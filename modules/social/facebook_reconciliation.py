"""Evidence-gated reconciliation of scheduled Facebook posts against Meta.

The default mode is read-only. A row becomes published only when Graph API
confirms the same post ID, is_published=true and a valid created_time.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

import requests

from modules.config.env import META_ENV_KEYS, load_env_values
from modules.intelligence.ledger_io import atomic_write_csv, exclusive_file_lock

GRAPH_FIELDS = "id,is_published,created_time,scheduled_publish_time"


def _is_meta_id(value: str) -> bool:
    parts = str(value or "").strip().split("_")
    return (len(parts) == 1 and parts[0].isdigit()) or (
        len(parts) == 2 and all(part.isdigit() for part in parts)
    )


def _identity(value: str) -> str:
    parts = str(value or "").strip().split("_")
    if len(parts) == 2 and all(part.isdigit() for part in parts):
        return parts[-1]
    return str(value or "").strip()


def _valid_created_time(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if parsed.tzinfo is None:
        return ""
    return parsed.isoformat(timespec="seconds")


def _inspect_post(publication_id: str, *, api_version: str,
                  access_token: str, get: Callable[..., Any] = requests.get) -> dict[str, Any]:
    try:
        response = get(
            f"https://graph.facebook.com/{api_version}/{publication_id}",
            params={"fields": GRAPH_FIELDS, "access_token": access_token},
            timeout=30,
        )
        payload = response.json()
    except Exception as exc:
        return {"publication_id": publication_id, "status": "unverified",
                "reason": f"{type(exc).__name__}: consulta sin resultado verificable"}

    if getattr(response, "status_code", 200) != 200 or not isinstance(payload, dict):
        return {"publication_id": publication_id, "status": "unverified",
                "reason": "Meta no confirmó el objeto"}
    returned_id = str(payload.get("id") or "").strip()
    created_at = _valid_created_time(payload.get("created_time"))
    if not returned_id or _identity(returned_id) != _identity(publication_id):
        return {"publication_id": publication_id, "status": "unverified",
                "reason": "El ID devuelto no coincide con la identidad solicitada"}
    if payload.get("is_published") is True and created_at:
        return {"publication_id": publication_id, "status": "published",
                "created_time": created_at, "meta_post_id": returned_id}
    if payload.get("is_published") is False:
        return {"publication_id": publication_id, "status": "scheduled",
                "reason": "Meta informa is_published=false"}
    return {"publication_id": publication_id, "status": "unverified",
            "reason": "Respuesta sin confirmación explícita de publicación"}


def reconcile_facebook_publications(tenant_root: Path, *,
                                    environment: Mapping[str, str] | None = None,
                                    apply: bool = False,
                                    get: Callable[..., Any] = requests.get) -> dict[str, Any]:
    """Check scheduled rows; mutate only confirmed posts when apply=True."""
    root = Path(tenant_root)
    ledger = root / "publication_log_week2.csv"
    if not ledger.is_file():
        raise FileNotFoundError(ledger)

    env = dict(environment) if environment is not None else load_env_values(
        (root.parent.parent / ".env", root / ".env"), keys=META_ENV_KEYS
    )
    token = (
        env.get("META_PAGE_ACCESS_TOKEN")
        or env.get("PAGE_ACCESS_TOKEN")
        or env.get("PAGE_ACCES_TOKEN")
        or env.get("META_ACCESS_TOKEN")
        or ""
    )
    if not token:
        raise ValueError("No hay credencial Meta configurada para el tenant.")
    version = str(env.get("META_API_VERSION") or "v20.0")

    with ledger.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    required_fields = {"platform", "status", "publication_id", "published_at"}
    if not required_fields.issubset(fields):
        raise ValueError("Publication Log sin columnas requeridas: platform/status/publication_id/published_at.")

    candidates = [
        row for row in rows
        if str(row.get("platform") or "").strip().lower() == "facebook"
        and str(row.get("status") or "").strip().lower() == "scheduled"
        and _is_meta_id(str(row.get("publication_id") or ""))
    ]
    results = [
        _inspect_post(str(row["publication_id"]).strip(), api_version=version,
                      access_token=token, get=get)
        for row in candidates
    ]
    confirmed = {item["publication_id"]: item for item in results
                 if item["status"] == "published"}
    changed = 0
    if apply and confirmed:
        with exclusive_file_lock(ledger):
            with ledger.open("r", encoding="utf-8-sig", newline="") as handle:
                current_reader = csv.DictReader(handle)
                current_fields = list(current_reader.fieldnames or [])
                current_rows = list(current_reader)
            for row in current_rows:
                publication_id = str(row.get("publication_id") or "").strip()
                evidence = confirmed.get(publication_id)
                if (evidence
                    and str(row.get("platform") or "").strip().lower() == "facebook"
                    and str(row.get("status") or "").strip().lower() == "scheduled"):
                    row["status"] = "published"
                    if "published_at" in current_fields:
                        row["published_at"] = evidence["created_time"]
                    changed += 1
            if changed:
                atomic_write_csv(ledger, current_fields, current_rows, encoding="utf-8-sig")

    return {
        "tenant": root.name,
        "mode": "apply" if apply else "dry_run",
        "checked": len(results),
        "confirmed_published": sum(item["status"] == "published" for item in results),
        "still_scheduled": sum(item["status"] == "scheduled" for item in results),
        "unverified": sum(item["status"] == "unverified" for item in results),
        "updated_rows": changed,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--apply", action="store_true",
                        help="Actualizar solo filas confirmadas por Meta; por defecto no escribe.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2] / "tenants" / args.tenant
    result = reconcile_facebook_publications(root, apply=args.apply)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
