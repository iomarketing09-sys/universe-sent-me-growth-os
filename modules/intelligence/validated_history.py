"""Read-only analytics over the validated historical reconstruction.

This bridge deliberately does not write to the operational snapshot ledger,
experiment log, hypothesis bank, publication contexts, or source datasets.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

KNOWN_CHARACTERS = {
    "Universe", "Wilfred", "Elara", "Ganso", "Payaso", "Kiri",
    "Evan", "Fantasma", "Kael", "Maeve", "Silvio", "Chipitillo",
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Validated source missing: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _number(value: Any) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        result = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return result if result >= 0 else None


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 3) if values else None


def _group_stats(rows: list[dict[str, str]], label: str) -> dict[str, Any]:
    interactions = [v for r in rows if (v := _number(r.get("interactions"))) is not None]
    impressions = [v for r in rows if (v := _number(r.get("impressions"))) is not None]
    shares = [v for r in rows if (v := _number(r.get("shares"))) is not None]
    rates = []
    e24 = [v for r in rows if (v := _number(r.get("snapshot_total_interactions_e24"))) is not None]
    e72 = [v for r in rows if (v := _number(r.get("snapshot_total_interactions_e72"))) is not None]
    for row in rows:
        i, s = _number(row.get("interactions")), _number(row.get("shares"))
        if i is not None and i > 0 and s is not None:
            rates.append(s / i)
    return {
        "group": label,
        "publications": len(rows),
        "interactions_n": len(interactions),
        "median_interactions": _median(interactions),
        "median_impressions": _median(impressions),
        "median_shares": _median(shares),
        "median_shares_per_interaction": _median(rates),
        "snapshot_e24_n": len(e24),
        "median_snapshot_interactions_e24": _median(e24),
        "snapshot_e72_n": len(e72),
        "median_snapshot_interactions_e72": _median(e72),
    }


def _single_character(value: str) -> str | None:
    raw = (value or "").strip()
    if raw in KNOWN_CHARACTERS:
        return raw
    # Some rows serialize a one-element Python list; accept only exact singleton forms.
    for name in KNOWN_CHARACTERS:
        if raw in {f"['{name}']", f'["{name}"]'}:
            return name
    return None


def build_historical_analysis(tenant_dir: Path) -> dict[str, Any]:
    validated = tenant_dir / "reports" / "historical_intelligence_2026" / "validated_2026-12-16"
    checks = _read_csv(validated / "validation_checks_2026.csv")
    failed_high = [
        row for row in checks
        if row.get("status") == "FAIL" and row.get("severity") == "high"
    ]
    if failed_high:
        raise ValueError(f"High-severity validation failures block analysis: {failed_high}")

    publications = _read_csv(validated / "publication_metrics_validated_2026.csv")
    asset_rows = _read_csv(validated / "asset_publication_metrics_validated_2026.csv")
    summary = json.loads((validated / "build_summary_2026.json").read_text(encoding="utf-8"))
    supplemental_path = (
        tenant_dir / "reports" / "historical_intelligence_2026"
        / "supplemental_recovery_2026-12-16"
        / "asset_publication_snapshot_links_supplemental_2026.csv"
    )
    supplemental_links = _read_csv(supplemental_path) if supplemental_path.is_file() else []
    lifetime_path = (
        tenant_dir / "reports" / "historical_intelligence_2026"
        / "lifetime_recovery_2026-12-16"
        / "asset_publication_lifetime_metrics_supplemental_2026.csv"
    )
    lifetime_links = _read_csv(lifetime_path) if lifetime_path.is_file() else []
    lifetime_links = [row for row in lifetime_links if row.get("verdict") == "Confirmado"]
    meta_graph_direct_path = (
        tenant_dir / "reports" / "historical_intelligence_2026"
        / "meta_graph_direct_2026-12-16" / "reconciliation"
        / "meta_graph_direct_asset_links_2026-12-16.csv"
    )
    meta_graph_direct_links = _read_csv(meta_graph_direct_path) if meta_graph_direct_path.is_file() else []

    # One row per export record/permalink; this dataset is already reconciled to source exports.
    publication_rows = []
    seen_publications = set()
    for row in publications:
        key = (row.get("canonical_post_id") or "").strip() or (row.get("permalink") or "").strip()
        if not key or key in seen_publications:
            continue
        seen_publications.add(key)
        publication_rows.append(row)

    by_format: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in publication_rows:
        fmt = (row.get("content_type") or "").strip().lower()
        if fmt in {"foto", "photo"}:
            fmt = "Foto/Photo"
        elif fmt == "reel":
            fmt = "Reel"
        elif fmt == "texto":
            fmt = "Texto"
        else:
            fmt = "No clasificado"
        by_format[fmt].append(row)

    # Character comparisons use only confirmed, metric-joined asset links and
    # deduplicate at publication grain (not asset-row grain).
    by_post: dict[str, dict[str, str]] = {}
    character_by_post: dict[str, set[str]] = defaultdict(set)
    for row in asset_rows:
        post_id = (row.get("facebook_post_id") or "").strip()
        if not post_id or row.get("metric_join_status") not in {
            "exact_post_id", "exact_asset_name_month",
            "asset_name_month_timestamp_disambiguated",
        }:
            continue
        if row.get("asset_status") not in {
            "confirmed_in_month", "confirmed_in_july", "confirmed_cross_month",
        }:
            continue
        by_post.setdefault(post_id, {
            "interactions": row.get("interactions", ""),
            "impressions": row.get("impressions", ""),
            "shares": row.get("shares", ""),
            "snapshot_total_interactions_e24": (
                row.get("snapshot_total_interactions_e24", "")
                if row.get("snapshot_status_e24") == "Captured" else ""
            ),
            "snapshot_total_interactions_e72": (
                row.get("snapshot_total_interactions_e72", "")
                if row.get("snapshot_status_e72") == "Captured" else ""
            ),
        })
        character = _single_character(row.get("character", ""))
        if character:
            character_by_post[post_id].add(character)

    by_character: dict[str, list[dict[str, str]]] = defaultdict(list)
    for post_id, metrics in by_post.items():
        chars = character_by_post.get(post_id, set())
        if len(chars) == 1:
            by_character[next(iter(chars))].append(metrics)

    format_stats = [
        _group_stats(rows, label) for label, rows in sorted(by_format.items())
    ]
    character_stats = [
        _group_stats(rows, label) for label, rows in sorted(by_character.items())
    ]
    character_stats.sort(
        key=lambda item: (item["median_interactions"] is None, -(item["median_interactions"] or 0))
    )

    # Supplemental links use snapshot windows, not lifetime export metrics.
    # Keep this analysis separate and deduplicate by publication ID.
    snapshot_by_post: dict[str, dict[str, Any]] = {}
    snapshot_character_by_post: dict[str, set[str]] = defaultdict(set)
    for row in supplemental_links:
        post_id = (row.get("facebook_post_id") or "").strip()
        if not post_id:
            continue
        record = snapshot_by_post.setdefault(post_id, {"e24": [], "e72": []})
        if row.get("e24_captured") == "true":
            value = _number(row.get("e24_total_interactions"))
            if value is not None:
                record["e24"].append(value)
        if row.get("e72_captured") == "true":
            value = _number(row.get("e72_total_interactions"))
            if value is not None:
                record["e72"].append(value)
        character = _single_character(row.get("character", ""))
        if character:
            snapshot_character_by_post[post_id].add(character)

    snapshot_by_character: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for post_id, metrics in snapshot_by_post.items():
        chars = snapshot_character_by_post.get(post_id, set())
        if len(chars) == 1:
            snapshot_by_character[next(iter(chars))].append(metrics)

    snapshot_character_stats = []
    for character, rows in sorted(snapshot_by_character.items()):
        e24 = [value for row in rows for value in row["e24"]]
        e72 = [value for row in rows for value in row["e72"]]
        snapshot_character_stats.append({
            "group": character,
            "publications": len(rows),
            "snapshot_e24_n": len(e24),
            "median_snapshot_interactions_e24": _median(e24),
            "snapshot_e72_n": len(e72),
            "median_snapshot_interactions_e72": _median(e72),
        })

    # Meta Graph lifetime recovery is a third, independent metric source.
    # Keep one record per exact publication ID and never merge it into E0/E24/E72.
    lifetime_by_post: dict[str, dict[str, Any]] = {}
    lifetime_character_by_post: dict[str, set[str]] = defaultdict(set)
    for row in lifetime_links:
        if row.get("verdict") != "Confirmado":
            continue
        post_id = (row.get("facebook_post_id") or "").strip()
        if not post_id:
            continue
        lifetime_by_post.setdefault(post_id, {
            "views": _number(row.get("views_lifetime")),
            "engagements": _number(row.get("engagements_lifetime")),
            "saves": _number(row.get("saves_lifetime")),
            "net_follows": _number(row.get("net_follows_lifetime")),
        })
        character = _single_character(row.get("character", ""))
        if character:
            lifetime_character_by_post[post_id].add(character)

    lifetime_by_character: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for post_id, metrics in lifetime_by_post.items():
        chars = lifetime_character_by_post.get(post_id, set())
        if len(chars) == 1:
            lifetime_by_character[next(iter(chars))].append(metrics)

    lifetime_character_stats = []
    for character, rows in sorted(lifetime_by_character.items()):
        views = [r["views"] for r in rows if r["views"] is not None]
        engagements = [r["engagements"] for r in rows if r["engagements"] is not None]
        saves = [r["saves"] for r in rows if r["saves"] is not None]
        net_follows = [r["net_follows"] for r in rows if r["net_follows"] is not None]
        lifetime_character_stats.append({
            "group": character,
            "publications": len(rows),
            "views_lifetime_n": len(views),
            "median_views_lifetime": _median(views),
            "engagements_lifetime_n": len(engagements),
            "median_engagements_lifetime": _median(engagements),
            "saves_lifetime_n": len(saves),
            "median_saves_lifetime": _median(saves),
            "net_follows_lifetime_n": len(net_follows),
            "median_net_follows_lifetime": _median(net_follows),
        })

    # Direct Graph counters are a fourth, independent source. Carousel rows
    # are deduplicated by post ID before calculating publication-level metrics.
    meta_graph_by_post: dict[str, dict[str, str]] = {}
    for row in meta_graph_direct_links:
        post_id = (row.get("facebook_post_id") or "").strip()
        if post_id:
            meta_graph_by_post.setdefault(post_id, row)
    graph_metric_fields = {
        "reactions": "reactions_lifetime_at_capture",
        "comments": "comments_lifetime_at_capture",
        "shares": "shares_lifetime_at_capture",
        "public_interactions": "public_interactions_sum",
        "post_clicks": "post_clicks_lifetime_at_capture",
    }
    meta_graph_direct_metrics = {
        "publications": len(meta_graph_by_post),
        "asset_links": len(meta_graph_direct_links),
        "capture_timestamps_utc": sorted({
            row.get("captured_at_utc", "") for row in meta_graph_by_post.values()
            if row.get("captured_at_utc")
        }),
    }
    for label, source_field in graph_metric_fields.items():
        values = [value for row in meta_graph_by_post.values()
                  if (value := _number(row.get(source_field))) is not None]
        meta_graph_direct_metrics[f"{label}_n"] = len(values)
        meta_graph_direct_metrics[f"median_{label}"] = _median(values)
        meta_graph_direct_metrics[f"total_{label}"] = round(sum(values), 3) if values else None

    existing_verified_links = sum(summary["asset_metric_joins"][k] for k in (
        "exact_post_id", "exact_asset_name_month", "asset_name_month_timestamp_disambiguated"
    ))
    all_verified_links = existing_verified_links + len(supplemental_links) + len(lifetime_links) + len(meta_graph_direct_links)
    unresolved_after_all_sources = max(0, summary["asset_metric_joins"]["no_verified_metric_join"]
        - len(supplemental_links) - len(lifetime_links) - len(meta_graph_direct_links))

    candidates = []
    eligible_formats = [r for r in format_stats if r["publications"] >= 20 and r["median_interactions"] is not None]
    if len(eligible_formats) >= 2:
        candidates.append({
            "candidate_id": "DRAFT-FORMAT-001",
            "question": "¿El formato Reel supera a Foto/Photo en interacciones por publicación?",
            "evidence": eligible_formats,
            "status": "draft_for_operator_review",
            "guardrail": "Comparación descriptiva; controlar fecha, personaje y distribución antes de atribuir causalidad.",
        })
    eligible_chars = [r for r in character_stats if r["publications"] >= 10 and r["median_interactions"] is not None]
    if len(eligible_chars) >= 2:
        candidates.append({
            "candidate_id": "DRAFT-CHARACTER-001",
            "question": "¿Qué personajes muestran diferencias consistentes en interacciones por publicación?",
            "evidence": eligible_chars,
            "status": "draft_for_operator_review",
            "guardrail": "Solo personajes con vínculo individual verificable; excluir multi-personaje y vínculos ambiguos.",
        })

    character_attributed = sum(item["publications"] for item in character_stats)
    unique_joined_posts = len(by_post)

    return {
        "tenant_id": tenant_dir.name,
        "dataset_version": "validated_2026-12-16",
        "source_summary": {
            "publication_export_rows": summary["publication_export_rows"],
            "asset_map_rows": summary["asset_map_rows"],
            "verified_asset_metric_joins": sum(summary["asset_metric_joins"][k] for k in (
                "exact_post_id", "exact_asset_name_month", "asset_name_month_timestamp_disambiguated"
            )),
            "unjoined_asset_rows": summary["asset_metric_joins"]["no_verified_metric_join"],
            "supplemental_snapshot_asset_links": len(supplemental_links),
            "supplemental_lifetime_asset_links": len(lifetime_links),
            "supplemental_meta_graph_direct_asset_links": len(meta_graph_direct_links),
            "supplemental_meta_graph_direct_publications": len(meta_graph_by_post),
            "verified_asset_metric_links_across_sources": all_verified_links,
            "unjoined_asset_rows_after_supplement": unresolved_after_all_sources,
            "verified_asset_metric_link_coverage_pct": round(
                all_verified_links / summary["asset_map_rows"] * 100, 2
            ) if summary["asset_map_rows"] else None,
            "snapshot_rows": summary["snapshot_rows"],
            "snapshot_publications": summary["snapshot_normalized_unique_publications"],
            "unique_verified_asset_linked_publications": unique_joined_posts,
            "unique_snapshot_linked_asset_publications": len(snapshot_by_post),
            "unique_lifetime_linked_asset_publications": len(lifetime_by_post),
            "unique_meta_graph_direct_linked_asset_publications": len(meta_graph_by_post),
            "unique_asset_linked_publications_across_sources": len(set(by_post) | set(snapshot_by_post) | set(lifetime_by_post) | set(meta_graph_by_post)),
            "single_character_attributed_publications": character_attributed,
            "single_character_attributed_snapshot_supplement_publications": sum(
                item["publications"] for item in snapshot_character_stats
            ),
            "single_character_attributed_lifetime_supplement_publications": sum(
                item["publications"] for item in lifetime_character_stats
            ),
            "unattributed_or_multi_character_publications": unique_joined_posts - character_attributed,
        },
        "analysis_limits": [
            "No se analizan franjas horarias: la validación detectó un offset temporal no resuelto.",
            f"La cola original tenía 99 relaciones sin unión; después de snapshots, lifetime y Meta Graph Direct quedan {unresolved_after_all_sources} sin métrica verificable.",
            "Métricas de publicación deduplicadas por ID; no sumar filas multi-asset.",
            "El suplemento de snapshots E0/E24/E72 y la recuperación lifetime de Meta Graph se analizan como fuentes independientes.",
            "Las métricas lifetime recuperadas por ID exacto se capturaron el 2026-12-16 y no son ventanas temporales comparables.",
            "No_Data y Pending no se interpretan como cero.",
            "Los candidatos son borradores descriptivos, no hipótesis aprobadas ni veredictos.",
        ],
        "by_format": format_stats,
        "by_character": character_stats,
        "by_character_snapshot_supplement": snapshot_character_stats,
        "by_character_lifetime_supplement": lifetime_character_stats,
        "meta_graph_direct_metrics": meta_graph_direct_metrics,
        "hypothesis_candidates": candidates,
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# Universe Sent Me — análisis histórico conectado a Intelligence",
        "",
        f"Dataset: {result['dataset_version']} | Tenant: {result['tenant_id']}",
        "",
        "## Cobertura",
        "",
    ]
    for key, value in result["source_summary"].items():
        lines.append(f"- {key}: {value}")
    lines += ["", "## Rendimiento por formato", "", "| Formato | Publicaciones | Mediana interacciones | Mediana impresiones | Mediana shares |", "|---|---:|---:|---:|---:|"]
    for row in result["by_format"]:
        lines.append(f"| {row['group']} | {row['publications']} | {row['median_interactions']} | {row['median_impressions']} | {row['median_shares']} |")
    lines += ["", "## Rendimiento por personaje (vínculo individual verificado)", "", "| Personaje | Publicaciones | Mediana interacciones | Mediana impresiones | Mediana shares | E24 (n / mediana) | E72 (n / mediana) |", "|---|---:|---:|---:|---:|---:|---:|"]
    for row in result["by_character"]:
        lines.append(f"| {row['group']} | {row['publications']} | {row['median_interactions']} | {row['median_impressions']} | {row['median_shares']} | {row['snapshot_e24_n']} / {row['median_snapshot_interactions_e24']} | {row['snapshot_e72_n']} / {row['median_snapshot_interactions_e72']} |")
    lines += [
        "",
        "## Cobertura suplementaria por snapshots",
        "",
        "Estas relaciones se verificaron por ID exacto y usan ventanas E24/E72. Se mantienen separadas de las métricas lifetime de exports Meta.",
        "",
        f"- Nuevas relaciones asset–publicación con snapshots: {result['source_summary'].get('supplemental_snapshot_asset_links', 0)}",
        f"- Relaciones verificadas combinando fuentes (export + snapshot): {result['source_summary'].get('verified_asset_metric_links_across_sources', 0)}",
        f"- Relaciones aún sin métrica verificable: {result['source_summary'].get('unjoined_asset_rows_after_supplement', result['source_summary']['unjoined_asset_rows'])}",
        f"- Publicaciones únicas con vínculo verificado entre ambas fuentes: {result['source_summary'].get('unique_asset_linked_publications_across_sources', result['source_summary']['unique_verified_asset_linked_publications'])}",
        "",
        "| Personaje | Publicaciones | E24 (n / mediana interacciones) | E72 (n / mediana interacciones) |",
        "|---|---:|---:|---:|",
    ]
    for row in result.get("by_character_snapshot_supplement", []):
        lines.append(f"| {row['group']} | {row['publications']} | {row['snapshot_e24_n']} / {row['median_snapshot_interactions_e24']} | {row['snapshot_e72_n']} / {row['median_snapshot_interactions_e72']} |")
    lines += [
        "",
        "## Recuperación suplementaria de Meta Graph (métricas lifetime)",
        "",
        "Consulta acumulada por ID exacto el 2026-12-16. No equivale a exports históricos ni a snapshots E0/E24/E72; no se combinan sus valores.",
        "",
        f"- Relaciones asset–publicación lifetime nuevas: {result['source_summary'].get('supplemental_lifetime_asset_links', 0)}",
        f"- Publicaciones únicas con lifetime recuperado: {result['source_summary'].get('unique_lifetime_linked_asset_publications', 0)}",
        "",
        "| Personaje | Publicaciones | Mediana vistas lifetime | Mediana engagements lifetime | Mediana saves lifetime | Mediana net follows lifetime |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in result.get("by_character_lifetime_supplement", []):
        lines.append(f"| {row['group']} | {row['publications']} | {row['median_views_lifetime']} | {row['median_engagements_lifetime']} | {row['median_saves_lifetime']} | {row['median_net_follows_lifetime']} |")
    graph = result.get("meta_graph_direct_metrics", {})
    lines += [
        "",
        "## Meta Graph Direct — contadores acumulados al momento de captura",
        "",
        "Fuente independiente consultada directamente por Growth OS. No contiene views_lifetime, saves ni net_follows por publicación; no equivale a engagements_lifetime de Muse ni a ventanas E0/E24/E72. Los carruseles se deduplican por publicación para los agregados.",
        "",
        f"- Publicaciones únicas: {graph.get('publications', 0)}",
        f"- Relaciones asset–publicación: {graph.get('asset_links', 0)}",
        f"- Capturas UTC: {', '.join(graph.get('capture_timestamps_utc', [])) or 'No disponible'}",
        "",
        "| Métrica | n | Mediana por publicación | Suma de contadores |",
        "|---|---:|---:|---:|",
    ]
    for label, title in [("reactions", "Reacciones"), ("comments", "Comentarios"), ("shares", "Compartidos"), ("public_interactions", "Interacciones públicas (reacciones + comentarios + compartidos)"), ("post_clicks", "Clics")]:
        lines.append(f"| {title} | {graph.get(label + '_n', 0)} | {graph.get('median_' + label)} | {graph.get('total_' + label)} |")
    lines += ["", "## Candidatos de hipótesis", ""]
    if not result["hypothesis_candidates"]:
        lines.append("No hay grupos con muestra suficiente para proponer candidatos.")
    for item in result["hypothesis_candidates"]:
        lines += [f"### {item['candidate_id']}", "", item["question"], "", f"Estado: {item['status']}.", "", item["guardrail"], ""]
    lines += ["## Límites de interpretación", ""]
    lines.extend(f"- {item}" for item in result["analysis_limits"])
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only analysis of the validated Universe history")
    parser.add_argument("--tenant", default="universe")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, help="Optional Markdown report path")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = build_historical_analysis(args.root / "tenants" / args.tenant)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) if args.json else render_markdown(result)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
