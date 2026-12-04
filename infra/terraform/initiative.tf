resource "azurerm_policy_set_definition" "cis_combined_l1" {
  name                = var.initiative_name
  policy_type         = "Custom"
  display_name        = var.initiative_display_name
  description         = "Combined CIS Level 1 security baseline covering Foundations v6.0.0, Compute v2.0, AKS v2.0, and Database v2.0 in non-disruptive Audit mode."
  management_group_id = local.mgmt_group_resource_id

  metadata = jsonencode({
    category = "CIS Level 1 Baseline"
    version  = "1.0.0-audit"
    phase    = "Phase 1 & 2 - Audit Only"
    sourceBenchmarks = [
      "CIS Microsoft Azure Foundations Benchmark v6.0.0",
      "CIS Microsoft Azure Compute Services Benchmark v2.0",
      "CIS AKS Benchmark v2.0",
      "CIS Microsoft Azure Database Services Benchmark v2.0"
    ]
    traceability = {
      for p in var.policy_definitions : p.reference_id => p.cis_ids
    }
  })

  dynamic "policy_definition_group" {
    for_each = local.benchmark_groups
    content {
      name         = policy_definition_group.value.name
      display_name = policy_definition_group.value.displayName
      category     = policy_definition_group.value.category
      description  = policy_definition_group.value.description
    }
  }

  dynamic "policy_definition_reference" {
    for_each = var.policy_definitions
    content {
      reference_id         = policy_definition_reference.value.reference_id
      policy_definition_id = policy_definition_reference.value.policy_definition_id
      policy_group_names   = policy_definition_reference.value.group_names

      parameter_values = length(policy_definition_reference.value.parameters) > 0 ? jsonencode({
        for k, v in policy_definition_reference.value.parameters : k => { value = v }
      }) : null
    }
  }
}
