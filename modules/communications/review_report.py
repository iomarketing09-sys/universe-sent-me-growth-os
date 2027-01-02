"""Genera reportes legibles para revisar propuestas de comentarios."""

from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from modules.communications.policy import check_response


CSV_FIELDS = [
    "numero",
    "comment_id",
    "post_id",
    "publication_id",
    "autor",
    "personaje",
    "contexto_personaje",
    "contexto_asset",
    "contexto_meme",
    "contexto_visual",
    "contexto_caption",
    "contexto_publicado",
    "comentario",
    "respuesta_propuesta",
    "imagen_sugerida",
    "intencion_imagen",
    "tono_imagen",
    "contexto_compatible_imagen",
    "evitar_contexto_imagen",
    "estado",
    "descartado",
    "motivo_descarte",
    "descartado_en",
    "ya_respondido",
    "calidad",
    "alertas",
    "motivo_revision",
    "modelo",
    "publicado",
]

ANSWERED_STATUSES = {"already_replied", "published", "already_published"}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _find_context_file(source: Path) -> Optional[Path]:
    current = source.parent
    for _ in range(5):
        candidate = current / "publication_contexts.json"
        if candidate.is_file():
            return candidate
        if current.parent == current:
            break
        current = current.parent
    return None


def load_publication_contexts(source: Path) -> Dict[str, Dict[str, Any]]:
    path = _find_context_file(source)
    if path is None:
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    values = payload.values() if isinstance(payload, dict) else payload
    index: Dict[str, Dict[str, Any]] = {}
    for context in values:
        if not isinstance(context, dict):
            continue
        publication_id = _text(context.get("publication_id"))
        if not publication_id:
            continue
        index[publication_id] = context
        index.setdefault(publication_id.rsplit("_", 1)[-1], context)
    return index


def _lookup_publication_context(
    contexts: Dict[str, Dict[str, Any]], post_id: str
) -> Dict[str, Any]:
    """Resuelve IDs de Graph completos y sus IDs de publicación finales.

    Facebook entrega ``page_id_post_id`` en comentarios, mientras que algunos
    históricos guardan únicamente el segundo componente. La relación se
    resuelve por ID exacto o sufijo numérico, nunca por coincidencia parcial.
    """
    value = _text(post_id)
    if not value:
        return {}
    direct = contexts.get(value)
    if direct is not None:
        return direct
    suffix = value.rsplit("_", 1)[-1]
    if suffix != value:
        return contexts.get(suffix, {})
    return {}


def load_comment_statuses(source: Path) -> Dict[str, str]:
    candidates = [source.parent / "data" / "comments_log.csv", source.parent / "comments_log.csv"]
    path = next((candidate for candidate in candidates if candidate.is_file()), None)
    if path is None:
        return {}
    statuses: Dict[str, str] = {}
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                comment_id = _text(row.get("comment_id"))
                if comment_id:
                    statuses[comment_id] = _text(row.get("publish_status"))
    except OSError:
        return {}
    return statuses


def _context_fields(context: Dict[str, Any]) -> Dict[str, str]:
    return {
        "contexto_personaje": _text(context.get("character")),
        "contexto_asset": _text(context.get("asset_ref")),
        "contexto_meme": _text(context.get("meme_text")),
        "contexto_visual": _text(context.get("visual_context")),
        "contexto_caption": _text(context.get("caption")),
        "contexto_publicado": _text(context.get("published_at")),
    }


def _approval_item(
    item: Dict[str, Any],
    index: int,
    *,
    context: Optional[Dict[str, Any]] = None,
    log_status: str = "",
) -> Dict[str, Any]:
    embedded_context = item.get("publication_context")
    if isinstance(embedded_context, dict) and any(
        _text(embedded_context.get(key))
        for key in ("publication_id", "meme_text", "asset_ref", "caption")
    ):
        context = embedded_context
    agent = item.get("agent") if isinstance(item.get("agent"), dict) else {}
    response = _text(item.get("approved_response") or item.get("response"))
    quality = check_response(response) if response else None
    flags = list(agent.get("policy_flags") or [])
    if quality:
        flags.extend(quality.flags)
    flags = list(dict.fromkeys(flags))
    already_answered = log_status in ANSWERED_STATUSES
    sticker = item.get("sticker_suggestion") if isinstance(item.get("sticker_suggestion"), dict) else {}
    if item.get("discarded") is True:
        status = "descartada"
    elif item.get("published") or item.get("reply_id"):
        status = "publicada"
    elif already_answered:
        status = "ya respondido"
    elif item.get("approved") is True:
        status = "aprobada"
    elif response:
        status = "pendiente de aprobación"
    else:
        status = "sin respuesta propuesta"

    result = {
        "numero": index,
        "comment_id": _text(item.get("comment_id")),
        "post_id": _text(item.get("post_id")) or (
            _text(embedded_context.get("post_id")) if isinstance(embedded_context, dict) else ""
        ),
        "publication_id": _text((context or {}).get("publication_id")) or (
            _text(embedded_context.get("publication_id")) if isinstance(embedded_context, dict) else ""
        ),
        "autor": _text(item.get("author")),
        "personaje": _text(item.get("character")) or "Universe",
        "comentario": _text(item.get("comment_text") or item.get("original_comment")),
        "respuesta_propuesta": response,
        "imagen_sugerida": _text(sticker.get("filename")),
        "intencion_imagen": _text(sticker.get("intent")),
        "tono_imagen": _text(sticker.get("tone")),
        "contexto_compatible_imagen": "; ".join(sticker.get("compatible_context") or []),
        "evitar_contexto_imagen": "; ".join(sticker.get("avoid_context") or []),
        "estado": status,
        "descartado": bool(item.get("discarded")),
        "motivo_descarte": _text(item.get("discard_reason")),
        "descartado_en": _text(item.get("discarded_at")),
        "ya_respondido": already_answered,
        "calidad_ok": quality.ok if quality else False,
        "calidad": "OK" if quality and quality.ok else "REVISAR",
        "alertas": ", ".join(flags),
        "motivo_revision": _text(item.get("review_reason") or agent.get("reason")),
        "modelo": _text(agent.get("model")),
        "publicado": bool(item.get("published") or item.get("reply_id")),
    }
    result.update(_context_fields(context or {}))
    return result


def _shadow_item(
    record: Dict[str, Any],
    index: int,
    *,
    context: Optional[Dict[str, Any]] = None,
    log_status: str = "",
) -> Dict[str, Any]:
    agent = record.get("agent") if isinstance(record.get("agent"), dict) else {}
    reference = record.get("reference") if isinstance(record.get("reference"), dict) else {}
    item = {
        "comment_id": record.get("comment_id"),
        "comment_text": record.get("comment_text"),
        "character": agent.get("character"),
        "approved": reference.get("approved") is True,
        "approved_response": agent.get("draft") or agent.get("response"),
        "review_reason": agent.get("reason") if agent.get("decision") == "review" else "",
        "agent": agent,
    }
    return _approval_item(item, index, context=context, log_status=log_status)


def _item_decision(item: Dict[str, Any]) -> str:
    agent = item.get("agent") if isinstance(item.get("agent"), dict) else {}
    return _text(agent.get("decision") or item.get("decision")).casefold()


def load_review_items(
    path: Path,
    *,
    only_decision: Optional[str] = None,
    contexts: Optional[Dict[str, Dict[str, Any]]] = None,
    log_statuses: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        source = payload
        converter = _approval_item
    elif isinstance(payload, dict) and isinstance(payload.get("approvals"), list):
        source = payload["approvals"]
        converter = _approval_item
    elif isinstance(payload, dict) and isinstance(payload.get("records"), list):
        source = payload["records"]
        converter = _shadow_item
    else:
        raise ValueError("El archivo no contiene 'approvals' ni 'records'")

    if contexts is None:
        contexts = load_publication_contexts(path)
    if log_statuses is None:
        log_statuses = load_comment_statuses(path)

    items = []
    for item in source:
        if isinstance(item, dict):
            if only_decision and _item_decision(item) != only_decision.casefold():
                continue
            comment_id = _text(item.get("comment_id"))
            post_id = _text(item.get("post_id"))
            if not post_id and isinstance(item.get("publication_context"), dict):
                post_id = _text(item["publication_context"].get("publication_id"))
            # Los IDs de comentarios de Graph no codifican el post_id; no
            # inferirlo separando el comment_id por guiones bajos.
            items.append(
                converter(
                    item,
                    len(items) + 1,
                    context=_lookup_publication_context(contexts, post_id),
                    log_status=log_statuses.get(comment_id, ""),
                )
            )
    return items


def _quote_block(value: str, empty: str = "(vacío)") -> str:
    text = value or empty
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def render_markdown(
    items: Iterable[Dict[str, Any]],
    *,
    source: Path,
    only_decision: Optional[str] = None,
) -> str:
    items = list(items)
    lines = [
        "# Revisión de propuestas de comentarios",
        "",
        f"- Fuente: `{source}`",
        f"- Generado: `{datetime.now(timezone.utc).isoformat()}`",
        f"- Propuestas: {len(items)}",
    ]
    if only_decision:
        lines.append(f"- Filtro: `{only_decision}`")
    lines.extend(
        [
            "",
            "Este archivo es solo para revisión. Para publicar, edita `approved: true`",
            "en la cola de aprobaciones correspondiente y usa el publicador autorizado.",
            "",
        ]
    )
    for item in items:
        lines.extend(
            [
                f"## {item['numero']}. {item['personaje']}",
                "",
                f"- **Estado:** {item['estado']}",
                f"- **Post ID:** {item.get('post_id') or '(no registrado)'}",
                f"- **Publication ID:** {item.get('publication_id') or '(no registrado)'}",
                f"- **Calidad:** {item['calidad']}",
                f"- **Autor:** {item['autor'] or 'Usuario'}",
                f"- **Modelo:** {item['modelo'] or 'legacy'}",
            ]
        )
        if item["alertas"]:
            lines.append(f"- **Alertas:** {item['alertas']}")
        if item["motivo_revision"]:
            lines.append(f"- **Motivo:** {item['motivo_revision']}")
        if item.get("descartado"):
            reason = item.get("motivo_descarte") or "(sin motivo registrado)"
            lines.append(f"- **Motivo de descarte:** {reason}")
            if item.get("descartado_en"):
                lines.append(f"- **Descartado en:** {item['descartado_en']}")

        context_rows = [
            ("Personaje", item.get("contexto_personaje")),
            ("Asset", item.get("contexto_asset")),
            ("Texto del meme", item.get("contexto_meme")),
            ("Visual", item.get("contexto_visual")),
            ("Caption", item.get("contexto_caption")),
            ("Publicado", item.get("contexto_publicado")),
        ]
        context_rows = [(label, value) for label, value in context_rows if value]
        lines.extend(["", "**Contexto del meme**", ""])
        if context_rows:
            lines.extend(f"- **{label}:** {value}" for label, value in context_rows)
        else:
            lines.append("- **Contexto:** sin contexto registrado")

        lines.extend(
            [
                "",
                "**Comentario**",
                "",
                _quote_block(item["comentario"]),
                "",
                "**Respuesta propuesta**",
                "",
                _quote_block(item["respuesta_propuesta"], "(sin respuesta propuesta)"),
            ]
        )
        if item.get("imagen_sugerida"):
            lines.extend([
                "",
                f"**Imagen sugerida (requiere aprobación):** `{item['imagen_sugerida']}`",
                f"- **Intención:** {item.get('intencion_imagen') or 'No definida'}",
                f"- **Tono:** {item.get('tono_imagen') or 'No definido'}",
                f"- **Contexto compatible:** {item.get('contexto_compatible_imagen') or 'No especificado'}",
                f"- **Evitar en:** {item.get('evitar_contexto_imagen') or 'No especificado'}",
                "Para usarla en lugar del texto, copia ese nombre en `approved_sticker` y aprueba el comentario. La sugerencia no autoriza la publicación.",
            ])
        if item["estado"] in {"ya respondido", "publicada"}:
            lines.extend(["", f"- [x] {item['estado'].capitalize()}", ""])
        else:
            lines.extend(["", "- [ ] Revisada", "- [ ] Aprobada para publicar", ""])
    return "\n".join(lines).rstrip() + "\n"


def _atomic_text(path: Path, content: str, *, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding=encoding,
        newline="",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    os.replace(temporary, path)


def write_csv(path: Path, items: Iterable[Dict[str, Any]]) -> None:
    rows = list(items)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8-sig",
        newline="",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows({field: row.get(field, "") for field in CSV_FIELDS} for row in rows)
        temporary = Path(handle.name)
    os.replace(temporary, path)


def default_output_paths(source: Path) -> tuple[Path, Path]:
    output_dir = source.parent if source.parent.name == "reports" else source.parent / "reports"
    return output_dir / f"{source.stem}.md", output_dir / f"{source.stem}.csv"


def generate_review_files(
    source: Path,
    *,
    markdown_path: Optional[Path] = None,
    csv_path: Optional[Path] = None,
    only_decision: Optional[str] = None,
    only_status: Optional[str] = None,
) -> Dict[str, Any]:
    source = Path(source)
    items = load_review_items(source, only_decision=only_decision)
    if only_status:
        items = [item for item in items if item["estado"] == only_status.casefold()]
    for index, item in enumerate(items, 1):
        item["numero"] = index
    default_markdown, default_csv = default_output_paths(source)
    markdown_path = Path(markdown_path) if markdown_path else default_markdown
    csv_path = Path(csv_path) if csv_path else default_csv
    _atomic_text(
        markdown_path,
        render_markdown(items, source=source, only_decision=only_decision),
    )
    write_csv(csv_path, items)
    return {
        "source": str(source),
        "items": len(items),
        "markdown": str(markdown_path),
        "csv": str(csv_path),
        "pending": sum(item["estado"] == "pendiente de aprobación" for item in items),
        "quality_failed": sum(item["calidad"] != "OK" for item in items),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Genera Markdown y CSV para revisar comentarios")
    parser.add_argument("--input", type=Path, required=True, help="JSON de aprobaciones o reporte sombra")
    parser.add_argument("--markdown", type=Path, default=None)
    parser.add_argument("--csv", type=Path, default=None)
    parser.add_argument(
        "--only-suggested",
        action="store_true",
        help="incluye solo registros cuya decisión sea suggest",
    )
    parser.add_argument(
        "--only-status",
        default=None,
        help="filtra por estado, por ejemplo: descartada",
    )
    args = parser.parse_args(argv)
    try:
        result = generate_review_files(
            args.input,
            markdown_path=args.markdown,
            csv_path=args.csv,
            only_decision="suggest" if args.only_suggested else None,
            only_status=args.only_status,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"❌ No se pudo generar la revisión: {type(exc).__name__}: {exc}")
        return 1
    print(f"📝 Markdown: {result['markdown']}")
    print(f"📊 CSV: {result['csv']}")
    print(f"   Propuestas: {result['items']} · Pendientes: {result['pending']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
