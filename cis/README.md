# CIS GKE Audit CLI

Công cụ Python đánh giá cấu hình bảo mật của **VLeague trên GKE Standard** theo **CIS GKE Benchmark v2.0.0**. CLI đọc Kubernetes API qua kubeconfig và Google Cloud API qua Application Default Credentials (ADC), rồi xuất báo cáo HTML và JSON.

[Tổng quan đồ án và ma trận 12 tiêu chí](../README.md)

## Phạm vi đã triển khai

CLI triển khai cả **12 tiêu chí** trong danh mục đồ án.

| CIS ID | Nhãn CIS | Nội dung đánh giá |
| --- | --- | --- |
| 4.1.2 | Level 1 · Manual | Quyền đọc Kubernetes Secret qua RBAC. |
| 4.1.4 | Level 1 · Automated | Sử dụng ServiceAccount mặc định và các binding liên quan. |
| 4.1.5 | Level 1 · Manual | Việc gắn ServiceAccount token so với nhu cầu truy cập Kubernetes API. |
| 4.2.1 | Level 1 · Manual | Pod Security Standards ở chế độ `enforce`. |
| 4.3.1 | Level 1 · Manual | Cơ chế NetworkPolicy enforcement qua Dataplane V2 hoặc Calico. |
| 4.3.2 | Level 2 · Automated | Enforcement theo CIS và kết quả default-deny hai chiều của lab. |
| 4.4.1 | Level 2 · Automated | Kiểm tra Secret truyền qua biến môi trường và ghi nhận Secret mount dạng file. |
| 4.4.2 | Level 2 · Manual | Secret Manager, GKE Workload Identity, External Secrets Operator và workload sử dụng Secret. |
| 4.6.3 | Level 2 · Manual | Cấu hình security context ở cấp Pod và container. |
| 4.6.4 | Level 2 · Manual | Vị trí triển khai tài nguyên ứng dụng và việc sử dụng namespace `default`. |
| 5.1.1 | Level 2 · Automated | Image digest và trạng thái vulnerability scanning tại Artifact Registry. |
| 5.9.1 | Level 2 · Manual | Khóa CMEK của StorageClass, PVC/PV và Compute Disk của PostgreSQL. |

`Manual` và `Automated` là nhãn đánh giá của CIS. Với tiêu chí `Manual`, CLI hỗ trợ thu thập và phân tích bằng chứng. Kết quả là `REVIEW` khi còn thiếu xác nhận cần thiết. [Runbook quyền và workload](../docs/dev/phase2-workload-audit.md) · [Runbook mạng, Secret, image và lưu trữ](../docs/dev/phase3-cloud-audit.md)

## Cấu trúc công cụ

| Đường dẫn | Vai trò |
| --- | --- |
| [pyproject.toml](pyproject.toml) | Cấu hình package, dependency, Ruff và pytest. |
| [cli.py](src/cis_gke_audit/cli.py) · [config.py](src/cis_gke_audit/config.py) | Điểm vào của CLI và kiểm tra tham số, policy context. |
| [collectors/](src/cis_gke_audit/collectors/) · [normalizers/](src/cis_gke_audit/normalizers/) | Đọc Kubernetes và Google Cloud API, chuẩn hóa bằng chứng dùng cho các rule. |
| [audit.py](src/cis_gke_audit/audit.py) · [evaluation/](src/cis_gke_audit/evaluation/) · [rules/](src/cis_gke_audit/rules/) | Danh mục tiêu chí, quy tắc đánh giá và tổng hợp kết quả. |
| [reporting/](src/cis_gke_audit/reporting/) | Xuất JSON và dựng báo cáo HTML bằng Jinja. |
| [tests/](../tests/) | Kiểm thử offline và policy fixture tại thư mục gốc của repo. |

## Cài đặt và kiểm thử

Chạy các lệnh PowerShell từ **thư mục gốc của repo**, với Python **3.12 trở lên**.

```powershell
python -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -e './cis[dev]'
& $python -m cis_gke_audit.cli list-rules
& $python -m ruff check --config cis/pyproject.toml .
& $python -m ruff format --check --config cis/pyproject.toml .
& $python -m pytest -c cis/pyproject.toml
```

Pytest dùng dữ liệu giả lập, gồm các tình huống đánh giá rule, lỗi thu thập và xuất báo cáo.

## Chạy audit và xuất báo cáo trên máy local

Tiếp tục trong phiên PowerShell ở thư mục gốc của repo. Audit cụm thật cần `kubectl`, Google Cloud CLI và `gke-gcloud-auth-plugin`. Máy local cần kết nối được tới Kubernetes API và tài khoản cần có quyền đọc Kubernetes lẫn GCP. [Quyền Kubernetes và GCP](../docs/dev/contracts.md#quyền-kubernetes-cho-runner)

### 1. Kiểm tra kết nối và chuẩn bị policy

Các giá trị dưới đây là của cụm lab VLeague. Nếu audit cụm khác, cập nhật các biến và mục `environment` trong policy cho khớp.

```powershell
$project = 'cis-gke-vleague-lab'
$cluster = 'vleague-gke-standard'
$location = 'asia-southeast1-a'
$namespace = 'vleague'
$context = "gke_${project}_${location}_${cluster}"

kubectl --context $context get namespace $namespace
```

Nếu máy chưa có context của cụm, đăng nhập và lấy cấu hình kết nối. Sau đó chạy lại lệnh `kubectl` ở trên.

```powershell
gcloud auth login
gcloud container clusters get-credentials $cluster --project $project --zone $location
```

CLI dùng `KUBECONFIG` hoặc `~/.kube/config` theo mặc định. Dùng `--kubeconfig` để chỉ định tệp kubeconfig khác và `--kube-context` nếu context dùng tên riêng.

Thiết lập ADC trên máy local để các collector Python gọi Google Cloud API.

```powershell
gcloud auth application-default login
```

Nếu ADC chưa có quota project và tài khoản có quyền `serviceusage.services.use` trên project audit, dùng `gcloud auth application-default set-quota-project $project` để gắn quota cho các truy vấn Google Cloud API.

Ưu tiên policy đã được nhóm xác nhận. Cho smoke test trên cụm lab, tạo bản sao từ mẫu bàn giao bằng lệnh dưới đây. Nếu tệp đã tồn tại, kiểm tra lại mục `environment` trước khi dùng.

```powershell
$policy = './reports/local/policy-context.yaml'
New-Item -ItemType Directory -Path './reports/local' -Force | Out-Null
if (!(Test-Path -LiteralPath $policy)) {
    $draft = Get-Content -LiteralPath './k8s/handoff/policy-context.draft.yaml' -Raw -Encoding UTF8
    $draft.Replace('REPLACE_WITH_PROJECT_ID', $project) |
        Set-Content -LiteralPath $policy -Encoding UTF8
}
```

### 2. Chạy audit và mở báo cáo

```powershell
& $python -m cis_gke_audit.cli audit `
    --project $project `
    --cluster $cluster `
    --location $location `
    --namespace $namespace `
    --context-file $policy

$auditExitCode = $LASTEXITCODE
Write-Output "Audit exit code: $auditExitCode"
Get-Item ./reports/report.html, ./reports/report.json
Start-Process (Resolve-Path -LiteralPath './reports/report.html').Path
```

- `reports/report.html` dùng để đọc và bàn giao. `reports/report.json` chứa kết quả và bằng chứng dạng có cấu trúc.
- Mã thoát `0` cho biết audit đã hoàn tất, kể cả khi có `FAIL` hoặc `REVIEW`. Mã `1` báo lỗi kỹ thuật và mã `2` báo đầu vào không hợp lệ. Xem kết luận từng tiêu chí trong báo cáo.
- Khi lưu hai mốc đo riêng, thêm `--out-dir ./reports/before` hoặc `--out-dir ./reports/after` vào lệnh audit. Thư mục `reports/` được Git bỏ qua. [Hợp đồng CLI và đầu ra](../docs/dev/contracts.md)

## Đối chiếu Before và After

Khai báo các report JSON, biên bản Manual Audit và metadata của từng lần đo trong một manifest. Lệnh đối chiếu chạy ngoại tuyến và ghi `comparison.html` cùng `comparison.json`.

```powershell
cis-gke-audit compare --input ./reports/comparison.yaml --out-dir ./reports/comparison
```

Khi chưa có mốc chính thức, dùng mẫu manifest trống để xem bảng 12 tiêu chí và các mục đang chờ bằng chứng. [Runbook và cấu trúc đầu vào](../docs/dev/phase4-comparison.md) · [Manifest bắt đầu](../docs/examples/phase4-comparison.yaml)
