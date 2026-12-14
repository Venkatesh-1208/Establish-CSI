<#
.SYNOPSIS
    Validates Azure Built-in Policy IDs in the CIS Level 1 Traceability Matrix
    against the live Azure tenant and checks Audit/AuditIfNotExists support.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$InputCsv = "./catalog/combined_l1_traceability_matrix.csv",

    [Parameter(Mandatory = $false)]
    [string]$OutputCsv = "./catalog/policy_validation_report.csv"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path $InputCsv)) {
    throw "Traceability CSV not found at '$InputCsv'. Run scripts/merge_all_benchmarks.py first."
}

$rows = @(Import-Csv -Path $InputCsv)
Write-Host "Loaded $($rows.Count) rows from $InputCsv" -ForegroundColor Cyan

Write-Host "Fetching Azure Built-in Policy definitions (single batch call)..." -ForegroundColor Cyan
$builtinByGuid = @{}
try {
    $allBuiltins = Get-AzPolicyDefinition -Builtin -ErrorAction Stop
    foreach ($b in $allBuiltins) {
        $bGuid = if ($b.PSObject.Properties.Name -contains "Name" -and $b.Name) {
            $b.Name.ToLower()
        } else {
            (($b.PolicyDefinitionId -split "/")[-1]).ToLower()
        }
        $builtinByGuid[$bGuid] = $b
    }
    Write-Host "Cached $($builtinByGuid.Count) built-in policy definitions." -ForegroundColor Cyan
}
catch {
    Write-Warning "Batch fetch failed ($($_.Exception.Message)). Falling back to per-policy lookup."
}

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

    $policyIds = $row.Policy_IDs -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    foreach ($policyId in $policyIds) {
        try {
            $lookupKey = $policyId.ToLower()
            $def = if ($builtinByGuid.ContainsKey($lookupKey)) {
                $builtinByGuid[$lookupKey]
            } else {
                Get-AzPolicyDefinition -Id "/providers/Microsoft.Authorization/policyDefinitions/$policyId" -ErrorAction Stop
            }

            $props = if (($def.PSObject.Properties.Name -contains "Properties") -and $def.Properties) { $def.Properties } else { $def }

            $isDeprecated = $false
            if (($props.PSObject.Properties.Name -contains "Metadata") -and $props.Metadata) {
                if ($props.Metadata.PSObject.Properties.Name -contains "deprecated") {
                    $isDeprecated = [bool]$props.Metadata.deprecated
                }
            }

            $paramsObj = if ($props.PSObject.Properties.Name -contains "Parameters") { $props.Parameters } else { $null }
            $effectParam = if ($paramsObj -and ($paramsObj.PSObject.Properties.Name -contains "effect")) { $paramsObj.effect } else { $null }

            $hasAllowedEffects = $effectParam -and ($effectParam.PSObject.Properties.Name -contains "allowedValues") -and $effectParam.allowedValues
            $allowedEffects = if ($hasAllowedEffects) {
                ($effectParam.allowedValues -join ", ")
            } else {
                "Fixed / No effect param"
            }

            $auditSupported = if ($hasAllowedEffects) {
                ($effectParam.allowedValues -contains "Audit") -or ($effectParam.allowedValues -contains "AuditIfNotExists")
            } else {
                $true
            }

            $otherParams = @()
            if ($paramsObj) {
                $otherParams = $paramsObj.PSObject.Properties.Name | Where-Object { $_ -ne "effect" }
            }

            $results.Add([pscustomobject]@{
                CIS_ID          = $row.CIS_Recommendation_ID
                Policy_ID       = $policyId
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
                Policy_ID       = $policyId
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
Write-Host "Validation report written to $OutputCsv ($($results.Count) rows)" -ForegroundColor Green
$results | Where-Object {
    $_.Status -notin @("VALID", "Non_Policy_Control", "Custom_Policy_Candidate_Or_Lookup", "Needs_Lookup_Or_NonPolicy")
} | Format-Table -AutoSize
