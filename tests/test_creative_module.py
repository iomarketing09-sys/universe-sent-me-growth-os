"""Tests del módulo creative: kit de marca y selección de imágenes."""

from __future__ import annotations

import json
from pathlib import Path

from modules.creative.brand_kit import load_brand_kit, logo_path, palette_hex
from modules.creative.image_selector import (
    load_approved_models,
    select_campaign_assets,
)


ROOT = Path(__file__).resolve().parents[1]


def test_brand_kit_flexi_tiene_rojo_de_marca_y_logo(tmp_path):
    tenant = tmp_path / "tenants" / "flexi"
    logo = tenant / "assets" / "logo.png"
    logo.parent.mkdir(parents=True)
    logo.write_bytes(b"test-logo")
    (tenant / "brand_kit.json").write_text(json.dumps({
        "tenant_id": "flexi",
        "season": {"macrotendencia": "Luz y sombra"},
        "palette": [
            {"name": "Rojo Flexi", "hex": "#D82232"},
            {"name": "Arena", "hex": "#D8C3A5"},
        ],
        "logo": {"primary": "assets/logo.png"},
    }), encoding="utf-8")

    kit = load_brand_kit("flexi", base_path=str(tmp_path))
    palette = palette_hex("flexi", base_path=str(tmp_path))
    assert kit["season"]["macrotendencia"] == "Luz y sombra"
    assert palette["Rojo Flexi"] == "#D82232"
    assert "Arena" in palette
    assert logo_path("flexi", base_path=str(tmp_path)) == logo


def test_brand_kit_es_aislado_por_tenant():
    flexi = load_brand_kit("flexi", base_path=str(ROOT))
    micas = load_brand_kit("micas-art-deco", base_path=str(ROOT))
    assert flexi["tenant_id"] != micas["tenant_id"]
    assert flexi["palette"] != micas["palette"]


def test_selector_solo_usa_modelos_aprobados(tmp_path):
    tenant = tmp_path / "tenants" / "flexi"
    asset_dir = tenant / "assets" / "models" / "142801"
    asset_dir.mkdir(parents=True)
    (asset_dir / "ISAURA_142801_BEIGE.jpg").write_bytes(b"test-image")
    (tenant / "config.json").write_text(json.dumps({
        "ads": {"approved_models": [
            {"code": "142801", "name": "ISAURA", "asset_dir": "assets/models/142801"},
            {"code": "999999", "name": "NO APROBADO", "asset_dir": "assets/models/999999"},
        ]}
    }), encoding="utf-8")

    approved = {str(m["code"]) for m in load_approved_models("flexi", base_path=str(tmp_path))}
    result = select_campaign_assets("flexi", base_path=str(tmp_path), max_total=20)
    assert result["selected"], "debe seleccionar al menos una imagen aprobada"
    assert {item["model_code"] for item in result["selected"]} <= approved


def test_selector_deduplica_mayusculas_y_copias(tmp_path):
    tenant = tmp_path / "tenants" / "flexi"
    asset_dir = tenant / "assets" / "models" / "142801"
    asset_dir.mkdir(parents=True)
    for name in ("ISAURA_142801_BEIGE.jpg", "ISAURA_142801_BEIGE (1).jpg", "ISAURA_142801_NEGRO.JPG"):
        (asset_dir / name).write_bytes(b"test-image")
    (tenant / "config.json").write_text(json.dumps({"ads": {"approved_models": [
        {"code": "142801", "name": "ISAURA", "asset_dir": "assets/models/142801"}
    ]}}), encoding="utf-8")
    result = select_campaign_assets("flexi", base_path=str(tmp_path), max_total=50)
    names = [item["filename"].lower() for item in result["selected"]]
    assert len(names) == len(set(names))
    assert not any("(1)" in name for name in names)


def test_selector_respeta_limites(tmp_path):
    tenant = tmp_path / "tenants" / "flexi"
    models = []
    for code in ("142801", "142901"):
        asset_dir = tenant / "assets" / "models" / code
        asset_dir.mkdir(parents=True)
        for index in range(3):
            (asset_dir / f"MODEL_{code}_{index}.jpg").write_bytes(b"test-image")
        models.append({"code": code, "name": code, "asset_dir": f"assets/models/{code}"})
    (tenant / "config.json").write_text(json.dumps({"ads": {"approved_models": models}}), encoding="utf-8")
    result = select_campaign_assets(
        "flexi", base_path=str(tmp_path), max_per_model=2, max_total=4
    )
    assert result["total"] <= 4
    per_model = {}
    for item in result["selected"]:
        per_model[item["model_code"]] = per_model.get(item["model_code"], 0) + 1
    assert all(count <= 2 for count in per_model.values())


def test_selector_reporta_modelos_sin_assets(tmp_path):
    tenant = tmp_path / "tenants" / "flexi"
    tenant.mkdir(parents=True)
    (tenant / "config.json").write_text(json.dumps({"ads": {"approved_models": [
        {"code": "999999", "name": "SIN ASSETS", "asset_dir": "assets/models/999999"}
    ]}}), encoding="utf-8")
    result = select_campaign_assets(
        "flexi", base_path=str(tmp_path), model_codes=["999999"]
    )
    assert result["selected"] == []
    assert result["models_without_assets"] == ["999999"]
