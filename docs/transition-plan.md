# CIS Baseline Transition Plan (Reference)

**Scope:** Level 1 only

**Combined baseline:**
- CIS Microsoft Azure Foundations Benchmark v6.0.0
- CIS Microsoft Azure Compute Services Benchmark v2.0
- CIS AKS Benchmark v2.0
- CIS Microsoft Azure Database Services Benchmark v2.0

| Phase | Activity | Target | Mode / Outcome | In This Feature? |
| :--- | :--- | :--- | :--- | :---: |
| **1** | **Build combined baseline** | Azure Policy / IaC | New Level 1 baseline ready (Audit/AuditIfNotExists only) | **Yes** |
| **2** | **Platform Audit & Validate GAP** | Platform | Baseline deployed in Audit mode; Gap analysis & remediation backlog | **Yes** |
| **3** | **Landing Zone Audit & Validate GAP** | Landing Zones | Baseline deployed in Audit mode; Gap analysis & ownership | No (Future) |
| **4** | **Update IaC modules & Validate** | Platform / module catalogue | Compliant module versions released & tested | No (Future) |
| **5** | **Platform remediation** | Platform | Existing findings resolved or formally exempted | No (Future) |
| **6** | **Platform enforcement** | Platform | Audit → enforce (`Deny`/`Modify`/`DINE`/`Audit`) | No (Future) |
| **7** | **Landing Zone remediation** | Landing Zones | Existing findings resolved/exempted (Dev → Test → Acc → Prod) | No (Future) |
| **8** | **Landing Zone enforcement** | Dev → Test → Acc → Prod | Audit → enforce | No (Future) |
