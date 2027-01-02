"""Resolve the TKP's operational knowledge without mixing it with Canon.

File-backed evidence is accepted only while its SHA-256 matches the TKP source
manifest. Operator-reported evidence remains explicitly labelled as such.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from modules.identity.knowledge_projection import load_profile


class OperationalKnowledgeError(RuntimeError):
    """Operational knowledge cannot be resolved safely."""


def _verified_source(source: dict[str, Any], base_path: Path) -> dict[str, Any]:
    authority = source.get("authority")
    path_value = source.get("path")
    expected_hash = source.get("sha256")
    if authority == "operator_reported":
        if path_value is not None or expected_hash is not None:
            raise OperationalKnowledgeError("operator_reported source must not claim a file hash")
        return {**source, "verification": "operator_reported"}
    if not path_value or not expected_hash:
        raise OperationalKnowledgeError("file-backed source is missing path or SHA-256")
    relative = Path(path_value)
    if relative.is_absolute() or ".." in relative.parts:
        raise OperationalKnowledgeError("source path must remain inside the repository")
    root = base_path.resolve()
    path = (root / relative).resolve()
    if root not in path.parents:
        raise OperationalKnowledgeError("source path escapes the repository")
    if not path.is_file():
        raise OperationalKnowledgeError(f"source file is missing: {path_value}")
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual_hash != expected_hash:
        raise OperationalKnowledgeError(f"source hash mismatch: {path_value}")
    return {**source, "verification": "sha256_match"}


def resolve_operational_knowledge(
    profile: dict[str, Any], *, base_path: str | Path, domain: str | None = None,
) -> dict[str, Any]:
    """Return operational projections with source verification and gaps."""
    layer = profile.get("operational_knowledge")
    if not isinstance(layer, dict):
        raise OperationalKnowledgeError("TKP has no operational_knowledge layer")
    sources = {item.get("source_id"): item for item in layer.get("sources", [])}
    resolved: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    for projection in layer.get("projections", []):
        if domain is not None and projection.get("domain") != domain:
            continue
        refs = projection.get("source_refs", [])
        if not refs or any(ref not in sources for ref in refs):
            rejected.append({"projection_id": projection.get("projection_id", ""), "reason": "source_not_in_manifest"})
            continue
        provenance = []
        failure = None
        for ref in refs:
            try:
                provenance.append(_verified_source(sources[ref], Path(base_path)))
            except (OperationalKnowledgeError, OSError) as exc:
                failure = str(exc)
                break
        if failure:
            rejected.append({"projection_id": projection.get("projection_id", ""), "reason": failure})
            continue
        resolved.append({
            "projection_id": projection["projection_id"],
            "domain": projection["domain"],
            "subject": projection["subject"],
            "status": projection["status"],
            "evidence_level": projection["evidence_level"],
            "data": projection["data"],
            "limitations": projection["limitations"],
            "provenance": provenance,
        })
    gaps = [item for item in layer.get("gaps", []) if domain is None or item.get("domain") == domain]
    return {
        "tenant_id": profile.get("tenant_id"),
        "generated_at": layer.get("generated_at"),
        "status": layer.get("status"),
        "domain_filter": domain,
        "projection_count": len(resolved),
        "projections": resolved,
        "gaps": gaps,
        "rejected": rejected,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolver read-only de conocimiento operativo TKP")
    parser.add_argument("--tenant", default="universe")
    parser.add_argument("--domain")
    parser.add_argument("--base-path", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        profile = load_profile(
            args.base_path / "tenants" / args.tenant / "data/knowledge/tenant_knowledge_profile.json",
            args.base_path / "schemas/tenant_knowledge_profile.schema.json",
            args.tenant,
        )
        result = resolve_operational_knowledge(profile, base_path=args.base_path, domain=args.domain)
    except (OperationalKnowledgeError, OSError, ValueError) as exc:
        parser.exit(2, f"operational-knowledge: {type(exc).__name__}: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
