"""Durable pre-publication claim for Facebook scheduled slots."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping
import logging

logger = logging.getLogger(__name__)


def publish_facebook_claimed(
    tenant_root: Path,
    slot: Mapping[str, Any],
    publish_call,
    *,
    dry_run: bool,
) -> MetaResponse:
    """Reserve a Facebook slot before the remote request and quarantine ambiguity."""
    if dry_run:
        return publish_call()

    from modules.social.meta_publisher import MetaResponse, _tenant_timezone, record_scheduled_publication
    from modules.social.publish_state import PublishJobStore

    tenant_root = Path(tenant_root)
    tenant_id = tenant_root.name
    try:
        moment = datetime.fromisoformat(
            str(slot.get("datetime_utc") or "").replace("Z", "+00:00")
        )
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        local = moment.astimezone(_tenant_timezone(tenant_root))
    except (TypeError, ValueError):
        return MetaResponse(success=False, status="blocked", error="Fecha/hora del slot inválida; no se envió a Meta.")

    assets = slot.get("source_filename") or slot.get("asset_ref") or ""
    item = SimpleNamespace(
        date_str=local.date().isoformat(),
        time_str=local.strftime("%H:%M"),
        media_filename=str(assets),
    )
    store = PublishJobStore(
        tenant_root.parent.parent,
        tenant_id,
        platform="Facebook",
    )
    # A Facebook calendar slot is unique by tenant + local date/time; changing
    # its asset must not silently create a second idempotency identity.
    key = f"facebook|{tenant_id}|{item.date_str}|{item.time_str}"
    claim_token = store.claim(key, item)
    if claim_token is None:
        existing = store.get(key)
        state = existing.status if existing else "claim_conflict"
        response_status = "skipped" if state in {"publishing", "published"} else state
        return MetaResponse(
            success=False,
            status=response_status,
            error=f"Slot Facebook no reservado; estado persistente: {state}.",
        )

    try:
        result = publish_call()
    except Exception as exc:  # transport/worker exception after claim is ambiguous
        store.record_uncertain(key, item, exc, claim_token=claim_token)
        return MetaResponse(success=False, status="uncertain", error="Resultado remoto desconocido; slot en cuarentena.")

    if result.success and result.post_id and not str(result.post_id).startswith("mock_"):
        store.record_success(key, item, str(result.post_id), claim_token=claim_token)
        try:
            record_scheduled_publication(tenant_root, slot, result)
        except Exception as exc:  # remote success is already durable in publish_state
            logger.error("Facebook aceptó el slot, pero falló el Publication Log local: %s", exc)
            if result.raw_response is None:
                result.raw_response = {}
            result.raw_response["local_log_error"] = str(exc)[:500]
        return result

    if result.success and str(result.post_id or "").startswith("mock_"):
        # Defensive only: live mode must never persist a mock as a real success.
        store.record_uncertain(key, item, "Publisher devolvió ID mock en modo real", claim_token=claim_token)
        return MetaResponse(success=False, status="uncertain", error="Respuesta mock inesperada en modo real; slot en cuarentena.")

    raw = result.raw_response if isinstance(result.raw_response, dict) else {}
    status_code = raw.get("status_code")
    if result.raw_response is None or (
        isinstance(status_code, int) and 400 <= status_code < 500 and status_code not in {408, 429}
    ):
        store.mark_blocked(
            key, item, result.error or f"HTTP {status_code}", claim_token=claim_token
        )
        result.status = "blocked"
    else:
        store.record_uncertain(key, item, result.error or "Resultado remoto desconocido", claim_token=claim_token)
        result.status = "uncertain"
    return result
