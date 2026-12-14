#!/usr/bin/env python3
"""Merge CIS Foundations v6.0 JSON + Compute/AKS/Database v2.0 Excel (.xlsx/.csv) files.

Zero external Python dependencies (reads .xlsx via standard-library zipfile + XML).

Usage:
  1. Place files in benchmarks/:
     - CIS Azure 6.0.json
     - Compute v2.0 (.xlsx or .csv)
     - AKS v2.0 (.xlsx or .csv)
     - Database v2.0 (.xlsx or .csv)
  2. Inspect Excel sheet/column names first (optional):
       python scripts/merge_all_benchmarks.py --inspect
  3. Merge all 4 benchmarks (Level 1 only):
       python scripts/merge_all_benchmarks.py
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

# Ensure repo root is on sys.path whether invoked as `python scripts/merge_all_benchmarks.py`
# or `python -m scripts.merge_all_benchmarks`.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.parse_cis_v6 import parse_benchmark, write_csv

UUID_RE = re.compile(
    r"\b([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\b"
)

HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "id": ("recommendation #", "recommendation id", "cis id", "control id", "rec #", "id", "#"),
    "description": ("title", "recommendation", "description", "control title", "control"),
    "profile": ("profile", "level", "cis profile", "applicability"),
    "section": ("section", "domain", "category"),
    "subsection": ("subsection", "sub-section", "service"),
    "assessment": ("assessment status", "assessment", "status"),
    "audit": ("audit procedure", "audit", "azure policy", "policy id", "policy"),
    "policy_id": ("policy id", "azure policy id", "policy definition id", "builtin policy id"),
}


def _col_letters_to_index(cell_ref: str) -> int:
    """Convert Excel cell reference like 'AB12' to 0-based column index."""
    letters = "".join(ch for ch in cell_ref if ch.isalpha()).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(idx - 1, 0)


def read_xlsx_sheets(xlsx_path: Path) -> dict[str, list[list[str]]]:
    """Read all worksheets from an .xlsx file into {sheet_name: rows} using stdlib."""
    ns_main = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    ns_rel = {"r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}

    with zipfile.ZipFile(xlsx_path, "r") as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("m:si", ns_main):
                parts = [t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")]
                shared_strings.append("".join(parts))

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rid_to_target = {
            rel.attrib["Id"]: rel.attrib["Target"].lstrip("/")
            for rel in rels_root
        }

        sheets: dict[str, list[list[str]]] = {}
        for sheet_el in wb_root.findall(".//m:sheet", ns_main):
            name = sheet_el.attrib["name"]
            rid = sheet_el.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", "")
            target = rid_to_target.get(rid, "")
            if not target.startswith("xl/"):
                target = f"xl/{target}"
            if target not in zf.namelist():
                continue

            ws_root = ET.fromstring(zf.read(target))
            parsed_rows: list[list[str]] = []
            for row_el in ws_root.findall(".//m:sheetData/m:row", ns_main):
                row_vals: dict[int, str] = {}
                max_col = -1
                for c_el in row_el.findall("m:c", ns_main):
                    ref = c_el.attrib.get("r", "A1")
                    col_idx = _col_letters_to_index(ref)
                    max_col = max(max_col, col_idx)
                    cell_type = c_el.attrib.get("t", "")

                    if cell_type == "inlineStr":
                        text = "".join(
                            t.text or ""
                            for t in c_el.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")
                        )
                    else:
                        v_el = c_el.find("m:v", ns_main)
                        raw = v_el.text if (v_el is not None and v_el.text is not None) else ""
                        if cell_type == "s" and raw.isdigit():
                            s_idx = int(raw)
                            text = shared_strings[s_idx] if s_idx < len(shared_strings) else ""
                        else:
                            text = raw

                    row_vals[col_idx] = text.strip()

                if max_col >= 0:
                    row_list = [row_vals.get(i, "") for i in range(max_col + 1)]
                    if any(cell for cell in row_list):
                        parsed_rows.append(row_list)
            sheets[name] = parsed_rows
        return sheets


def read_tabular_file(file_path: Path) -> dict[str, list[list[str]]]:
    """Read .xlsx or .csv file into {sheet_name: rows}."""
    if file_path.suffix.lower() == ".csv":
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            return {"CSV": [[c.strip() for c in row] for row in csv.reader(f) if any(row)]}
    return read_xlsx_sheets(file_path)


def _match_header_row(rows: list[list[str]]) -> tuple[int, dict[str, int]]:
    """Locate header row index and map canonical field names to column indices."""
    for idx, row in enumerate(rows[:15]):
        normalized = [c.lower().strip() for c in row]
        mapping: dict[str, int] = {}
        for field, aliases in HEADER_ALIASES.items():
            for col_idx, col_name in enumerate(normalized):
                if col_name in aliases or any(alias == col_name for alias in aliases):
                    mapping[field] = col_idx
                    break
        if "id" in mapping and "description" in mapping:
            return idx, mapping
    return -1, {}


def _select_candidate_sheets(sheets: dict[str, list[list[str]]]) -> list[tuple[str, list[list[str]]]]:
    """Prefer Level 1 / Combined Profiles sheets and skip dedicated Level 2 sheets."""
    names = list(sheets.keys())
    l1_or_combined = [
        n for n in names
        if any(k in n.lower() for k in ("level 1", "l1", "combined"))
    ]
    if l1_or_combined:
        return [(n, sheets[n]) for n in l1_or_combined]

    return [
        (n, rows)
        for n, rows in sheets.items()
        if "level 2" not in n.lower() and "l2" not in n.lower() and "summary" not in n.lower()
    ]


def infer_domain_from_filename(path: Path) -> str:
    """Infer benchmark group name from Excel filename."""
    lower = path.name.lower()
    if "aks" in lower or "kubernetes" in lower:
        return "AKS"
    if "compute" in lower or "vm" in lower:
        return "Compute"
    if "database" in lower or "db" in lower or "sql" in lower:
        return "Database"
    return "Other"


def parse_excel_benchmark(file_path: Path, domain: str | None = None) -> tuple[list[dict[str, Any]], int]:
    """Extract Level 1 controls and any cited Policy GUIDs from an Excel/CSV CIS file."""
    domain_name = domain or infer_domain_from_filename(file_path)
    sheets = read_tabular_file(file_path)
    selected = _select_candidate_sheets(sheets)

    rows_out: list[dict[str, Any]] = []
    l2_skipped = 0
    seen_ids: set[str] = set()

    for sheet_name, raw_rows in selected:
        hdr_idx, col_map = _match_header_row(raw_rows)
        if hdr_idx < 0:
            continue

        sheet_implies_l1 = "level 1" in sheet_name.lower() or "l1" in sheet_name.lower()

        for row in raw_rows[hdr_idx + 1:]:
            def get_col(key: str) -> str:
                c_idx = col_map.get(key, -1)
                return row[c_idx].strip() if 0 <= c_idx < len(row) else ""

            control_id = get_col("id")
            description = get_col("description")
            if not control_id or not description:
                continue

            profile_val = get_col("profile")
            if profile_val:
                norm_prof = profile_val.lower()
                if "level 1" not in norm_prof and "l1" not in norm_prof:
                    l2_skipped += 1
                    continue
                profile = "Level 1"
            elif sheet_implies_l1:
                profile = "Level 1"
            else:
                # If no profile column & sheet is not explicitly L1, keep as Unverified_Profile
                profile = "Level 1 (Verify)"

            if control_id in seen_ids:
                continue
            seen_ids.add(control_id)

            policy_text = " ".join([get_col("policy_id"), get_col("audit")])
            if not policy_text.strip():
                policy_text = " ".join(row)
            policy_ids = list(dict.fromkeys(g.lower() for g in UUID_RE.findall(policy_text)))

            status = "Standard_Builtin_Policy" if policy_ids else "Custom_Policy_Candidate_Or_Lookup"
            rows_out.append(
                {
                    "Internal_Control_ID": f"CIS-{domain_name.upper()}-{control_id}",
                    "Benchmark": file_path.stem,
                    "Domain_Group": domain_name,
                    "CIS_Recommendation_ID": control_id,
                    "Profile": profile,
                    "Section": get_col("section"),
                    "SubSection": get_col("subsection"),
                    "Platform_Service_Area": domain_name,
                    "Assessment_Status": get_col("assessment"),
                    "Description": description,
                    "Policy_IDs": "; ".join(policy_ids),
                    "Policy_Names": "",
                    "Policy_Count": len(policy_ids),
                    "Mapping_Status": status,
                    "Duplicate_Policy_Flag": "",
                    "Audit_Notes": "" if policy_ids else "No Policy GUID found in Excel; check Azure built-ins or Non-Policy register.",
                    "_policies": [(pid, "") for pid in policy_ids],
                }
            )

    return rows_out, l2_skipped


def inspect_excel_files(benchmarks_dir: Path) -> None:
    """Print sheet names and top header rows for all Excel/CSV files in benchmarks_dir."""
    files = sorted(
        list(benchmarks_dir.glob("*.xlsx")) + list(benchmarks_dir.glob("*.csv"))
    )
    if not files:
        print(f"No .xlsx or .csv files found in {benchmarks_dir}")
        return

    for fpath in files:
        print(f"\n=== {fpath.name} (detected domain: {infer_domain_from_filename(fpath)}) ===")
        sheets = read_tabular_file(fpath)
        for sname, srows in sheets.items():
            hdr_idx, col_map = _match_header_row(srows)
            preview = srows[hdr_idx] if hdr_idx >= 0 else (srows[0] if srows else [])
            print(f"  Sheet '{sname}': {len(srows)} rows | Header row={hdr_idx} | Mapped={list(col_map.keys())}")
            print(f"    Columns: {preview[:10]}")


def merge_all(benchmarks_dir: Path, repo_root: Path) -> dict[str, Any]:
    """Merge Foundations JSON + all Compute/AKS/Database Excel files into combined outputs."""
    all_rows: list[dict[str, Any]] = []
    l2_total = 0
    sources_loaded: list[str] = []

    json_files = sorted(benchmarks_dir.glob("*.json"))
    for jf in json_files:
        with jf.open("r", encoding="utf-8") as f:
            data = json.load(f)
        f_rows, l2_count = parse_benchmark(data)
        for r in f_rows:
            r["Domain_Group"] = "Foundations"
        all_rows.extend(f_rows)
        l2_total += l2_count
        sources_loaded.append(f"{jf.name} ({len(f_rows)} L1, {l2_count} L2 excluded)")

    excel_files = sorted(
        list(benchmarks_dir.glob("*.xlsx")) + list(benchmarks_dir.glob("*.csv"))
    )
    for ef in excel_files:
        e_rows, l2_count = parse_excel_benchmark(ef)
        all_rows.extend(e_rows)
        l2_total += l2_count
        sources_loaded.append(f"{ef.name} ({len(e_rows)} L1, {l2_count} L2 excluded)")

    pid_counts = Counter(pid for row in all_rows for pid, _ in row["_policies"])
    for row in all_rows:
        dups = [
            f"{pid} (x{pid_counts[pid]})"
            for pid, _ in row["_policies"]
            if pid_counts[pid] > 1
        ]
        row["Duplicate_Policy_Flag"] = "; ".join(dups)

    trace_fields = [
        "Internal_Control_ID",
        "Benchmark",
        "Domain_Group",
        "CIS_Recommendation_ID",
        "Profile",
        "Section",
        "SubSection",
        "Platform_Service_Area",
        "Assessment_Status",
        "Description",
        "Policy_IDs",
        "Policy_Names",
        "Policy_Count",
        "Mapping_Status",
        "Duplicate_Policy_Flag",
        "Audit_Notes",
    ]
    write_csv(repo_root / "catalog/combined_l1_traceability_matrix.csv", all_rows, trace_fields)

    # Consolidated catalogue across all benchmarks
    pid_to_entries: dict[str, list[dict[str, Any]]] = defaultdict(list)
    custom_candidates: list[dict[str, Any]] = []
    non_policy: list[dict[str, Any]] = []

    for row in all_rows:
        status = row["Mapping_Status"]
        if status == "Standard_Builtin_Policy":
            for pid, pname in row["_policies"]:
                pid_to_entries[pid].append({"row": row, "policy_name": pname})
        elif status == "Non_Policy_Control":
            non_policy.append(row)
        else:
            custom_candidates.append(row)

    consolidated: list[dict[str, Any]] = []
    tfvars_defs: list[dict[str, Any]] = []
    idx = 1
    for pid, entries in pid_to_entries.items():
        cis_refs = [f"{e['row']['Domain_Group']}:{e['row']['CIS_Recommendation_ID']}" for e in entries]
        groups = sorted({e["row"]["Domain_Group"] for e in entries})
        pname = next((e["policy_name"] for e in entries if e["policy_name"]), "")
        first_desc = entries[0]["row"]["Description"]

        consolidated.append(
            {
                "Baseline_Control_ID": f"BASE-L1-{idx:03d}",
                "Implementation_Type": "Azure Policy (Built-in)",
                "Azure_Policy_ID": pid,
                "Azure_Policy_Name": pname,
                "Source_Benchmarks": "; ".join(groups),
                "Mapped_CIS_IDs": "; ".join(cis_refs),
                "Consolidated_Count": len(cis_refs),
                "Summary": first_desc,
                "Target_Audit_Effect": "Audit / AuditIfNotExists",
            }
        )
        safe_ref = re.sub(r"[^A-Za-z0-9_]", "_", f"CIS_L1_{groups[0]}_{pid[:8]}")
        tfvars_defs.append(
            {
                "reference_id": safe_ref[:64],
                "policy_definition_id": f"/providers/Microsoft.Authorization/policyDefinitions/{pid}",
                "display_name": pname or first_desc,
                "cis_ids": cis_refs,
                "group_names": groups,
            }
        )
        idx += 1

    write_csv(
        repo_root / "catalog/combined_l1_consolidated.csv",
        consolidated,
        list(consolidated[0].keys()) if consolidated else [],
    )
    write_csv(repo_root / "catalog/custom_policy_candidates.csv", custom_candidates, trace_fields)
    write_csv(repo_root / "catalog/non_policy_control_register.csv", non_policy, trace_fields)

    tfvars_path = repo_root / "infra/terraform/generated/policy_mappings.auto.tfvars.json"
    tfvars_path.parent.mkdir(parents=True, exist_ok=True)
    with tfvars_path.open("w", encoding="utf-8") as f:
        json.dump({"policy_definitions": tfvars_defs}, f, indent=2)

    return {
        "sources": sources_loaded,
        "total_level1": len(all_rows),
        "total_level2_excluded": l2_total,
        "unique_builtin_policies": len(tfvars_defs),
        "custom_policy_candidates": len(custom_candidates),
        "non_policy_controls": len(non_policy),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Merge CIS Foundations JSON and Compute/AKS/DB Excel benchmarks."
    )
    parser.add_argument("--benchmarks-dir", type=Path, default=Path("benchmarks"))
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect Excel sheet names and column headers without generating outputs.",
    )
    args = parser.parse_args()

    if args.inspect:
        inspect_excel_files(args.benchmarks_dir)
        return

    stats = merge_all(args.benchmarks_dir, args.repo_root)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
