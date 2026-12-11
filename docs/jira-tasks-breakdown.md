# JIRA Feature Task Breakdown (10 Tasks — 21 Person-Days)

> Updated per Architecture answers: Standard (Built-in) Policies first + Custom Policy Candidates list, one single Combined Initiative for all, AKS/Guest Config already enabled, Non-Policy controls just listed, and final deployment via the **`management` repo (`platform/` folder)**. Named triage owners & schedule adjustment targeted for **16-Dec**.

## Phase 1: Build Combined CIS Level 1 Baseline (11 Days)

### Task 1: Extract & Normalize Level 1 Controls from All 4 CIS Benchmarks (1.5 Days)
* **Owner:** DevOps / Platform Engineer
* **Details:**
  * Download all newly attached benchmark exports (Compute v2.0, AKS v2.0, Database v2.0) and official CIS source file from JIRA into `benchmarks/`.
  * Run `scripts/parse_cis_v6.py` and extend extraction for Compute/AKS/DB to filter out all Level 2 recommendations.
* **Done Criteria:** All 4 benchmarks parsed into a unified Level 1 dataset.

### Task 2: Consolidate Duplicate Controls & Build Traceability + Applicability Matrices (2.5 Days)
* **Owner:** DevOps Engineer + Security Architecture
* **Details:**
  * Merge overlapping controls across the 4 benchmarks into **one combined baseline** (including Databricks L1 controls).
  * Preserve 1-to-many traceability to originating CIS benchmarks and recommendation IDs, and tag Azure service applicability.
* **Done Criteria:** `cis_combined_l1_catalogue.csv` and `service_applicability_matrix.csv` reviewed.

### Task 3: Validate Standard Built-in Policies, List Custom Candidates & List Non-Policy Controls (3.0 Days)
* **Owner:** DevOps Engineer + Security Architecture
* **Details:**
  * Cross-check `6.1.1.2`, `6.1.2.9`, `6.1.2.10` against the official CIS source file.
  * Run `scripts/Validate-BuiltinPolicies.ps1` against Azure to confirm every Built-in Policy ID is valid and supports `Audit`/`AuditIfNotExists`.
  * Output `catalog/custom_policy_candidates.csv` (where standard built-ins don't exist) and `catalog/non_policy_control_register.csv` (Entra ID / manual reviews — just listed).
* **Done Criteria:** All L1 controls mapped to Standard Built-in Policies, listed as Custom Policy Candidates, or listed in Non-Policy Register.

### Task 4: Author Single Combined Audit-Mode Initiative in `management` Repo (`platform/`) (3.0 Days)
* **Owner:** DevOps / Platform Engineer
* **Details:**
  * Inspect the existing `management` repo under `platform/` (policies & initiatives folders and deployment pipeline).
  * Add the single Combined CIS Level 1 Audit Initiative (`Audit`/`AuditIfNotExists` only, parameterized effects, CIS traceability metadata) following the `management` repo conventions.
* **Done Criteria:** PR validated cleanly in the `management` repo with zero `Deny`/`Modify`/`DeployIfNotExists` effects.

### Task 5: Security Review & Sandbox Dry-Run via `management` Pipeline — Phase 1 Gate (1.0 Day)
* **Owner:** DevOps Engineer + Security Architecture + Platform Engineering
* **Details:**
  * Review initiative parameters and exclusions with Security Architecture.
  * Deploy to Sandbox/Test scope via the `management` repo pipeline.
* **Done Criteria:** Baseline deploys cleanly in Audit mode without preventive controls.

---

## Phase 2: Platform Audit & GAP Analysis (10 Days)

### Task 6: Assign Audit-Mode Baseline to Platform MG via `management` Pipeline & Scan (1.5 Days)
* **Owner:** DevOps / Platform Engineer
* **Details:**
  * Assign the single Combined Initiative to Platform Management Group in Audit mode via the `management` repo pipeline.
  * Run `az policy state trigger-scan` and wait 24 hours for full evaluation.
* **Done Criteria:** Platform assignment active in Audit mode with compliance data populated.

### Task 7: Verify AKS/Guest Config Reporting & Export ARG Compliance Report (1.5 Days)
* **Owner:** DevOps Engineer
* **Details:**
  * Confirm AKS Azure Policy Add-on and VM Guest Configuration (already enabled) are reporting compliance data.
  * Run `scripts/Export-PlatformCompliance.ps1` to produce `exports/platform_gap_analysis.csv` joined with CIS traceability IDs.
* **Done Criteria:** Complete non-compliant dataset ready for triage workshops.

### Task 8: Run Multi-Team GAP Triage Workshops & Classify Every Finding (4.0 Days)
* **Owner:** DevOps Engineer + Named Owners (confirming 16-Dec)
* **Details:**
  * Triage findings with Security, Platform Ops, IaC Maintainers, and Service Owners (AKS, Compute, DB, Network, Monitoring).
  * Classify every non-compliant finding (`Genuine configuration gap`, `Policy/configuration issue`, `False positive`, `Not applicable`, `Architectural exception`) and tag IaC module defaults for Phase 4.
* **Done Criteria:** 100% of findings classified with stakeholder agreement.

### Task 9: Create Prioritized Platform Remediation Backlog & Apply Baseline v1.1 Fixes (2.0 Days)
* **Owner:** DevOps Engineer + Platform Product Owner
* **Details:**
  * Create prioritized Phase 5 remediation stories for genuine gaps (do not modify resources now).
  * Apply any `Policy/configuration issue` or `Not applicable` scope fixes to the `management` repo baseline.
* **Done Criteria:** Prioritized Platform Remediation Backlog created and Baseline v1.1 merged.

### Task 10: Compile Phase 2 Exit Assessment & Obtain Stakeholder Sign-Off — Phase 2 Gate (1.0 Day)
* **Owner:** DevOps Engineer + Platform Product Owner + Security Architecture
* **Details:**
  * Present baseline validation summary, Custom Policy Candidates list, Non-Policy list, and Platform Remediation Backlog for Phase 2 exit approval.
* **Done Criteria:** Formal sign-off to proceed to Phase 3 (Landing Zone Audit).
