"""Regression tests: measurement starts only after confirmed publication."""

import csv
from datetime import datetime, timezone

from modules.intelligence import metrics_snapshot as ms


def _write_log(root, rows):
    tenant = root / "tenants" / "universe"
    tenant.mkdir(parents=True, exist_ok=True)
    fields = ["date", "time", "platform", "piece", "asset_filename", "status",
              "publication_id", "published_at", "reach", "interactions", "DMs", "leads"]
    with (tenant / "publication_log_week2.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _row(status, publication_id, published_at=""):
    return {
        "date": "2026-10-28", "time": "10:00", "platform": "Facebook",
        "piece": "Wilfred", "asset_filename": "2608001.jpg", "status": status,
        "publication_id": publication_id, "published_at": published_at,
    }


def test_scheduled_only_facebook_row_does_not_create_snapshots(tmp_path, monkeypatch):
    _write_log(tmp_path, [_row("scheduled", "122185548171072582")])
    monkeypatch.chdir(tmp_path)

    created = ms.ensure_snapshots_for_publications(
        "universe", now=datetime(2026, 10, 28, 15, 6, tzinfo=timezone.utc)
    )

    assert created == []
    assert ms.load_snapshot_log("universe") == []


def test_published_alias_wins_over_stale_scheduled_row(tmp_path, monkeypatch):
    short_id = "122185548171072582"
    compound_id = f"1036844829507460_{short_id}"
    _write_log(tmp_path, [
        _row("scheduled", short_id),
        _row("published", compound_id, "2026-10-28T15:00:00+00:00"),
    ])
    monkeypatch.chdir(tmp_path)

    created = ms.ensure_snapshots_for_publications(
        "universe", now=datetime(2026, 10, 28, 15, 6, tzinfo=timezone.utc)
    )

    assert [snapshot.window for snapshot in created] == ["E0", "E24", "E72"]
    assert {snapshot.publication_id for snapshot in created} == {compound_id}
    e0 = next(snapshot for snapshot in created if snapshot.window == "E0")
    assert e0.target_at_utc == "2026-10-28T15:00:00+00:00"
