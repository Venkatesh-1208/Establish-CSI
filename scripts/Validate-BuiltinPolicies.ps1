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

function Get-SafePropNames {
    param($Obj)
    if ($null -eq $Obj) { return @() }
    if ($Obj -is [System.Collections.IDictionary]) {
        return @($Obj.Keys | ForEach-Object { [string]$_ })
    }
    return @($Obj.PSObject.Properties | ForEach-Object { $_.Name })
}

function Get-SafePropValue {
    param($Obj, [string]$PropName)
    if ($null -eq $Obj) { return $null }
    if ($Obj -is [System.Collections.IDictionary]) {
        foreach ($k in $Obj.Keys) {
            if ([string]$k -ieq $PropName) { return $Obj[$k] }
        }
        return $null
    }
    $prop = $Obj.PSObject.Properties | Where-Object { $_.Name -ieq $PropName } | Select-Object -First 1
    if ($prop) { return $prop.Value }
    return $null
}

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
        $bName = Get-SafePropValue -Obj $b -PropName "Name"
        $bId = Get-SafePropValue -Obj $b -PropName "PolicyDefinitionId"
        $bGuid = if ($bName) {
            [string]$bName
        } elseif ($bId) {
            ([string]$bId -split "/")[-1]
        } else {
            ""
        }
        if ($bGuid) {
            $builtinByGuid[$bGuid.ToLower()] = $b
        }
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

            $nestedProps = Get-SafePropValue -Obj $def -PropName "Properties"
            $props = if ($nestedProps) { $nestedProps } else { $def }

            $displayName = [string](Get-SafePropValue -Obj $props -PropName "DisplayName")
            $metadata = Get-SafePropValue -Obj $props -PropName "Metadata"
            $isDeprecated = [bool](Get-SafePropValue -Obj $metadata -PropName "deprecated")

            $paramsObj = Get-SafePropValue -Obj $props -PropName "Parameters"
            $effectParam = Get-SafePropValue -Obj $paramsObj -PropName "effect"
            $allowedValues = Get-SafePropValue -Obj $effectParam -PropName "allowedValues"

            $hasAllowedEffects = ($null -ne $allowedValues) -and (@($allowedValues).Count -gt 0)
            $allowedEffects = if ($hasAllowedEffects) {
                (@($allowedValues) -join ", ")
            } else {
                "Fixed / No effect param"
            }

            $auditSupported = if ($hasAllowedEffects) {
                (@($allowedValues) -contains "Audit") -or (@($allowedValues) -contains "AuditIfNotExists")
            } else {
                $true
            }

            $otherParams = @(Get-SafePropNames -Obj $paramsObj | Where-Object { $_ -ine "effect" })

            $results.Add([pscustomobject]@{
                CIS_ID          = $row.CIS_Recommendation_ID
                Policy_ID       = $policyId
                Azure_Name      = $displayName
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
                Status          = "NOT_FOUND_IN_AZURE ($($_.Exception.Message))"
            })
        }
    }
}

$results | Export-Csv -Path $OutputCsv -NoTypeInformation -Encoding UTF8
Write-Host "Validation report written to $OutputCsv ($($results.Count) rows)" -ForegroundColor Green
$results | Where-Object {
    $_.Status -notin @("VALID", "Non_Policy_Control", "Custom_Policy_Candidate_Or_Lookup", "Needs_Lookup_Or_NonPolicy")
} | Format-Table -AutoSize
