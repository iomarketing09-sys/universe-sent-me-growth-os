import csv
import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tenants/universe/reports/asset_publication_reconciliation_2026/reconcile_snapshot_observations_dry_run.py"
spec = importlib.util.spec_from_file_location("snapshot_observation_dry_run", SCRIPT)
reconciler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reconciler)


def write_csv(path, rows):
    fields = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_fixture(tmp_path, monkeypatch, snapshots, observations):
    snapshot_path = tmp_path / "snapshots.csv"
    observation_path = tmp_path / "observations.csv"
    write_csv(snapshot_path, snapshots)
    write_csv(observation_path, observations)
    monkeypatch.setattr(reconciler, "SNAPSHOTS", snapshot_path)
    monkeypatch.setattr(reconciler, "OBSERVATIONS", observation_path)
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["reconcile", "--output-dir", str(out), "--prefix", "test"])
    reconciler.main()
    with (out / "test.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def snap(pid, window="E24", status="Captured", total="12"):
    return {"snapshot_id": "S-" + pid + "-" + window, "publication_id": pid,
            "platform": "Facebook", "window": window, "status": status,
            "total_interactions": total, "created_at": "2027-01-01T00:00:00Z",
            "captured_at_utc": "2027-01-01T00:00:00Z"}


def obs(oid="OBS-1", meta="123456789012345", e24="12", e72="0", aliases="[]"):
    return {"observacion_id": oid, "plataforma": "Facebook", "meta_id": meta,
            "meta_id_aliases": aliases, "interacciones_24h": e24,
            "interacciones_72h": e72, "created_at": "2026-12-01", "updated_at": "2026-12-02"}


def test_dry_run_matches_captured_and_never_compares_e0_to_total(tmp_path, monkeypatch, capsys):
    rows = run_fixture(tmp_path, monkeypatch,
        [snap("123456789012345", "E24"), snap("123456789012345", "E0")],
        [obs()])
    by_window = {row["window"]: row for row in rows}
    assert by_window["E24"]["comparison"] == "match"
    assert by_window["E0"]["comparison"] == "presence_only"
    assert json.loads(capsys.readouterr().out)["canonical_sources_modified"] is False


def test_no_data_is_not_converted_to_zero(tmp_path, monkeypatch, capsys):
    rows = run_fixture(tmp_path, monkeypatch, [snap("123456789012345", status="No_Data", total="0")], [obs(e24="0")])
    assert rows[0]["comparison"] == "no_data"
    assert rows[0]["captured_total_interactions"] == ""


def test_ambiguous_alias_observations_fail_closed(tmp_path, monkeypatch, capsys):
    rows = run_fixture(tmp_path, monkeypatch, [snap("123456789012345")],
        [obs("OBS-1"), obs("OBS-2", meta="123456789012345")])
    assert rows[0]["comparison"] == "ambiguous_observations"
    assert rows[0]["observation_count"] == "2"
