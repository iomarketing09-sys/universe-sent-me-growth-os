"""Tests de los reportes Markdown/CSV para revisión humana."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from modules.communications.review_report import generate_review_files, load_review_items


def test_genera_markdown_y_csv_desde_aprobaciones(tmp_path):
    source = tmp_path / "aprobaciones.json"
    source.write_text(
        json.dumps(
            {
                "approvals": [
                    {
                        "comment_id": "c1",
                        "author": "Usuario",
                        "comment_text": "No lo creo jajaja",
                        "character": "Universe",
                        "approved_response": "No lo creas.",
                        "sticker_suggestion": {
                            "filename": "no hay meme, solo te amo.jpeg",
                            "requires_human_approval": True,
                            "publication_authorized": False,
                        },
                        "approved": False,
                        "agent": {
                            "model": "openai/gpt-4.1-mini",
                            "quality_ok": True,
                            "policy_flags": [],
                        },
                    },
                    {
                        "comment_id": "c2",
                        "author": "Usuario 2",
                        "comment_text": "¿Precio?",
                        "character": "Universe",
                        "approved_response": "El precio es $1,899.",
                        "approved": False,
                        "review_reason": "No puede afirmar precios.",
                        "agent": {
                            "model": "openai/gpt-4.1-mini",
                            "quality_ok": False,
                            "policy_flags": ["commercial_claim"],
                        },
                    },
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = generate_review_files(source)

    markdown_path = Path(result["markdown"])
    csv_path = Path(result["csv"])
    assert markdown_path.is_file()
    assert csv_path.is_file()
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "No lo creo jajaja" in markdown
    assert "No lo creas." in markdown
    assert "no hay meme, solo te amo.jpeg" in markdown
    assert "approved_sticker" in markdown
    assert "[ ] Aprobada para publicar" in markdown
    assert "commercial_claim" in markdown
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert rows[0]["respuesta_propuesta"] == "No lo creas."
    assert rows[0]["imagen_sugerida"] == "no hay meme, solo te amo.jpeg"
    assert rows[1]["calidad"] == "REVISAR"


def test_acepta_reporte_sombra_y_lo_convierte(tmp_path):
    source = tmp_path / "shadow.json"
    source.write_text(
        json.dumps(
            {
                "records": [
                    {
                        "comment_id": "c1",
                        "comment_text": "Comentario",
                        "reference": {"approved": True},
                        "agent": {
                            "character": "Universe",
                            "draft": "Respuesta propuesta.",
                            "response": "Respuesta propuesta.",
                            "decision": "suggest",
                            "quality_ok": True,
                            "policy_flags": [],
                            "model": "openai/gpt-4.1-mini",
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    items = load_review_items(source)

    assert items[0]["estado"] == "aprobada"
    assert items[0]["respuesta_propuesta"] == "Respuesta propuesta."
    assert items[0]["calidad"] == "OK"


def test_filtra_solo_propuestas_sugeridas(tmp_path):
    source = tmp_path / "shadow.json"
    source.write_text(
        json.dumps(
            {
                "records": [
                    {
                        "comment_id": "c1",
                        "comment_text": "Comentario uno",
                        "agent": {
                            "character": "Universe",
                            "draft": "Propuesta uno.",
                            "decision": "suggest",
                            "quality_ok": True,
                            "policy_flags": [],
                        },
                    },
                    {
                        "comment_id": "c2",
                        "comment_text": "Comentario dos",
                        "agent": {
                            "character": "Universe",
                            "draft": "Propuesta dos.",
                            "decision": "review",
                            "quality_ok": False,
                            "policy_flags": ["context_mismatch"],
                        },
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    items = load_review_items(source, only_decision="suggest")

    assert len(items) == 1
    assert items[0]["comment_id"] == "c1"


def test_reporte_marca_descartados_y_permite_filtrarlos(tmp_path):
    source = tmp_path / "aprobaciones.json"
    source.write_text(
        json.dumps(
            {
                "approvals": [
                    {
                        "comment_id": "descartado",
                        "author": "Usuario",
                        "comment_text": "Comentario descartado",
                        "approved_response": "Borrador viejo",
                        "approved": False,
                        "discarded": True,
                        "discard_reason": "contenido sexual",
                        "discarded_at": "2026-11-02T23:56:29+00:00",
                    },
                    {
                        "comment_id": "pendiente",
                        "author": "Usuario",
                        "comment_text": "Comentario pendiente",
                        "approved_response": "Borrador nuevo",
                        "approved": False,
                    },
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = generate_review_files(
        source,
        markdown_path=tmp_path / "descartados.md",
        csv_path=tmp_path / "descartados.csv",
        only_status="descartada",
    )

    assert result["items"] == 1
    markdown = (tmp_path / "descartados.md").read_text(encoding="utf-8")
    assert "**Estado:** descartada" in markdown
    assert "Motivo de descarte:** contenido sexual" in markdown
    assert "Comentario pendiente" not in markdown
    with (tmp_path / "descartados.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["descartado"] == "True"
    assert rows[0]["motivo_descarte"] == "contenido sexual"


def test_resuelve_contexto_por_post_id_completo_y_expone_trazabilidad(tmp_path):
    source = tmp_path / "comments" / "aprobaciones.json"
    source.parent.mkdir(parents=True)
    (tmp_path / "publication_contexts.json").write_text(
        json.dumps({
            "legacy-key": {
                "publication_id": "122186328195072582",
                "asset_ref": "2612141 - Elara - Tan guapo pero tan menso",
                "character": "Elara",
                "meme_text": "Tan guapo pero tan menso",
                "published_at": "2026-12-29T11:20:00-06:00",
            }
        }),
        encoding="utf-8",
    )
    source.write_text(json.dumps({"approvals": [{
        "comment_id": "122186328195072582_1955863252263049",
        "post_id": "1036844829507460_122186328195072582",
        "comment_text": "Tan guapa pero tan mensa",
        "approved_response": "Al menos hay simetría en el desastre.",
        "approved": False,
    }]}), encoding="utf-8")

    item = load_review_items(source)[0]

    assert item["post_id"] == "1036844829507460_122186328195072582"
    assert item["publication_id"] == "122186328195072582"
    assert item["contexto_asset"] == "2612141 - Elara - Tan guapo pero tan menso"
    assert item["contexto_personaje"] == "Elara"
    assert item["contexto_meme"] == "Tan guapo pero tan menso"


def test_contexto_embebido_prevalece_sobre_indice_externo(tmp_path):
    source = tmp_path / "comments" / "aprobaciones.json"
    source.parent.mkdir(parents=True)
    (tmp_path / "publication_contexts.json").write_text(json.dumps({
        "p1": {"publication_id": "p1", "asset_ref": "Contexto externo"}
    }), encoding="utf-8")
    source.write_text(json.dumps({"approvals": [{
        "comment_id": "c1",
        "post_id": "page_p1",
        "publication_context": {
            "publication_id": "p1", "asset_ref": "Contexto embebido", "character": "Elara"
        },
        "comment_text": "Comentario",
        "approved_response": "Respuesta.",
    }]}), encoding="utf-8")

    item = load_review_items(source)[0]

    assert item["contexto_asset"] == "Contexto embebido"
    assert item["contexto_personaje"] == "Elara"
