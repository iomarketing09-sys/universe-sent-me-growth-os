"""Utilidades compartidas por las capacidades de CGO."""

from __future__ import annotations

import csv
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from modules.cgo.result import CgoContext
from modules.cgo.tracks import load_config


def schedule_path(tenant_dir: Path) -> Optional[Path]:
    """Resolve the canonical tenant calendar before considering legacy exports.

    The canonical filename is ``meta_import.csv``. Tenants migrated to the
    data layout keep it under ``data/``; older tenants keep it at the root.
    Timestamp-based selection is intentionally limited to legacy fallbacks,
    because a recently generated dry-run/export must never displace the live
    calendar.
    """
    tenant_dir = Path(tenant_dir)
    for canonical in (
        tenant_dir / "data" / "meta_import.csv",
        tenant_dir / "meta_import.csv",
    ):
        if canonical.is_file():
            return canonical

    legacy = [
        path
        for path in tenant_dir.glob("meta_import*.csv")
        if path.is_file() and path.name != "meta_import.csv"
    ]
    future = tenant_dir / "future_schedule.csv"
    if future.is_file():
        legacy.append(future)
    return max(legacy, key=lambda path: path.stat().st_mtime) if legacy else None


def count_csv_rows(path: Optional[Path]) -> int:
    if path is None or not path.is_file():
        return 0
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def publication_log_summary(
    path: Optional[Path], *, as_of: Optional[date] = None,
) -> tuple[Dict[str, int], int]:
    """Count actual publication states and scheduled slots whose date has passed."""
    counts: Dict[str, int] = {}
    overdue_scheduled = 0
    if path is None or not path.is_file():
        return counts, overdue_scheduled
    today = as_of or date.today()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            status = str(row.get("status") or "unknown").strip().lower() or "unknown"
            counts[status] = counts.get(status, 0) + 1
            if status == "scheduled":
                raw_date = str(row.get("date") or row.get("Date (YYYY-MM-DD)") or "").strip()
                try:
                    scheduled_date = date.fromisoformat(raw_date[:10])
                except ValueError:
                    continue
                if scheduled_date < today:
                    overdue_scheduled += 1
    return counts, overdue_scheduled


def snapshot_age_days(tenant_dir: Path) -> Optional[int]:
    path = tenant_dir / "data" / "sync" / "latest.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        stamp = payload.get("generated_at") or payload.get("timestamp")
        when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except (OSError, ValueError, TypeError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0, (datetime.now(timezone.utc) - when).days)


def ads_summary(ctx: CgoContext, tenant_id: str) -> Dict[str, Any]:
    """Resumen local de Meta Ads (sin red)."""
    from modules.intelligence import MetaAdsAgent

    agent = MetaAdsAgent(tenant_id, base_path=str(ctx.base_path))
    return agent.summary(offline=True)


def tenant_config(ctx: CgoContext, tenant_id: str) -> Dict[str, Any]:
    try:
        return load_config(tenant_id, ctx.base_path)
    except (FileNotFoundError, ValueError):
        return {}
