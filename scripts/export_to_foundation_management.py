#!/usr/bin/env python3
"""Generate config/policyDefinition_sets/CIS-Combined-L1-Audit.json
matching the exact schema expected by TenneT's foundation_management repo
(terraform/management/policy_sets.tf).

Reads:
  - catalog/combined_l1_consolidated.csv (or catalog/cis_combined_l1_catalogue.csv)
  - catalog/policy_validation_report.csv (optional, recommended to filter deprecated/invalid)

Outputs:
  - exports/CIS-Combined-L1-Audit.json (ready to copy into
    foundation_management/config/policyDefinition_sets/CIS-Combined-L1-Audit.json)
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

GROUP_METADATA: dict[str, dict[str, Any]] = {
    "Foundations": {
        "name": "Foundations",
        "displayName": "CIS Microsoft Azure Foundations Benchmark v6.0.0 (Level 1)",
        "category": "CIS Baseline",
        "description": "Foundations v6.0.0 Level 1 controls.",
        "additionalMetadataId": None,
    },
    "Compute": {
        "name": "Compute",
        "displayName": "CIS Microsoft Azure Compute Services Benchmark v2.0 (Level 1)",
        "category": "CIS Baseline",
        "description": "Compute & App Service v2.0 Level 1 controls.",
        "additionalMetadataId": None,
    },
    "AKS": {
        "name": "AKS",
        "displayName": "CIS AKS Benchmark v2.0 (Level 1)",
        "category": "CIS Baseline",
        "description": "Azure Kubernetes Service v2.0 Level 1 controls.",
        "additionalMetadataId": None,
    },
    "Database": {
        "name": "Database",
        "displayName": "CIS Microsoft Azure Database Services Benchmark v2.0 (Level 1)",
        "category": "CIS Baseline",
        "description": "Database Services v2.0 Level 1 controls.",
        "additionalMetadataId": None,
    },
}


def load_validation_map(validation_csv: Path) -> dict[str, dict[str, str]]:
    """Load policy_validation_report.csv keyed by lowercase Policy_ID."""
    if not validation_csv.exists():
        return {}
    mapping: dict[str, dict[str, str]] = {}
    with validation_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            pid = (row.get("Policy_ID") or "").strip().lower()
            if pid:
                mapping[pid] = row
    return mapping


def pick_audit_parameters(allowed_effects_str: str) -> dict[str, Any]:
    """Return Audit/AuditIfNotExists parameter override or {} for fixed-effect policies."""
    effects = [e.strip() for e in (allowed_effects_str or "").split(",") if e.strip()]
    if "Audit" in effects:
        return {"effect": {"value": "Audit"}}
    if "AuditIfNotExists" in effects:
        return {"effect": {"value": "AuditIfNotExists"}}
    return {}


def build_initiative_json(
    consolidated_csv: Path,
    validation_csv: Path,
    display_name: str = "CIS Combined Level 1 Security Baseline (Audit Only)",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build policyDefinition_sets JSON payload and return (payload, summary_stats)."""
    val_map = load_validation_map(validation_csv)

    with consolidated_csv.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    policy_refs: list[dict[str, Any]] = []
    used_groups: set[str] = set()
    skipped_invalid: list[str] = []
    extra_param_warnings: list[str] = []

    for row in rows:
        pid = (row.get("Azure_Policy_ID") or "").strip().lower()
        if not pid:
            continue

        val_row = val_map.get(pid)
        if val_row:
            status = (val_row.get("Status") or "").strip()
            if status != "VALID":
                skipped_invalid.append(f"{pid} ({status}: {val_row.get('CIS_ID', '')})")
                continue
            ref_params = pick_audit_parameters(val_row.get("Allowed_Effects", ""))
            req_params = (val_row.get("Required_Params") or "").strip()
            if req_params:
                extra_param_warnings.append(f"{pid} ({val_row.get('CIS_ID', '')}): {req_params}")
        else:
            ref_params = {}

        raw_groups = (row.get("Source_Benchmarks") or row.get("Service_Areas") or "Foundations")
        groups = [
            g.strip()
            for g in raw_groups.split(";")
            if g.strip() in GROUP_METADATA
        ]
        if not groups:
            groups = ["Foundations"]
        used_groups.update(groups)

        safe_ref = re.sub(r"[^A-Za-z0-9_]", "_", f"CIS_L1_{groups[0]}_{pid[:8]}")[:64]

        policy_refs.append(
            {
                "policyDefinitionReferenceId": safe_ref,
                "policyDefinitionId": f"/providers/Microsoft.Authorization/policyDefinitions/{pid}",
                "parameters": ref_params,
                "groupNames": groups,
            }
        )

    payload = {
        "properties": {
            "policyType": "Custom",
            "displayName": display_name,
            "description": (
                "Combined CIS Level 1 security baseline covering Azure Foundations v6.0.0, "
                "Compute v2.0, AKS v2.0, and Database v2.0 in non-disruptive Audit mode."
            ),
            "metadata": {
                "version": "1.0.0",
                "category": "CIS Level 1 Baseline",
                "sourceBenchmarks": [
                    "CIS Microsoft Azure Foundations Benchmark v6.0.0",
                    "CIS Microsoft Azure Compute Services Benchmark v2.0",
                    "CIS AKS Benchmark v2.0",
                    "CIS Microsoft Azure Database Services Benchmark v2.0",
                ],
            },
            "parameters": {},
            "policyDefinitions": policy_refs,
            "policyDefinitionGroups": [
                GROUP_METADATA[g] for g in ("Foundations", "Compute", "AKS", "Database") if g in used_groups
            ],
        }
    }

    stats = {
        "included_policies": len(policy_refs),
        "groups": sorted(used_groups),
        "skipped_non_valid": skipped_invalid,
        "policies_with_extra_params": extra_param_warnings,
    }
    return payload, stats


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export CIS L1 Audit Initiative JSON for TenneT foundation_management."
    )
    parser.add_argument(
        "--consolidated-csv",
        type=Path,
        default=Path("catalog/combined_l1_consolidated.csv"),
    )
    parser.add_argument(
        "--validation-csv",
        type=Path,
        default=Path("catalog/policy_validation_report.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("exports/CIS-Combined-L1-Audit.json"),
    )
    args = parser.parse_args()

    payload, stats = build_initiative_json(args.consolidated_csv, args.validation_csv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"Generated: {args.output}")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
