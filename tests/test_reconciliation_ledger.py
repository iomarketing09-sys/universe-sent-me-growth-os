from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from modules.intelligence import reconciliation_ledger as ledger


def _append_worker(args):
    root, index = args
    return ledger.append_reconciliation_event(
        "demo",
        {
            "reconciliation_id": f"R-{index}",
            "event_type": "finding",
            "platform": "Facebook",
            "canonical_identity": f"post-{index}",
            "window": "E24",
            "comparison_status": "mismatch",
            "source_hashes": {"snapshot": f"sha-{index}"},
        },
        Path(root),
    )


def _finding(**overrides):
    event = {
        "reconciliation_id": "R-001",
        "event_type": "finding",
        "platform": "Facebook",
        "canonical_identity": "12345_67890",
        "window": "E24",
        "comparison_status": "mismatch",
        "snapshot_ids": ["S-1"],
        "observation_ids": ["OBS-1"],
        "source_hashes": {"snapshot": "abc", "experiment": "def"},
    }
    event.update(overrides)
    return event


def test_append_and_read_isolated_event(tmp_path):
    result = ledger.append_reconciliation_event("demo", _finding(), tmp_path)
    events = ledger.read_reconciliation_events("demo", tmp_path)

    assert result["appended"] is True
    assert len(events) == 1
    assert events[0]["decision_status"] == "unreviewed"
    assert events[0]["source_hashes"]["snapshot"] == "abc"
    assert not (tmp_path / "tenants/demo/experiment_log.csv").exists()
    assert not (tmp_path / "tenants/demo/metrics/metrics_snapshot_log.csv").exists()


def test_identical_retry_is_idempotent(tmp_path):
    first = ledger.append_reconciliation_event("demo", _finding(), tmp_path)
    second = ledger.append_reconciliation_event("demo", _finding(), tmp_path)

    assert first["event_id"] == second["event_id"]
    assert first["appended"] is True
    assert second["appended"] is False
    assert len(ledger.read_reconciliation_events("demo", tmp_path)) == 1


def test_decision_is_separate_append_only_event(tmp_path):
    ledger.append_reconciliation_event("demo", _finding(), tmp_path)
    decision = ledger.append_reconciliation_event(
        "demo",
        _finding(
            event_type="decision",
            decision_status="deferred",
            reviewer="human-review",
            decision_note="Falta evidencia",
        ),
        tmp_path,
    )

    events = ledger.read_reconciliation_events("demo", tmp_path)
    assert decision["appended"] is True
    assert [item["event_type"] for item in events] == ["finding", "decision"]
    assert events[0]["decision_status"] == "unreviewed"
    assert events[1]["decision_status"] == "deferred"


def test_rejects_unsafe_state_or_tenant_mismatch(tmp_path):
    with pytest.raises(ledger.ReconciliationLedgerError):
        ledger.append_reconciliation_event(
            "demo", _finding(event_type="finding", decision_status="approved"), tmp_path
        )
    with pytest.raises(ledger.ReconciliationLedgerError):
        ledger.append_reconciliation_event("demo", _finding(tenant="other"), tmp_path)
    assert ledger.read_reconciliation_events("demo", tmp_path) == []


def test_corrupt_ledger_fails_closed_without_appending(tmp_path):
    path = ledger.get_reconciliation_ledger_path("demo", tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("{broken json}\n", encoding="utf-8")

    with pytest.raises(ledger.ReconciliationLedgerError):
        ledger.append_reconciliation_event("demo", _finding(), tmp_path)
    assert path.read_text(encoding="utf-8") == "{broken json}\n"


def test_concurrent_appends_preserve_all_events(tmp_path):
    with ProcessPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_append_worker, [(str(tmp_path), i) for i in range(24)]))

    events = ledger.read_reconciliation_events("demo", tmp_path)
    assert len(events) == 24
    assert sum(bool(item["appended"]) for item in results) == 24
    assert len({item["event_id"] for item in events}) == 24


def test_application_requires_explicit_applied_status(tmp_path):
    with pytest.raises(ledger.ReconciliationLedgerError):
        ledger.append_reconciliation_event(
            "demo", _finding(event_type="application", decision_status="approved"), tmp_path
        )
    assert ledger.read_reconciliation_events("demo", tmp_path) == []
