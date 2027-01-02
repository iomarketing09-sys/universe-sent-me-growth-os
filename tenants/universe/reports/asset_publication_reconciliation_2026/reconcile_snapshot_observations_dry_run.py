#!/usr/bin/env python3
"""Read-only reconciliation of terminal E0/E24/E72 snapshots vs Experiment Log."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TENANT = "universe"
SNAPSHOTS = ROOT / "tenants/universe/metrics/metrics_snapshot_log.csv"
OBSERVATIONS = ROOT / "tenants/universe/experiment_log.csv"
WINDOWS = {"E0", "E24", "E72"}

def identity(value, platform):
    value = str(value or "").strip()
    parts = value.split("_")
    if str(platform or "").strip().lower() == "facebook" and len(parts) == 2 and all(x.isdigit() for x in parts):
        return parts[-1]
    return value

def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

def integer(value):
    try:
        return int(float(value or 0))
    except (TypeError, ValueError):
        return None

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "tenants/universe/reports/asset_publication_reconciliation_2026")
    parser.add_argument("--prefix", default="snapshot_observation_dry_run_v1_2027-01-01")
    args = parser.parse_args()
    snapshots = read_csv(SNAPSHOTS)
    observations = read_csv(OBSERVATIONS)

    obs_index = defaultdict(list)
    for obs in observations:
        platform = (obs.get("plataforma") or "").strip().lower()
        ids = [obs.get("meta_id", "")]
        try:
            aliases = json.loads(obs.get("meta_id_aliases") or "[]")
            if isinstance(aliases, list):
                ids.extend(aliases)
        except (TypeError, ValueError):
            pass
        for meta_id in set(str(x).strip() for x in ids if str(x or "").strip()):
            obs_index[(platform, identity(meta_id, platform))].append(obs)

    groups = defaultdict(list)
    for snap in snapshots:
        window = (snap.get("window") or "").strip().upper()
        if window not in WINDOWS:
            continue
        platform = (snap.get("platform") or "").strip().lower()
        key = (platform, identity(snap.get("publication_id"), platform), window)
        groups[key].append(snap)

    output = []
    for (platform, canonical_id, window), rows in sorted(groups.items()):
        matches_by_id = {}
        for snap in rows:
            for obs in obs_index.get((platform, canonical_id), []):
                matches_by_id[obs.get("observacion_id", "")] = obs
        matches = list(matches_by_id.values())
        states = sorted(set((r.get("status") or "").strip() for r in rows))
        captured = [r for r in rows if (r.get("status") or "").strip() == "Captured"]
        no_data = [r for r in rows if (r.get("status") or "").strip() == "No_Data"]
        failed = [r for r in rows if (r.get("status") or "").strip() == "Failed"]
        pending = [r for r in rows if (r.get("status") or "").strip() == "Pending"]
        aliases = sorted(set(r.get("publication_id", "") for r in rows))
        candidate_ids = sorted(matches_by_id)
        reason = []
        field = {"E24": "interacciones_24h", "E72": "interacciones_72h"}.get(window)
        comparison = "not_applicable"
        snapshot_values = sorted(set(integer(r.get("total_interactions")) for r in captured if integer(r.get("total_interactions")) is not None))
        obs_values = sorted(set(integer(o.get(field)) for o in matches if field and integer(o.get(field)) is not None)) if field else []
        if len(matches) == 0:
            comparison = "missing_observation"
            reason.append("No existe observación coincidente por plataforma e identidad normalizada.")
        elif len(matches) > 1:
            comparison = "ambiguous_observations"
            reason.append("Más de una observación coincide; no seleccionar ni fusionar.")
        elif window == "E0":
            comparison = "presence_only"
            reason.append("Experiment Log no tiene campo E0; no comparar E0 con interacciones_totales.")
        elif captured:
            if len(snapshot_values) > 1:
                comparison = "conflicting_snapshot_aliases"
                reason.append("Los snapshots Captured del mismo grupo discrepan entre alias.")
            elif len(obs_values) > 1:
                comparison = "invalid_observation_values"
                reason.append("El campo de observación no es un valor único.")
            elif not obs_values:
                comparison = "missing_observation_value"
                reason.append("La observación no contiene valor para esta ventana.")
            elif snapshot_values and snapshot_values[0] == obs_values[0]:
                comparison = "match"
                reason.append("El valor de ventana coincide con total_interactions del snapshot Captured.")
            elif snapshot_values:
                comparison = "metric_mismatch"
                reason.append("El valor de ventana difiere del snapshot Captured; no se repara.")
        elif no_data:
            comparison = "no_data"
            reason.append("No_Data no se interpreta como cero ni como métrica capturada.")
        elif failed:
            comparison = "failed"
            reason.append("Snapshot Failed: sin comparación numérica.")
        elif pending:
            comparison = "pending"
            reason.append("Snapshot Pending: sin comparación numérica.")
        else:
            comparison = "non_terminal_state"
            reason.append("Estado no reconocido; revisión requerida.")

        output.append({
            "tenant": TENANT, "platform": platform, "canonical_identity": canonical_id,
            "window": window, "snapshot_ids": "|".join(sorted(r.get("snapshot_id", "") for r in rows)),
            "publication_aliases": "|".join(aliases), "snapshot_statuses": "|".join(states),
            "captured_count": len(captured), "no_data_count": len(no_data),
            "failed_count": len(failed), "pending_count": len(pending),
            "captured_total_interactions": "|".join(map(str, snapshot_values)),
            "observation_ids": "|".join(candidate_ids), "observation_count": len(matches),
            "observation_field": field or "", "observation_values": "|".join(map(str, obs_values)),
            "comparison": comparison, "reason": " ".join(reason),
            "snapshot_created_at": "|".join(sorted(set(r.get("created_at", "") for r in rows))),
            "snapshot_captured_at_utc": "|".join(sorted(set(r.get("captured_at_utc", "") for r in rows))),
            "observation_created_at": "|".join(sorted(set(o.get("created_at", "") for o in matches))),
            "observation_updated_at": "|".join(sorted(set(o.get("updated_at", "") for o in matches))),
        })

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / f"{args.prefix}.csv"
    json_path = args.output_dir / f"{args.prefix}_summary.json"
    fields = list(output[0]) if output else []
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        if fields:
            writer.writeheader()
            writer.writerows(output)
    counts = defaultdict(int)
    for row in output:
        counts[row["comparison"]] += 1
    summary = {
        "mode": "dry_run_read_only", "tenant": TENANT,
        "source_files": [str(SNAPSHOTS), str(OBSERVATIONS)],
        "snapshot_rows_read": len(snapshots), "observation_rows_read": len(observations),
        "standard_snapshot_groups": len(output), "comparison_counts": dict(sorted(counts.items())),
        "output_csv": str(csv_path), "canonical_sources_modified": False,
        "numeric_policy": "Captured only; No_Data/Pending/Failed are never converted to zero.",
        "identity_policy": "platform + normalized publication identity; short/compound aliases only for Facebook.",
        "e0_policy": "presence only; Experiment Log has no E0 field.",
        "decision_policy": "no merge, no maximum selection, no repair, no write to canonical ledgers.",
    }
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
