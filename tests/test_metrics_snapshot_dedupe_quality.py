"""Regresión: deduplicar snapshots conserva la captura con mejor evidencia."""

from modules.intelligence import metrics_snapshot as ms


def test_dedupe_prefers_richer_facebook_alias_over_earlier_zero_capture(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    short_id = "122180221659072582"
    long_id = f"1036844829507460_{short_id}"
    ms.save_snapshot_log("universe", [
        ms.MetricsSnapshot(
            snapshot_id="SNAP-ZERO-SHORT", publication_id=short_id,
            tenant_id="universe", platform="Facebook", window="E72",
            captured_at_utc="2026-11-10T23:11:41+00:00",
            status=ms.SnapshotStatus.CAPTURED.value, insights_available=True,
        ),
        ms.MetricsSnapshot(
            snapshot_id="SNAP-RICH-LONG", publication_id=long_id,
            tenant_id="universe", platform="Facebook", window="E72",
            captured_at_utc="2026-11-10T23:11:48+00:00",
            status=ms.SnapshotStatus.CAPTURED.value, insights_available=True,
            reactions=3110, comments=21, shares=630, total_interactions=3761,
        ),
    ])

    result = ms.dedupe_snapshot_log("universe", dry_run=True)

    assert result["removed"] == 1
    snapshots = ms.load_snapshot_log("universe")
    assert {snap.snapshot_id for snap in snapshots} == {"SNAP-ZERO-SHORT", "SNAP-RICH-LONG"}
    assert min(snapshots, key=ms._dedupe_rank).snapshot_id == "SNAP-RICH-LONG"
