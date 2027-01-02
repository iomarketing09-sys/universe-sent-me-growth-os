"""Escritor del contexto de publicaciones para comentarios y análisis.

Mantiene ``publication_contexts.json`` como fuente única por tenant. No abre
imágenes: solo usa el nombre del asset, la transcripción disponible en
``assets_meme_text.csv`` y los datos que ya trae la publicación.
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from modules.intelligence.planner import parse_asset_filename
from modules.intelligence.ledger_io import exclusive_file_lock


def contexts_path(tenant_root: Path) -> Path:
    return Path(tenant_root) / "publication_contexts.json"


def load_contexts(tenant_root: Path) -> Dict[str, Any]:
    path = contexts_path(tenant_root)
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _write_contexts_atomic(path: Path, contexts: Dict[str, Any]) -> None:
    """Replace the JSON atomically; the caller owns the transaction lock."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(contexts, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def save_contexts(tenant_root: Path, contexts: Dict[str, Any]) -> None:
    """Escribe de forma atómica y serializada para no truncar ni cruzar writers."""
    path = contexts_path(tenant_root)
    with exclusive_file_lock(path):
        _write_contexts_atomic(path, contexts)


def _short_id(value: Any) -> str:
    return str(value or "").strip().split("_")[-1]


def _matching_keys(contexts: Dict[str, Any], post_id: str) -> list[str]:
    post_id = str(post_id or "").strip()
    short = _short_id(post_id)
    matches: list[str] = []
    for key, value in contexts.items():
        stored = str((value or {}).get("publication_id") or key).strip()
        if stored == post_id or _short_id(stored) == short:
            matches.append(key)
    if post_id in contexts and post_id not in matches:
        matches.insert(0, post_id)
    return matches


def _caption_key(value: Any) -> str:
    return " ".join(str(value or "").split())


def _prefer_existing_caption(candidates: list[Any]) -> str:
    values = [str(value) for value in candidates if str(value or "").strip()]
    if not values:
        return ""
    normalized = {_caption_key(value) for value in values}
    if len(normalized) == 1:
        return max(values, key=lambda value: ("\n" in value, len(value)))
    return max(values, key=len)


def _prefer_published_at(*values: Any) -> str:
    candidates = [str(value or "").strip() for value in values if str(value or "").strip()]
    if not candidates:
        return ""
    # Meta's ISO timestamp (with time and offset) is more precise than a
    # date-only alias. Preserve it when a later caller supplies only a date.
    return max(candidates, key=lambda value: ("T" in value, len(value)))


def _canonical_publication_id(*values: Any) -> str:
    candidates = [str(value or "").strip() for value in values if str(value or "").strip()]
    if not candidates:
        return ""
    # Facebook page_id_post_id is the canonical identity; the short post ID
    # remains a lookup alias, not the value copied into every record.
    return max(candidates, key=lambda value: ("_" in value, len(value)))


def _merged_existing(contexts: Dict[str, Any], keys: list[str]) -> Dict[str, Any]:
    merged: Dict[str, Any] = {}
    captions: list[str] = []
    timestamps: list[str] = []
    publication_ids: list[str] = []
    for key in keys:
        value = contexts.get(key) or {}
        if not isinstance(value, dict):
            continue
        if str(value.get("publication_id") or key).strip():
            publication_ids.append(str(value.get("publication_id") or key).strip())
        if str(value.get("caption") or "").strip():
            captions.append(str(value["caption"]))
        if str(value.get("published_at") or "").strip():
            timestamps.append(str(value["published_at"]).strip())
        for field in ("asset_ref", "character", "meme_text", "visual_context"):
            if not merged.get(field) and str(value.get(field) or "").strip():
                merged[field] = value.get(field)
    merged["publication_id"] = _canonical_publication_id(*publication_ids)
    merged["caption"] = _prefer_existing_caption(captions)
    merged["published_at"] = _prefer_published_at(*timestamps)
    return merged


def _meme_text_index(tenant_root: Path) -> Dict[str, str]:
    tenant_root = Path(tenant_root)
    path = tenant_root / "data" / "assets_meme_text.csv"
    if not path.is_file():
        path = tenant_root / "assets_meme_text.csv"  # legacy compatibility
    if not path.is_file():
        return {}
    index: Dict[str, str] = {}
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                filename = str(row.get("filename") or "").strip()
                text = str(row.get("meme_text") or "").strip()
                if filename and text:
                    index[filename] = text
    except (OSError, csv.Error, UnicodeDecodeError):
        return {}
    return index


def _derived_asset_fields(
    tenant_root: Path,
    asset_filename: str,
) -> Dict[str, str]:
    filename = Path(str(asset_filename or "")).name
    parsed = parse_asset_filename(filename) if filename else {}
    characters = parsed.get("characters") or []
    meme_text = str(parsed.get("meme_text") or "").strip()
    if not meme_text and filename:
        meme_text = _meme_text_index(tenant_root).get(filename, "")
    return {
        "character": "+".join(str(name) for name in characters),
        "meme_text": meme_text,
    }


def record_publication(
    tenant_root: Path,
    *,
    post_id: str,
    asset_filename: str,
    caption: str,
    published_at: str = "",
    character: str = "",
    meme_text: str = "",
    visual_context: str = "",
) -> Dict[str, Any]:
    """Crea o completa el contexto de una publicación.

    Es idempotente y conserva los campos ricos que ya existan, por ejemplo el
    ``visual_context`` obtenido por visión. Si el post ya tiene alias corto y
    largo, actualiza ambos para no dejar copias divergentes.
    """
    post_id = str(post_id or "").strip()
    if not post_id:
        return {}

    path = contexts_path(tenant_root)
    with exclusive_file_lock(path):
        # Reload only after acquiring the lock: atomic replace alone does not
        # protect a concurrent read-modify-write from losing another post.
        contexts = load_contexts(tenant_root)
        keys = _matching_keys(contexts, post_id)
        existing = _merged_existing(contexts, keys)
        derived = _derived_asset_fields(tenant_root, asset_filename)

        merged = {
            "publication_id": _canonical_publication_id(existing.get("publication_id"), post_id),
            "asset_ref": str(existing.get("asset_ref") or asset_filename or ""),
            "character": str(character or existing.get("character") or derived["character"] or ""),
            "meme_text": str(meme_text or existing.get("meme_text") or derived["meme_text"] or ""),
            "visual_context": str(visual_context or existing.get("visual_context") or ""),
            "caption": (
                str(existing.get("caption") or "")
                if caption and _caption_key(caption) == _caption_key(existing.get("caption"))
                and "\n" in str(existing.get("caption") or "")
                else str(caption or existing.get("caption") or "")
            ),
            "published_at": _prefer_published_at(published_at, existing.get("published_at")),
        }

        targets = keys or [post_id]
        changed = False
        for key in targets:
            if contexts.get(key) != merged:
                contexts[key] = dict(merged)
                changed = True

        if changed:
            _write_contexts_atomic(path, contexts)
    return merged


__all__ = [
    "contexts_path",
    "load_contexts",
    "save_contexts",
    "record_publication",
]
