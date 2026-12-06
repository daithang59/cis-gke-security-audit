# Bộ 4 Script Tự Động Hóa Vận Hành (Windows PowerShell)

Các script dưới đây hỗ trợ Thắng thực thi nhanh, chính xác và không làm bẩn template trong Git trong suốt **Ngày 4 $\rightarrow$ Ngày 7**. Chạy tất cả các lệnh từ **thư mục gốc repository**.

| Script | Dùng khi nào? | Tác dụng chính |
|---|---|---|
| `render-manifests.ps1` | Ngày 4 & Ngày 5 | Điền `PROJECT_ID`, 2 image digest `@sha256:...` và IP K8s API endpoint ra `artifacts/rendered-k8s/` (đã nằm trong `.gitignore`), giữ sạch template gốc trong `k8s/`. |
| `verify-vleague.ps1` | Ngày 4 & sau **mỗi đợt** Ngày 5 | Tự động kiểm tra HTTPS `tnvhoang.id.vn`, `/api/health/ready`, ESO `SecretSynced`, CNPG healthy + ClusterIP, CMEK `kmsKeyName`, Wave 1 (mất token + sạch env), Wave 2 (PSS + `securityContext`), Wave 3 (`default-deny-all` + `netpol-probe` bị chặn DB `5432`). |
| `collect-evidence.ps1` | Cuối Ngày 4 (`before`) & Ngày 6 (`after`) | Tự động xuất đầy đủ 8 file log bằng chứng sạch (không dump giá trị Secret) vào `evidence/thang/<phase>-<timestamp>/` (đã nằm trong `.gitignore`) kèm bước quét rò rỉ bí mật. |
| `teardown-lab.ps1` | Ngày 7 (sau khi cả nhóm đủ bằng chứng) | Dọn hạ tầng đúng thứ tự ngược (K8s/PVC $\rightarrow$ Helm Traefik/ESO/CNPG $\rightarrow$ đợi hết LB/PV $\rightarrow$ `terraform destroy` `standard` $\rightarrow$ `shared` $\rightarrow$ rà soát 5 mục hay sót phí trên GCP). Có bước xác nhận gõ `DESTROY-VLEAGUE-LAB`. |

## Ví dụ luồng chạy nhanh

```powershell
# 1. Render manifests an toàn ra artifacts/rendered-k8s/
.\k8s\scripts\render-manifests.ps1 `
  -ProjectId "<PROJECT_ID>" `
  -WebImageDigest "asia-southeast1-docker.pkg.dev/<PROJECT_ID>/vleague-images/web@sha256:<64-hex>" `
  -ApiImageDigest "asia-southeast1-docker.pkg.dev/<PROJECT_ID>/vleague-images/api@sha256:<64-hex>" `
  -AutoDetectK8sApiIp

# 2. Kiểm thử sau Baseline và sau từng đợt Hardening
.\k8s\scripts\verify-vleague.ps1 -Stage baseline -ProjectId "<PROJECT_ID>"
.\k8s\scripts\verify-vleague.ps1 -Stage wave1
.\k8s\scripts\verify-vleague.ps1 -Stage wave2
.\k8s\scripts\verify-vleague.ps1 -Stage wave3 -ProjectId "<PROJECT_ID>"

# 3. Thu thập bằng chứng sạch
.\k8s\scripts\collect-evidence.ps1 -ProjectId "<PROJECT_ID>" -Phase before
.\k8s\scripts\collect-evidence.ps1 -ProjectId "<PROJECT_ID>" -Phase after

# 4. Dọn hạ tầng sạch chi phí vào Ngày 7
.\k8s\scripts\teardown-lab.ps1 -ProjectId "<PROJECT_ID>"
```
