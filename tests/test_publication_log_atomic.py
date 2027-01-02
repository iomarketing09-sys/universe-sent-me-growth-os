from __future__ import annotations

import csv
from pathlib import Path

from tenants.universe.metrics import sync_publication_log


def test_write_rows_replaces_log_atomically_and_preserves_existing_mode(tmp_path, monkeypatch):
    log_path = tmp_path / "publication_log_week2.csv"
    log_path.write_text("previous content\n", encoding="utf-8")
    log_path.chmod(0o640)
    monkeypatch.setattr(sync_publication_log, "LOG_PATH", log_path)

    row = {field: "" for field in sync_publication_log.LOG_FIELDS}
    row.update({"date": "2026-12-29", "time": "10:00", "platform": "Facebook", "publication_id": "post-1"})
    sync_publication_log.write_rows([row])

    with log_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert rows[0]["publication_id"] == "post-1"
    assert log_path.stat().st_mode & 0o777 == 0o640
    assert sorted(path.name for path in tmp_path.iterdir()) == [log_path.name]


def test_write_rows_creates_parent_directory(tmp_path, monkeypatch):
    log_path = tmp_path / "nested" / "publication_log_week2.csv"
    monkeypatch.setattr(sync_publication_log, "LOG_PATH", log_path)

    sync_publication_log.write_rows([])

    assert log_path.is_file()
    assert log_path.read_text(encoding="utf-8-sig").startswith(",".join(sync_publication_log.LOG_FIELDS))
