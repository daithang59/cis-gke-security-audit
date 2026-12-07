# Kubernetes Manifests 4 Tầng — Ứng Dụng VLeague trên GKE Standard

Thư mục `k8s/` tổ chức hạ tầng ứng dụng VLeague theo đúng kiến trúc 4 tầng để thực nghiệm đối chiếu **Baseline (Before)** $\rightarrow$ **Hardened (After)** trên 12 tiêu chí *CIS GKE Standard Benchmark v2.0.0*.

## Cấu trúc 4 tầng

```text
k8s/
├── cluster/          # Tầng 1: StorageClass pd-cmek (CIS 5.9.1)
├── addons/           # Tầng 2: Helm values cho Traefik, ESO, CNPG (cài trước tầng 3)
├── platform/         # Tầng 3: Namespace vleague, ESO SecretStore/ExternalSecret, CNPG PostgreSQL 16 (1 instance)
├── scripts/          # Bộ 4 script PowerShell tự động hóa (render, verify, collect-evidence, teardown)
└── workloads/        # Tầng 4: Ứng dụng VLeague (FE, BE, Migration Job, IngressRoute)
    ├── baseline/     # Trạng thái đo Before (dữ liệu tổng hợp, mạng cô lập)
    └── hardened/     # Trạng thái đo After (áp dụng cuốn chiếu 3 đợt)
        ├── wave1-identity-secrets/  # CIS 4.1.4, 4.1.5, 4.4.1
        ├── wave2-pod-security/      # CIS 4.6.3, 4.2.1 (kèm --dry-run=server)
        └── wave3-network-policies/  # CIS 4.3.2 (Allow rules + Default-Deny 2 chiều)
```

## Các placeholder cần thay trước khi `kubectl apply`

| Placeholder | Nguồn lấy giá trị thực | Xuất hiện tại |
|---|---|---|
| `REPLACE_WITH_PROJECT_ID` | GCP Project ID (`terraform output project_id`) | `cluster/storageclass-pd-cmek.yaml`, `platform/01-*.yaml`, `platform/02-*.yaml` |
| `REPLACE_WITH_WEB_IMAGE_DIGEST` | Output từ workflow `build-push-vleague.yml` của Thái (`...@sha256:...`) | `baseline/01-*.yaml`, `hardened/wave1/01-*.yaml`, `hardened/wave2/01-*.yaml` |
| `REPLACE_WITH_API_IMAGE_DIGEST` | Output từ workflow `build-push-vleague.yml` của Thái (`...@sha256:...`) | `baseline/02-*.yaml`, `03-*.yaml`, `hardened/wave1/02-*.yaml`, `03-*.yaml`, `wave2/02-*.yaml`, `03-*.yaml` |
| `REPLACE_WITH_K8S_API_ENDPOINT_IP` | `kubectl get endpoints kubernetes -n default -o jsonpath="{.subsets[0].addresses[0].ip}"` | `hardened/wave3-network-policies/04-allow-cnpg-operator-and-api.yaml` |

> **Khuyến nghị:** Dùng script [k8s/scripts/render-manifests.ps1](scripts/render-manifests.ps1) để tự động điền 4 placeholder trên ra thư mục tạm `artifacts/rendered-k8s/` (đã nằm trong `.gitignore`) thay vì sửa trực tiếp file mẫu trong Git. Xem đầy đủ bộ 4 script vận hành tại [k8s/scripts/README.md](scripts/README.md).

## Thứ tự triển khai chuẩn (Ngày 4 $\rightarrow$ Ngày 5)

1. **Tầng 2 (`addons/`):** Cài Helm Traefik, ESO, CNPG trước để đăng ký CRD (xem [k8s/addons/README.md](addons/README.md)).
2. **TLS Origin Cert:** Tạo secret `vleague-origin-tls` trong namespace `vleague` từ Cloudflare Origin Cert (không commit lên Git).
3. **Tầng 1 & Tầng 3 (`cluster/` $\rightarrow$ `platform/`):**
   ```powershell
   kubectl apply -f k8s/cluster/
   kubectl apply -f k8s/platform/
   ```
   Xác nhận `ExternalSecret` ở trạng thái `SecretSynced`, `vleague-postgres` ở `Cluster in healthy state`, và đĩa GCE PD có `kmsKeyName` khớp `vleague-pd-cmek`.
4. **Tầng 4a — Baseline (`workloads/baseline/`):**
   ```powershell
   kubectl apply -f k8s/workloads/baseline/
   ```
   Chạy test web `https://tnvhoang.id.vn`, đăng nhập, gọi `/api` đọc/ghi OK $\rightarrow$ đóng băng cho Hoàng đo **Before**.
5. **Tầng 4b — Hardened cuốn chiếu 3 đợt (`workloads/hardened/`):**
   - **Đợt 1:** Xóa Job Baseline cũ (`kubectl delete job vleague-migration -n vleague --ignore-not-found`) để không còn Pod Baseline tồn dư trong namespace khi audit After, sau đó `kubectl apply -f k8s/workloads/hardened/wave1-identity-secrets/` $\rightarrow$ test chức năng.
   - **Đợt 2:** Xóa Job Đợt 1 (`kubectl delete job vleague-migration -n vleague --ignore-not-found`), chạy `kubectl apply -f k8s/workloads/hardened/wave2-pod-security/`, chạy thử `kubectl label --dry-run=server --overwrite ns vleague pod-security.kubernetes.io/enforce=baseline pod-security.kubernetes.io/warn=restricted pod-security.kubernetes.io/audit=restricted` rồi gắn nhãn thật $\rightarrow$ test chức năng.
   - **Đợt 3:** Apply theo thứ tự `01..04` rồi `99-default-deny-all.yaml` (xem [wave3-network-policies/README.md](workloads/hardened/wave3-network-policies/README.md)) $\rightarrow$ chạy Positive + Negative traffic test $\rightarrow$ đóng băng cho Hoàng & Thái đo **After**.
