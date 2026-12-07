# Ma Trận Luồng Mạng & Kiểm Chứng NetworkPolicy (`CIS 4.3.2`)

Tài liệu này là hợp đồng bàn giao giữa Thắng và Hoàng trước khi bật chính sách chặn mặc định hai chiều (`default-deny-all`) trong namespace `vleague`.

## 1. Ma trận Nguồn $\rightarrow$ Đích $\rightarrow$ Cổng (Namespace `vleague`)

| File Policy | Nguồn (Source) | Đích (Destination) | Giao thức / Cổng | Lý do nghiệp vụ |
|---|---|---|---|---|
| `01-allow-dns-egress.yaml` | Mọi Pod trong `vleague` | `kube-system` (`k8s-app=kube-dns`) | UDP/TCP `53` | Phân giải DNS nội bộ (`vleague-postgres-rw`, services) |
| `02-allow-traefik-ingress.yaml` | Namespace `traefik` | `vleague-web`, `vleague-api` | TCP `8080` | Traefik chuyển tiếp lưu lượng HTTPS đã giải mã từ Cloudflare |
| `03-allow-api-to-postgres.yaml` | `vleague-api`, `vleague-migration` | `cnpg.io/cluster=vleague-postgres` | TCP `5432` | Backend & Migration Job đọc/ghi PostgreSQL nội bộ |
| `04-allow-cnpg-operator-and-api.yaml` | Namespace `cnpg-system` | `cnpg.io/cluster=vleague-postgres` | TCP `8000`, `5432` | CNPG Operator giám sát và quản trị instance manager |
| `04-allow-cnpg-operator-and-api.yaml` | `cnpg.io/cluster=vleague-postgres` | Kubernetes API Endpoint (`/32`) | TCP `443` | CNPG instance manager đồng bộ trạng thái cụm với K8s API |
| `99-default-deny-all.yaml` | Mọi nguồn khác | Mọi Pod trong `vleague` | **DENY ALL** (Ingress & Egress) | Chặn mọi kết nối trái phép (vd: Pod FE hoặc Pod lạ gọi vào DB `5432`) |

## 2. Trình tự Apply & Kiểm chứng thực tế (Ngày 5)

```powershell
# 1. Lấy IP endpoint thực của Kubernetes API Server để điền vào 04-allow-cnpg-operator-and-api.yaml:
kubectl get endpoints kubernetes -n default -o jsonpath="{.subsets[0].addresses[0].ip}"

# 2. Apply Allow Rules TRƯỚC, Default-Deny CUỐI CÙNG:
kubectl apply -f k8s/workloads/hardened/wave3-network-policies/01-allow-dns-egress.yaml
kubectl apply -f k8s/workloads/hardened/wave3-network-policies/02-allow-traefik-ingress.yaml
kubectl apply -f k8s/workloads/hardened/wave3-network-policies/03-allow-api-to-postgres.yaml
kubectl apply -f k8s/workloads/hardened/wave3-network-policies/04-allow-cnpg-operator-and-api.yaml
kubectl apply -f k8s/workloads/hardened/wave3-network-policies/99-default-deny-all.yaml

# 3. Positive Test (phải trả về 200 OK và CNPG giữ trạng thái Healthy):
curl.exe -s https://tnvhoang.id.vn/api/health/ready
kubectl get cluster -n vleague

# 4. Negative Test (Pod ngoài chính sách phải bị TIMEOUT / EXIT_CODE=1 khi chạm DB 5432):
kubectl run netpol-probe -n vleague --rm -i --restart=Never `
  --image=busybox:1.36 `
  --overrides='{"spec":{"automountServiceAccountToken":false,"securityContext":{"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"netpol-probe","image":"busybox:1.36","command":["sh","-c","nc -zv -w 3 vleague-postgres-rw 5432; echo EXIT_CODE=$?"],"securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]}}}]}}'
```
