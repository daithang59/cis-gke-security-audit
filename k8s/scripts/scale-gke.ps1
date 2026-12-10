<#
.SYNOPSIS
    Tạm dừng (scale về 0 node) hoặc bật lại (scale về 2 node) Node Pool của cụm GKE Standard
    để tiết kiệm chi phí compute khi không chạy thực nghiệm mà vẫn giữ nguyên dữ liệu DB & cấu hình.

.EXAMPLE
    # Kiểm tra số node & trạng thái hiện tại
    .\k8s\scripts\scale-gke.ps1 -Action status

.EXAMPLE
    # Tạm dừng cụm khi nghỉ (scale vleague-pool -> 0 node, giữ nguyên PV pd-cmek & Traefik IP)
    .\k8s\scripts\scale-gke.ps1 -Action pause

.EXAMPLE
    # Bật lại cụm khi làm việc (scale vleague-pool -> 2 node & kiểm tra sức khỏe)
    .\k8s\scripts\scale-gke.ps1 -Action resume
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("pause", "resume", "status")]
    [string]$Action,

    [string]$ProjectId = "cis-gke-vleague-lab",

    [string]$ClusterName = "vleague-gke-standard",

    [string]$NodePool = "vleague-pool",

    [string]$Zone = "asia-southeast1-a",

    [ValidateRange(1, 5)]
    [int]$ResumeNodes = 2
)

$ErrorActionPreference = "Stop"

function Show-PoolStatus {
    Write-Host "`n=== Trạng thái Node Pool '$NodePool' ($ClusterName / $Zone) ===" -ForegroundColor Cyan
    gcloud container node-pools describe $NodePool `
        --cluster=$ClusterName `
        --zone=$Zone `
        --project=$ProjectId `
        --format="table(name,status,initialNodeCount,config.machineType)"
    Write-Host "`n=== Số lượng GCE Instance hiện tại trong Node Pool ===" -ForegroundColor Cyan
    gcloud compute instances list `
        --project=$ProjectId `
        --filter="name~'^gke-$ClusterName-$NodePool-' AND zone:($Zone)" `
        --format="table(name,status,networkInterfaces[0].networkIP,machineType.basename())"
}

switch ($Action) {
    "status" {
        Show-PoolStatus
    }

    "pause" {
        Write-Host ">>> Đang tạm dừng cụm: scale Node Pool '$NodePool' về 0 node..." -ForegroundColor Yellow
        Write-Host "    (Giữ nguyên cụm GKE, Secret, NetworkPolicy, External IP Traefik và ổ đĩa PostgreSQL pd-cmek)" -ForegroundColor DarkGray
        gcloud container clusters resize $ClusterName `
            --node-pool=$NodePool `
            --num-nodes=0 `
            --zone=$Zone `
            --project=$ProjectId `
            --quiet

        Show-PoolStatus
        Write-Host "`n[OK] Đã scale về 0 node. Khi làm tiếp chạy: .\k8s\scripts\scale-gke.ps1 -Action resume" -ForegroundColor Green
    }

    "resume" {
        Write-Host ">>> Đang bật lại cụm: scale Node Pool '$NodePool' lên $ResumeNodes node..." -ForegroundColor Cyan
        gcloud container clusters resize $ClusterName `
            --node-pool=$NodePool `
            --num-nodes=$ResumeNodes `
            --zone=$Zone `
            --project=$ProjectId `
            --quiet

        Write-Host "`n>>> Đợi $ResumeNodes node ở trạng thái Ready..." -ForegroundColor Cyan
        for ($i = 1; $i -le 30; $i++) {
            $readyCount = (kubectl get nodes --no-headers 2>$null | Where-Object { $_ -match "\bReady\b" }).Count
            if ($readyCount -ge $ResumeNodes) {
                Write-Host "[OK] Đã có $readyCount/$ResumeNodes node Ready!" -ForegroundColor Green
                break
            }
            Write-Host "    Chờ node Ready ($readyCount/$ResumeNodes)... lần $i/30" -ForegroundColor DarkGray
            Start-Sleep -Seconds 5
        }

        Write-Host "`n=== Trạng thái Cluster & VLeague sau khi bật lại ===" -ForegroundColor Cyan
        kubectl get nodes -o wide
        kubectl get svc -n traefik 2>$null
        kubectl get cluster -n vleague 2>$null
        kubectl get pods -n vleague 2>$null
        Write-Host "`n[OK] Cụm đã bật lại! Đợi ~30-60s để PostgreSQL & VLeague API sẵn sàng rồi kiểm tra https://tnvhoang.id.vn" -ForegroundColor Green
    }
}
