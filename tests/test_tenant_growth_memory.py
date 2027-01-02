import csv
from pathlib import Path

from modules.intelligence.tenant_growth_memory import build_growth_memory_snapshot


def _csv(path: Path, headers, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def test_growth_memory_composes_existing_sources_without_writing(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _csv(tenant / "historical/publications/cortes_diarios_agosto_2026.csv",
         ["date_local", "time_local", "content_type", "piece_id", "asset_ref",
          "meta_post_id", "permalink_url", "interactions", "reactions", "comments",
          "shares", "experiment_id", "hypothesis_id", "join_status", "is_published",
          "observation_quality", "family_character_note", "publicacion_id",
          "planned_time_local"],
         [{"date_local":"2026-08-24", "asset_ref":"2607825 - Kael - post",
           "interactions":"25", "reactions":"20", "comments":"3", "shares":"2"}])
    _csv(tenant / "historical/assets/inventario_memes.csv",
         ["asset_filename", "character"], [{"asset_filename":"2607825 - Kael.png","character":"Kael"}])
    _csv(tenant / "historical/experiments/experimentos_históricos.csv",
         ["experiment_id", "descripcion", "fecha_asociada", "fuente", "estado"], [])
    _csv(tenant / "data/meta_exports/asset_performance_ledger.csv",
         ["asset_filename", "character", "pub_count", "avg_impressions",
          "avg_interactions", "engagement_rate", "tier"],
         [{"asset_filename":"2607825 - Kael.png", "character":"Kael",
           "pub_count":"1", "avg_impressions":"1000", "avg_interactions":"25",
           "engagement_rate":"2.5", "tier":"TOP"}])

    before = {str(p.relative_to(tmp_path)): p.read_bytes()
              for p in tmp_path.rglob("*") if p.is_file()}
    result = build_growth_memory_snapshot("demo", tmp_path)
    after = {str(p.relative_to(tmp_path)): p.read_bytes()
             for p in tmp_path.rglob("*") if p.is_file()}

    assert result["mode"] == "read_only_composite"
    assert result["counts"]["historical_publications_with_metrics"] == 1
    assert result["counts"]["ranked_assets"] == 1
    assert result["counts"]["historical_inventory_assets"] == 1
    assert "historical_publications" in result["provenance"]["present_sources"]
    assert before == after


def test_growth_memory_includes_live_publications_context_metrics_and_hypothesis_coverage(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "status"], [
             {"publication_id": "page_101", "status": "published"},
             {"publication_id": "page_102", "status": "published"},
             {"publication_id": "page_103", "status": "draft"},
         ])
    _csv(tenant / "metrics" / "publication_contexts_review.csv",
         ["id", "copy", "personaje", "meme_text", "asset_ref", "status"], [
             {"id": "page_101", "personaje": "Kael", "meme_text": "Remate", "asset_ref": "260001.png"},
             {"id": "page_102", "personaje": "Maeve", "meme_text": "", "asset_ref": ""},
         ])
    _csv(tenant / "metrics" / "metrics_snapshot_log.csv",
         ["publication_id", "window", "status", "created_at"], [
             {"publication_id": "page_101", "window": "E24", "status": "Captured", "created_at": "2026-12-01T10:00:00+00:00"},
             {"publication_id": "page_102", "window": "E24", "status": "Pending", "created_at": "2026-12-01T10:00:00+00:00"},
         ])
    _csv(tenant / "experiment_log.csv",
         ["meta_id", "platform_native_id", "hypothesis_id"], [
             {"meta_id": "page_101", "platform_native_id": "", "hypothesis_id": "HB-001"},
             {"meta_id": "page_102", "platform_native_id": "", "hypothesis_id": ""},
             {"meta_id": "", "platform_native_id": "tt-101", "hypothesis_id": "HB-TT-001"},
         ])

    result = build_growth_memory_snapshot("demo", tmp_path)
    counts = result["counts"]

    assert counts["published_publications"] == 2
    assert counts["publications_with_complete_context"] == 1
    assert counts["publications_with_partial_context"] == 1
    assert counts["captured_metric_windows"] == 1
    assert counts["pending_metric_windows"] == 1
    assert counts["experiment_observations_linked_to_hypotheses"] == 2
    assert counts["experiment_observations_without_hypothesis"] == 1
    assert result["health"]["status"] == "partial"
    assert result["health"]["context_gap_publications"] == 1


def test_growth_memory_recovers_meme_text_only_by_exact_asset_identity(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "status", "asset_filename"], [
             {"publication_id": "page_201", "status": "published", "asset_filename": "260201 - Kael.png"},
             {"publication_id": "page_202", "status": "published", "asset_filename": "260202 - Kael.png"},
         ])
    _csv(tenant / "data" / "assets_meme_text.csv",
         ["asset_ref", "filename", "meme_text"], [
             {"asset_ref": "260201", "filename": "260201 - Kael.png", "meme_text": "Texto verificado"},
         ])

    result = build_growth_memory_snapshot("demo", tmp_path)

    assert result["counts"]["publications_with_complete_context"] == 1
    assert result["counts"]["publications_with_partial_context"] == 1
    assert result["counts"]["exact_asset_text_recoveries"] == 1


def test_growth_memory_health_is_partial_when_historical_sources_are_missing(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _csv(tenant / "publication_log_week2.csv", ["publication_id", "status"], [
        {"publication_id": "page_301", "status": "published"},
    ])

    result = build_growth_memory_snapshot("demo", tmp_path)

    assert result["health"]["status"] == "partial"
    assert result["health"]["missing_sources"]
    assert result["health"]["operational_evidence_available"] is True


def test_growth_memory_health_is_unavailable_without_historical_or_operational_evidence(tmp_path):
    result = build_growth_memory_snapshot("demo", tmp_path)

    assert result["health"]["status"] == "unavailable"
    assert result["health"]["operational_evidence_available"] is False
    assert result["health"]["missing_sources"]


def test_growth_memory_health_is_ok_only_when_sources_and_context_are_complete(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _csv(tenant / "historical/publications/cortes_diarios_agosto_2026.csv",
         ["date_local", "piece_id"], [{"date_local": "2026-08-24", "piece_id": "p-1"}])
    _csv(tenant / "historical/assets/inventario_memes.csv",
         ["asset_filename", "character"], [{"asset_filename": "260001 - Kael.png", "character": "Kael"}])
    _csv(tenant / "historical/experiments/experimentos_históricos.csv",
         ["experiment_id", "descripcion"], [{"experiment_id": "EXP-1", "descripcion": "Test"}])
    _csv(tenant / "reports/historical_intelligence_2026/validated_2026-12-16/asset_publication_metrics_validated_2026.csv",
         ["asset_filename", "asset_status", "published_at"],
         [{"asset_filename": "260001 - Kael.png", "asset_status": "confirmed_in_month", "published_at": "2026-08-24"}])
    _csv(tenant / "data/meta_exports/asset_performance_ledger.csv",
         ["asset_filename", "character", "pub_count", "avg_impressions", "avg_interactions", "engagement_rate", "tier"],
         [{"asset_filename": "260001 - Kael.png", "character": "Kael", "pub_count": "1", "avg_impressions": "1000", "avg_interactions": "25", "engagement_rate": "2.5", "tier": "TOP"}])

    result = build_growth_memory_snapshot("demo", tmp_path)

    assert result["health"]["status"] == "ok"
    assert result["health"]["missing_sources"] == []
    assert result["health"]["operational_evidence_available"] is False


def test_growth_memory_exposes_validated_history_separately_from_legacy_sources(tmp_path):
    import json

    tenant = tmp_path / "tenants" / "demo"
    validated = tenant / "reports" / "historical_intelligence_2026" / "validated_2026-12-16"
    _csv(validated / "validation_checks_2026.csv",
         ["check_id", "status", "severity"],
         [{"check_id": "H-1", "status": "PASS", "severity": "high"}])
    (validated / "build_summary_2026.json").write_text(json.dumps({
        "publication_export_rows": 2,
        "asset_map_rows": 2,
        "asset_metric_joins": {
            "exact_post_id": 1,
            "exact_asset_name_month": 0,
            "asset_name_month_timestamp_disambiguated": 0,
            "no_verified_metric_join": 1,
        },
        "snapshot_rows": 0,
        "snapshot_normalized_unique_publications": 0,
    }), encoding="utf-8")
    _csv(validated / "publication_metrics_validated_2026.csv",
         ["canonical_post_id", "permalink", "content_type", "interactions", "impressions", "shares"],
         [
             {"canonical_post_id": "post-1", "permalink": "url-1", "content_type": "Reel", "interactions": "30", "impressions": "500", "shares": "4"},
             {"canonical_post_id": "post-2", "permalink": "url-2", "content_type": "Foto", "interactions": "10", "impressions": "200", "shares": "1"},
         ])
    _csv(validated / "asset_publication_metrics_validated_2026.csv",
         ["facebook_post_id", "metric_join_status", "asset_status", "character", "interactions", "impressions", "shares"],
         [
             {"facebook_post_id": "post-1", "metric_join_status": "exact_post_id", "asset_status": "confirmed_in_month", "character": "Kael", "interactions": "30", "impressions": "500", "shares": "4"},
             {"facebook_post_id": "post-2", "metric_join_status": "no_verified_metric_join", "asset_status": "pending_global", "character": "Maeve", "interactions": "10", "impressions": "200", "shares": "1"},
         ])

    result = build_growth_memory_snapshot("demo", tmp_path)

    assert result["provenance"]["validated_history"]["status"] == "available"
    assert result["counts"]["validated_historical_publications"] == 2
    assert result["counts"]["validated_asset_publication_links"] == 1
    assert result["counts"]["validated_character_groups"] == 1
    assert result["signals"]["validated_characters"][0]["group"] == "Kael"
    assert result["signals"]["validated_formats"]
    assert result["provenance"]["validated_history"]["dataset_version"] == "validated_2026-12-16"


def test_growth_memory_separates_identity_editorial_and_complete_context_by_platform(tmp_path):
    tenant = tmp_path / "tenants" / "demo"
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "platform", "status", "asset_filename"], [
             {"publication_id": "fb_401", "platform": "Facebook", "status": "published", "asset_filename": "260401 - Kael.png"},
             {"publication_id": "fb_402", "platform": "Facebook", "status": "published", "asset_filename": "260402 - Maeve.png"},
             {"publication_id": "ig_403", "platform": "Instagram", "status": "published", "asset_filename": "260403 - Elara.png"},
         ])
    (tenant / "publication_contexts.json").parent.mkdir(parents=True, exist_ok=True)
    (tenant / "publication_contexts.json").write_text(
        '{"fb_401":{"publication_id":"fb_401","character":"Kael","meme_text":"Remate"},'
        '"fb_402":{"publication_id":"fb_402","character":"Maeve","caption":"Caption editorial"}}',
        encoding="utf-8",
    )

    result = build_growth_memory_snapshot("demo", tmp_path)
    counts = result["counts"]

    assert counts["publications_with_identity"] == 2
    assert counts["publications_with_editorial_context"] == 2
    assert counts["publications_with_complete_context"] == 1
    assert counts["identity_coverage_pct"] == 66.67
    assert counts["editorial_context_coverage_pct"] == 66.67
    assert counts["context_coverage_pct"] == 33.33
    assert counts["context_by_platform"]["facebook"]["publications_with_identity"] == 2
    assert counts["context_by_platform"]["instagram"]["publications_with_identity"] == 0
    assert counts["context_by_platform"]["instagram"]["published_publications"] == 1


def test_growth_memory_reads_legacy_root_metrics_snapshot_log(tmp_path):
    tenant = tmp_path / "tenants" / "physical"
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "platform", "status"], [
             {"publication_id": "fb_501", "platform": "Facebook", "status": "published"},
             {"publication_id": "fb_502", "platform": "Facebook", "status": "published"},
         ])
    _csv(tenant / "metrics_snapshot_log.csv",
         ["publication_id", "platform", "window", "status", "insights_available", "captured_at_utc"], [
             {"publication_id": "fb_501", "platform": "Facebook", "window": "E24",
              "status": "Captured", "insights_available": "True",
              "captured_at_utc": "2027-01-01T10:00:00+00:00"},
             {"publication_id": "fb_501", "platform": "Facebook", "window": "E72",
              "status": "No_Data", "insights_available": "False",
              "captured_at_utc": "2027-01-02T10:00:00+00:00"},
             {"publication_id": "fb_502", "platform": "Facebook", "window": "E24",
              "status": "Captured", "insights_available": "True",
              "captured_at_utc": "2027-01-01T11:00:00+00:00"},
             {"publication_id": "fb_502", "platform": "Facebook", "window": "E72",
              "status": "Captured", "insights_available": "False",
              "captured_at_utc": "2027-01-02T11:00:00+00:00"},
         ])

    result = build_growth_memory_snapshot("physical", tmp_path)
    counts = result["counts"]

    assert counts["source_rows"]["metrics_snapshots"] == 4
    assert counts["captured_metric_windows"] == 2
    assert counts["failed_or_no_data_metric_windows"] == 2
    assert counts["publications_with_captured_metrics"] == 2


def test_growth_memory_keeps_scheduled_posts_out_of_published_metrics(tmp_path):
    import json

    tenant = tmp_path / "tenants" / "demo"
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "platform", "status", "asset_filename"], [
             {"publication_id": "page_601", "platform": "Facebook", "status": "published", "asset_filename": "a.jpg"},
             {"publication_id": "page_602", "platform": "Facebook", "status": "scheduled", "asset_filename": "b.jpg"},
         ])
    (tenant / "publication_contexts.json").write_text(json.dumps({
        "page_601": {"publication_id": "page_601", "asset_ref": "a.jpg", "character": "Kael", "meme_text": "A"},
        "page_602": {"publication_id": "page_602", "asset_ref": "b.jpg", "character": "Maeve", "meme_text": "B"},
    }), encoding="utf-8")
    _csv(tenant / "metrics_snapshot_log.csv",
         ["publication_id", "platform", "window", "status", "insights_available", "captured_at_utc"], [
             {"publication_id": "page_601", "platform": "Facebook", "window": "E24", "status": "Captured", "insights_available": "True", "captured_at_utc": "2027-01-01T10:00:00+00:00"},
             {"publication_id": "page_602", "platform": "Facebook", "window": "E24", "status": "Captured", "insights_available": "True", "captured_at_utc": "2027-01-01T11:00:00+00:00"},
         ])

    result = build_growth_memory_snapshot("demo", tmp_path)
    counts = result["counts"]

    assert counts["published_publications"] == 1
    assert counts["scheduled_publications"] == 1
    assert counts["scheduled_publications_with_context"] == 1
    assert counts["scheduled_context_coverage_pct"] == 100.0
    assert counts["publications_with_complete_context"] == 1
    assert counts["captured_metric_windows"] == 1
    assert counts["publications_with_captured_metrics"] == 1



def test_growth_memory_uses_product_context_for_physical_cro(tmp_path):
    import json

    tenant = tmp_path / "tenants" / "physical"
    (tenant / "config.json").parent.mkdir(parents=True, exist_ok=True)
    (tenant / "config.json").write_text(
        json.dumps({"tenant_id": "physical", "tenant_type": "physical_cro"}),
        encoding="utf-8",
    )
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "platform", "status", "asset_filename", "piece"], [
             {"publication_id": "fb_701", "platform": "Facebook", "status": "published",
              "asset_filename": "flexi_123456_negro.jpg", "piece": "Modelo 123456 en negro."},
             {"publication_id": "fb_702", "platform": "Facebook", "status": "published",
              "asset_filename": "producto_sin_modelo.jpg", "piece": "Calzado cómodo para diario."},
         ])
    (tenant / "publication_contexts.json").write_text(json.dumps({
        "fb_701": {"publication_id": "fb_701", "asset_ref": "flexi_123456_negro.jpg",
                   "caption": "Modelo 123456 en negro."},
    }), encoding="utf-8")
    _csv(tenant / "data" / "catalogo_con_assets.csv",
         ["modelo", "nombre_asset", "marca"], [
             {"modelo": "123456", "nombre_asset": "MODELO DEMO", "marca": "flexi"},
         ])

    result = build_growth_memory_snapshot("physical", tmp_path)
    counts = result["counts"]

    assert counts["identity_basis"] == "product_model_code"
    assert counts["published_publications"] == 2
    assert counts["publications_with_complete_context"] == 2
    assert counts["publications_with_editorial_context"] == 2
    assert counts["publications_with_asset_identity"] == 2
    assert counts["publications_with_context_record"] == 1
    assert counts["publications_with_product_model_identity"] == 1
    assert counts["publications_with_identity"] == 1
    assert counts["product_model_identity_coverage_pct"] == 50.0
    assert counts["context_record_coverage_pct"] == 50.0



def test_growth_memory_uses_asset_identity_for_physical_tenant_without_model_catalog(tmp_path):
    import json

    tenant = tmp_path / "tenants" / "art_shop"
    (tenant / "config.json").parent.mkdir(parents=True, exist_ok=True)
    (tenant / "config.json").write_text(
        json.dumps({"tenant_id": "art_shop", "tenant_type": "physical_cro"}),
        encoding="utf-8",
    )
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "platform", "status", "asset_filename", "piece"], [
             {"publication_id": "fb_801", "platform": "Facebook", "status": "published",
              "asset_filename": "obra-frida-mini-10x10.jpg", "piece": "Autorretrato de Frida Kahlo."},
         ])

    result = build_growth_memory_snapshot("art_shop", tmp_path)
    counts = result["counts"]

    assert counts["identity_basis"] == "asset_reference"
    assert counts["publications_with_identity"] == 1
    assert counts["publications_with_asset_identity"] == 1
    assert counts["publications_with_product_model_identity"] == 0
    assert counts["publications_with_complete_context"] == 1


def test_growth_memory_does_not_require_universe_legacy_history_for_physical_tenant(tmp_path):
    import json

    tenant = tmp_path / "tenants" / "physical"
    (tenant / "config.json").parent.mkdir(parents=True, exist_ok=True)
    (tenant / "config.json").write_text(
        json.dumps({"tenant_id": "physical", "tenant_type": "physical_cro"}),
        encoding="utf-8",
    )
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "platform", "status", "asset_filename", "piece"], [
             {"publication_id": "fb_901", "platform": "Facebook", "status": "published",
              "asset_filename": "producto-901.jpg", "piece": "Modelo 901."},
         ])
    _csv(tenant / "metrics_snapshot_log.csv",
         ["publication_id", "platform", "window", "status", "insights_available", "captured_at_utc"], [
             {"publication_id": "fb_901", "platform": "Facebook", "window": "E24",
              "status": "Captured", "insights_available": "True",
              "captured_at_utc": "2027-01-01T10:00:00+00:00"},
         ])

    result = build_growth_memory_snapshot("physical", tmp_path)

    assert result["health"]["status"] == "ok"
    assert result["health"]["optional_missing_sources"]
    assert result["health"]["required_sources_missing"] == []
    assert result["health"]["publications_without_metrics"] == 0
    assert "opcionales" in result["health"]["reason"]
    assert result["provenance"]["historical_sources_scope"] == "optional_legacy"


def test_growth_memory_reports_missing_measurement_separately_from_legacy_sources(tmp_path):
    import json

    tenant = tmp_path / "tenants" / "physical"
    (tenant / "config.json").parent.mkdir(parents=True, exist_ok=True)
    (tenant / "config.json").write_text(
        json.dumps({"tenant_id": "physical", "tenant_type": "physical_cro"}),
        encoding="utf-8",
    )
    _csv(tenant / "publication_log_week2.csv",
         ["publication_id", "platform", "status", "asset_filename", "piece"], [
             {"publication_id": "fb_902", "platform": "Facebook", "status": "published",
              "asset_filename": "producto-902.jpg", "piece": "Modelo 902."},
         ])

    result = build_growth_memory_snapshot("physical", tmp_path)

    assert result["health"]["status"] == "partial"
    assert result["health"]["publications_without_metrics"] == 1
    assert "1 publicaciones no tienen métricas capturadas" in result["health"]["reason"]
    assert "fuentes históricas" not in result["health"]["reason"]
