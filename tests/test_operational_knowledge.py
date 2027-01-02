import hashlib

import pytest

from modules.intelligence.operational_knowledge import (
    OperationalKnowledgeError,
    resolve_operational_knowledge,
)


def _profile(path, content=b"source"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    return {
        "tenant_id": "demo",
        "operational_knowledge": {
            "generated_at": "2027-01-01T12:00:00-06:00",
            "status": "PARTIAL",
            "sources": [
                {"source_id": "file:one", "authority": "operational", "path": "evidence.csv",
                 "sha256": digest, "recorded_at": "2027-01-01T12:00:00-06:00", "notes": "test"},
                {"source_id": "operator:one", "authority": "operator_reported", "path": None,
                 "sha256": None, "recorded_at": "2027-01-01T12:00:00-06:00", "notes": "reported"},
            ],
            "projections": [
                {"projection_id": "channels:test", "domain": "channels", "subject": "Channels",
                 "status": "PROVISIONAL", "evidence_level": "mixed_operator_reported_and_historical",
                 "data": {"channels": ["Facebook"]}, "source_refs": ["file:one", "operator:one"],
                 "limitations": ["test"]},
                {"projection_id": "audience:test", "domain": "audience", "subject": "Audience",
                 "status": "UNKNOWN", "evidence_level": "unknown", "data": {},
                 "source_refs": ["file:one"], "limitations": ["test"]},
            ],
            "gaps": [{"domain": "audience", "status": "UNKNOWN", "gap": "No data", "next_evidence": "Insights"}],
        },
    }


def test_resolver_verifies_file_hash_and_labels_operator_reported_source(tmp_path):
    profile = _profile(tmp_path / "evidence.csv")
    result = resolve_operational_knowledge(profile, base_path=tmp_path, domain="channels")

    assert result["projection_count"] == 1
    provenance = result["projections"][0]["provenance"]
    assert provenance[0]["verification"] == "sha256_match"
    assert provenance[1]["verification"] == "operator_reported"
    assert result["rejected"] == []


def test_resolver_rejects_changed_source_file(tmp_path):
    profile = _profile(tmp_path / "evidence.csv")
    (tmp_path / "evidence.csv").write_bytes(b"changed")

    result = resolve_operational_knowledge(profile, base_path=tmp_path)

    assert result["projection_count"] == 0
    assert result["rejected"][0]["reason"] == "source hash mismatch: evidence.csv"


def test_resolver_filters_domains_and_gaps(tmp_path):
    profile = _profile(tmp_path / "evidence.csv")

    result = resolve_operational_knowledge(profile, base_path=tmp_path, domain="audience")

    assert [item["projection_id"] for item in result["projections"]] == ["audience:test"]
    assert len(result["gaps"]) == 1


def test_resolver_rejects_path_traversal(tmp_path):
    profile = _profile(tmp_path / "evidence.csv")
    source = profile["operational_knowledge"]["sources"][0]
    source["path"] = "../outside.csv"

    result = resolve_operational_knowledge(profile, base_path=tmp_path)

    assert result["projection_count"] == 0
    assert "inside the repository" in result["rejected"][0]["reason"]


def test_resolver_rejects_operator_source_with_file_claim(tmp_path):
    profile = _profile(tmp_path / "evidence.csv")
    profile["operational_knowledge"]["sources"][1]["sha256"] = "a" * 64

    result = resolve_operational_knowledge(profile, base_path=tmp_path, domain="channels")

    assert result["projection_count"] == 0
    assert "must not claim" in result["rejected"][0]["reason"]


def test_universe_channel_strategy_remains_proposal_until_operator_review(tmp_path):
    import json
    from pathlib import Path

    repo = Path.cwd()
    profile = json.loads((repo / "tenants/universe/data/knowledge/tenant_knowledge_profile.json").read_text(encoding="utf-8"))
    result = resolve_operational_knowledge(profile, base_path=repo, domain="strategy")

    proposal = next(item for item in result["projections"] if item["projection_id"] == "strategy:channel_distribution_proposal")
    assert proposal["status"] == "PROVISIONAL"
    assert proposal["evidence_level"] == "proposal"
    assert proposal["data"]["state"] == "DRAFT_FOR_OPERATOR_REVIEW"
    assert proposal["data"]["experiments_activated"] is False
    assert result["rejected"] == []
