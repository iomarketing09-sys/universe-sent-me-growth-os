from __future__ import annotations

from modules.intelligence import metrics_snapshot as ms


def test_save_snapshot_log_replaces_file_and_preserves_mode(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tenant_dir = tmp_path / "tenants" / "universe"
    tenant_dir.mkdir(parents=True)
    log_path = tenant_dir / "metrics_snapshot_log.csv"
    log_path.write_text("old ledger\n", encoding="utf-8")
    log_path.chmod(0o640)

    snapshot = ms.MetricsSnapshot(
        snapshot_id="atomic-test",
        publication_id="post-1",
        tenant_id="universe",
        platform="Facebook",
        window="E0",
        status=ms.SnapshotStatus.CAPTURED.value,
    )
    ms.save_snapshot_log("universe", [snapshot])

    loaded = ms.load_snapshot_log("universe")
    assert [item.snapshot_id for item in loaded] == ["atomic-test"]
    assert log_path.stat().st_mode & 0o777 == 0o640
    assert sorted(path.name for path in tenant_dir.iterdir()) == [log_path.name]
