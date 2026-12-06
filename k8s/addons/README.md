# Tầng 2 — Helm Addons (Traefik, External Secrets Operator, CloudNativePG)

Cài đặt **bắt buộc trước khi apply tầng `k8s/platform/` và `k8s/workloads/`** để các CRD (`IngressRoute`, `SecretStore`, `ExternalSecret`, `Cluster`) tồn tại trong cụm. Mỗi addon nằm ở một namespace và danh tính ServiceAccount riêng biệt.

## Danh sách phiên bản ghim (Cập nhật lại nếu dùng bản mới hơn khi cài thật & bàn giao cho Hoàng)

| Addon | Namespace | Helm Repo | Phiên bản gợi ý |
|---|---|---|---|
| **Traefik** | `traefik` | `https://traefik.github.io/charts` | Kiểm tra & ghim bằng `--version` |
| **External Secrets Operator** | `external-secrets` | `https://charts.external-secrets.io` | `0.14.4` *(hỗ trợ `external-secrets.io/v1beta1`)* |
| **CloudNativePG** | `cnpg-system` | `https://cloudnative-pg.github.io/charts` | Kiểm tra & ghim bằng `--version` |

## Lệnh cài đặt trên Windows PowerShell (`pwsh`)

```powershell
helm repo add traefik https://traefik.github.io/charts
helm repo add external-secrets https://charts.external-secrets.io
helm repo add cnpg https://cloudnative-pg.github.io/charts
helm repo update

# Xem phiên bản mới nhất để ghi lại vào biên bản bàn giao cho Hoàng:
helm search repo traefik/traefik --versions | Select-Object -First 5
helm search repo external-secrets/external-secrets --versions | Select-Object -First 5
helm search repo cnpg/cloudnative-pg --versions | Select-Object -First 5

# 1. Traefik
helm upgrade --install traefik traefik/traefik `
  -n traefik --create-namespace `
  --version <TRAEFIK_VERSION> `
  -f k8s/addons/traefik/values.yaml

# 2. External Secrets Operator
helm upgrade --install external-secrets external-secrets/external-secrets `
  -n external-secrets --create-namespace `
  --version 0.14.4 `
  -f k8s/addons/external-secrets/values.yaml

# 3. CloudNativePG Operator
helm upgrade --install cnpg cnpg/cloudnative-pg `
  -n cnpg-system --create-namespace `
  --version <CNPG_VERSION> `
  -f k8s/addons/cnpg/values.yaml

# Xác nhận tất cả Pod addons ở trạng thái Running/Ready:
kubectl get pods -n traefik
kubectl get pods -n external-secrets
kubectl get pods -n cnpg-system
```
