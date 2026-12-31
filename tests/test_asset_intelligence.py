import csv
from datetime import date, timedelta

import pytest

from modules.intelligence.asset_intelligence import AssetIntelligence


def _write_csv(path, headers, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _ledger(tmp_path):
    path = tmp_path / "tenants" / "demo" / "data" / "meta_exports" / "asset_performance_ledger.csv"
    _write_csv(path, ["asset_filename", "character", "pub_count", "avg_impressions", "avg_interactions", "engagement_rate", "tier"], [
        {"asset_filename": "recent.jpg", "character": "Maeve", "pub_count": 1, "avg_impressions": 1000, "avg_interactions": 20, "engagement_rate": 2, "tier": "TOP"},
        {"asset_filename": "old.jpg", "character": "Maeve", "pub_count": 1, "avg_impressions": 900, "avg_interactions": 18, "engagement_rate": 2, "tier": "TOP"},
        {"asset_filename": "unknown.jpg", "character": "Maeve", "pub_count": 1, "avg_impressions": 800, "avg_interactions": 17, "engagement_rate": 2, "tier": "MID"},
    ])
    return path


def test_excludes_recent_and_unknown_assets_using_explicit_export_dates(tmp_path):
    _ledger(tmp_path)
    exports = tmp_path / "tenants" / "demo" / "data" / "meta_exports"
    _write_csv(exports / "Jun-01_Contenido_Fecha de publicación_Resumen_x.csv",
               ["ASSET NAME", "Hora de publicación", "Fecha"], [
                   {"ASSET NAME": "recent.jpg", "Hora de publicación": "12/05/2026 10:00", "Fecha": "Total"},
                   {"ASSET NAME": "old.jpg", "Hora de publicación": "10/01/2026 10:00", "Fecha": "Total"},
               ])
    ai = AssetIntelligence("demo", base_path=tmp_path)
    result = ai.get_assets_for_reuse(exclude_recent_days=30, as_of=date(2026, 12, 12))
    assert [row["asset_filename"] for row in result] == ["old.jpg"]


def test_zero_window_does_not_require_date_evidence(tmp_path):
    _ledger(tmp_path)
    ai = AssetIntelligence("demo", base_path=tmp_path)
    result = ai.get_assets_for_reuse(exclude_recent_days=0)
    assert {row["asset_filename"] for row in result} == {"recent.jpg", "old.jpg", "unknown.jpg"}


def test_negative_window_is_rejected(tmp_path):
    _ledger(tmp_path)
    ai = AssetIntelligence("demo", base_path=tmp_path)
    with pytest.raises(ValueError, match="exclude_recent_days"):
        ai.get_assets_for_reuse(exclude_recent_days=-1)


def test_latest_date_wins_across_manual_and_publication_logs(tmp_path):
    _ledger(tmp_path)
    tenant = tmp_path / "tenants" / "demo"
    _write_csv(tenant / "data" / "meta_exports" / "2026-11_manual_asset_log.csv",
               ["asset_filename", "date"], [{"asset_filename": "old.jpg", "date": "2026-12-01"}])
    _write_csv(tenant / "publication_log_week2.csv",
               ["asset_filename", "published_at"], [{"asset_filename": "old.jpg", "published_at": "2026-12-10T10:00:00+00:00"}])
    ai = AssetIntelligence("demo", base_path=tmp_path)
    assert ai.get_assets_for_reuse(exclude_recent_days=30, as_of=date(2026, 12, 12)) == []
