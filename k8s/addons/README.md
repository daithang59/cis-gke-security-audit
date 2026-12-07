# Tầng 2 — Helm Addons (Traefik, External Secrets Operator, CloudNativePG)

Cài đặt **bắt buộc trước khi apply tầng `k8s/platform/` và `k8s/workloads/`** để các CRD (`IngressRoute`, `SecretStore`, `ExternalSecret`, `Cluster`) tồn tại trong cụm. Mỗi addon nằm ở một namespace và danh tính ServiceAccount riêng biệt.

## Danh sách phiên bản ghim (Đã kiểm chứng bằng `helm template` với `values.yaml`)

| Addon | Namespace | Helm Repo | Chart Version | App Version |
|---|---|---|---|---|
| **Traefik** | `traefik` | `https://traefik.github.io/charts` | **`43.1.0`** | `v3.8.0` |
| **External Secrets Operator** | `external-secrets` | `https://charts.external-secrets.io` | **`2.15.0`** | `v2.15.0` |
| **CloudNativePG** | `cnpg-system` | `https://cloudnative-pg.github.io/charts` | **`0.29.2`** | `1.30.2` |

## Lệnh cài đặt trên Windows PowerShell (`pwsh`)

```powershell
helm repo add traefik https://traefik.github.io/charts --force-update
helm repo add external-secrets https://charts.external-secrets.io --force-update
helm repo add cnpg https://cloudnative-pg.github.io/charts --force-update
helm repo update

# 1. Traefik
helm upgrade --install traefik traefik/traefik `
  -n traefik --create-namespace `
  --version 43.1.0 `
  -f k8s/addons/traefik/values.yaml

# 2. External Secrets Operator
helm upgrade --install external-secrets external-secrets/external-secrets `
  -n external-secrets --create-namespace `
  --version 2.15.0 `
  -f k8s/addons/external-secrets/values.yaml

# 3. CloudNativePG Operator
helm upgrade --install cnpg cnpg/cloudnative-pg `
  -n cnpg-system --create-namespace `
  --version 0.29.2 `
  -f k8s/addons/cnpg/values.yaml

# Xác nhận tất cả Pod addons ở trạng thái Running/Ready:
kubectl get pods -n traefik
kubectl get pods -n external-secrets
kubectl get pods -n cnpg-system
```
