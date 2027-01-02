from __future__ import annotations

from modules.cgo.orchestrator import CgoOrchestrator
from tests.tenant_factory import make_tenant


def test_meta_publishing_reports_partial_when_facebook_has_failed_slots(tmp_path, monkeypatch):
    import modules.cgo.capabilities.meta_publishing as publishing
    import modules.cgo.gates as gates

    make_tenant(tmp_path, "tienda", track="physical_cro")
    monkeypatch.setattr(gates, "has_token", lambda ctx, tenant_id: True)
    monkeypatch.setattr(publishing, "_publish_instagram", lambda ctx, tenant_id: {"published": 0})
    monkeypatch.setattr(
        publishing,
        "_publish_facebook",
        lambda ctx, tenant_id: {"total": 3, "ok": 2, "failed": 1},
    )

    result = CgoOrchestrator(
        base_path=str(tmp_path), dry_run=False, publish=True
    ).run_one("meta_publishing", "tienda")

    facebook = next(item for item in result.actions if item["kind"] == "publish:facebook")
    assert result.status == "PARTIAL"
    assert facebook["status"] == "warn"
    assert "'failed': 1" in facebook["detail"]
