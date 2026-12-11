# Phase 1 Control Catalogues & Matrices

Run `python scripts/parse_cis_v6.py --input "benchmarks/CIS Azure 6.0.json"` from the repository root to regenerate:
- `cis_v6_level1_traceability_matrix.csv` — All 74 Level 1 controls from Foundations v6.0.0
- `cis_combined_l1_catalogue.csv` — Deduplicated controls consolidated by shared Azure Policy ID
- `custom_policy_candidates.csv` — Controls needing built-in lookup, CIS source verification, or future Custom Azure Policies (20 controls pre-seeded from v6.0)
- `non_policy_control_register.csv` — Controls outside Azure Policy, just listed per Architecture decision (15 controls pre-seeded from v6.0)
- `service_applicability_matrix.csv` — Controls mapped to Azure service areas & Platform scope
