"""Isolated append-only audit log for snapshot/observation reconciliation.

This module is intentionally not imported by canonical ledger readers or writers.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from .ledger_io import exclusive_file_lock

EVENT_TYPES = {"finding", "decision", "application"}
DECISION_STATUSES = {
    "unreviewed", "approved", "rejected", "deferred", "applied", "superseded"
}
COMPARISON_STATUSES = {
    "match", "mismatch", "ambiguous", "missing_observation",
    "no_data", "pending", "failed", "presence_only",
}


class ReconciliationLedgerError(ValueError):
    """Invalid append-only reconciliation event."""


def get_reconciliation_ledger_path(
    tenant_id: str, base_path: Path | None = None
) -> Path:
    if not tenant_id or any(ch in tenant_id for ch in "/\\"):
        raise ReconciliationLedgerError("tenant_id inválido")
    root = Path(base_path) if base_path is not None else Path(".")
    return root / "tenants" / tenant_id / "reconciliation" / "snapshot_observation_events.jsonl"


def _canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _event_id(event: Mapping[str, Any]) -> str:
    stable = {key: value for key, value in event.items() if key not in {"event_id", "recorded_at"}}
    return "RECON-EVT-" + hashlib.sha256(_canonical_json(stable).encode("utf-8")).hexdigest()[:24].upper()


def append_reconciliation_event(
    tenant_id: str,
    event: Mapping[str, Any],
    base_path: Path | None = None,
) -> dict[str, Any]:
    """Append one validated event; identical retries are idempotent.

    The caller supplies evidence references/hashes. This function never reads
    or modifies canonical metrics, publication, experiment, or hypothesis logs.
    """
    required = ("reconciliation_id", "event_type", "platform", "canonical_identity")
    missing = [key for key in required if not str(event.get(key, "")).strip()]
    if missing:
        raise ReconciliationLedgerError(f"campos obligatorios ausentes: {', '.join(missing)}")

    item = dict(event)
    if item["event_type"] not in EVENT_TYPES:
        raise ReconciliationLedgerError("event_type inválido")
    if item.get("comparison_status") and item["comparison_status"] not in COMPARISON_STATUSES:
        raise ReconciliationLedgerError("comparison_status inválido")
    status = item.get("decision_status", "unreviewed")
    if status not in DECISION_STATUSES:
        raise ReconciliationLedgerError("decision_status inválido")
    item["decision_status"] = status
    if item["event_type"] == "finding" and status != "unreviewed":
        raise ReconciliationLedgerError("un finding debe iniciar como unreviewed")
    if item["event_type"] == "application" and status != "applied":
        raise ReconciliationLedgerError("application requiere decision_status=applied")

    item.setdefault("tenant", tenant_id)
    if item["tenant"] != tenant_id:
        raise ReconciliationLedgerError("tenant del evento no coincide")
    item.setdefault("recorded_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    item["event_id"] = _event_id(item)

    path = get_reconciliation_ledger_path(tenant_id, base_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (_canonical_json(item) + "\n").encode("utf-8")
    with exclusive_file_lock(path):
        existing_ids: set[str] = set()
        if path.exists():
            with path.open("r", encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, 1):
                    if not line.strip():
                        continue
                    try:
                        existing_ids.add(json.loads(line)["event_id"])
                    except (json.JSONDecodeError, KeyError, TypeError) as exc:
                        raise ReconciliationLedgerError(
                            f"ledger append-only corrupto en línea {line_number}; no se escribió"
                        ) from exc
        if item["event_id"] in existing_ids:
            return {**item, "appended": False}
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o640)
        try:
            with os.fdopen(descriptor, "ab") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
        except BaseException:
            raise
    return {**item, "appended": True}


def read_reconciliation_events(
    tenant_id: str, base_path: Path | None = None
) -> list[dict[str, Any]]:
    """Read and validate the isolated event stream without modifying it."""
    path = get_reconciliation_ledger_path(tenant_id, base_path)
    if not path.exists():
        return []
    events = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                if item.get("tenant") != tenant_id or item.get("event_id") != _event_id(item):
                    raise ReconciliationLedgerError("tenant/event_id inválido")
                events.append(item)
            except (json.JSONDecodeError, AttributeError) as exc:
                raise ReconciliationLedgerError(
                    f"ledger append-only inválido en línea {line_number}"
                ) from exc
    return events
