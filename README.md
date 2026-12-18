# Establish CIS Level 1 Security Baseline (Phase 1 & Phase 2 Toolkit)

This repository is the **benchmark-parsing, policy-validation, and Phase 2 compliance-export toolkit** for **Phase 1 (Build Combined CIS Level 1 Baseline)** and **Phase 2 (Platform Audit & GAP Analysis)**.

> **Architecture Alignment (Confirmed):**
> - **Start with Standard (Built-in) Azure Policies only** in `Audit` / `AuditIfNotExists` mode, and generate a list of **Custom Policy Candidates** (`catalog/custom_policy_candidates.csv`) where built-ins don't exist.
> - **One single Combined Policy Initiative** covering all 4 CIS benchmarks (including Databricks).
> - **AKS Azure Policy Add-on & VM Guest Configuration** are already enabled in Platform.
> - **Non-Policy Controls** are listed in `catalog/non_policy_control_register.csv` (no extra custom audit scripts needed in Phase 2).
> - **Production Deployment Repo:** The final Terraform Policy Initiative & Platform Assignment are deployed through the existing **`management` repository under `platform/`** using your existing policy/initiative folders and pipeline.

---

## Repository Structure

```text
Establish-CSI/
├── benchmarks/                     # Drop official CIS exports & source files here
├── catalog/                        # Generated L1 traceability, custom-policy candidates & non-policy register
├── docs/
│   ├── architecture-decisions.md   # Confirmed Architecture answers & rules
│   ├── transition-plan.md          # Full 8-phase CIS transition plan reference
│   └── jira-tasks-breakdown.md     # 10 JIRA tasks (21 person-days) with step-by-step details
├── infra/terraform/                # Reference Audit-only Terraform Initiative (mirror into management/platform/)
│   ├── environments/               # Example tfvars for Sandbox (Phase 1 gate) & Platform (Phase 2)
│   └── generated/                  # Auto-generated policy mapping tfvars from Python parser
├── scripts/
│   ├── merge_all_benchmarks.py     # Merges Foundations JSON + Compute/AKS/DB Excel (.xlsx) files
│   ├── parse_cis_v6.py             # Parses CIS Foundations v6.0.0 JSON -> CSV matrices + tfvars
│   ├── Validate-BuiltinPolicies.ps1# Verifies Policy IDs against live Azure tenant & Audit support
│   ├── export_to_foundation_management.py # Generates foundation_management Initiative JSON (Audit-only)
│   └── Export-PlatformCompliance.ps1# Phase 2 ARG export joined with CIS traceability IDs for GAP triage
├── tests/
│   └── test_parse_cis_v6.py        # Unit tests for CIS parser & classification
└── .github/workflows/
    ├── ci-validate.yml             # PR checks: Python tests, Terraform fmt/validate, no-Deny guardrail
    └── deploy-audit-baseline.yml   # Reference workflow (actual deployment uses management repo pipeline)
```

---

## End-to-End Execution Guide

### Prerequisites
* **CLI Tools:** Python 3.11+, Terraform >= 1.6, Azure CLI (`az`), PowerShell 7 + `Az` & `Az.ResourceGraph` modules.
* **Azure Permissions:** `Resource Policy Contributor` at Sandbox/Platform Management Groups; `Reader` on Platform subscriptions.
* **Repos:** This toolkit repo (`Establish-CSI`) + your organization's **`management` repo** (`platform/` folder).

### Phase 1: Build Combined Baseline
1. **Download CIS Files from JIRA** into `benchmarks/`:
   * `CIS Azure 6.0.json` + official CIS source file (to verify `6.1.1.2`, `6.1.2.9`, `6.1.2.10`).
   * **Compute Services v2.0**, **AKS v2.0**, and **Database Services v2.0** Excel (`.xlsx`) files.
2. **Inspect & Merge All 4 Benchmarks (Level 1 Only, Zero Extra Python Packages Needed):**
   ```bash
   python scripts/merge_all_benchmarks.py --inspect
   python scripts/merge_all_benchmarks.py
   ```
   This generates:
   * `catalog/combined_l1_traceability_matrix.csv` (all L1 controls across all 4 benchmarks)
   * `catalog/combined_l1_consolidated.csv` (deduplicated across all 4 benchmarks)
   * `catalog/custom_policy_candidates.csv` (**list of controls needing built-in lookup or future custom policies**)
   * `catalog/non_policy_control_register.csv` (**non-Policy controls just listed**)
   * `infra/terraform/generated/policy_mappings.auto.tfvars.json`
3. **Validate Built-in Policy IDs Against Live Azure Tenant:**
   ```powershell
   ./scripts/Validate-BuiltinPolicies.ps1 -InputCsv "./catalog/combined_l1_traceability_matrix.csv"
   ```
   Verify every Built-in Policy ID exists, is not deprecated, and supports `Audit`/`AuditIfNotExists`.
4. **Generate & Add Single Combined Initiative to `foundation_management` Repo:**
   ```bash
   python scripts/export_to_foundation_management.py
   ```
   * Copy `exports/CIS-Combined-L1-Audit.json` into `foundation_management/config/policyDefinition_sets/CIS-Combined-L1-Audit.json` and merge **PR 1** to `main` first (`policy_sets.tf` creates the Initiative).
   * In **PR 2**, assign the Initiative under `mg-sandboxes` in `foundation_management/config/policies/assignments.yaml` (`enforce: false`) to validate zero preventive effects (**Phase 1 Exit Gate**).

### Phase 2: Platform Audit & GAP Analysis
5. **Assign Baseline to Platform via `management` Repo Pipeline:**
   Deploy the single Audit-only Initiative to the Platform Management Group, trigger evaluation, and wait **24 hours**:
   ```bash
   az policy state trigger-scan --management-group "<platform-mg-id>"
   ```
6. **Export Compliance Results for GAP Triage:**
   ```powershell
   ./scripts/Export-PlatformCompliance.ps1 `
     -ManagementGroupId "<platform-mg-id>" `
     -AssignmentName "<your-platform-assignment-name>" `
     -TraceabilityCsv "./catalog/cis_v6_level1_traceability_matrix.csv" `
     -OutputCsv "./exports/platform_gap_analysis.csv"
   ```
7. **Run Multi-Team Triage & Create Remediation Backlog:**
   Classify every non-compliant row (`Genuine configuration gap`, `Policy/configuration issue`, `False positive`, `Not applicable`, `Architectural exception`), create prioritized remediation tickets for Phase 5, and obtain Phase 2 sign-off before Phase 3 (Landing Zone Audit).
