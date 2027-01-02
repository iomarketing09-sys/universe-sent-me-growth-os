"""Read-only tenant growth memory facade over existing historical and live stores.

This module deliberately owns no storage. It composes established intelligence
readers so CGO and planning workflows can consume one provenance-aware snapshot.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path
from typing import Any


def _read_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    except (OSError, csv.Error):
        return []


def _first_existing_path(*paths: Path) -> Path:
    """Resolve canonical nested metrics paths with support for tenant legacy layouts."""
    return next((path for path in paths if path.is_file()), paths[0])


_METRIC_VALUE_FIELDS = (
    "reactions", "comments", "shares", "reach", "impressions", "views",
    "saved", "total_interactions", "engaged_users", "clicks", "video_views",
    "video_watch_time", "video_views_organic", "video_view_time",
    "video_complete_views", "page_impressions", "page_reach",
    "page_engaged_users",
)


def _snapshot_state(row: dict[str, str]) -> str:
    """Do not count an explicit no-insights/zero row as a successful capture."""
    status = str(row.get("status") or "").strip().lower()
    insights_available = str(row.get("insights_available") or "").strip().lower()
    if status == "captured" and insights_available in {"false", "0", "no"}:
        for field in _METRIC_VALUE_FIELDS:
            try:
                if float(row.get(field) or 0) > 0:
                    return "captured"
            except (TypeError, ValueError):
                continue
        return "no_data"
    return status


def _tenant_type(tenant_dir: Path) -> str:
    """Read the tenant business track without depending on the CGO orchestrator."""
    from modules.identity.config import resolve_config_path

    try:
        config_path = resolve_config_path(tenant_dir)
        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return "native_digital"
    if not isinstance(config, dict):
        return "native_digital"
    return str(config.get("tenant_type") or "native_digital").strip().lower()


def _product_model_codes(tenant_dir: Path) -> set[str]:
    """Load exact model codes from tenant product catalog and asset manifest."""
    codes: set[str] = set()
    for row in _read_rows(tenant_dir / "data" / "catalogo_con_assets.csv"):
        code = str(row.get("modelo") or "").strip()
        if code and code != "000000":
            codes.add(code)
    manifest_path = tenant_dir / "data" / "asset_manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            for model in (manifest.get("by_model") or {}).values():
                code = str(model.get("model_code") or "").strip()
                if code and code != "000000":
                    codes.add(code)
        except (OSError, json.JSONDecodeError, AttributeError):
            pass
    return codes


def _exact_product_model_code(asset_ref: str, caption: str, codes: set[str]) -> str:
    text = f"{asset_ref} {caption}"
    matches = [code for code in codes if re.search(r"(?<!\d)" + re.escape(code) + r"(?!\d)", text)]
    return matches[0] if len(matches) == 1 else ""


def _operational_evidence(tenant_dir: Path) -> dict[str, Any]:
    """Join current operational records by exact publication ID; never infer links."""
    def publication_identity_key(publication_id: str, platform: str = "") -> str:
        value = str(publication_id or "").strip()
        parts = value.split("_")
        if (
            str(platform or "").strip().lower() == "facebook"
            and len(parts) == 2
            and all(part.isdigit() for part in parts)
        ):
            return parts[-1]
        return value

    publication_rows = _read_rows(tenant_dir / "publication_log_week2.csv")
    published: dict[tuple[str, str], dict[str, str]] = {}
    scheduled: dict[tuple[str, str], dict[str, str]] = {}
    publication_ids: set[str] = set()
    for row in publication_rows:
        publication_id = str(row.get("publication_id") or "").strip()
        status = str(row.get("status") or "").strip().lower()
        if not publication_id or status not in {"published", "scheduled"}:
            continue
        platform = str(row.get("platform") or "").strip()
        identity = publication_identity_key(publication_id, platform)
        key = (platform.lower(), identity)
        target = published if status == "published" else scheduled
        current = target.get(key)
        if current is None or (
            not str(current.get("asset_filename") or "").strip()
            and str(row.get("asset_filename") or "").strip()
        ):
            target[key] = row
        if status == "published":
            publication_ids.update({publication_id, identity})

    # A confirmed publication supersedes any stale scheduled alias for the same ID.
    for key in published:
        scheduled.pop(key, None)

    context_by_id: dict[str, dict[str, Any]] = {}
    context_path = tenant_dir / "publication_contexts.json"
    if context_path.is_file():
        try:
            payload = json.loads(context_path.read_text(encoding="utf-8-sig"))
            if isinstance(payload, dict):
                for key, value in payload.items():
                    if isinstance(value, dict):
                        record_id = str(value.get("publication_id") or key).strip()
                        context_by_id[record_id] = value
                        context_by_id.setdefault(record_id.rsplit("_", 1)[-1], value)
        except (OSError, json.JSONDecodeError):
            pass

    review_path = _first_existing_path(
        tenant_dir / "metrics" / "publication_contexts_review.csv",
        tenant_dir / "publication_contexts_review.csv",
    )
    review_rows = _read_rows(review_path)
    for row in review_rows:
        record_id = str(row.get("id") or "").strip()
        if record_id:
            context_by_id.setdefault(record_id, {
                "publication_id": record_id,
                "asset_ref": row.get("asset_ref", ""),
                "character": row.get("personaje", ""),
                "meme_text": row.get("meme_text", ""),
                "caption": row.get("copy", ""),
            })
            context_by_id.setdefault(record_id.rsplit("_", 1)[-1], context_by_id[record_id])

    asset_text_by_name: dict[str, str] = {}
    asset_text_by_ref: dict[str, str] = {}
    for row in _read_rows(tenant_dir / "data" / "assets_meme_text.csv"):
        filename = str(row.get("filename") or "").strip()
        asset_ref = str(row.get("asset_ref") or "").strip()
        meme_text = str(row.get("meme_text") or "").strip()
        if meme_text:
            if filename:
                asset_text_by_name[filename.casefold()] = meme_text
            if asset_ref:
                asset_text_by_ref[asset_ref.casefold()] = meme_text

    tenant_type = _tenant_type(tenant_dir)
    is_physical_cro = tenant_type == "physical_cro"
    product_model_codes = _product_model_codes(tenant_dir) if is_physical_cro else set()
    identity_basis = (
        "product_model_code" if product_model_codes
        else "asset_reference" if is_physical_cro
        else "character"
    )
    scheduled_context_count = sum(
        bool(context_by_id.get(str(row.get("publication_id") or "").strip())
             or context_by_id.get(identity))
        for (_, identity), row in scheduled.items()
    )
    complete_context = partial_context = missing_context = 0
    exact_asset_text_recoveries = 0
    identity_complete = editorial_context_available = 0
    asset_identity_count = context_record_count = product_model_identity_count = 0
    context_by_platform: dict[str, dict[str, int]] = {}
    for (platform, identity), publication in published.items():
        publication_id = str(publication.get("publication_id") or identity).strip()
        short_id = identity
        context = dict(context_by_id.get(publication_id) or context_by_id.get(short_id) or {})
        asset_ref = str(context.get("asset_ref") or publication.get("asset_filename") or "").strip()
        meme_text = str(context.get("meme_text") or "").strip()
        if not meme_text and asset_ref:
            meme_text = asset_text_by_name.get(asset_ref.casefold(), "")
            if not meme_text:
                asset_key = asset_ref.split(" - ", 1)[0].strip().casefold()
                meme_text = asset_text_by_ref.get(asset_key, "")
            if meme_text:
                exact_asset_text_recoveries += 1
        character = str(context.get("character") or "").strip()
        caption = str(context.get("caption") or "").strip()
        if is_physical_cro and not caption:
            caption = str(publication.get("piece") or "").strip()
        has_asset = bool(asset_ref)
        has_meme = bool(meme_text)
        product_model_code = _exact_product_model_code(asset_ref, caption, product_model_codes)
        has_product_model = bool(product_model_code)
        has_identity = (
            has_asset and (has_product_model if identity_basis == "product_model_code" else True)
            if is_physical_cro else has_asset and bool(character)
        )
        has_editorial = has_meme or bool(caption)
        has_complete_context = has_asset and (bool(caption) if is_physical_cro else has_meme)
        identity_complete += int(has_identity)
        asset_identity_count += int(has_asset)
        context_record_count += int(bool(context))
        product_model_identity_count += int(has_product_model)
        editorial_context_available += int(has_editorial)
        platform_counts = context_by_platform.setdefault(platform or "unknown", {
            "published_publications": 0,
            "publications_with_asset": 0,
            "publications_with_asset_identity": 0,
            "publications_with_context_record": 0,
            "publications_with_product_model_identity": 0,
            "publications_with_character": 0,
            "publications_with_meme_text": 0,
            "publications_with_caption": 0,
            "publications_with_identity": 0,
            "publications_with_editorial_context": 0,
            "publications_with_complete_context": 0,
        })
        platform_counts["published_publications"] += 1
        platform_counts["publications_with_asset"] += int(has_asset)
        platform_counts["publications_with_asset_identity"] += int(has_asset)
        platform_counts["publications_with_context_record"] += int(bool(context))
        platform_counts["publications_with_product_model_identity"] += int(has_product_model)
        platform_counts["publications_with_character"] += int(bool(character))
        platform_counts["publications_with_meme_text"] += int(has_meme)
        platform_counts["publications_with_caption"] += int(bool(caption))
        platform_counts["publications_with_identity"] += int(has_identity)
        platform_counts["publications_with_editorial_context"] += int(has_editorial)
        platform_counts["publications_with_complete_context"] += int(has_complete_context)
        if has_complete_context:
            complete_context += 1
        elif has_asset or has_meme or character or caption:
            partial_context += 1
        else:
            missing_context += 1

    snapshot_path = _first_existing_path(
        tenant_dir / "metrics" / "metrics_snapshot_log.csv",
        tenant_dir / "metrics_snapshot_log.csv",
    )
    snapshots = _read_rows(snapshot_path)
    latest_snapshot_by_pair: dict[tuple[str, str, str], tuple[str, str]] = {}
    for row in snapshots:
        publication_id = str(row.get("publication_id") or "").strip()
        window = str(row.get("window") or "").strip()
        platform = str(row.get("platform") or "").strip().lower()
        identity = publication_identity_key(publication_id, platform)
        if (platform, identity) not in published or not window:
            continue
        pair = (platform, identity, window)
        observed_at = str(row.get("captured_at_utc") or row.get("created_at") or "")
        current = latest_snapshot_by_pair.get(pair)
        if current is None or observed_at >= current[0]:
            latest_snapshot_by_pair[pair] = (observed_at, _snapshot_state(row))
    captured_pairs = {pair for pair, (_, status) in latest_snapshot_by_pair.items() if status == "captured"}
    pending_pairs = {pair for pair, (_, status) in latest_snapshot_by_pair.items() if status in {"pending", ""}}
    failed_pairs = {pair for pair, (_, status) in latest_snapshot_by_pair.items() if status in {"failed", "no_data", "skipped"}}

    experiment_rows = _read_rows(tenant_dir / "experiment_log.csv")
    linked_hypotheses = sum(
        bool(str(row.get("hypothesis_id") or "").strip())
        and (
            str(row.get("meta_id") or "").strip() in publication_ids
            or bool(str(row.get("platform_native_id") or "").strip())
        )
        for row in experiment_rows
    )

    return {
        "published_publications": len(published),
        "scheduled_publications": len(scheduled),
        "scheduled_publications_with_context": scheduled_context_count,
        "scheduled_context_coverage_pct": round(
            scheduled_context_count / len(scheduled) * 100, 2
        ) if scheduled else None,
        "publications_with_complete_context": complete_context,
        "publications_with_partial_context": partial_context,
        "publications_missing_context": missing_context,
        "publications_with_identity": identity_complete,
        "identity_basis": identity_basis,
        "publications_with_asset_identity": asset_identity_count,
        "publications_with_context_record": context_record_count,
        "publications_with_product_model_identity": product_model_identity_count,
        "publications_with_editorial_context": editorial_context_available,
        "exact_asset_text_recoveries": exact_asset_text_recoveries,
        "context_coverage_pct": round(complete_context / len(published) * 100, 2) if published else None,
        "identity_coverage_pct": round(identity_complete / len(published) * 100, 2) if published else None,
        "asset_identity_coverage_pct": round(asset_identity_count / len(published) * 100, 2) if published else None,
        "context_record_coverage_pct": round(context_record_count / len(published) * 100, 2) if published else None,
        "product_model_identity_coverage_pct": round(product_model_identity_count / len(published) * 100, 2) if published else None,
        "editorial_context_coverage_pct": round(editorial_context_available / len(published) * 100, 2) if published else None,
        "context_by_platform": context_by_platform,
        "captured_metric_windows": len(captured_pairs),
        "pending_metric_windows": len(pending_pairs),
        "failed_or_no_data_metric_windows": len(failed_pairs),
        "publications_with_captured_metrics": len({(platform, identity) for platform, identity, _ in captured_pairs}),
        "experiment_observations_linked_to_hypotheses": linked_hypotheses,
        "experiment_observations_without_hypothesis": max(0, len(experiment_rows) - linked_hypotheses),
        "source_rows": {
            "publication_log": len(publication_rows),
            "publication_context_review": len(review_rows),
            "metrics_snapshots": len(snapshots),
            "experiment_log": len(experiment_rows),
        },
    }


def build_growth_memory_snapshot(
    tenant_id: str, base_path: str | Path, *, as_of: date | None = None,
) -> dict[str, Any]:
    """Build a compact, read-only evidence snapshot for a tenant."""
    from modules.intelligence.asset_intelligence import AssetIntelligence
    from modules.intelligence.historical_baseline import (
        get_publicaciones_con_metricas,
        get_signals_by_formato,
        load_asset_inventory,
        load_historical_experiments,
        load_reuse_queue,
    )

    root = Path(base_path)
    tenant_dir = root / "tenants" / tenant_id
    publications = get_publicaciones_con_metricas(tenant_id, root)
    historical_formats = get_signals_by_formato(tenant_id, root)
    inventory = load_asset_inventory(tenant_id, root)
    reuse_history = load_reuse_queue(tenant_id, root)
    experiments = load_historical_experiments(tenant_id, root)

    asset_intelligence = AssetIntelligence(tenant_id, root)
    character_rows = asset_intelligence.get_character_performance()

    # The validated reconstruction is a separate evidence source from the
    # legacy August cut and the descriptive asset ledger. Keep its metric
    # families separate; never merge lifetime values into E24/E72 snapshots.
    validated_history: dict[str, Any] = {}
    validated_history_status = "unavailable"
    validated_history_error = ""
    validated_history_path = (
        tenant_dir / "reports" / "historical_intelligence_2026"
        / "validated_2026-12-16" / "publication_metrics_validated_2026.csv"
    )
    if validated_history_path.is_file():
        try:
            from modules.intelligence.validated_history import build_historical_analysis

            validated_history = build_historical_analysis(tenant_dir)
            validated_history_status = "available"
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            validated_history_status = "blocked"
            validated_history_error = f"{type(exc).__name__}: {exc}"
    characters = [
        {"label": name, **stats, "evidence_level": "ledger_descriptive_unresolved_label"}
        for name, stats in sorted(
            character_rows.items(), key=lambda item: item[1].get("avg_impressions", 0), reverse=True
        )
    ]
    format_rows = asset_intelligence.get_format_performance()
    formats = [
        {"format": name, **stats, "evidence_level": "ledger_descriptive_filename_heuristic"}
        for name, stats in sorted(
            format_rows.items(), key=lambda item: item[1].get("avg_impressions", 0), reverse=True
        )
    ]
    top_assets = asset_intelligence.get_top_assets(min_tier="MID", limit=10)
    reuse_candidates = asset_intelligence.get_assets_for_reuse(
        exclude_recent_days=30, as_of=as_of,
    )

    sources = {
        "historical_publications": str(tenant_dir / "historical/publications/cortes_diarios_agosto_2026.csv"),
        "historical_assets": str(tenant_dir / "historical/assets/inventario_memes.csv"),
        "historical_reuse": str(tenant_dir / "reports/historical_intelligence_2026/validated_2026-12-16/asset_publication_metrics_validated_2026.csv"),
        "asset_performance": str(tenant_dir / "data/meta_exports/asset_performance_ledger.csv"),
        "historical_experiments": str(tenant_dir / "historical/experiments/experimentos_históricos.csv"),
    }
    present_sources = [name for name, path in sources.items() if Path(path).is_file()]
    missing_sources = [name for name, path in sources.items() if not Path(path).is_file()]
    operational = _operational_evidence(tenant_dir)
    context_gap = operational["publications_missing_context"] + operational["publications_with_partial_context"]
    operational_evidence_available = any(
        operational["source_rows"].get(key, 0) > 0
        for key in ("publication_log", "publication_context_review", "metrics_snapshots", "experiment_log")
    )
    published_count = operational["published_publications"]
    publications_without_metrics = max(
        0, published_count - operational["publications_with_captured_metrics"]
    )
    measurement_gap = bool(published_count and publications_without_metrics)
    if not present_sources and not operational_evidence_available:
        health_status = "unavailable"
        health_reason = "No hay fuentes históricas ni evidencia operativa disponible para este tenant."
    elif context_gap or measurement_gap:
        health_status = "partial"
        details = []
        if context_gap:
            details.append(f"{context_gap} publicaciones tienen contexto incompleto")
        if measurement_gap:
            details.append(f"{publications_without_metrics} publicaciones no tienen métricas capturadas")
        health_reason = "Evidencia operativa incompleta: " + "; ".join(details) + "."
    else:
        health_status = "ok"
        health_reason = (
            "Evidencia operativa completa; las fuentes históricas legacy ausentes son opcionales para este tenant."
            if missing_sources else
            "Fuentes históricas disponibles y evidencia operativa completa."
        )

    return {
        "tenant_id": tenant_id,
        "as_of": (as_of or date.today()).isoformat(),
        "mode": "read_only_composite",
        "counts": {
            "historical_publications_with_metrics": len(publications),
            "character_performance_groups": len(characters),
            "format_performance_groups": len(formats),
            "historical_format_groups": len(historical_formats),
            "historical_inventory_assets": len(inventory),
            "historical_reuse_records": len(reuse_history),
            "historical_experiments": len(experiments),
            "validated_historical_publications": validated_history.get("source_summary", {}).get("publication_export_rows", 0),
            "validated_asset_publication_links": validated_history.get("source_summary", {}).get("verified_asset_metric_links_across_sources", 0),
            "validated_unique_asset_linked_publications": validated_history.get("source_summary", {}).get("unique_asset_linked_publications_across_sources", 0),
            "validated_character_groups": len(validated_history.get("by_character", [])),
            "validated_format_groups": len(validated_history.get("by_format", [])),
            "ranked_assets": len(top_assets),
            "eligible_reuse_candidates": len(reuse_candidates),
            **operational,
        },
        "health": {
            "status": health_status,
            "context_gap_publications": context_gap,
            "reason": health_reason,
            "missing_sources": missing_sources,
            "optional_missing_sources": missing_sources,
            "required_sources_missing": [],
            "publications_without_metrics": publications_without_metrics,
            "operational_evidence_available": operational_evidence_available,
        },
        "signals": {
            "characters": characters[:10],
            "formats": formats[:10],
            "historical_formats": historical_formats[:10],
            "validated_characters": validated_history.get("by_character", []),
            "validated_formats": validated_history.get("by_format", []),
            "validated_snapshot_character_signals": validated_history.get("by_character_snapshot_supplement", []),
            "validated_lifetime_character_signals": validated_history.get("by_character_lifetime_supplement", []),
            "top_assets": top_assets,
            "reuse_candidates": reuse_candidates[:20],
            "reuse_candidates_for_planner": reuse_candidates,
        },
        "provenance": {
            "present_sources": present_sources,
            "missing_sources": missing_sources,
            "source_paths": sources,
            "historical_sources_scope": "optional_legacy",
            "historical_sources_note": (
                "Estas fuentes describen históricos legacy disponibles por tenant; su ausencia no es por sí sola un fallo operativo."
            ),
            "validated_history": {
                "status": validated_history_status,
                "path": str(validated_history_path),
                "dataset_version": validated_history.get("dataset_version"),
                "error": validated_history_error,
                "analysis_limits": validated_history.get("analysis_limits", []),
            },
            "rules": [
                "Validated historical reconstruction is exposed as a separate evidence family; it does not overwrite legacy or operational records.",
                "Validated export metrics, E24/E72 snapshots, lifetime recovery, and direct Meta counters remain separate and are never pooled.",
                "Validated character groups require confirmed asset-to-publication joins and a single recognized character.",
                "Historical observations are evidence, not automatic causal conclusions.",
                "Ledger character labels are descriptive and are not canonical identities.",
                "Ledger filename-derived format labels are heuristics, not validated editorial classifications.",
                "Reuse candidates exclude assets without proven publication dates.",
                "No historical rows are copied into active publication or metrics logs.",
                "Native-digital context completeness uses asset plus meme text; physical-CRO context completeness uses asset plus caption.",
                "Physical-CRO product model identity is counted only when an exact model code matches the tenant catalog or asset manifest; otherwise identity falls back to the exact asset reference.",
            ],
        },
    }
