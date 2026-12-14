<#
.SYNOPSIS
    Phase 2: Exports Non-Compliant Azure Policy findings for the Platform Management Group
    via Azure Resource Graph and joins them with CIS Traceability IDs for GAP triage.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ManagementGroupId,

    [Parameter(Mandatory = $false)]
    [string]$AssignmentName = "cis-l1-audit-platform",

    [Parameter(Mandatory = $false)]
    [string]$TraceabilityCsv = "./catalog/combined_l1_traceability_matrix.csv",

    [Parameter(Mandatory = $false)]
    [string]$OutputCsv = "./exports/platform_gap_analysis.csv"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$outDir = Split-Path -Path $OutputCsv -Parent
if ($outDir -and -not (Test-Path $outDir)) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
}

# Build lookup from Policy_ID -> CIS metadata
$traceLookup = @{}
if (Test-Path $TraceabilityCsv) {
    foreach ($row in (Import-Csv -Path $TraceabilityCsv)) {
        if (-not [string]::IsNullOrWhiteSpace($row.Policy_IDs)) {
            foreach ($policyGuid in ($row.Policy_IDs -split ";" | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })) {
                if (-not $traceLookup.ContainsKey($policyGuid)) {
                    $traceLookup[$policyGuid] = [System.Collections.Generic.List[object]]::new()
                }
                $traceLookup[$policyGuid].Add($row)
            }
        }
    }
}

$kql = @"
policyresources
| where type == 'microsoft.policyinsights/policystates'
| where properties.complianceState == 'NonCompliant'
| where properties.policyAssignmentName == '$AssignmentName'
| extend
    policyDefId = tolower(tostring(properties.policyDefinitionId)),
    policyDefRefId = tostring(properties.policyDefinitionReferenceId),
    resourceId = tostring(properties.resourceId),
    resourceType = tostring(properties.resourceType),
    resourceGroup = tostring(properties.resourceGroup),
    subscriptionId = tostring(properties.subscriptionId),
    policyEffect = tostring(properties.policyDefinitionAction)
| project
    subscriptionId,
    resourceGroup,
    resourceType,
    resourceId,
    policyDefRefId,
    policyDefId,
    policyEffect
"@

Write-Host "Querying Azure Resource Graph for assignment '$AssignmentName' under MG '$ManagementGroupId'..." -ForegroundColor Cyan

$allFindings = [System.Collections.Generic.List[object]]::new()
$skipToken = $null
do {
    $params = @{
        Query           = $kql
        ManagementGroup = $ManagementGroupId
        First           = 1000
    }
    if ($skipToken) {
        $params["SkipToken"] = $skipToken
    }

    $page = Search-AzGraph @params
    foreach ($item in $page) {
        $guid = ($item.policyDefId -split "/")[-1]
        $cisMatches = if ($traceLookup.ContainsKey($guid)) { $traceLookup[$guid] } else { @() }
        $cisIds = ($cisMatches | ForEach-Object { $_.CIS_Recommendation_ID } | Select-Object -Unique) -join "; "
        $serviceArea = ($cisMatches | ForEach-Object { $_.Platform_Service_Area } | Select-Object -Unique) -join "; "

        $allFindings.Add([pscustomobject]@{
            Subscription_ID      = $item.subscriptionId
            Resource_Group       = $item.resourceGroup
            Resource_Type        = $item.resourceType
            Resource_ID          = $item.resourceId
            Policy_Ref_ID        = $item.policyDefRefId
            Policy_GUID          = $guid
            Policy_Effect        = $item.policyEffect
            CIS_IDs              = $cisIds
            Platform_Domain      = $serviceArea
            # Columns populated during Phase 2 multi-team GAP triage workshops:
            GAP_Classification   = "" # Genuine configuration gap | Policy/configuration issue | False positive | Not applicable | Architectural exception
            Remediation_Required = "" # Yes | No
            Priority             = "" # High | Medium | Low
            IaC_Module_Default   = "" # Yes (Phase 4) | No
            Assigned_Owner       = ""
            Triage_Notes         = ""
        })
    }
    $skipToken = $page.SkipToken
} while ($skipToken)

$allFindings | Export-Csv -Path $OutputCsv -NoTypeInformation -Encoding UTF8
Write-Host "Exported $($allFindings.Count) non-compliant findings to $OutputCsv" -ForegroundColor Green
