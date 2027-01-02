from __future__ import annotations

from modules.cgo.orchestrator import CgoOrchestrator
from modules.social.meta_publisher import MetaResponse
from tests.tenant_factory import make_tenant


def test_facebook_meta_import_reports_publication_log_update(tmp_path, monkeypatch):
    import modules.cgo.capabilities.meta_publishing as publishing
    import modules.social as social

    tenant = make_tenant(tmp_path, "tienda", track="physical_cro")
    (tenant / ".env").write_text(
        "FB_PAGE_ID=123\nMETA_ACCESS_TOKEN=token-de-prueba\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        social,
        "publish_meta_import_slots",
        lambda **kwargs: [
            MetaResponse(success=True, post_id="123_456", status="scheduled"),
            MetaResponse(success=True, status="skipped"),
            MetaResponse(success=False, error="asset missing"),
        ],
    )

    result = publishing._publish_facebook(
        CgoOrchestrator(
            base_path=str(tmp_path), dry_run=False, publish=True
        ).ctx,
        "tienda",
    )

    assert result["publication_log_updated"] is True
    assert result["ok"] == 2
    assert result["failed"] == 1
    assert result["skipped"] == 1


def test_meta_publishing_emits_publication_log_artifact_for_facebook(tmp_path, monkeypatch):
    import modules.cgo.capabilities.meta_publishing as publishing
    import modules.cgo.gates as gates

    make_tenant(tmp_path, "tienda", track="physical_cro")
    monkeypatch.setattr(gates, "has_token", lambda ctx, tenant_id: True)
    monkeypatch.setattr(
        publishing, "_publish_instagram", lambda ctx, tenant_id: {"published": 0}
    )
    monkeypatch.setattr(
        publishing,
        "_publish_facebook",
        lambda ctx, tenant_id: {
            "total": 1,
            "ok": 1,
            "failed": 0,
            "publication_log_updated": True,
        },
    )

    result = CgoOrchestrator(
        base_path=str(tmp_path), dry_run=False, publish=True
    ).run_one("meta_publishing", "tienda")

    assert result.status == "OK", result.to_dict()
    assert result.artifacts == ["publication_log:tienda"]
