resource "azurerm_management_group_policy_assignment" "cis_combined_l1_audit" {
  count = var.enable_assignment ? 1 : 0

  name                 = var.assignment_name
  display_name         = var.initiative_display_name
  description          = "Phase 2 non-blocking Audit assignment for Platform compliance assessment and GAP backlog generation."
  management_group_id  = local.mgmt_group_resource_id
  policy_definition_id = azurerm_policy_set_definition.cis_combined_l1.id
  location             = var.assignment_location
  enforce              = var.enforce_policy_assignment
  not_scopes           = var.not_scopes

  non_compliance_message {
    content = "Resource is non-compliant with the CIS Level 1 Audit Baseline. Tracked for Phase 2 GAP assessment."
  }
}
