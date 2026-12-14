<#
.SYNOPSIS
    Kiểm thử tự động ứng dụng VLeague và trạng thái bảo mật CIS sau Baseline và sau MỖI ĐỢT Hardening.

.EXAMPLE
    .\k8s\scripts\verify-vleague.ps1 -Stage baseline -ProjectId "my-gcp-project"
    .\k8s\scripts\verify-vleague.ps1 -Stage wave1
    .\k8s\scripts\verify-vleague.ps1 -Stage wave2
    .\k8s\scripts\verify-vleague.ps1 -Stage wave3 -ProjectId "my-gcp-project"
#>
[CmdletBinding()]
param(
    [ValidateSet("baseline", "wave1", "wave2", "wave3")]
    [string]$Stage = "baseline",

    [string]$Namespace = "vleague",

    [string]$Domain = "tnvhoang.id.vn",

    [string]$Zone = "asia-southeast1-a",

    [string]$ProjectId = "",

    [switch]$SkipNetpolProbe
)

$ErrorActionPreference = "Continue"

$script:passed = 0
$script:failed = 0
$script:warned = 0

function Invoke-Kubectl {
    param(
        [string[]]$KubectlArgs,
        [int]$Retries = 3
    )
    for ($attempt = 1; $attempt -le $Retries; $attempt++) {
        $out = (& kubectl @KubectlArgs 2>$null)
        if ($LASTEXITCODE -eq 0) {
            return ($out -join "`n").Trim()
        }
        if ($attempt -lt $Retries) {
            Start-Sleep -Milliseconds 600
        }
    }
    return ""
}

function Write-CheckResult {
    param(
        [string]$Status,
        [string]$Name,
        [string]$Detail
    )
    switch ($Status) {
        "PASS" { $script:passed++; Write-Host ("[PASS] {0} — {1}" -f $Name, $Detail) -ForegroundColor Green }
        "FAIL" { $script:failed++; Write-Host ("[FAIL] {0} — {1}" -f $Name, $Detail) -ForegroundColor Red }
        "WARN" { $script:warned++; Write-Host ("[WARN] {0} — {1}" -f $Name, $Detail) -ForegroundColor Yellow }
    }
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " KIỂM THỬ VẬN HÀNH & BẢO MẬT VLEAGUE — GIAI ĐOẠN: $($Stage.ToUpper())" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Kiểm tra HTTPS Frontend & API Health Endpoints qua Cloudflare Full (Strict)
$feCode = (curl.exe -sS -o NUL -w "%{http_code}" --max-time 15 "https://$Domain" 2>$null)
if ($feCode -eq "200") {
    Write-CheckResult "PASS" "HTTPS Frontend (https://$Domain)" "HTTP $feCode"
} else {
    Write-CheckResult "FAIL" "HTTPS Frontend (https://$Domain)" "HTTP '$feCode' (kỳ vọng 200)"
}

$liveCode = (curl.exe -sS -o NUL -w "%{http_code}" --max-time 15 "https://$Domain/api/health/live" 2>$null)
if ($liveCode -eq "200") {
    Write-CheckResult "PASS" "API Liveness (/api/health/live)" "HTTP $liveCode"
} else {
    Write-CheckResult "FAIL" "API Liveness (/api/health/live)" "HTTP '$liveCode' (kỳ vọng 200)"
}

$readyCode = (curl.exe -sS -o NUL -w "%{http_code}" --max-time 15 "https://$Domain/api/health/ready" 2>$null)
if ($readyCode -eq "200") {
    Write-CheckResult "PASS" "API Readiness + DB (/api/health/ready)" "HTTP $readyCode"
} else {
    Write-CheckResult "FAIL" "API Readiness + DB (/api/health/ready)" "HTTP '$readyCode' (kỳ vọng 200)"
}

# 2. Kiểm tra Deployment Web & API Ready (cache JSON để dùng lại cho bước Wave 1-2)
$deployments = @{}
foreach ($dep in @("vleague-web", "vleague-api")) {
    $depJson = Invoke-Kubectl @("get", "deploy", $dep, "-n", $Namespace, "-o", "json")
    $depObj = if ($depJson) { $depJson | ConvertFrom-Json } else { $null }
    $deployments[$dep] = $depObj
    $readyReplicas = if ($depObj -and $depObj.status) { $depObj.status.readyReplicas } else { $null }
    if ($readyReplicas -and [int]$readyReplicas -ge 1) {
        Write-CheckResult "PASS" "Deployment/$dep" "readyReplicas=$readyReplicas"
    } else {
        Write-CheckResult "FAIL" "Deployment/$dep" "readyReplicas='$readyReplicas' (chưa Ready)"
    }
}

# 3. Kiểm tra ESO ExternalSecrets (CIS 4.4.2)
$esReasons = Invoke-Kubectl @("get", "externalsecret", "-n", $Namespace, "-o", "jsonpath={range .items[*]}{.metadata.name}={.status.conditions[0].reason} {end}")
if ($esReasons -and $esReasons -match "SecretSynced" -and $esReasons -notmatch "Error") {
    Write-CheckResult "PASS" "ExternalSecrets Sync (CIS 4.4.2)" $esReasons.Trim()
} else {
    Write-CheckResult "FAIL" "ExternalSecrets Sync (CIS 4.4.2)" "Trạng thái: '$esReasons'"
}

# 4. Kiểm tra CNPG PostgreSQL Healthy & chỉ mở ClusterIP nội bộ
$cnpgPhase = Invoke-Kubectl @("get", "cluster", "vleague-postgres", "-n", $Namespace, "-o", "jsonpath={.status.phase}")
if ($cnpgPhase -match "healthy") {
    Write-CheckResult "PASS" "CNPG Cluster vleague-postgres" $cnpgPhase
} else {
    Write-CheckResult "FAIL" "CNPG Cluster vleague-postgres" "Phase='$cnpgPhase'"
}

$pgSvcJson = Invoke-Kubectl @("get", "svc", "vleague-postgres-rw", "-n", $Namespace, "-o", "json")
$pgSvcObj = if ($pgSvcJson) { $pgSvcJson | ConvertFrom-Json } else { $null }
$pgSvcType = if ($pgSvcObj -and $pgSvcObj.spec) { $pgSvcObj.spec.type } else { "" }
$pgExtIp = if ($pgSvcObj -and $pgSvcObj.status -and $pgSvcObj.status.loadBalancer) { $pgSvcObj.status.loadBalancer.ingress } else { $null }
if ($pgSvcType -eq "ClusterIP" -and -not $pgExtIp) {
    Write-CheckResult "PASS" "PostgreSQL Service Isolation" "type=ClusterIP, không có External IP"
} else {
    Write-CheckResult "FAIL" "PostgreSQL Service Isolation" "type='$pgSvcType', external='$pgExtIp'"
}

# 5. Kiểm tra CMEK trên ổ đĩa GCE thật (CIS 5.9.1) nếu có ProjectId
if ($ProjectId -ne "") {
    $volHandle = Invoke-Kubectl @("get", "pv", "-o", "jsonpath={.items[?(@.spec.claimRef.namespace=='$Namespace')].spec.csi.volumeHandle}")
    if ($volHandle) {
        $diskName = $volHandle.Split("/")[-1].Trim()
        $kmsKey = (gcloud compute disks describe $diskName --project $ProjectId --zone $Zone --format="value(diskEncryptionKey.kmsKeyName)" 2>$null)
        if ($kmsKey -and $kmsKey -match "vleague-pd-cmek") {
            Write-CheckResult "PASS" "CMEK Compute Disk (CIS 5.9.1)" "$diskName -> $kmsKey"
        } else {
            Write-CheckResult "FAIL" "CMEK Compute Disk (CIS 5.9.1)" "Disk '$diskName' kmsKeyName='$kmsKey'"
        }
    } else {
        Write-CheckResult "WARN" "CMEK Compute Disk (CIS 5.9.1)" "Chưa tìm thấy PV thuộc namespace $Namespace"
    }
} else {
    Write-CheckResult "WARN" "CMEK Compute Disk (CIS 5.9.1)" "Bỏ qua (truyền -ProjectId để kiểm tra trực tiếp Compute Disk)"
}

# 6. Kiểm tra riêng Wave 1+ (CIS 4.1.4, 4.1.5, 4.4.1)
if ($Stage -in @("wave1", "wave2", "wave3")) {
    $webSa = if ($deployments["vleague-web"]) { $deployments["vleague-web"].spec.template.spec.serviceAccountName } else { "" }
    $apiSa = if ($deployments["vleague-api"]) { $deployments["vleague-api"].spec.template.spec.serviceAccountName } else { "" }
    if ($webSa -eq "vleague-web-sa" -and $apiSa -eq "vleague-api-sa") {
        Write-CheckResult "PASS" "Dedicated ServiceAccounts (CIS 4.1.4)" "web=$webSa, api=$apiSa"
    } else {
        Write-CheckResult "FAIL" "Dedicated ServiceAccounts (CIS 4.1.4)" "web='$webSa', api='$apiSa'"
    }

    foreach ($dep in @("vleague-web", "vleague-api")) {
        $saDirState = Invoke-Kubectl @("exec", "-n", $Namespace, "deploy/$dep", "--", "sh", "-c", "test -d /var/run/secrets/kubernetes.io/serviceaccount && echo EXISTS || echo ABSENT")
        if ($saDirState -eq "ABSENT") {
            Write-CheckResult "PASS" "No Mounted SA Token ($dep - CIS 4.1.5)" "/var/run/secrets/kubernetes.io/serviceaccount không tồn tại"
        } else {
            Write-CheckResult "FAIL" "No Mounted SA Token ($dep - CIS 4.1.5)" "Thư mục SA token trạng thái='$saDirState'"
        }
    }

    $apiEnvRaw = Invoke-Kubectl @("exec", "-n", $Namespace, "deploy/vleague-api", "--", "env")
    $apiEnvLeaks = if ($apiEnvRaw) { ($apiEnvRaw -split "`n") | Select-String -Pattern "^(DATABASE_URL|JWT_ACCESS_SECRET|JWT_REFRESH_SECRET)=" } else { $null }
    $secretFileState = Invoke-Kubectl @("exec", "-n", $Namespace, "deploy/vleague-api", "--", "sh", "-c", "test -r /run/secrets/vleague/DATABASE_URL && echo OK || echo MISSING")
    $secretFileOk = ($secretFileState -eq "OK")
    if ($apiEnvRaw -and -not $apiEnvLeaks -and $secretFileOk) {
        Write-CheckResult "PASS" "File-Mounted Secrets Only (CIS 4.4.1)" "env sạch secret và /run/secrets/vleague/DATABASE_URL đọc được"
    } else {
        Write-CheckResult "FAIL" "File-Mounted Secrets Only (CIS 4.4.1)" "envLeaks=$([bool]$apiEnvLeaks), secretFileReadable=$secretFileOk"
    }
}

# 7. Kiểm tra riêng Wave 2+ (CIS 4.2.1, 4.6.3)
if ($Stage -in @("wave2", "wave3")) {
    $pssEnforce = Invoke-Kubectl @("get", "ns", $Namespace, "-o", "jsonpath={.metadata.labels['pod-security\.kubernetes\.io/enforce']}")
    if ($pssEnforce -in @("baseline", "restricted")) {
        Write-CheckResult "PASS" "Pod Security Admission Label (CIS 4.2.1)" "enforce=$pssEnforce"
    } else {
        Write-CheckResult "FAIL" "Pod Security Admission Label (CIS 4.2.1)" "Chưa bật nhãn enforce (hiện tại: '$pssEnforce')"
    }

    foreach ($dep in @("vleague-web", "vleague-api")) {
        $podSpec = if ($deployments[$dep]) { $deployments[$dep].spec.template.spec } else { $null }
        $c0Sec = if ($podSpec -and $podSpec.containers -and $podSpec.containers.Count -gt 0) { $podSpec.containers[0].securityContext } else { $null }
        $nonRoot = if ($podSpec -and $podSpec.securityContext) { [string]$podSpec.securityContext.runAsNonRoot } else { "" }
        $noEsc = if ($c0Sec) { [string]$c0Sec.allowPrivilegeEscalation } else { "" }
        $dropCaps = if ($c0Sec -and $c0Sec.capabilities -and $c0Sec.capabilities.drop -and $c0Sec.capabilities.drop.Count -gt 0) { [string]$c0Sec.capabilities.drop[0] } else { "" }
        if ($nonRoot -ieq "true" -and $noEsc -ieq "false" -and $dropCaps -eq "ALL") {
            Write-CheckResult "PASS" "Hardened SecurityContext ($dep - CIS 4.6.3)" "runAsNonRoot=true, allowPrivilegeEscalation=false, drop=ALL"
        } else {
            Write-CheckResult "FAIL" "Hardened SecurityContext ($dep - CIS 4.6.3)" "runAsNonRoot='$nonRoot', allowPrivilegeEscalation='$noEsc', drop='$dropCaps'"
        }
    }
}

# 8. Kiểm tra riêng Wave 3 (CIS 4.3.2 Default-Deny + Negative Traffic Test)
if ($Stage -eq "wave3") {
    $ddTypes = Invoke-Kubectl @("get", "networkpolicy", "default-deny-all", "-n", $Namespace, "-o", "jsonpath={.spec.policyTypes[*]}")
    if ($ddTypes -match "Ingress" -and $ddTypes -match "Egress") {
        Write-CheckResult "PASS" "NetworkPolicy default-deny-all (CIS 4.3.2)" "policyTypes=$ddTypes"
    } else {
        Write-CheckResult "FAIL" "NetworkPolicy default-deny-all (CIS 4.3.2)" "policyTypes='$ddTypes'"
    }

    if (-not $SkipNetpolProbe) {
        Write-Host "==> Đang chạy Negative Traffic Test (netpol-probe -> vleague-postgres-rw:5432)..." -ForegroundColor Cyan
        $probeOverride = '{"spec":{"automountServiceAccountToken":false,"securityContext":{"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"netpol-probe","image":"busybox:1.36","command":["sh","-c","nc -zv -w 3 vleague-postgres-rw 5432; echo EXIT_CODE=$?"],"securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]}}}]}}'
        $probeOut = (kubectl run netpol-probe -n $Namespace --rm -i --restart=Never --image=busybox:1.36 --overrides=$probeOverride 2>&1 | Out-String)
        if ($probeOut -match "EXIT_CODE=1" -or $probeOut -match "timed out") {
            Write-CheckResult "PASS" "Negative NetworkPolicy Probe (CIS 4.3.2)" "Pod ngoài chính sách bị chặn chạm PostgreSQL 5432 (EXIT_CODE=1)"
        } else {
            Write-CheckResult "FAIL" "Negative NetworkPolicy Probe (CIS 4.3.2)" "Kết quả bất thường: $($probeOut.Trim())"
        }
    }
}

Write-Host ""
Write-Host ("=== TỔNG KẾT: PASS={0} | FAIL={1} | WARN={2} ===" -f $script:passed, $script:failed, $script:warned) -ForegroundColor Cyan
if ($script:failed -gt 0) {
    exit 1
}
exit 0
