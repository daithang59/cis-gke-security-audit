<#
.SYNOPSIS
    Dọn dẹp toàn bộ hạ tầng lab theo đúng thứ tự ngược vào Ngày 7 để tránh sót
    Persistent Disk, Load Balancer hoặc Static IP phát sinh chi phí trên GCP.

.NOTES
    CHỈ CHẠY SAU KHI CẢ 3 THÀNH VIÊN (THẮNG, HOÀNG, THÁI) ĐÃ XÁC NHẬN ĐỦ 100% BẰNG CHỨNG NGOẠI TUYẾN!

.EXAMPLE
    .\k8s\scripts\teardown-lab.ps1 -ProjectId "my-gcp-project"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ProjectId,

    [string]$RenderedDir = "artifacts/rendered-k8s",

    [string]$Namespace = "vleague",

    [switch]$SkipK8sCleanup,

    [switch]$SkipTerraformDestroy,

    [switch]$DestroyBootstrap
)

$ErrorActionPreference = "Continue"

Write-Host "==================================================================" -ForegroundColor Red
Write-Host " CẢNH BÁO: BẠN SẮP XÓA TOÀN BỘ CỤM GKE & HẠ TẦNG LAB VLEAGUE!" -ForegroundColor Red
Write-Host " Project ID : $ProjectId" -ForegroundColor Yellow
Write-Host " Hãy chắc chắn cả Thắng, Hoàng, Thái đã lưu đủ 100% bằng chứng!" -ForegroundColor Yellow
Write-Host "==================================================================" -ForegroundColor Red

$confirm = Read-Host "Gõ chính xác 'DESTROY-VLEAGUE-LAB' để tiếp tục (hoặc Enter để hủy)"
if ($confirm -ne "DESTROY-VLEAGUE-LAB") {
    Write-Host "Đã hủy thao tác dọn hạ tầng. Không có tài nguyên nào bị xóa." -ForegroundColor Green
    exit 0
}

# Bước 1: Gỡ tài nguyên Kubernetes theo thứ tự ngược để GCP tự thu hồi Disk & LoadBalancer
if (-not $SkipK8sCleanup) {
    Write-Host ""
    Write-Host "==> [1/4] Xóa Workloads, Platform & PVC trong namespace '$Namespace'..." -ForegroundColor Cyan

    $cleanupStages = [ordered]@{
        'wave3-default-deny.yaml' = 'k8s/workloads/hardened/wave3-network-policies/default-deny'
        'wave3-allow.yaml' = 'k8s/workloads/hardened/wave3-network-policies/allow'
        'wave2.yaml' = 'k8s/workloads/hardened/wave2-pod-security'
        'database.yaml' = 'k8s/platform/database'
        'external-secrets.yaml' = 'k8s/platform/external-secrets'
    }
    foreach ($stage in $cleanupStages.Keys) {
        $renderedFile = Join-Path $RenderedDir $stage
        if (Test-Path -LiteralPath $renderedFile -PathType Leaf) {
            kubectl delete -f $renderedFile --ignore-not-found
        } else {
            kubectl delete -k $cleanupStages[$stage] --ignore-not-found
        }
    }
    kubectl delete pvc --all -n $Namespace --ignore-not-found
    kubectl delete -k k8s/platform/namespace --ignore-not-found

    Write-Host "==> [2/4] Gỡ Helm Addons (Traefik, ESO, CNPG)..." -ForegroundColor Cyan
    helm uninstall traefik -n traefik 2>$null
    helm uninstall external-secrets -n external-secrets 2>$null
    helm uninstall cnpg -n cnpg-system 2>$null

    Write-Host "==> Đợi tối đa 120 giây cho GCP thu hồi LoadBalancer & PersistentVolume..." -ForegroundColor Cyan
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
        $lbs = (kubectl get svc -A -o jsonpath="{range .items[?(@.spec.type=='LoadBalancer')]}{.metadata.namespace}/{.metadata.name} {end}" 2>$null).Trim()
        $pvs = (kubectl get pv -o jsonpath="{.items[*].metadata.name}" 2>$null).Trim()
        if (-not $lbs -and -not $pvs) {
            Write-Host "    Đã giải phóng toàn bộ LoadBalancer và PersistentVolume!" -ForegroundColor Green
            break
        }
        Write-Host "    Đang chờ giải phóng... LB=[$lbs] PV=[$pvs]" -ForegroundColor Yellow
        Start-Sleep -Seconds 10
    }
}

# Bước 2: Terraform Destroy ngược thứ tự (standard -> shared -> [optional bootstrap])
if (-not $SkipTerraformDestroy) {
    Write-Host ""
    Write-Host "==> [3/4] Chạy terraform destroy: standard -> shared..." -ForegroundColor Cyan

    terraform -chdir=terraform/standard destroy -auto-approve
    if ($LASTEXITCODE -ne 0) {
        Write-Host "LỖI khi destroy terraform/standard! Hãy kiểm tra lỗi trên trước khi destroy shared." -ForegroundColor Red
        exit $LASTEXITCODE
    }

    terraform -chdir=terraform/shared destroy -auto-approve
    if ($LASTEXITCODE -ne 0) {
        Write-Host "LỖI khi destroy terraform/shared!" -ForegroundColor Red
        exit $LASTEXITCODE
    }

    if ($DestroyBootstrap) {
        Write-Host "==> Destroy terraform/bootstrap (GCS state bucket) theo cờ -DestroyBootstrap..." -ForegroundColor Yellow
        terraform -chdir=terraform/bootstrap destroy -auto-approve
    }
}

# Bước 3: Kiểm tra 5 mục hay sót chi phí trên GCP
Write-Host ""
Write-Host "==> [4/4] Kiểm tra tài nguyên còn sót có thể phát sinh phí trên Project '$ProjectId'..." -ForegroundColor Cyan

$checks = [ordered]@{
    "GKE Clusters"          = { gcloud container clusters list --project $ProjectId --format="value(name)" 2>$null }
    "Compute Disks"         = { gcloud compute disks list --project $ProjectId --format="value(name)" 2>$null }
    "Compute Snapshots"     = { gcloud compute snapshots list --project $ProjectId --format="value(name)" 2>$null }
    "Static External IPs"   = { gcloud compute addresses list --project $ProjectId --format="value(name)" 2>$null }
    "Load Balancer Rules"   = { gcloud compute forwarding-rules list --project $ProjectId --format="value(name)" 2>$null }
}

foreach ($label in $checks.Keys) {
    $res = (& $checks[$label] | Out-String).Trim()
    if (-not $res) {
        Write-Host ("  [SẠCH] {0}" -f $label) -ForegroundColor Green
    } else {
        Write-Host ("  [CÒN SÓT] {0}: {1}" -f $label, ($res -replace "`r?`n", ", ")) -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "Lưu ý bổ sung: Kiểm tra GCP Console -> Security -> Key Management để xác nhận key version KMS đã ở trạng thái 'Scheduled for destruction'." -ForegroundColor Yellow
