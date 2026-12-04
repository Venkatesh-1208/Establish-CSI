# JIRA Feature Task Breakdown (10 Tasks — 21 Person-Days)

## Phase 1: Build Combined CIS Level 1 Baseline (11 Days)

### Task 1: Extract & Normalize Level 1 Controls from All 4 CIS Benchmarks (1.5 Days)
* **Owner:** DevOps / Platform Engineer
* **Details:**
  * Obtain official exports for Compute v2.0, AKS v2.0, and Database Services v2.0 alongside `CIS Azure 6.0.json`.
  * Run `scripts/parse_cis_v6.py` (and extend for the remaining 3 benchmarks) to filter out all Level 2 recommendations and normalize into a unified schema.
* **Done Criteria:** All 4 benchmarks parsed into a single Level 1 control list with 0 Level 2 controls included.

### Task 2: Consolidate Duplicate Controls & Build Traceability + Service Applicability Matrices (2.5 Days)
* **Owner:** DevOps Engineer + Security Architecture
* **Details:**
  * Identify and merge overlapping controls across Foundations v6.0.0 and the service-specific benchmarks (e.g., Network/Storage/Key Vault/Logging overlaps, plus intra-benchmark duplicates like `6.1.2.1`+`6.1.2.2`, `6.1.2.3`–`6.1.2.8`, `7.1`+`7.2`, `8.3.1`+`8.3.2`, `8.3.3`+`8.3.4`, `9.3.1.1`+`9.3.1.2`).
  * Assign unique internal IDs while preserving 1-to-many traceability to every originating CIS benchmark and recommendation ID.
  * Map each consolidated control to applicable Azure services and Platform domains (Management, Connectivity, Shared Services, Monitoring, Compute, AKS, Databases).
* **Done Criteria:** `cis_combined_l1_catalogue.csv` and `service_applicability_matrix.csv` reviewed and signed off by Security Architecture.

### Task 3: Map Azure Built-in Policies, Fix Mismatches & Create Non-Policy Register (3.0 Days)
* **Owner:** DevOps Engineer + Security Architecture
* **Details:**
  * Run `scripts/Validate-BuiltinPolicies.ps1` against the Azure tenant to confirm every Policy ID exists, is not deprecated, and supports `Audit` or `AuditIfNotExists`.
  * Correct known CIS v6.0 JSON mismatches (`6.1.1.2`, `6.1.2.9`, `6.1.2.10`) and search Azure built-ins for controls without cited IDs (`2.1.7`, `6.1.1.1`, `6.1.2.11`, `7.12`, `7.13`, `9.1.x`, `9.2.x`, `9.3.3.1`).
  * Document controls that cannot be evaluated via Azure Policy (Entra ID tenant settings, periodic IAM reviews, OS/DB internal configs, Resource Locks `9.3.9`) in `non_policy_control_register.csv` with alternative verification steps.
* **Done Criteria:** 100% of consolidated L1 controls are either mapped to a validated Azure Policy or logged in the Non-Policy Control Register.

### Task 4: Build Combined Audit-Mode Policy Initiative (`policySetDefinition`) in IaC (3.0 Days)
* **Owner:** DevOps / Platform Engineer
* **Details:**
  * Generate `infra/terraform/generated/policy_mappings.auto.tfvars.json` and build the `azurerm_policy_set_definition` in `infra/terraform/`.
  * Configure `policy_definition_group` tags by benchmark domain (`Foundations`, `Compute`, `AKS`, `Database`).
  * Embed CIS traceability IDs in `reference_id` and parameterize all policy effects with hard validation allowing only `Audit`, `AuditIfNotExists`, or `Disabled`.
* **Done Criteria:** `terraform fmt`, `terraform validate`, and CI no-Deny guardrails pass cleanly.

### Task 5: Security/Peer Review & Sandbox Dry-Run Validation — Phase 1 Exit Gate (1.0 Day)
* **Owner:** DevOps Engineer + Security Architecture + Platform Engineering
* **Details:**
  * Peer review Terraform code, parameter defaults, and exclusions (e.g., AKS managed resource groups `MC_*`).
  * Deploy Initiative and assignment to a Sandbox/Dev scope using `environments/sandbox.tfvars.example`.
* **Done Criteria:** Baseline deploys cleanly in Audit mode with zero preventive enforcement (`Deny`/`Modify`/`DeployIfNotExists`).

---

## Phase 2: Platform Audit & GAP Analysis (10 Days)

### Task 6: Assign Audit-Mode Baseline to Platform Management Groups & Trigger Scan (1.5 Days)
* **Owner:** DevOps / Platform Engineer
* **Details:**
  * Configure `environments/platform.tfvars` with Platform Management Group IDs covering Management, Connectivity, Shared Services, Monitoring, Compute, AKS, and Databases.
  * Deploy assignment via CI/CD, run `az policy state trigger-scan`, and allow 24 hours for full evaluation cycles to settle.
* **Done Criteria:** Policy assignment is active at Platform scope in `Audit` mode and compliance states are populated.

### Task 7: Verify AKS/Compute Audit Prerequisites & Export ARG Compliance Report (1.5 Days)
* **Owner:** DevOps Engineer
* **Details:**
  * Confirm Azure Policy Add-on for AKS (Gatekeeper) and Diagnostic/Guest Configuration prerequisites are reporting accurately.
  * Run `scripts/Export-PlatformCompliance.ps1` to export all `NonCompliant` findings joined with the CIS Traceability Matrix.
* **Done Criteria:** Clean, domain-grouped compliance dataset ready for multi-team GAP triage.

### Task 8: Run Multi-Team GAP Triage Workshops & Classify Every Finding (4.0 Days)
* **Owner:** DevOps Engineer + Platform Ops + Security + Service Owners + IaC Maintainers
* **Details:**
  * Facilitate domain triage sessions (Networking, Compute, AKS, Databases, Monitoring/IAM).
  * Classify every non-compliant finding as: `Genuine configuration gap`, `Policy/configuration issue`, `False positive`, `Not applicable`, or `Architectural exception`.
  * Flag findings originating from central IaC module defaults for Phase 4 input (without editing modules or resources now).
* **Done Criteria:** 100% of Platform non-compliant findings reviewed and classified with stakeholder agreement.

### Task 9: Create Prioritized Platform Remediation Backlog & Apply Baseline v1.1 Fixes (2.0 Days)
* **Owner:** DevOps Engineer + Platform Product Owner
* **Details:**
  * Convert verified `Genuine configuration gap` findings into grouped, prioritized remediation tickets (by risk/severity and blast radius) for Phase 5.
  * Update Initiative parameters, scope exclusions (`Not applicable`), and documentation for any `Policy/configuration issue` or `False positive` discovered.
* **Done Criteria:** Prioritized Platform Remediation Backlog created in JIRA and Baseline v1.1 updated in Git.

### Task 10: Compile Phase 2 Exit Assessment & Obtain Stakeholder Sign-Off — Phase 2 Exit Gate (1.0 Day)
* **Owner:** DevOps Engineer + Platform Product Owner + Security Architecture
* **Details:**
  * Produce the Phase 2 Validation Summary showing coverage (Policy vs. Non-Policy), classification breakdown, and baseline reliability evidence.
  * Present findings and get formal approval to proceed to Phase 3 (Landing Zone Audit).
* **Done Criteria:** Formal sign-off recorded from Platform Product Owner and Security Architecture.
