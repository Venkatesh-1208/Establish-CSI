# Architecture Alignment & Decisions (Phase 1 & Phase 2)

Recorded responses from Architecture review:

| Topic | Decision | Impact on Implementation |
| :--- | :--- | :--- |
| **CIS Benchmark Files** | Compute v2.0, AKS v2.0, and Database v2.0 files attached in JIRA + official CIS source file to be cross-checked | Download all attachments into `benchmarks/` and cross-verify `6.1.1.2`, `6.1.2.9`, `6.1.2.10` against the official CIS source file. |
| **Built-in vs. Custom Policies** | Start with **Standard (Built-in) Azure Policies** only and **identify where custom policies are needed** | `infra/terraform/` deploys only validated Built-in policies in `Audit`/`AuditIfNotExists` mode. Gaps without built-ins are exported to `catalog/custom_policy_candidates.csv`. |
| **Single Combined Baseline** | *"Create one policy for all"* | All 4 CIS domains (including the 9 L1 Databricks controls) sit inside **one** combined Policy Initiative (`cis-combined-l1-audit-baseline`). |
| **AKS & VM Guest Config** | **Both are enabled** (AKS Azure Policy Add-on & Machine/Guest Configuration) | Built-in AKS & Compute Guest Config policies can be included directly in Audit mode without extra extension rollout work. |
| **Non-Policy Controls** | *"Just list them"* | Controls outside Azure Policy (e.g., Entra ID, periodic IAM reviews) are documented in `catalog/non_policy_control_register.csv` without extra custom audit scripts in Phase 2. |
| **Deployment Repo & Pipeline** | Pipeline lives in the existing **`management` repo under `platform/`** (existing policy & initiative folders) | Use `Establish-CSI` to parse benchmarks, validate built-ins, and export Phase 2 GAP findings; place the final Terraform Initiative/Assignment into `management/platform/` using the existing pipeline. |
| **Owners & Schedule Adjustment** | Follow-up scheduled for **16-Dec (`16-12`)** | Confirm named GAP triage owners across Platform Ops, Security, AKS, Compute, DB, Network, and Monitoring, plus confirm CSV typo (`Landing Zones` → `Platform`). |
