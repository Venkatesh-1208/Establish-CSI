# Phase 1 Control Catalogues & Matrices

Run `python scripts/parse_cis_v6.py --input "benchmarks/CIS Azure 6.0.json"` from the repository root to regenerate:
- `cis_v6_level1_traceability_matrix.csv`
- `cis_combined_l1_catalogue.csv`
- `non_policy_control_register.csv`
- `service_applicability_matrix.csv`

`non_policy_control_register.csv` is pre-seeded from CIS Microsoft Azure Foundations Benchmark v6.0.0 (Level 1) for the 35 controls that either require evaluation outside Azure Policy (e.g., Entra ID, Databricks internal settings, periodic IAM/IP reviews, Resource Locks) or need built-in Azure Policy lookup/mismatch resolution.
