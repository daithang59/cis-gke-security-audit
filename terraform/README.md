# Hạ tầng GCP cho CIS GKE Security Audit (Terraform)

Thư mục này quản lý toàn bộ hạ tầng lab **GKE Standard** phục vụ triển khai ứng dụng **VLeague** và kiểm chứng 12 tiêu chí *CIS GKE Standard Benchmark v2.0.0*.

## Cấu trúc 3 Root Modules

| Module | Vai trò | State Backend |
|---|---|---|
| `terraform/bootstrap/` | Tạo GCS bucket `<PROJECT_ID>-tfstate` (bật versioning, chặn public access). | Local state |
| `terraform/shared/` | VPC + Subnet (secondary ranges Pods/Services) + Cloud NAT, Artifact Registry (`vleague-images` + Container Scanning `5.1.1`), Cloud KMS CMEK (`5.9.1`), Secret Manager shells + `sa-eso-vleague` (`4.4.2`), GitHub Actions OIDC WIF + 2 SA tách biệt (`sa-ci-builder`, `sa-cis-auditor`), SA tối thiểu quyền cho GKE nodes, và tùy chọn GCE Self-hosted Runner VM. | GCS (`vleague/shared`) |
| `terraform/standard/` | Cụm **GKE Standard** (Dataplane V2 `4.3.1`/`4.3.2`, Workload Identity `4.4.2`, Private Nodes, Master Authorized Networks cấm `0.0.0.0/0`), Node Pool `GKE_METADATA`, và gắn GKE WIF binding cho `sa-eso-vleague`. | GCS (`vleague/standard`) |

## Trình tự triển khai trên Windows PowerShell (`pwsh`)

> **Lưu ý:** File `*.tfvars` đã nằm trong `.gitignore` — tuyệt đối không commit giá trị IP/Project nội bộ hoặc mật khẩu lên Git.

### 1. Đăng nhập GCP (không dùng JSON key tĩnh)
```powershell
$PROJECT_ID = "<PROJECT_ID>"
$TF_BUCKET  = "$PROJECT_ID-tfstate"

gcloud auth login
gcloud auth application-default login
gcloud config set project $PROJECT_ID
```

### 2. Tạo GCS Remote State Bucket (`bootstrap`)
```powershell
Copy-Item terraform/bootstrap/terraform.tfvars.example terraform/bootstrap/terraform.tfvars
# Sửa project_id trong terraform/bootstrap/terraform.tfvars

terraform -chdir=terraform/bootstrap init
terraform -chdir=terraform/bootstrap apply
```

### 3. Dựng hạ tầng dùng chung (`shared`)
```powershell
Copy-Item terraform/shared/terraform.tfvars.example terraform/shared/terraform.tfvars
# Sửa project_id, github_repository, github_allowed_refs, enable_self_hosted_runner trong terraform/shared/terraform.tfvars

terraform -chdir=terraform/shared init `
  -backend-config="bucket=$TF_BUCKET" `
  -backend-config="prefix=vleague/shared"

terraform -chdir=terraform/shared plan -out=shared.tfplan
terraform -chdir=terraform/shared apply shared.tfplan
terraform -chdir=terraform/shared output
```

### 4. Dựng cụm GKE Standard (`standard`)
```powershell
Copy-Item terraform/standard/terraform.tfvars.example terraform/standard/terraform.tfvars
# Sửa project_id, tfstate_bucket và authorized_networks (IP /32 thật của bạn & Hoàng — cấm 0.0.0.0/0)

terraform -chdir=terraform/standard init `
  -backend-config="bucket=$TF_BUCKET" `
  -backend-config="prefix=vleague/standard"

terraform -chdir=terraform/standard plan -out=standard.tfplan
terraform -chdir=terraform/standard apply standard.tfplan
terraform -chdir=terraform/standard output lab_handoff_summary
```

## Trình tự dọn hạ tầng (Ngày 7 — sau khi cả nhóm đủ bằng chứng)
1. Xóa toàn bộ `k8s/workloads`, `k8s/platform`, `PVC` và chạy `helm uninstall traefik` trước để GCP tự thu hồi Persistent Disk và LoadBalancer/External IP.
2. Chạy destroy ngược thứ tự:
```powershell
terraform -chdir=terraform/standard destroy
terraform -chdir=terraform/shared destroy
```
3. Kiểm tra lại GCP Console (Disks, Snapshots, Static IPs, Load Balancers, KMS Key Versions).
