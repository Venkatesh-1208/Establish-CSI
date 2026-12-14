# CIS Benchmark Source Exports

Place the official CIS benchmark files in this directory:

| Benchmark | Expected Format | Notes |
| :--- | :--- | :--- |
| CIS Microsoft Azure Foundations Benchmark v6.0.0 | `CIS Azure 6.0.json` + official CIS source file | 127 total → **74 Level 1** in scope |
| CIS Microsoft Azure Compute Services Benchmark v2.0 | `.xlsx` (Excel) | Filename containing `compute` (e.g. `CIS_Azure_Compute_v2.0.xlsx`) |
| CIS AKS Benchmark v2.0 | `.xlsx` (Excel) | Filename containing `aks` (e.g. `CIS_AKS_v2.0.xlsx`) |
| CIS Microsoft Azure Database Services Benchmark v2.0 | `.xlsx` (Excel) | Filename containing `database` or `db` (e.g. `CIS_Azure_Database_v2.0.xlsx`) |

### Inspect & Merge All 4 Benchmarks
```bash
# 1. Inspect sheet names & columns of your Excel files
python scripts/merge_all_benchmarks.py --inspect

# 2. Merge JSON + all Excel files (Level 1 only, zero extra Python packages needed)
python scripts/merge_all_benchmarks.py
```
