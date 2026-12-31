from __future__ import annotations

import json
from pathlib import Path

import pytest

from modules.identity.config import resolve_config_path
from modules.identity.tenant_registry import TenantRegistry


def test_resolve_config_path_supports_legacy_layout(tmp_path: Path) -> None:
    tenant_dir = tmp_path / "tenant"
    tenant_dir.mkdir()
    legacy = tenant_dir / "config.json"
    legacy.write_text('{"layout": "legacy"}', encoding="utf-8")
    assert resolve_config_path(tenant_dir) == legacy


def test_resolve_config_path_supports_data_layout(tmp_path: Path) -> None:
    tenant_dir = tmp_path / "tenant"
    data_dir = tenant_dir / "data"
    data_dir.mkdir(parents=True)
    current = data_dir / "config.json"
    current.write_text('{"layout": "data"}', encoding="utf-8")
    assert resolve_config_path(tenant_dir) == current


def test_resolve_config_path_prefers_legacy_when_both_exist(tmp_path: Path) -> None:
    tenant_dir = tmp_path / "tenant"
    data_dir = tenant_dir / "data"
    data_dir.mkdir(parents=True)
    legacy = tenant_dir / "config.json"
    current = data_dir / "config.json"
    legacy.write_text('{"layout": "legacy"}', encoding="utf-8")
    current.write_text('{"layout": "data"}', encoding="utf-8")
    assert resolve_config_path(tenant_dir) == legacy


def test_resolve_config_path_raises_when_missing(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="tenant"):
        resolve_config_path(tmp_path / "tenant")


def test_registry_reads_and_writes_data_config_layout(tmp_path: Path) -> None:
    tenant_dir = tmp_path / "tenants" / "universe"
    data_dir = tenant_dir / "data"
    data_dir.mkdir(parents=True)
    config_path = data_dir / "config.json"
    config_path.write_text('{"tenant_id": "universe"}', encoding="utf-8")

    registry = TenantRegistry(base_path=tmp_path)
    assert registry.get_config_path("universe") == config_path
    assert registry.load_config("universe") == {"tenant_id": "universe"}

    registry.save_config("universe", {"tenant_id": "universe", "updated": True})
    assert json.loads(config_path.read_text(encoding="utf-8")) == {
        "tenant_id": "universe",
        "updated": True,
    }
    assert not (tenant_dir / "config.json").exists()
