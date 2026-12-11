#!/usr/bin/env python3
"""Parse CIS Microsoft Azure Foundations Benchmark v6.0.0 JSON into Phase 1 matrices.

Aligned with Architecture decisions:
- Start with Azure Built-in (Standard) Policies only in Audit/AuditIfNotExists mode.
- Identify controls needing Custom Policies -> catalog/custom_policy_candidates.csv.
- List Non-Policy controls (Entra ID, manual reviews, etc.) -> catalog/non_policy_control_register.csv.
- Emit one combined policy mapping -> infra/terraform/generated/policy_mappings.auto.tfvars.json.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

# Known Policy ID mismatches in the CIS Azure Foundations v6.0.0 JSON export.
# Cross-check against the official CIS source file before mapping.
KNOWN_POLICY_MISMATCHES: dict[str, str] = {
    "6.1.1.2": (
        "MISMATCH: Cited Policy IDs audit Activity Log Alerts, not Subscription "
        "Diagnostic Setting categories. Cross-check official CIS source file."
    ),
    "6.1.2.9": (
        "MISMATCH: Cited Policy ID (1513498c...) audits Public IP Resource Logs, "
        "not Activity Log Alerts for Public IP write. Cross-check CIS source file."
    ),
    "6.1.2.10": (
        "MISMATCH: Cited Policy ID (1513498c...) audits Public IP Resource Logs, "
        "not Activity Log Alerts for Public IP delete. Cross-check CIS source file."
    ),
}

# Controls in CIS Foundations v6.0.0 that are true Non-Policy controls
# (Entra ID tenant settings, Databricks internal workspace config, periodic reviews, etc.).
TRUE_NON_POLICY_IDS: set[str] = {
    "2.1.4",
    "2.1.5",
    "2.1.6",
    "2.1.12",
    "5.1.1",
    "5.1.2",
    "5.1.3",
    "5.1.4",
    "5.3.1",
    "5.3.3",
    "5.3.4",
    "5.3.6",
    "5.3.7",
    "7.7",
    "8.1.11",
}

POLICY_PATTERN = re.compile(
    r"Policy ID:\**\s*\[?([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\]?(?:\([^)]*\))?(?:[^']*?'([^']+)')?"
)

SECTION_TO_AREA: dict[str, str] = {
    "2 Analytics Services": "Analytics / Databricks",
    "3 Compute Services": "Compute",
    "5 Identity Services": "Identity / IAM",
    "6 Management and Governance Services": "Monitoring & Governance",
    "7 Networking Services": "Networking",
    "8 Security Services": "Security / Key Vault / Defender",
    "9 Storage Services": "Storage",
}

SECTION_TO_PLATFORM_SCOPE: dict[str, str] = {
    "2 Analytics Services": "Shared Services / Combined Baseline",
    "3 Compute Services": "Platform-managed compute",
    "5 Identity Services": "Management / Tenant Identity",
    "6 Management and Governance Services": "Central monitoring and logging / Management",
    "7 Networking Services": "Connectivity",
    "8 Security Services": "Management / Shared Services",
    "9 Storage Services": "Shared Services / Central monitoring",
}


def extract_policies(audit_procedure: str) -> list[tuple[str, str]]:
    """Extract unique (guid, name) pairs from a CIS AuditProcedure block."""
    seen: set[str] = set()
    extracted: list[tuple[str, str]] = []
    for pid, pname in POLICY_PATTERN.findall(audit_procedure):
        pid_lower = pid.lower()
        if pid_lower not in seen:
            seen.add(pid_lower)
            extracted.append((pid_lower, pname.strip() if pname else ""))
    return extracted


def classify_mapping_status(control_id: str, policy_ids: list[str]) -> str:
    """Classify control as built-in mapped, mismatch, custom candidate, or non-policy."""
    if control_id in KNOWN_POLICY_MISMATCHES:
        return "Mismatch_Verify_Source"
    if policy_ids:
        return "Standard_Builtin_Policy"
    if control_id in TRUE_NON_POLICY_IDS:
        return "Non_Policy_Control"
    return "Custom_Policy_Candidate_Or_Lookup"


def parse_benchmark(data: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    """Return (level1_rows, level2_excluded_count) from parsed benchmark JSON."""
    benchmark_name = data.get("Name", "CIS Microsoft Azure Foundations Benchmark v6.0.0")
    requirements = data.get("Requirements", [])

    rows: list[dict[str, Any]] = []
    l2_count = 0

    for req in requirements:
        attrs = (req.get("Attributes") or [{}])[0]
        profile = attrs.get("Profile", "").strip()
        if profile != "Level 1":
            l2_count += 1
            continue

        control_id = str(req.get("Id", "")).strip()
        section = attrs.get("Section", "").strip()
        subsection = attrs.get("SubSection", "").strip()
        description = req.get("Description", "").strip()
        assessment_status = attrs.get("AssessmentStatus", "").strip()
        audit_proc = attrs.get("AuditProcedure", "")

        policies = extract_policies(audit_proc)
        policy_ids = [p[0] for p in policies]
        policy_names = [p[1] for p in policies if p[1]]
        mapping_status = classify_mapping_status(control_id, policy_ids)

        rows.append(
            {
                "Internal_Control_ID": f"CIS-AZ6-{control_id}",
                "Benchmark": benchmark_name,
                "CIS_Recommendation_ID": control_id,
                "Profile": profile,
                "Section": section,
                "SubSection": subsection,
                "Platform_Service_Area": SECTION_TO_AREA.get(section, "Other"),
                "Platform_Target_Scope": SECTION_TO_PLATFORM_SCOPE.get(section, "Platform"),
                "Assessment_Status": assessment_status,
                "Description": description,
                "Policy_IDs": "; ".join(policy_ids),
                "Policy_Names": "; ".join(policy_names),
                "Policy_Count": len(policy_ids),
                "Mapping_Status": mapping_status,
                "Duplicate_Policy_Flag": "",
                "Audit_Notes": KNOWN_POLICY_MISMATCHES.get(control_id, ""),
                "_policies": policies,
            }
        )

    pid_counts = Counter(pid for row in rows for pid, _ in row["_policies"])
    for row in rows:
        dups = [
            f"{pid} (x{pid_counts[pid]})"
            for pid, _ in row["_policies"]
            if pid_counts[pid] > 1
        ]
        row["Duplicate_Policy_Flag"] = "; ".join(dups)

    return rows, l2_count


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    """Write rows to CSV ensuring parent directory exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def build_consolidated_catalogue(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group controls sharing identical Azure Policy IDs into consolidated records."""
    pid_to_controls: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unmapped_rows: list[dict[str, Any]] = []

    for row in rows:
        if row["Mapping_Status"] == "Standard_Builtin_Policy":
            for pid, pname in row["_policies"]:
                pid_to_controls[pid].append({"row": row, "policy_name": pname})
        else:
            unmapped_rows.append(row)

    consolidated: list[dict[str, Any]] = []
    idx = 1
    for pid, entries in pid_to_controls.items():
        cis_ids = [e["row"]["CIS_Recommendation_ID"] for e in entries]
        descriptions = [e["row"]["Description"] for e in entries]
        areas = sorted({e["row"]["Platform_Service_Area"] for e in entries})
        pname = next((e["policy_name"] for e in entries if e["policy_name"]), "")
        consolidated.append(
            {
                "Baseline_Control_ID": f"BASE-L1-{idx:03d}",
                "Implementation_Type": "Azure Policy (Built-in)",
                "Azure_Policy_ID": pid,
                "Azure_Policy_Name": pname,
                "Source_Benchmark": "CIS Azure Foundations v6.0.0",
                "Mapped_CIS_IDs": "; ".join(cis_ids),
                "Consolidated_Count": len(cis_ids),
                "Service_Areas": "; ".join(areas),
                "Summary": " | ".join(descriptions),
                "Target_Audit_Effect": "Audit / AuditIfNotExists",
            }
        )
        idx += 1

    for row in unmapped_rows:
        consolidated.append(
            {
                "Baseline_Control_ID": f"BASE-L1-{idx:03d}",
                "Implementation_Type": row["Mapping_Status"],
                "Azure_Policy_ID": "",
                "Azure_Policy_Name": "",
                "Source_Benchmark": "CIS Azure Foundations v6.0.0",
                "Mapped_CIS_IDs": row["CIS_Recommendation_ID"],
                "Consolidated_Count": 1,
                "Service_Areas": row["Platform_Service_Area"],
                "Summary": row["Description"],
                "Target_Audit_Effect": "Non-Policy / Custom Candidate",
            }
        )
        idx += 1

    return consolidated


def build_terraform_tfvars(rows: list[dict[str, Any]], output_path: Path) -> None:
    """Emit Terraform auto.tfvars.json for unique valid Standard Built-in Policy IDs."""
    seen: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row["Mapping_Status"] != "Standard_Builtin_Policy":
            continue
        cis_id = row["CIS_Recommendation_ID"]
        for pid, pname in row["_policies"]:
            if pid not in seen:
                safe_ref = re.sub(r"[^A-Za-z0-9_]", "_", f"CIS_AZ6_{cis_id}_{pid[:8]}")
                seen[pid] = {
                    "reference_id": safe_ref[:64],
                    "policy_definition_id": f"/providers/Microsoft.Authorization/policyDefinitions/{pid}",
                    "display_name": pname or row["Description"],
                    "cis_ids": [cis_id],
                    "group_names": ["Foundations"],
                }
            elif cis_id not in seen[pid]["cis_ids"]:
                seen[pid]["cis_ids"].append(cis_id)

    payload = {"policy_definitions": list(seen.values())}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def run_pipeline(input_path: Path, repo_root: Path) -> dict[str, int]:
    """Run full parsing & artifact generation pipeline."""
    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    rows, l2_count = parse_benchmark(data)

    trace_fields = [
        "Internal_Control_ID",
        "Benchmark",
        "CIS_Recommendation_ID",
        "Profile",
        "Section",
        "SubSection",
        "Platform_Service_Area",
        "Platform_Target_Scope",
        "Assessment_Status",
        "Description",
        "Policy_IDs",
        "Policy_Names",
        "Policy_Count",
        "Mapping_Status",
        "Duplicate_Policy_Flag",
        "Audit_Notes",
    ]
    write_csv(repo_root / "catalog/cis_v6_level1_traceability_matrix.csv", rows, trace_fields)

    consolidated = build_consolidated_catalogue(rows)
    write_csv(
        repo_root / "catalog/cis_combined_l1_catalogue.csv",
        consolidated,
        list(consolidated[0].keys()) if consolidated else [],
    )

    non_policy = [r for r in rows if r["Mapping_Status"] == "Non_Policy_Control"]
    write_csv(repo_root / "catalog/non_policy_control_register.csv", non_policy, trace_fields)

    custom_candidates = [
        r
        for r in rows
        if r["Mapping_Status"] in {"Custom_Policy_Candidate_Or_Lookup", "Mismatch_Verify_Source"}
    ]
    write_csv(repo_root / "catalog/custom_policy_candidates.csv", custom_candidates, trace_fields)

    applicability_fields = [
        "Internal_Control_ID",
        "CIS_Recommendation_ID",
        "Platform_Service_Area",
        "Platform_Target_Scope",
        "Mapping_Status",
        "Description",
    ]
    write_csv(
        repo_root / "catalog/service_applicability_matrix.csv",
        rows,
        applicability_fields,
    )

    build_terraform_tfvars(
        rows, repo_root / "infra/terraform/generated/policy_mappings.auto.tfvars.json"
    )

    unique_valid_pids = {
        pid
        for row in rows
        if row["Mapping_Status"] == "Standard_Builtin_Policy"
        for pid, _ in row["_policies"]
    }
    return {
        "total": len(rows) + l2_count,
        "level1": len(rows),
        "level2": l2_count,
        "unique_builtin_policies": len(unique_valid_pids),
        "custom_policy_candidates": len(custom_candidates),
        "non_policy_controls": len(non_policy),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse CIS Azure Foundations v6.0 JSON.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("benchmarks/CIS Azure 6.0.json"),
        help="Path to CIS Azure Foundations v6.0.0 JSON file.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root directory for generated outputs.",
    )
    args = parser.parse_args()
    stats = run_pipeline(args.input, args.repo_root)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
