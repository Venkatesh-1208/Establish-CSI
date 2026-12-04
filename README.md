# Establish CIS Level 1 Security Baseline (Phase 1 & Phase 2)

This repository implements **Phase 1 (Build Combined CIS Level 1 Baseline)** and **Phase 2 (Platform Audit & GAP Analysis)** of the Azure CIS Baseline Transition Plan.

> **Guardrail:** All Policy-as-Code definitions and assignments in this repo strictly enforce **`Audit` / `AuditIfNotExists` / `Disabled`** effects only. Preventive effects (`Deny`, `Modify`, `DeployIfNotExists`) are blocked by Terraform variable validation and CI checks until Phase 6.

---

## Repository Structure

```text
Establish-CSI/
├── benchmarks/                     # Drop official CIS exports here (v6.0 JSON + Compute/AKS/DB v2.0)
├── catalog/                        # Generated CIS L1 traceability, applicability, & non-policy matrices
├── docs/
│   ├── transition-plan.md          # Full 8-phase CIS transition plan reference
│   └── jira-tasks-breakdown.md     # 10 JIRA tasks (21 person-days) with step-by-step details
├── infra/terraform/                # Azure Policy Initiative & Platform Management Group Assignment (IaC)
│   ├── environments/               # Example tfvars for Sandbox (Phase 1 gate) & Platform (Phase 2)
│   └── generated/                  # Auto-generated policy mapping tfvars from Python catalog builder
├── scripts/
│   ├── parse_cis_v6.py             # Parses CIS Foundations v6.0.0 JSON -> CSV matrices + tfvars
│   ├── Validate-BuiltinPolicies.ps1# Verifies Policy IDs against live Azure tenant & Audit support
│   └── Export-PlatformCompliance.ps1# Phase 2 ARG export joined with CIS traceability IDs for GAP triage
├── tests/
│   └── test_parse_cis_v6.py        # Unit tests for CIS parser & duplicate/mismatch detection
└── .github/workflows/
    ├── ci-validate.yml             # PR checks: Python tests, Terraform fmt/validate, no-Deny guardrail
    └── deploy-audit-baseline.yml   # Controlled Audit-mode deployment to Sandbox / Platform MG
```

---

## End-to-End Execution Guide

### Prerequisites
* **CLI Tools:** Python 3.11+, Terraform >= 1.6, Azure CLI (`az`), PowerShell 7 + `Az` & `Az.ResourceGraph` modules.
* **Azure Permissions:** `Resource Policy Contributor` (or custom Policy-as-Code SPN) at the Sandbox and Platform Management Group scopes; `Reader` on Platform subscriptions for compliance queries.
* **Platform Readiness:** Ensure **Azure Policy Add-on** is enabled on Platform AKS clusters before Phase 2 compliance collection.

### Phase 1: Build Combined Baseline
1. **Place CIS Benchmark Exports** in `benchmarks/`:
   * `CIS Azure 6.0.json` (Foundations v6.0.0 — 127 total controls → **74 Level 1** in scope).
   * Add exports for **Compute Services v2.0**, **AKS v2.0**, and **Database Services v2.0** when retrieved from CIS Workbench.
2. **Generate Traceability & Applicability Matrices:**
   ```bash
   python scripts/parse_cis_v6.py --input "benchmarks/CIS Azure 6.0.json"
   ```
   This updates:
   * `catalog/cis_v6_level1_traceability_matrix.csv`
   * `catalog/cis_combined_l1_catalogue.csv`
   * `catalog/non_policy_control_register.csv`
   * `catalog/service_applicability_matrix.csv`
   * `infra/terraform/generated/policy_mappings.auto.tfvars.json`
3. **Validate Policy IDs against Live Azure Tenant:**
   ```powershell
   ./scripts/Validate-BuiltinPolicies.ps1 -InputCsv "./catalog/cis_v6_level1_traceability_matrix.csv"
   ```
   Confirm every built-in GUID exists, is not deprecated, supports `Audit`/`AuditIfNotExists`, and resolve any flagged mismatches (such as `6.1.1.2`, `6.1.2.9`, `6.1.2.10` in the CIS v6.0 JSON).
4. **Deploy to Sandbox (Phase 1 Exit Gate):**
   ```bash
   cd infra/terraform
   terraform init
   terraform plan -var-file="environments/sandbox.tfvars.example"
   terraform apply -var-file="environments/sandbox.tfvars.example"
   ```
   Verify the Initiative deploys cleanly with **zero preventive effects**.

### Phase 2: Platform Audit & GAP Analysis
5. **Assign Baseline to Platform Management Group:**
   Update `environments/platform.tfvars.example` with your real Platform Management Group ID and apply via CI/CD (`deploy-audit-baseline.yml`) or `terraform apply`.
6. **Trigger Evaluation & Wait 24 Hours:**
   ```bash
   az policy state trigger-scan --management-group "<platform-mg-id>"
   ```
   Allow 24 hours for `AuditIfNotExists` and AKS Gatekeeper evaluations to complete.
7. **Export Compliance Results for GAP Triage:**
   ```powershell
   ./scripts/Export-PlatformCompliance.ps1 `
     -ManagementGroupId "<platform-mg-id>" `
     -AssignmentName "cis-l1-audit-platform" `
     -TraceabilityCsv "./catalog/cis_v6_level1_traceability_matrix.csv" `
     -OutputCsv "./exports/platform_gap_analysis.csv"
   ```
8. **Run Multi-Team Triage & Create Remediation Backlog:**
   Classify every non-compliant row in `platform_gap_analysis.csv` as:
   * `Genuine configuration gap` (create prioritized Phase 5 remediation item; flag if caused by Phase 4 IaC module default)
   * `Policy/configuration issue` (fix in baseline before Phase 3 Landing Zone Audit)
   * `False positive`
   * `Not applicable`
   * `Architectural exception`
9. **Phase 2 Exit Sign-Off:** Review the validated baseline and prioritized Platform Remediation Backlog with the Platform Product Owner and Security Architecture before advancing to Phase 3 (Landing Zone Audit).
