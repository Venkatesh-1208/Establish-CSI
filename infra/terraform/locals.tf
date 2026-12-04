locals {
  # Benchmark groups matching the 4 combined CIS Level 1 domains
  benchmark_groups = [
    {
      name        = "Foundations"
      displayName = "CIS Microsoft Azure Foundations Benchmark v6.0.0 (Level 1)"
      category    = "CIS Baseline"
      description = "Foundational Azure L1 controls (Identity, Monitoring, Networking, Key Vault, Storage, Databricks)."
    },
    {
      name        = "Compute"
      displayName = "CIS Microsoft Azure Compute Services Benchmark v2.0 (Level 1)"
      category    = "CIS Baseline"
      description = "Compute & App Service L1 controls (pending benchmark ingestion)."
    },
    {
      name        = "AKS"
      displayName = "CIS AKS Benchmark v2.0 (Level 1)"
      category    = "CIS Baseline"
      description = "Azure Kubernetes Service L1 controls (pending benchmark ingestion)."
    },
    {
      name        = "Database"
      displayName = "CIS Microsoft Azure Database Services Benchmark v2.0 (Level 1)"
      category    = "CIS Baseline"
      description = "Azure SQL, PostgreSQL, MySQL, and Cosmos DB L1 controls (pending benchmark ingestion)."
    }
  ]

  mgmt_group_resource_id = "/providers/Microsoft.Management/managementGroups/${var.management_group_id}"
}
