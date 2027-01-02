"""Tests del orquestador CGO."""

from __future__ import annotations

import csv
import json

import pytest

from modules.cgo import CgoOrchestrator
from modules.cgo.__main__ import main as cgo_main
from modules.cgo.tracks import (
    NATIVE_DIGITAL,
    PHYSICAL_CRO,
    UNKNOWN,
    capability_allowed,
    load_config,
    tenant_config_path,
    tenant_ids,
    tenant_track,
)
from tests.tenant_factory import make_tenant


def ctx(**kwargs):
    return CgoOrchestrator(**kwargs)


def _expire_schedule(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    for row in rows:
        row["Date (YYYY-MM-DD)"] = "2020-01-01"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# --------------------------------------------------------------------- tracks
def test_tracks_por_tenant(tmp_path):
    make_tenant(tmp_path, "digital", track="native_digital")
    make_tenant(tmp_path, "tienda", track="physical_cro")
    assert tenant_track("digital", tmp_path) == NATIVE_DIGITAL
    assert tenant_track("tienda", tmp_path) == PHYSICAL_CRO
    assert tenant_track("no-existe", tmp_path) == UNKNOWN


def test_config_en_data_es_compatible_con_cgo(tmp_path):
    tenant = tmp_path / "tenants" / "universe" / "data"
    tenant.mkdir(parents=True)
    (tenant / "config.json").write_text(
        json.dumps({"tenant_id": "universe", "client_name": "Universe Sent Me", "tenant_type": "native_digital"}),
        encoding="utf-8",
    )

    assert tenant_config_path("universe", tmp_path) == tenant / "config.json"
    assert load_config("universe", tmp_path)["tenant_id"] == "universe"
    assert tenant_track("universe", tmp_path) == NATIVE_DIGITAL
    assert tenant_ids(tmp_path) == ["universe"]
    assert CgoOrchestrator(base_path=str(tmp_path)).ctx.tenant_ids() == ["universe"]


def test_capacidades_por_track():
    assert capability_allowed("weekly_calendar", NATIVE_DIGITAL)
    assert not capability_allowed("weekly_calendar", PHYSICAL_CRO)
    assert capability_allowed("daily_pipeline", PHYSICAL_CRO)
    assert capability_allowed("monetization_report", NATIVE_DIGITAL)
    assert capability_allowed("monetization_report", PHYSICAL_CRO)
    assert capability_allowed("comments_review", NATIVE_DIGITAL)
    assert not capability_allowed("comments_review", PHYSICAL_CRO)


# ------------------------------------------------------------- daily pipeline
def test_daily_pipeline_ok(tmp_path):
    make_tenant(tmp_path, "digital", track="native_digital")
    result = ctx(base_path=str(tmp_path)).run_one("daily_pipeline", "digital")
    assert result.status == "OK", result.to_dict()
    kinds = {item["kind"] for item in result.actions}
    assert {"snapshot", "schedule", "publication_log", "ads"} <= kinds
    assert result.data["schedule_rows"] == 3
    assert result.data["ads"]["campaigns"] == 1


def test_daily_pipeline_advierte_calendario_sin_slots_futuros(tmp_path):
    tenant = make_tenant(tmp_path, "digital", track="native_digital")
    _expire_schedule(tenant / "meta_import.csv")

    result = ctx(base_path=str(tmp_path)).run_one("daily_pipeline", "digital")

    schedule = next(item for item in result.actions if item["kind"] == "schedule")
    assert result.status == "PARTIAL"
    assert schedule["status"] == "warn"
    assert result.data["future_schedule_rows"] == 0
    assert any("nuevos slots" in item for item in result.next_actions)


def test_daily_pipeline_sin_calendario_es_partial(tmp_path):
    make_tenant(tmp_path, "digital", track="native_digital", with_schedule=False)
    result = ctx(base_path=str(tmp_path)).run_one("daily_pipeline", "digital")
    assert result.status == "PARTIAL"
    assert any("calendario" in item.lower() for item in result.next_actions)


# ------------------------------------------------------------ weekly calendar
def test_weekly_calendar_bloqueado_en_physical(tmp_path):
    make_tenant(tmp_path, "tienda", track="physical_cro")
    result = ctx(base_path=str(tmp_path)).run_one("weekly_calendar", "tienda")
    assert result.status == "BLOCKED"
    assert any(gate.name == "track" and gate.state == "FAIL" for gate in result.gates)


def test_weekly_calendar_native_cuenta_slots(tmp_path):
    make_tenant(tmp_path, "digital", track="native_digital")
    result = ctx(base_path=str(tmp_path)).run_one("weekly_calendar", "digital")
    assert result.status == "OK", result.to_dict()
    assert result.data["counts"] == {"photo": 2, "text": 1}


def test_weekly_calendar_advierte_si_todos_los_slots_expiraron(tmp_path):
    tenant = make_tenant(tmp_path, "digital", track="native_digital")
    _expire_schedule(tenant / "meta_import.csv")

    result = ctx(base_path=str(tmp_path)).run_one("weekly_calendar", "digital")

    assert result.status == "PARTIAL"
    assert result.data["slots"] == []
    assert any(item["kind"] == "schedule" and item["status"] == "warn" for item in result.actions)
    assert result.next_actions


# ------------------------------------------------------------ meta publishing
def test_meta_publishing_dry_run_no_publica(tmp_path, monkeypatch):
    import modules.social as social

    make_tenant(tmp_path, "tienda", track="physical_cro")

    def explotar(*args, **kwargs):
        raise AssertionError("no debe publicar en dry-run")

    monkeypatch.setattr(social, "IgScheduler", explotar)
    monkeypatch.setattr(social, "publish_schedule_from_dryrun", explotar)

    result = ctx(base_path=str(tmp_path)).run_one("meta_publishing", "tienda")
    routes = {item.get("platform"): item.get("route") for item in result.actions}
    assert routes["facebook"] == "native_scheduled"
    assert routes["instagram"] == "queued_for_cron"
    assert result.dry_run is True


def test_meta_publishing_publish_sin_token_bloquea(tmp_path, monkeypatch):
    import modules.cgo.gates as gates

    make_tenant(tmp_path, "tienda", track="physical_cro")
    monkeypatch.setattr(gates, "has_token", lambda ctx, tenant_id: False)

    result = ctx(base_path=str(tmp_path), dry_run=False, publish=True).run_one(
        "meta_publishing", "tienda"
    )
    assert result.status == "BLOCKED"
    assert any(gate.name == "token" and gate.state == "FAIL" for gate in result.gates)


def test_meta_publishing_publica_con_token(tmp_path, monkeypatch):
    import modules.cgo.capabilities.meta_publishing as publishing
    import modules.cgo.gates as gates

    make_tenant(tmp_path, "tienda", track="physical_cro")
    monkeypatch.setattr(gates, "has_token", lambda ctx, tenant_id: True)
    monkeypatch.setattr(
        publishing, "_publish_instagram", lambda ctx, tenant_id: {"published": 2}
    )
    monkeypatch.setattr(
        publishing, "_publish_facebook", lambda ctx, tenant_id: {"total": 1, "ok": 1}
    )

    result = ctx(base_path=str(tmp_path), dry_run=False, publish=True).run_one(
        "meta_publishing", "tienda"
    )
    assert result.status == "OK", result.to_dict()
    assert result.artifacts == ["publication_log:tienda"]


def test_publish_facebook_carga_env_del_tenant(tmp_path, monkeypatch):
    import modules.cgo.capabilities.meta_publishing as publishing
    import modules.social as social

    tenant = make_tenant(tmp_path, "tienda", track="physical_cro")
    (tenant / "meta_import.csv").unlink()
    (tenant / "dryrun_output.json").write_text(
        json.dumps({"tenant_id": "tienda", "schedule": []}),
        encoding="utf-8",
    )
    (tenant / ".env").write_text(
        "FB_PAGE_ID=123\nMETA_ACCESS_TOKEN=token-de-prueba\n",
        encoding="utf-8",
    )

    captured = {}

    def fake_publish(**kwargs):
        captured.update(kwargs)
        return []

    monkeypatch.setattr(social, "publish_schedule_from_dryrun", fake_publish)

    context = ctx(base_path=str(tmp_path), dry_run=False, publish=True).ctx
    result = publishing._publish_facebook(context, "tienda")

    assert result == {"total": 0, "ok": 0, "failed": 0}
    assert captured["environment"]["FB_PAGE_ID"] == "123"
    assert captured["environment"]["META_ACCESS_TOKEN"] == "token-de-prueba"


def test_publish_facebook_prefiere_meta_import(tmp_path, monkeypatch):
    import modules.cgo.capabilities.meta_publishing as publishing
    import modules.social as social

    tenant = make_tenant(tmp_path, "tienda", track="physical_cro")
    (tenant / "dryrun_output.json").write_text(
        json.dumps({"tenant_id": "tienda", "schedule": []}),
        encoding="utf-8",
    )
    (tenant / ".env").write_text(
        "FB_PAGE_ID=123\nMETA_ACCESS_TOKEN=token-de-prueba\n",
        encoding="utf-8",
    )

    captured = {}

    def fake_import(**kwargs):
        captured.update(kwargs)
        return []

    def fail_dryrun(**kwargs):
        raise AssertionError("no debe usarse dryrun_output.json si hay meta_import.csv")

    monkeypatch.setattr(social, "publish_meta_import_slots", fake_import)
    monkeypatch.setattr(social, "publish_schedule_from_dryrun", fail_dryrun)

    context = ctx(base_path=str(tmp_path), dry_run=False, publish=True).ctx
    result = publishing._publish_facebook(context, "tienda")

    assert result["source"] == "meta_import"
    assert captured["since"] is None and captured["until"] is None
    assert captured["environment"]["FB_PAGE_ID"] == "123"


# ---------------------------------------------------------------- canon sync
def test_canon_sync_no_configurado(tmp_path):
    make_tenant(tmp_path, "digital", track="native_digital")
    result = ctx(base_path=str(tmp_path)).run_one("canon_sync", "digital")
    assert result.status == "NOT_CONFIGURED"
    assert result.next_actions


def test_canon_sync_directorio_legacy_no_sustituye_tkp(tmp_path):
    root = make_tenant(tmp_path, "digital", track="native_digital")
    canon = root / "canon"
    canon.mkdir()
    (canon / "governance.md").write_text("# canon", encoding="utf-8")

    result = ctx(base_path=str(tmp_path)).run_one("canon_sync", "digital")
    assert result.status == "NOT_CONFIGURED"
    assert any(gate.name == "knowledge_profile" for gate in result.gates)


# -------------------------------------------------------------- onboarding
def test_onboarding_reporta_checks(tmp_path):
    make_tenant(tmp_path, "tienda", track="physical_cro")
    result = ctx(base_path=str(tmp_path)).run_one("tenant_onboarding", "tienda")
    assert result.status == "OK", result.to_dict()
    assert any(item["kind"].startswith("check:") for item in result.actions)


# -------------------------------------------------------- cross-tenant report
def test_cross_tenant_agrega_totales(tmp_path):
    make_tenant(tmp_path, "uno", track="native_digital")
    make_tenant(tmp_path, "dos", track="physical_cro")
    result = ctx(base_path=str(tmp_path)).run_one("cross_tenant_report")
    assert result.status == "OK", result.to_dict()
    assert result.data["totals"]["spend"] == 200.0
    assert result.data["totals"]["conversations"] == 20
    assert set(result.data["tenants"]) == {"uno", "dos"}


# --------------------------------------------------------------- verify setup
def test_verify_setup_sin_env_es_partial(tmp_path):
    make_tenant(tmp_path, "uno", track="native_digital")
    result = ctx(base_path=str(tmp_path)).run_one("verify_setup")
    assert result.status == "PARTIAL"
    assert all(
        item["status"] == "ok"
        for item in result.actions
        if item["kind"].startswith("module:")
    )


# --------------------------------------------------------------- orchestrator
def test_capacidad_desconocida_falla(tmp_path):
    make_tenant(tmp_path, "uno", track="native_digital")
    with pytest.raises(ValueError):
        ctx(base_path=str(tmp_path)).run("no_existe", "uno")


def test_strict_convierte_unknown_en_blocked(tmp_path):
    root = make_tenant(tmp_path, "uno", track="native_digital")
    config = json.loads((root / "config.json").read_text(encoding="utf-8"))
    config.pop("client_name")
    (root / "config.json").write_text(json.dumps(config), encoding="utf-8")

    normal = ctx(base_path=str(tmp_path)).run_one("daily_pipeline", "uno")
    strict = ctx(base_path=str(tmp_path), strict=True).run_one("daily_pipeline", "uno")
    assert normal.status == "PARTIAL"
    assert strict.status == "BLOCKED"
    assert "strict" in strict.reason


def test_cli_json(capsys):
    code = cgo_main(["--mode", "verify_setup", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload[0]["capability"] == "verify_setup"



def _write_tkp_for_canon_sync(tmp_path, tenant_root, commit="abc123"):
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir(exist_ok=True)
    schema_source = __import__("pathlib").Path(__file__).resolve().parents[1] / "schemas" / "tenant_knowledge_profile.schema.json"
    (schema_dir / "tenant_knowledge_profile.schema.json").write_text(
        schema_source.read_text(encoding="utf-8"), encoding="utf-8"
    )
    knowledge = tenant_root / "data" / "knowledge"
    knowledge.mkdir(parents=True, exist_ok=True)
    profile = {
        "schema_version": "1.0.0",
        "tenant_id": "digital",
        "generated_at": "2026-12-29T12:00:00+00:00",
        "profile_status": "VERIFIED",
        "sources": [],
        "domains": {},
        "projections": [],
        "confidence": {"confirmed": [], "inferred": [], "unknown": []},
        "permissions": {"automatic": [], "approval_required": [], "prohibited": []},
        "conflicts": [],
        "source_snapshot": {
            "repository": "iomarketing09-sys/universe-sent-me-1",
            "ref": "main",
            "commit_sha": commit,
            "tree_sha": "tree123",
            "document_count": 1,
        },
    }
    (knowledge / "tenant_knowledge_profile.json").write_text(
        json.dumps(profile), encoding="utf-8"
    )
    return knowledge / "tenant_knowledge_profile.json"


def test_canon_sync_tkp_vigente_sin_descargar_documentos(tmp_path, monkeypatch):
    import modules.cgo.capabilities.canon_sync as canon_sync

    tenant = make_tenant(tmp_path, "digital", track="native_digital")
    _write_tkp_for_canon_sync(tmp_path, tenant, commit="abc123")
    monkeypatch.setattr(canon_sync, "_gh_api", lambda endpoint: {"sha": "abc123"})
    result = ctx(base_path=str(tmp_path)).run_one("canon_sync", "digital")

    assert result.status == "OK", result.to_dict()
    assert result.data["freshness"] == "CURRENT"
    assert result.data["document_count"] == 1
    assert result.data["manifest_commit"] == result.data["head_commit"]


def test_canon_sync_tkp_desfasado_no_refresca_automaticamente(tmp_path, monkeypatch):
    import modules.cgo.capabilities.canon_sync as canon_sync

    tenant = make_tenant(tmp_path, "digital", track="native_digital")
    profile_path = _write_tkp_for_canon_sync(tmp_path, tenant, commit="old123")
    original = profile_path.read_text(encoding="utf-8")
    monkeypatch.setattr(canon_sync, "_gh_api", lambda endpoint: {"sha": "new456"})
    result = ctx(base_path=str(tmp_path)).run_one("canon_sync", "digital")

    assert result.status == "PARTIAL", result.to_dict()
    assert result.data["freshness"] == "STALE"
    assert result.data["head_commit"] == "new456"
    assert "refresco explícito" in " ".join(result.next_actions)
    assert profile_path.read_text(encoding="utf-8") == original


def test_canon_sync_tkp_invalido_bloquea(tmp_path):
    tenant = make_tenant(tmp_path, "digital", track="native_digital")
    profile_path = _write_tkp_for_canon_sync(tmp_path, tenant, commit="abc123")
    profile_path.write_text("{invalid", encoding="utf-8")

    result = ctx(base_path=str(tmp_path)).run_one("canon_sync", "digital")
    assert result.status == "BLOCKED"
    assert any(gate.name == "knowledge_profile" and gate.state == "FAIL" for gate in result.gates)


def test_canon_sync_github_no_disponible_conserva_tkp(tmp_path, monkeypatch):
    import modules.cgo.capabilities.canon_sync as canon_sync

    tenant = make_tenant(tmp_path, "digital", track="native_digital")
    profile_path = _write_tkp_for_canon_sync(tmp_path, tenant, commit="abc123")
    original = profile_path.read_text(encoding="utf-8")

    def unavailable(endpoint):
        raise canon_sync.CanonAdapterError("network unavailable")

    monkeypatch.setattr(canon_sync, "_gh_api", unavailable)
    result = ctx(base_path=str(tmp_path)).run_one("canon_sync", "digital")

    assert result.status == "PARTIAL"
    assert result.data["freshness"] == "UNKNOWN"
    assert profile_path.read_text(encoding="utf-8") == original


def test_daily_pipeline_separa_publicadas_de_programadas_vencidas(tmp_path):
    tenant = make_tenant(tmp_path, "digital", track="native_digital")
    rows = [
        {"date": "2026-12-01", "time": "10:00", "platform": "Facebook",
         "status": "published", "publication_id": "page_601", "asset_filename": "a.jpg"},
        {"date": "2026-12-02", "time": "10:00", "platform": "Facebook",
         "status": "scheduled", "publication_id": "page_602", "asset_filename": "b.jpg"},
        {"date": "2026-12-03", "time": "10:00", "platform": "Facebook",
         "status": "scheduled", "publication_id": "page_603", "asset_filename": "c.jpg"},
        {"date": "2026-12-04", "time": "10:00", "platform": "Facebook",
         "status": "unverified", "publication_id": "page_604", "asset_filename": "d.jpg"},
    ]
    with (tenant / "publication_log_week2.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    result = ctx(base_path=str(tmp_path)).run_one("daily_pipeline", "digital")
    publication_action = next(item for item in result.actions if item["kind"] == "publication_log")

    assert result.data["published_rows"] == 1
    assert result.data["scheduled_rows"] == 2
    assert result.data["overdue_scheduled_rows"] == 2
    assert result.data["unverified_rows"] == 1
    assert result.data["publication_status_counts"]["published"] == 1
    assert publication_action["status"] == "warn"
    assert "1 publicadas; 2 programadas (2 vencidas); 1 sin verificar" in publication_action["detail"]
    assert any("Conciliar 2 publicaciones programadas" in item for item in result.next_actions)
