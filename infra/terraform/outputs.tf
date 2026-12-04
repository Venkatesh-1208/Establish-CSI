output "policy_set_definition_id" {
  description = "Resource ID of the deployed CIS Combined Level 1 Audit Initiative."
  value       = azurerm_policy_set_definition.cis_combined_l1.id
}

output "policy_count" {
  description = "Number of consolidated Azure Policy definitions included in the Initiative."
  value       = length(var.policy_definitions)
}

output "policy_assignment_id" {
  description = "Resource ID of the Management Group Policy Assignment (if enabled)."
  value       = try(azurerm_management_group_policy_assignment.cis_combined_l1_audit[0].id, null)
}
