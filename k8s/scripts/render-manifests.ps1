<#
.SYNOPSIS
    Render Kustomize manifests for each VLeague deployment stage. This script only writes local files.
.EXAMPLE
    .\k8s\scripts\render-manifests.ps1 -ProjectId cis-gke-vleague-lab
.EXAMPLE
    .\k8s\scripts\render-manifests.ps1 -ProjectId cis-gke-vleague-lab `
      -WebImageDigest '<web-repository>@sha256:<64-hex>' `
      -ApiImageDigest '<api-repository>@sha256:<64-hex>' -AutoDetectK8sApiIp
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('^[a-z][a-z0-9-]{4,28}[a-z0-9]$')]
    [string]$ProjectId,
    [string]$WebImageDigest = '',
    [string]$ApiImageDigest = '',
    [string]$K8sApiEndpointIp = '',
    [switch]$AutoDetectK8sApiIp,
    [string]$SourceDir = 'k8s',
    [string]$OutputDir = 'artifacts/rendered-k8s'
)

$ErrorActionPreference = 'Stop'

if ([bool]$WebImageDigest -ne [bool]$ApiImageDigest) {
    throw 'Provide both -WebImageDigest and -ApiImageDigest to render the workload stages.'
}

$replacements = [ordered]@{ REPLACE_WITH_PROJECT_ID = $ProjectId }
foreach ($image in @(@{ Name = 'WEB'; Reference = $WebImageDigest }, @{ Name = 'API'; Reference = $ApiImageDigest })) {
    if ($image.Reference) {
        if ($image.Reference -cnotmatch '^(?<repository>[a-z0-9][a-z0-9._/-]*(?::[0-9]+/[a-z0-9._/-]+)?)@(?<digest>sha256:[a-f0-9]{64})$') {
            throw "$($image.Name) image must use repository@sha256:<64 lowercase hex digits>."
        }
        $replacements["REPLACE_WITH_$($image.Name)_IMAGE_REPOSITORY"] = $Matches.repository
        $replacements["REPLACE_WITH_$($image.Name)_IMAGE_SHA"] = $Matches.digest
    }
}

if ($AutoDetectK8sApiIp -and -not $K8sApiEndpointIp) {
    $response = kubectl get endpointslices -n default -l kubernetes.io/service-name=kubernetes -o json
    if ($LASTEXITCODE -ne 0) {
        throw 'Kubernetes API EndpointSlice lookup failed. Check your context or pass -K8sApiEndpointIp.'
    }
    $slices = ($response | ConvertFrom-Json).items | Where-Object addressType -eq 'IPv4'
    $addresses = @($slices | ForEach-Object { $_.endpoints.addresses } | Where-Object { $_ } | Sort-Object -Unique)
    if ($addresses.Count -ne 1) {
        throw 'Expected one IPv4 Kubernetes API endpoint. Inspect the cluster and pass -K8sApiEndpointIp explicitly.'
    }
    $K8sApiEndpointIp = $addresses[0]
}

if ($K8sApiEndpointIp) {
    [ipaddress]$parsedIp = $null
    if (-not [ipaddress]::TryParse($K8sApiEndpointIp, [ref]$parsedIp) -or
        $parsedIp.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork -or
        $parsedIp.ToString() -ne $K8sApiEndpointIp) {
        throw '-K8sApiEndpointIp must be an IPv4 address in dotted-decimal notation.'
    }
    $replacements['REPLACE_WITH_K8S_API_ENDPOINT_IP'] = $K8sApiEndpointIp
}

$stages = [ordered]@{
    'cluster.yaml'            = 'cluster'
    'namespace.yaml'          = 'platform/namespace'
    'external-secrets.yaml'   = 'platform/external-secrets'
    'database.yaml'           = 'platform/database'
}
if ($WebImageDigest) {
    $stages['baseline.yaml'] = 'workloads/baseline'
    $stages['wave1.yaml'] = 'workloads/hardened/wave1-identity-secrets'
    $stages['wave2.yaml'] = 'workloads/hardened/wave2-pod-security'
    $stages['pod-security.yaml'] = 'platform/pod-security'
}
if ($K8sApiEndpointIp) {
    $stages['wave3-allow.yaml'] = 'workloads/hardened/wave3-network-policies/allow'
    $stages['wave3-default-deny.yaml'] = 'workloads/hardened/wave3-network-policies/default-deny'
}

$sourcePath = (Resolve-Path -LiteralPath $SourceDir).Path
$outputPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDir)
$sourcePrefix = $sourcePath.TrimEnd([char[]]@('/', '\')) + [IO.Path]::DirectorySeparatorChar
if ($outputPath -eq $sourcePath -or $outputPath.StartsWith($sourcePrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Render into an output directory outside the source manifest tree.'
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$outputParent = Split-Path -Parent $outputPath
[void](New-Item -ItemType Directory -Path $outputParent -Force)
$tempRoot = (Resolve-Path -LiteralPath $outputParent).Path
$tempPath = Join-Path $tempRoot ('vleague-kustomize-' + [guid]::NewGuid().ToString())
[void](New-Item -ItemType Directory -Path $tempPath)
try {
    foreach ($layer in @('cluster', 'platform', 'workloads')) {
        Copy-Item -LiteralPath (Join-Path $sourcePath $layer) -Destination $tempPath -Recurse
    }
    foreach ($file in Get-ChildItem -LiteralPath $tempPath -Recurse -Filter '*.yaml') {
        $content = [IO.File]::ReadAllText($file.FullName)
        foreach ($key in $replacements.Keys) {
            $content = $content.Replace($key, $replacements[$key])
        }
        [IO.File]::WriteAllText($file.FullName, $content, $utf8NoBom)
    }

    $rendered = [ordered]@{}
    foreach ($stage in $stages.Keys) {
        $lines = kubectl kustomize (Join-Path $tempPath $stages[$stage])
        if ($LASTEXITCODE -ne 0 -or -not $lines) {
            throw "Kustomize build failed for $($stages[$stage])."
        }
        $manifest = $lines -join "`n"
        if ($manifest -match 'REPLACE_WITH_[A-Z0-9_]+') {
            throw "Unresolved placeholder '$($Matches[0])' in $stage."
        }
        $rendered[$stage] = $manifest + "`n"
    }

    $optionalFiles = @(
        'baseline.yaml', 'wave1.yaml', 'wave2.yaml', 'pod-security.yaml',
        'wave3-allow.yaml', 'wave3-default-deny.yaml'
    )
    $existing = @(Get-ChildItem -LiteralPath $outputPath -File -Filter '*.yaml' -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -in $optionalFiles -and -not $stages.Contains($_.Name) })
    if ($existing) {
        throw 'Output contains files from a fuller render. Provide the same inputs or use another -OutputDir.'
    }

    [void](New-Item -ItemType Directory -Path $outputPath -Force)
    foreach ($stage in $rendered.Keys) {
        [IO.File]::WriteAllText((Join-Path $outputPath $stage), $rendered[$stage], $utf8NoBom)
        Write-Output (Join-Path $outputPath $stage)
    }
} finally {
    if ((Resolve-Path -LiteralPath $tempPath).Path -eq $tempPath) {
        Remove-Item -LiteralPath $tempPath -Recurse -Force
    }
}
