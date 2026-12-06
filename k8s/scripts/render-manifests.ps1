<#
.SYNOPSIS
    Render toàn bộ Kubernetes manifests trong k8s/ bằng cách điền các placeholder thật
    ra thư mục tạm (mặc định artifacts/rendered-k8s/ — đã nằm trong .gitignore).

.EXAMPLE
    # Bước đầu (Ngày 4): chỉ điền ProjectId để apply cluster/ và platform/
    .\k8s\scripts\render-manifests.ps1 -ProjectId "my-gcp-project"

.EXAMPLE
    # Đầy đủ (Ngày 4-5): điền ProjectId, 2 Image Digest từ Thái, và tự động lấy IP K8s API
    .\k8s\scripts\render-manifests.ps1 `
      -ProjectId "my-gcp-project" `
      -WebImageDigest "asia-southeast1-docker.pkg.dev/my-gcp-project/vleague-images/web@sha256:..." `
      -ApiImageDigest "asia-southeast1-docker.pkg.dev/my-gcp-project/vleague-images/api@sha256:..." `
      -AutoDetectK8sApiIp
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ProjectId,

    [string]$WebImageDigest = "",

    [string]$ApiImageDigest = "",

    [string]$K8sApiEndpointIp = "",

    [switch]$AutoDetectK8sApiIp,

    [string]$SourceDir = "k8s",

    [string]$OutputDir = "artifacts/rendered-k8s"
)

$ErrorActionPreference = "Stop"

if ($WebImageDigest -ne "" -and $WebImageDigest -notmatch "@sha256:[0-9a-fA-F]{64}$") {
    throw "WebImageDigest phải ghim theo digest bất biến dạng '<repo>/web@sha256:<64-hex>'. Giá trị nhận được: $WebImageDigest"
}

if ($ApiImageDigest -ne "" -and $ApiImageDigest -notmatch "@sha256:[0-9a-fA-F]{64}$") {
    throw "ApiImageDigest phải ghim theo digest bất biến dạng '<repo>/api@sha256:<64-hex>'. Giá trị nhận được: $ApiImageDigest"
}

if ($AutoDetectK8sApiIp -and $K8sApiEndpointIp -eq "") {
    Write-Host "==> Đang tự động lấy IP endpoint của Kubernetes API Server từ cụm hiện hành..." -ForegroundColor Cyan
    $detectedIp = (kubectl get endpoints kubernetes -n default -o jsonpath="{.subsets[0].addresses[0].ip}" 2>$null).Trim()
    if (-not $detectedIp) {
        throw "Không thể lấy IP K8s API endpoint qua kubectl. Hãy kiểm tra kubeconfig hoặc truyền thủ công -K8sApiEndpointIp."
    }
    $K8sApiEndpointIp = $detectedIp
    Write-Host "    Đã phát hiện K8s API Endpoint IP: $K8sApiEndpointIp" -ForegroundColor Green
}

if ($K8sApiEndpointIp -ne "" -and $K8sApiEndpointIp -notmatch "^(\d{1,3}\.){3}\d{1,3}$") {
    throw "K8sApiEndpointIp không phải địa chỉ IPv4 hợp lệ: $K8sApiEndpointIp"
}

$repoRoot = (Get-Location).Path
$sourcePath = Join-Path $repoRoot $SourceDir
$outputPath = Join-Path $repoRoot $OutputDir

if (-not (Test-Path $sourcePath)) {
    throw "Không tìm thấy thư mục nguồn '$sourcePath'. Hãy chạy script từ thư mục gốc repository."
}

if (Test-Path $outputPath) {
    Remove-Item -Path $outputPath -Recurse -Force
}
New-Item -ItemType Directory -Path $outputPath -Force | Out-Null

$layers = @("cluster", "addons", "platform", "workloads")
foreach ($layer in $layers) {
    $srcLayer = Join-Path $sourcePath $layer
    if (Test-Path $srcLayer) {
        Copy-Item -Path $srcLayer -Destination (Join-Path $outputPath $layer) -Recurse -Force
    }
}

$replacements = [ordered]@{
    "REPLACE_WITH_PROJECT_ID"          = $ProjectId
    "REPLACE_WITH_WEB_IMAGE_DIGEST"    = $WebImageDigest
    "REPLACE_WITH_API_IMAGE_DIGEST"    = $ApiImageDigest
    "REPLACE_WITH_K8S_API_ENDPOINT_IP" = $K8sApiEndpointIp
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$yamlFiles = Get-ChildItem -Path $outputPath -Recurse -Filter "*.yaml"
$replacedCounts = @{}
foreach ($k in $replacements.Keys) { $replacedCounts[$k] = 0 }

foreach ($file in $yamlFiles) {
    $content = [System.IO.File]::ReadAllText($file.FullName, $utf8NoBom)
    $updated = $content
    foreach ($key in $replacements.Keys) {
        $val = $replacements[$key]
        if ($val -ne "" -and $updated.Contains($key)) {
            $occurrences = ([regex]::Matches($updated, [regex]::Escape($key))).Count
            $updated = $updated.Replace($key, $val)
            $replacedCounts[$key] += $occurrences
        }
    }
    if ($updated -ne $content) {
        [System.IO.File]::WriteAllText($file.FullName, $updated, $utf8NoBom)
    }
}

Write-Host ""
Write-Host "=== KẾT QUẢ RENDER MANIFESTS ($OutputDir) ===" -ForegroundColor Green
foreach ($key in $replacements.Keys) {
    $status = if ($replacements[$key] -ne "") { "Đã thay $($replacedCounts[$key]) vị trí" } else { "Chưa truyền (giữ nguyên placeholder)" }
    Write-Host ("  - {0,-34} : {1}" -f $key, $status)
}

$remainingAll = Get-ChildItem -Path $outputPath -Recurse -Filter "*.yaml" | Select-String -Pattern "REPLACE_WITH_"
if ($remainingAll) {
    Write-Host ""
    Write-Host "LƯU Ý: Các file sau vẫn còn placeholder chưa điền (không apply cho đến khi điền đủ):" -ForegroundColor Yellow
    $remainingAll | ForEach-Object {
        $rel = $_.Path.Replace($outputPath + "\", "")
        Write-Host ("  - {0}:{1} -> {2}" -f $rel, $_.LineNumber, $_.Line.Trim()) -ForegroundColor Yellow
    }
} else {
    Write-Host ""
    Write-Host "HOÀN TẤT: Không còn placeholder REPLACE_WITH_* nào trong $OutputDir!" -ForegroundColor Green
}

Write-Host ""
Write-Host "Thư mục đầu ra '$OutputDir' nằm trong .gitignore (an toàn, không commit lên Git)." -ForegroundColor Cyan
