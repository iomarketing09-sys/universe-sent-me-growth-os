"""Resolución compartida de configuración de tenants."""
from __future__ import annotations

from pathlib import Path


def resolve_config_path(tenant_dir: Path) -> Path:
    """Devuelve config.json histórico o data/config.json (layout actual)."""
    tenant_dir = Path(tenant_dir)
    for candidate in (tenant_dir / "config.json", tenant_dir / "data" / "config.json"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"No existe config.json para el tenant: {tenant_dir.name}")
