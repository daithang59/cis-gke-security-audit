# Script vận hành VLeague

Chạy từ thư mục gốc repository. Chọn đúng kubeconfig context trước khi dùng tùy chọn đọc từ cụm hoặc chạy kiểm thử.

| Script | Tác dụng |
|---|---|
| `render-manifests.ps1` | Điền Project ID, image digest và IP API endpoint vào bản sao nguồn, chạy `kubectl kustomize`, ghi YAML theo từng giai đoạn. |
| `verify-vleague.ps1` | Kiểm thử Web/API, ESO, CNPG, CMEK và cấu hình hardening ở từng giai đoạn. |
| `collect-evidence.ps1` | Thu bằng chứng Before/After vào `evidence/thang/`. |
| `teardown-lab.ps1` | Dọn tài nguyên theo các giai đoạn Kustomize, sau đó gỡ Helm và chạy Terraform destroy theo các tùy chọn và bước xác nhận hiện có. |
| `scale-gke.ps1` | Tạm dừng (`pause`: scale `vleague-pool` về `0` node) hoặc bật lại (`resume`: scale lên `2` node) để tiết kiệm chi phí compute mà vẫn giữ nguyên PV `pd-cmek` và IP Traefik. |

## Render

Render chỉ cần `kubectl` để build cục bộ. Khi truyền `-AutoDetectK8sApiIp`, script đọc EndpointSlice của Service `default/kubernetes` ở context hiện hành. Có thể truyền trực tiếp `-K8sApiEndpointIp` để dựng manifest hoàn toàn ngoại tuyến. Khi bỏ cả hai tham số digest, script bỏ qua các tệp workload và PSS. Nếu thiếu IP, hai tệp NetworkPolicy wave 3 chưa được xuất.

```powershell
.\k8s\scripts\render-manifests.ps1 `
  -ProjectId 'cis-gke-vleague-lab' `
  -WebImageDigest '<web-repository>@sha256:<64-hex>' `
  -ApiImageDigest '<api-repository>@sha256:<64-hex>' `
  -AutoDetectK8sApiIp
```

Script xuất YAML vào `reports/rendered-k8s/` theo mặc định. Dùng `-OutputDir` cho một lần đo riêng hoặc khi cần dựng bộ tệp có ít tham số hơn. Dùng các tệp theo thứ tự trong [hướng dẫn triển khai thủ công](../README.md).

## Kiểm thử và thu bằng chứng

```powershell
.\k8s\scripts\verify-vleague.ps1 -Stage baseline -ProjectId 'cis-gke-vleague-lab'
.\k8s\scripts\collect-evidence.ps1 -ProjectId 'cis-gke-vleague-lab' -Phase before

.\k8s\scripts\verify-vleague.ps1 -Stage wave1
.\k8s\scripts\verify-vleague.ps1 -Stage wave2
.\k8s\scripts\verify-vleague.ps1 -Stage wave3 -ProjectId 'cis-gke-vleague-lab'
.\k8s\scripts\collect-evidence.ps1 -ProjectId 'cis-gke-vleague-lab' -Phase after
```

## Tạm dừng và bật lại Node Pool tiết kiệm chi phí

```powershell
.\k8s\scripts\scale-gke.ps1 -Action status
.\k8s\scripts\scale-gke.ps1 -Action pause
.\k8s\scripts\scale-gke.ps1 -Action resume
```
