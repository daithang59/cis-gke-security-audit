<#
.SYNOPSIS
    Thu thập tự động toàn bộ log bằng chứng hạ tầng/ứng dụng (đã tách khỏi bí mật)
    vào thư mục evidence/thang/<phase>-<timestamp>/ (đã nằm trong .gitignore).

.EXAMPLE
    .\k8s\scripts\collect-evidence.ps1 -ProjectId "my-gcp-project" -Phase before
    .\k8s\scripts\collect-evidence.ps1 -ProjectId "my-gcp-project" -Phase after
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ProjectId,

    [ValidateSet("before", "after")]
    [string]$Phase = "after",

    [string]$ClusterName = "vleague-gke-standard",

    [string]$Region = "asia-southeast1",

    [string]$Zone = "asia-southeast1-a",

    [string]$Namespace = "vleague",

    [string]$Domain = "tnvhoang.id.vn",

    [string]$OutRoot = "evidence/thang"
)

$ErrorActionPreference = "Continue"

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$outDir = Join-Path (Get-Location).Path (Join-Path $OutRoot "$Phase-$stamp")
New-Item -ItemType Directory -Path $outDir -Force | Out-Null

function Save-Output {
    param([string]$FileName, [string]$Content)
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText((Join-Path $outDir $FileName), $Content, $utf8NoBom)
    Write-Host "  [+] Đã lưu $FileName" -ForegroundColor Green
}

Write-Host "==> Thu thập bằng chứng giai đoạn '$Phase' vào: $outDir" -ForegroundColor Cyan

# 00. Metadata & pinned image digests
$webImg = (kubectl get deploy vleague-web -n $Namespace -o jsonpath="{.spec.template.spec.containers[0].image}" 2>&1 | Out-String).Trim()
$apiImg = (kubectl get deploy vleague-api -n $Namespace -o jsonpath="{.spec.template.spec.containers[0].image}" 2>&1 | Out-String).Trim()
$ctx = (kubectl config current-context 2>&1 | Out-String).Trim()
$meta = @"
Timestamp (Local): $(Get-Date -Format "o")
Phase: $Phase
Project ID: $ProjectId
Cluster: $ClusterName ($Zone)
Namespace: $Namespace
Domain: https://$Domain
Kube Context: $ctx
Web Image: $webImg
API Image: $apiImg
"@
Save-Output "00-metadata.txt" $meta

# 01. Dataplane V2 & Workload Identity (CIS 4.3.1, 4.4.2)
$clusterYaml = (gcloud container clusters describe $ClusterName --project $ProjectId --zone $Zone `
    --format="yaml(name,location,status,networkConfig.datapathProvider,workloadIdentityConfig,privateClusterConfig.enablePrivateNodes,masterAuthorizedNetworksConfig)" 2>&1 | Out-String)
Save-Output "01-cluster-dataplane-wif.yaml" $clusterYaml

# 02. Artifact Registry & Container Scanning API (CIS 5.1.1)
$arOut = @"
=== Enabled Container Scanning API ===
$(gcloud services list --project $ProjectId --enabled --filter="name:containerscanning.googleapis.com" 2>&1 | Out-String)
=== Artifact Registry Images (vleague-images) ===
$(gcloud artifacts docker images list "$Region-docker.pkg.dev/$ProjectId/vleague-images" --project $ProjectId --include-tags 2>&1 | Out-String)
"@
Save-Output "02-artifact-registry-scanning.txt" $arOut

# 03. CMEK End-to-End Chain (CIS 5.9.1)
$volHandle = (kubectl get pv -o jsonpath="{.items[?(@.spec.claimRef.namespace=='$Namespace')].spec.csi.volumeHandle}" 2>$null)
$diskInfo = "Không tìm thấy PV thuộc namespace $Namespace"
if ($volHandle) {
    $diskName = $volHandle.Split("/")[-1].Trim()
    $diskInfo = (gcloud compute disks describe $diskName --project $ProjectId --zone $Zone `
        --format="yaml(name,zone,status,type,sizeGb,diskEncryptionKey.kmsKeyName)" 2>&1 | Out-String)
}
$cmekOut = @"
=== StorageClass pd-cmek ===
$(kubectl get sc pd-cmek -o yaml 2>&1 | Out-String)
=== PVC & PV ($Namespace) ===
$(kubectl get pvc -n $Namespace -o wide 2>&1 | Out-String)
$(kubectl get pv -o wide 2>&1 | Out-String)
=== GCE Persistent Disk KMS Key ===
$diskInfo
"@
Save-Output "03-cmek-chain.txt" $cmekOut

# 04. ESO Sync & Secret Mount Metadata (KHÔNG dump nội dung Secret!) (CIS 4.4.1, 4.4.2)
$esoOut = @"
=== SecretStore & ExternalSecret ===
$(kubectl get secretstore,externalsecret -n $Namespace -o wide 2>&1 | Out-String)
=== API Deployment Volumes & VolumeMounts ===
$(kubectl get deploy vleague-api -n $Namespace -o jsonpath="{.spec.template.spec.volumes}" 2>&1 | Out-String)
$(kubectl get deploy vleague-api -n $Namespace -o jsonpath="{.spec.template.spec.containers[0].volumeMounts}" 2>&1 | Out-String)
=== API Deployment Env Keys Only ===
$(kubectl get deploy vleague-api -n $Namespace -o jsonpath="{range .spec.template.spec.containers[0].env[*]}{.name} (secretKeyRef={.valueFrom.secretKeyRef.name}){'\n'}{end}" 2>&1 | Out-String)
"@
Save-Output "04-eso-and-secret-mounts.txt" $esoOut

# 05. Identity, PSS Labels & SecurityContext (CIS 4.1.4, 4.1.5, 4.2.1, 4.6.3, 4.6.4)
$idOut = @"
=== Namespace Labels ===
$(kubectl get ns $Namespace --show-labels 2>&1 | Out-String)
=== ServiceAccounts ===
$(kubectl get sa -n $Namespace -o yaml 2>&1 | Out-String)
=== Pods Overview ===
$(kubectl get pods -n $Namespace -o wide 2>&1 | Out-String)
=== Effective Pod Security & ServiceAccount Fields ===
$(kubectl get pods -n $Namespace -o custom-columns="NAME:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken,POD_NONROOT:.spec.securityContext.runAsNonRoot,POD_SECCOMP:.spec.securityContext.seccompProfile.type" 2>&1 | Out-String)
"@
Save-Output "05-identity-pss-securitycontext.txt" $idOut

# 06. CloudNativePG Health & Internal Service
$cnpgOut = @"
=== CNPG Cluster ===
$(kubectl get cluster -n $Namespace -o wide 2>&1 | Out-String)
=== Services in $Namespace ===
$(kubectl get svc -n $Namespace -o wide 2>&1 | Out-String)
"@
Save-Output "06-cnpg-database-health.txt" $cnpgOut

# 07. NetworkPolicies (CIS 4.3.2)
$netpolOut = @"
=== NetworkPolicies Overview ===
$(kubectl get networkpolicy -n $Namespace -o wide 2>&1 | Out-String)
=== NetworkPolicies YAML ===
$(kubectl get networkpolicy -n $Namespace -o yaml 2>&1 | Out-String)
"@
Save-Output "07-networkpolicies.txt" $netpolOut

# 08. Application HTTP Health Checks
$httpOut = @"
=== HEAD https://$Domain ===
$(curl.exe -sSI --max-time 15 "https://$Domain" 2>&1 | Out-String)
=== GET https://$Domain/api/health/live ===
$(curl.exe -sS -i --max-time 15 "https://$Domain/api/health/live" 2>&1 | Out-String)
=== GET https://$Domain/api/health/ready ===
$(curl.exe -sS -i --max-time 15 "https://$Domain/api/health/ready" 2>&1 | Out-String)
"@
Save-Output "08-app-health-http.txt" $httpOut

# Quét an toàn rò rỉ bí mật trong các file bằng chứng vừa xuất
Write-Host ""
Write-Host "==> Quét kiểm tra rò rỉ bí mật trong thư mục bằng chứng..." -ForegroundColor Cyan
$secretPatterns = "BEGIN PRIVATE KEY|BEGIN RSA PRIVATE KEY|postgresql://[^ ]+:[^ ]+@|Bearer [A-Za-z0-9._-]+|eyJ[A-Za-z0-9_-]{15,}"
$leaks = Get-ChildItem -Path $outDir -File | Select-String -Pattern $secretPatterns
if ($leaks) {
    Write-Host "CẢNH BÁO: Phát hiện chuỗi nghi ngờ nhạy cảm — HÃY RÀ SOÁT & XÓA TRƯỚC KHI CHIA SẺ:" -ForegroundColor Red
    $leaks | ForEach-Object { Write-Host ("  ! {0}:{1}" -f $_.Filename, $_.LineNumber) -ForegroundColor Red }
} else {
    Write-Host "OK: Không phát hiện mẫu khóa bí mật/token trong các file vừa thu thập." -ForegroundColor Green
}

Write-Host ""
Write-Host "Hoàn tất thu thập bằng chứng tại: $outDir" -ForegroundColor Green
