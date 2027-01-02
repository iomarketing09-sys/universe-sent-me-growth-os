"""daily_pipeline: estado local del día por tenant (sin red)."""

from __future__ import annotations

from modules.cgo.capabilities._common import (
    ads_summary,
    count_csv_rows,
    publication_log_summary,
    schedule_path,
    snapshot_age_days,
)
from modules.cgo.gates import gate_config, gate_track
from modules.cgo.result import (
    CgoContext,
    CgoResult,
    action,
    status_from,
)
from modules.cgo.tracks import PHYSICAL_CRO, tenant_track


def run(ctx: CgoContext, tenant_id: str) -> CgoResult:
    gates = [gate_track(ctx, "daily_pipeline", tenant_id)]
    config_gate, _ = gate_config(ctx, tenant_id)
    gates.append(config_gate)

    tenant_dir = ctx.tenant_path(tenant_id)
    actions = []
    next_actions = []

    age = snapshot_age_days(tenant_dir)
    if age is None:
        actions.append(action("snapshot", "warn", "Sin snapshot de sync legible."))
        next_actions.append("Ejecutar scripts/sync_all.py para el tenant")
    else:
        state = "ok" if age <= 3 else "warn"
        actions.append(action("snapshot", state, f"Snapshot de hace {age} días."))

    path = schedule_path(tenant_dir)
    rows = count_csv_rows(path)
    future_rows = 0
    if path is None:
        actions.append(action("schedule", "warn", "Sin calendario de publicación."))
        next_actions.append("Crear el calendario (meta_import.csv o future_schedule.csv)")
    else:
        try:
            from modules.intelligence import build_schedule

            future_rows = len(build_schedule(
                tenant_id,
                source="meta_import",
                meta_import_path=path,
                future_only=True,
            ))
            schedule_state = "ok" if future_rows else "warn"
            detail = (
                f"{rows} slots en {path.name}; {future_rows} futuros."
                if future_rows
                else f"{rows} slots en {path.name}; sin slots futuros."
            )
            actions.append(action("schedule", schedule_state, detail))
            if not future_rows:
                next_actions.append("Preparar y aprobar nuevos slots; el calendario actual ya no tiene publicaciones futuras.")
        except Exception as exc:
            actions.append(action(
                "schedule", "warn",
                f"No se pudo validar vigencia del calendario: {type(exc).__name__}",
            ))
            next_actions.append("Revisar fechas y formato del calendario antes de programar.")
            future_rows = None

    publication_counts, overdue_scheduled = publication_log_summary(
        tenant_dir / "publication_log_week2.csv"
    )
    published = publication_counts.get("published", 0)
    scheduled = publication_counts.get("scheduled", 0)
    unverified = publication_counts.get("unverified", 0)
    publication_state = "warn" if overdue_scheduled or unverified else "ok"
    publication_detail = (
        f"{published} publicadas; {scheduled} programadas"
        f" ({overdue_scheduled} vencidas); "
        f"{unverified} sin verificar; "
        f"{publication_counts.get('skipped', 0)} omitidas; "
        f"{publication_counts.get('cancelled', 0)} canceladas; "
        f"{publication_counts.get('deleted', 0)} eliminadas."
    )
    actions.append(action("publication_log", publication_state, publication_detail))
    if overdue_scheduled:
        next_actions.append(
            f"Conciliar {overdue_scheduled} publicaciones programadas con fecha vencida; "
            "no marcarlas como publicadas sin confirmación externa."
        )
    if unverified:
        next_actions.append(
            f"Resolver {unverified} publicaciones unverified antes de reintentar sus slots."
        )

    try:
        ads = ads_summary(ctx, tenant_id)
        actions.append(
            action(
                "ads",
                "ok",
                f"campañas={ads.get('campaigns')}, gasto={ads.get('spend')}, "
                f"conversaciones={ads.get('conversations')}",
            )
        )
        ads_data = ads
    except Exception as exc:
        actions.append(action("ads", "skip", f"Sin datos locales de ads: {type(exc).__name__}"))
        ads_data = {}

    monetization_data = {}
    try:
        from modules.intelligence import MonetizationAgent

        monetization = MonetizationAgent(tenant_id, base_path=str(ctx.base_path)).summary(
            since=ctx.since, until=ctx.until
        )
        if monetization.get("configured"):
            monetization_data = monetization
            threshold = (monetization.get("money") or {}).get("payout_threshold") or {}
            state = "warn" if monetization.get("warnings") else "ok"
            detail = (
                f"pipeline ${float((monetization.get('money') or {}).get('pipeline_net') or 0):,.2f} | "
                f"faltan ${float(threshold.get('remaining') or 0):,.2f} para el umbral"
                if threshold
                else "Ledger de monetización disponible."
            )
            actions.append(
                action("monetization", state, detail)
            )
            next_actions.extend((monetization.get("next_actions") or [])[:2])
        else:
            actions.append(action("monetization", "skip", "Sin datos de monetización."))
    except Exception as exc:
        actions.append(
            action("monetization", "skip", f"Sin ledger legible: {type(exc).__name__}")
        )

    growth_memory_data = {}
    try:
        from modules.intelligence.tenant_growth_memory import build_growth_memory_snapshot

        growth_memory_data = build_growth_memory_snapshot(tenant_id, ctx.base_path)
        counts = growth_memory_data["counts"]
        health = growth_memory_data.get("health", {})
        identity_basis = counts.get("identity_basis")
        identity_label = {
            "product_model_code": "modelos de producto",
            "asset_reference": "assets",
            "character": "personajes",
        }.get(identity_basis, "identidades")
        asset_identity_detail = (
            "" if identity_basis == "asset_reference" else
            f"assets identificables en {counts.get('publications_with_asset_identity', 0)} "
            f"({counts.get('asset_identity_coverage_pct', 0)}%); "
        )
        actions.append(action(
            "growth_memory",
            "warn" if health.get("status") == "partial" else (
                "ok" if counts["historical_publications_with_metrics"] or counts["ranked_assets"] else "skip"
            ),
            (
                f"Historial legado: {counts['historical_publications_with_metrics']} publicaciones; "
                f"reconstrucción validada: {counts.get('validated_historical_publications', 0)} publicaciones, "
                f"{counts.get('validated_asset_publication_links', 0)} vínculos verificados, "
                f"{counts.get('validated_character_groups', 0)} grupos de personaje y "
                f"{counts.get('validated_format_groups', 0)} formatos. "
                f"Ledger descriptivo: {counts['character_performance_groups']} grupos de etiquetas, "
                f"{counts['format_performance_groups']} formatos. "
                f"Operación actual: {counts.get('published_publications', 0)} publicadas, "
                f"{counts.get('scheduled_publications', 0)} programadas; "
                f"{counts.get('publications_with_complete_context', 0)} contextos completos; "
                f"{identity_label} identificados en {counts.get('publications_with_identity', 0)} "
                f"({counts.get('identity_coverage_pct', 0)}%); "
                f"{asset_identity_detail}"
                f"registro de contexto canónico en {counts.get('publications_with_context_record', 0)} "
                f"({counts.get('context_record_coverage_pct', 0)}%); "
                f"contexto editorial en {counts.get('publications_with_editorial_context', 0)} "
                f"({counts.get('editorial_context_coverage_pct', 0)}%); "
                f"{health.get('context_gap_publications', 0)} contextos incompletos; "
                f"{counts.get('captured_metric_windows', 0)} ventanas métricas capturadas; "
                f"{counts.get('experiment_observations_linked_to_hypotheses', 0)} observaciones vinculadas a hipótesis."
            ),
            mode=growth_memory_data["mode"],
            health=health.get("status", "unknown"),
            sources_loaded=len(growth_memory_data["provenance"]["present_sources"]),
            sources_missing=len(growth_memory_data["provenance"]["missing_sources"]),
        ))
    except Exception as exc:
        actions.append(action(
            "growth_memory", "warn",
            f"No se pudo construir la memoria de crecimiento: {type(exc).__name__}: {exc}",
        ))

    track = tenant_track(tenant_id, ctx.base_path)
    if track == PHYSICAL_CRO:
        actions.append(
            action(
                "reuse",
                "ok",
                "Tenant de producto: la restricción es inventario, no la ventana de 30 días.",
            )
        )

    status = status_from(gates, actions)
    reason = "; ".join(gate.reason for gate in gates if gate.state not in ("PASS", "SKIP"))
    return CgoResult(
        capability="daily_pipeline",
        tenant_id=tenant_id,
        status=status,
        dry_run=ctx.dry_run,
        gates=gates,
        actions=actions,
        next_actions=next_actions,
        reason=reason,
        data={
            "schedule_rows": rows,
            "future_schedule_rows": future_rows,
            "published_rows": published,
            "scheduled_rows": scheduled,
            "overdue_scheduled_rows": overdue_scheduled,
            "unverified_rows": unverified,
            "publication_status_counts": publication_counts,
            "snapshot_age_days": age,
            "ads": ads_data,
            "monetization": monetization_data,
            "growth_memory": growth_memory_data,
        },
    )
