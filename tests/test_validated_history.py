import csv
import json

import pytest

from modules.intelligence.validated_history import build_historical_analysis


def _write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _fixture(root):
    validated = root / "reports" / "historical_intelligence_2026" / "validated_2026-12-16"
    _write_csv(validated / "validation_checks_2026.csv", [
        {"check_id": "A", "status": "PASS", "severity": "high"}
    ])
    (validated / "build_summary_2026.json").write_text(json.dumps({
        "publication_export_rows": 3,
        "asset_map_rows": 4,
        "asset_metric_joins": {
            "exact_post_id": 2,
            "exact_asset_name_month": 1,
            "asset_name_month_timestamp_disambiguated": 0,
            "no_verified_metric_join": 1,
        },
        "snapshot_rows": 4,
        "snapshot_normalized_unique_publications": 2,
    }), encoding="utf-8")
    _write_csv(validated / "publication_metrics_validated_2026.csv", [
        {"canonical_post_id": "p1", "permalink": "u1", "content_type": "Foto", "interactions": "20", "impressions": "100", "shares": "4"},
        {"canonical_post_id": "p2", "permalink": "u2", "content_type": "Photo", "interactions": "40", "impressions": "200", "shares": "8"},
        {"canonical_post_id": "p3", "permalink": "u3", "content_type": "Reel", "interactions": "60", "impressions": "300", "shares": "12"},
    ])
    _write_csv(validated / "asset_publication_metrics_validated_2026.csv", [
        {"facebook_post_id": "p1", "metric_join_status": "exact_post_id", "asset_status": "confirmed_in_month", "character": "Maeve", "interactions": "20", "impressions": "100", "shares": "4", "publication_metrics_shared_across_assets": "false"},
        {"facebook_post_id": "p1", "metric_join_status": "exact_post_id", "asset_status": "confirmed_in_month", "character": "Maeve", "interactions": "20", "impressions": "100", "shares": "4", "publication_metrics_shared_across_assets": "true"},
        {"facebook_post_id": "p2", "metric_join_status": "exact_asset_name_month", "asset_status": "confirmed_cross_month", "character": "['Evan']", "interactions": "40", "impressions": "200", "shares": "8", "publication_metrics_shared_across_assets": "false"},
        {"facebook_post_id": "p3", "metric_join_status": "no_verified_metric_join", "asset_status": "pending_global", "character": "Kael", "interactions": "60", "impressions": "300", "shares": "12", "publication_metrics_shared_across_assets": "false"},
    ])


def test_analysis_deduplicates_publications_and_excludes_unverified_assets(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _fixture(tenant)
    result = build_historical_analysis(tenant)

    assert result["tenant_id"] == "demo"
    assert result["source_summary"]["verified_asset_metric_joins"] == 3
    assert result["source_summary"]["unjoined_asset_rows"] == 1
    assert result["by_format"][0]["publications"] + result["by_format"][1]["publications"] == 3
    assert {row["group"] for row in result["by_character"]} == {"Maeve", "Evan"}
    assert sum(row["publications"] for row in result["by_character"]) == 2
    assert "No se analizan franjas horarias" in result["analysis_limits"][0]


def test_high_severity_validation_failure_blocks_analysis(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _fixture(tenant)
    validated = tenant / "reports" / "historical_intelligence_2026" / "validated_2026-12-16"
    _write_csv(validated / "validation_checks_2026.csv", [
        {"check_id": "A", "status": "FAIL", "severity": "high"}
    ])
    with pytest.raises(ValueError, match="High-severity validation failures"):
        build_historical_analysis(tenant)


def test_analysis_includes_supplemental_snapshot_links_separately(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _fixture(tenant)
    supplemental = (
        tenant / "reports" / "historical_intelligence_2026"
        / "supplemental_recovery_2026-12-16"
    )
    _write_csv(supplemental / "asset_publication_snapshot_links_supplemental_2026.csv", [
        {
            "facebook_post_id": "p4",
            "character": "Maeve",
            "e24_captured": "true",
            "e24_total_interactions": "31",
            "e72_captured": "true",
            "e72_total_interactions": "45",
        }
    ])

    result = build_historical_analysis(tenant)

    assert result["source_summary"]["verified_asset_metric_joins"] == 3
    assert result["source_summary"]["supplemental_snapshot_asset_links"] == 1
    assert result["source_summary"]["verified_asset_metric_links_across_sources"] == 4
    assert result["source_summary"]["unjoined_asset_rows_after_supplement"] == 0
    maeve = next(
        row for row in result["by_character_snapshot_supplement"]
        if row["group"] == "Maeve"
    )
    assert maeve["publications"] == 1
    assert maeve["median_snapshot_interactions_e24"] == 31
    assert maeve["median_snapshot_interactions_e72"] == 45


def test_analysis_includes_lifetime_recovery_as_a_third_separate_source(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _fixture(tenant)
    lifetime = (
        tenant / "reports" / "historical_intelligence_2026"
        / "lifetime_recovery_2026-12-16"
    )
    summary_path = tenant / "reports" / "historical_intelligence_2026" / "validated_2026-12-16" / "build_summary_2026.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["asset_metric_joins"]["no_verified_metric_join"] = 2
    summary_path.write_text(json.dumps(summary), encoding="utf-8")
    _write_csv(lifetime / "asset_publication_lifetime_metrics_supplemental_2026.csv", [
        {
            "facebook_post_id": "p5",
            "character": "Maeve",
            "verdict": "Confirmado",
            "views_lifetime": "1,234",
            "engagements_lifetime": "56",
            "saves_lifetime": "7",
            "net_follows_lifetime": "2",
        },
        {
            "facebook_post_id": "p6",
            "character": "Kael",
            "verdict": "Sin coincidencia",
            "views_lifetime": "999",
            "engagements_lifetime": "99",
        },
    ])

    result = build_historical_analysis(tenant)

    assert result["source_summary"]["supplemental_lifetime_asset_links"] == 1
    assert result["source_summary"]["verified_asset_metric_links_across_sources"] == 4
    assert result["source_summary"]["unjoined_asset_rows_after_supplement"] == 1
    maeve = next(
        row for row in result["by_character_lifetime_supplement"]
        if row["group"] == "Maeve"
    )
    assert maeve["publications"] == 1
    assert maeve["median_views_lifetime"] == 1234
    assert maeve["median_engagements_lifetime"] == 56
    assert "E0/E24/E72" in result["analysis_limits"][3]


def test_analysis_includes_meta_graph_direct_counters_separately_and_deduplicates_carousels(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _fixture(tenant)
    validated = tenant / "reports" / "historical_intelligence_2026" / "validated_2026-12-16"
    summary_path = validated / "build_summary_2026.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["asset_metric_joins"]["no_verified_metric_join"] = 3
    summary_path.write_text(json.dumps(summary), encoding="utf-8")

    direct = (
        tenant / "reports" / "historical_intelligence_2026"
        / "meta_graph_direct_2026-12-16" / "reconciliation"
    )
    _write_csv(direct / "meta_graph_direct_asset_links_2026-12-16.csv", [
        {
            "facebook_post_id": "p4", "asset_filename": "carousel-1.jpg",
            "reactions_lifetime_at_capture": "10", "comments_lifetime_at_capture": "2",
            "shares_lifetime_at_capture": "3", "public_interactions_sum": "15",
            "post_clicks_lifetime_at_capture": "20", "captured_at_utc": "2026-12-17T00:41:55Z",
        },
        {
            "facebook_post_id": "p4", "asset_filename": "carousel-2.jpg",
            "reactions_lifetime_at_capture": "10", "comments_lifetime_at_capture": "2",
            "shares_lifetime_at_capture": "3", "public_interactions_sum": "15",
            "post_clicks_lifetime_at_capture": "20", "captured_at_utc": "2026-12-17T00:41:55Z",
        },
        {
            "facebook_post_id": "p5", "asset_filename": "single.jpg",
            "reactions_lifetime_at_capture": "20", "comments_lifetime_at_capture": "4",
            "shares_lifetime_at_capture": "6", "public_interactions_sum": "30",
            "post_clicks_lifetime_at_capture": "40", "captured_at_utc": "2026-12-17T00:43:14Z",
        },
    ])

    result = build_historical_analysis(tenant)

    assert result["source_summary"]["supplemental_meta_graph_direct_asset_links"] == 3
    assert result["source_summary"]["supplemental_meta_graph_direct_publications"] == 2
    assert result["source_summary"]["verified_asset_metric_links_across_sources"] == 6
    assert result["source_summary"]["unjoined_asset_rows_after_supplement"] == 0
    metrics = result["meta_graph_direct_metrics"]
    assert metrics["publications"] == 2
    assert metrics["asset_links"] == 3
    assert metrics["median_reactions"] == 15
    assert metrics["total_reactions"] == 30
    assert metrics["median_post_clicks"] == 30
    assert len(metrics["capture_timestamps_utc"]) == 2
