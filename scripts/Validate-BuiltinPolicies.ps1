<#
.SYNOPSIS
    Validates Azure Built-in Policy IDs in the CIS Level 1 Traceability Matrix
    against the live Azure tenant and checks Audit/AuditIfNotExists support.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$InputCsv = "./catalog/cis_v6_level1_traceability_matrix.csv",

    [Parameter(Mandatory = $false)]
    [string]$OutputCsv = "./catalog/policy_validation_report.csv"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path $InputCsv)) {
    throw "Traceability CSV not found at '$InputCsv'. Run scripts/parse_cis_v6.py first."
}

$rows = Import-Csv -Path $InputCsv
$results = [System.Collections.Generic.List[object]]::new()

foreach ($row in $rows) {
    if ([string]::IsNullOrWhiteSpace($row.Policy_IDs)) {
        $results.Add([pscustomobject]@{
            CIS_ID          = $row.CIS_Recommendation_ID
            Policy_ID       = ""
            Azure_Name      = ""
            Deprecated      = "N/A"
            Allowed_Effects = "N/A"
            Audit_Supported = "N/A"
            Required_Params = ""
            Status          = $row.Mapping_Status
        })
        continue
    }

    $pids = $row.Policy_IDs -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    foreach ($pid in $pids) {
        try {
            $def = Get-AzPolicyDefinition -Id "/providers/Microsoft.Authorization/policyDefinitions/$pid" -ErrorAction Stop
            $props = $def.Properties
            $isDeprecated = [bool]$props.Metadata.deprecated
            $effectParam = $props.Parameters.effect
            $allowedEffects = if ($effectParam -and $effectParam.allowedValues) {
                ($effectParam.allowedValues -join ", ")
            } else {
                "Fixed / No effect param"
            }

            $auditSupported = if ($effectParam -and $effectParam.allowedValues) {
                ($effectParam.allowedValues -contains "Audit") -or ($effectParam.allowedValues -contains "AuditIfNotExists")
            } else {
                $true
            }

            $otherParams = @()
            if ($props.Parameters) {
                $otherParams = $props.Parameters.PSObject.Properties.Name | Where-Object { $_ -ne "effect" }
            }

            $results.Add([pscustomobject]@{
                CIS_ID          = $row.CIS_Recommendation_ID
                Policy_ID       = $pid
                Azure_Name      = $props.DisplayName
                Deprecated      = $isDeprecated
                Allowed_Effects = $allowedEffects
                Audit_Supported = $auditSupported
                Required_Params = ($otherParams -join ", ")
                Status          = if ($isDeprecated) { "DEPRECATED_CHECK" } elseif (-not $auditSupported) { "NO_AUDIT_EFFECT" } else { "VALID" }
            })
        }
        catch {
            $results.Add([pscustomobject]@{
                CIS_ID          = $row.CIS_Recommendation_ID
                Policy_ID       = $pid
                Azure_Name      = "NOT FOUND"
                Deprecated      = "Unknown"
                Allowed_Effects = "Unknown"
                Audit_Supported = $false
                Required_Params = ""
                Status          = "NOT_FOUND_IN_AZURE"
            })
        }
    }
}

$results | Export-Csv -Path $OutputCsv -NoTypeInformation -Encoding UTF8
Write-Host "Validation report written to $OutputCsv" -ForegroundColor Green
$results | Where-Object { $_.Status -notin @("VALID", "Needs_Lookup_Or_NonPolicy") } | Format-Table -AutoSize
