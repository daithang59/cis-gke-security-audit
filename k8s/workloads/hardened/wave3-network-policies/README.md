# Ma Trận Luồng Mạng & Kiểm Chứng NetworkPolicy (`CIS 4.3.2`)

Tài liệu này là hợp đồng bàn giao giữa Thắng và Hoàng trước khi bật chính sách chặn mặc định hai chiều (`default-deny-all`) trong namespace `vleague`.

## 1. Ma trận Nguồn $\rightarrow$ Đích $\rightarrow$ Cổng (Namespace `vleague`)

| File Policy | Nguồn (Source) | Đích (Destination) | Giao thức / Cổng | Lý do nghiệp vụ |
|---|---|---|---|---|
| `allow-dns-egress.yaml` | Mọi Pod trong `vleague` | `kube-system` (`k8s-app in (kube-dns, node-local-dns)`) | UDP/TCP `53` | Phân giải DNS nội bộ (`vleague-postgres-rw`, services) |
| `allow-traefik-ingress.yaml` | Namespace `traefik` | `vleague-web`, `vleague-api` | TCP `8080` | Traefik chuyển tiếp lưu lượng HTTPS đã giải mã từ Cloudflare |
| `allow-api-to-postgres.yaml` | `vleague-api`, `vleague-migration` | `cnpg.io/cluster=vleague-postgres` | TCP `5432` | Backend & Migration Job đọc/ghi PostgreSQL nội bộ |
| `allow-cnpg-operator-and-api.yaml` | Namespace `cnpg-system` | `cnpg.io/cluster=vleague-postgres` | TCP `8000`, `5432` | CNPG Operator giám sát và quản trị instance manager |
| `allow-cnpg-operator-and-api.yaml` | `cnpg.io/cluster=vleague-postgres` | Kubernetes API Endpoint (`/32`) | TCP `443` | CNPG instance manager đồng bộ trạng thái cụm với K8s API |
| `default-deny-all.yaml` | Mọi nguồn khác | Mọi Pod trong `vleague` | **DENY ALL** (Ingress & Egress) | Chặn mọi kết nối trái phép (vd: Pod FE hoặc Pod lạ gọi vào DB `5432`) |

## 2. Trình tự Apply & Kiểm chứng thực tế (Ngày 5)

Một rule `allow` có thể bắt đầu cô lập chiều Ingress hoặc Egress của các Pod mà nó chọn. Kiểm tra đủ các luồng API, DNS và CNPG sau khi áp dụng nhóm allow, rồi mới bật `default-deny-all`.

```powershell
# 1. Xác nhận IPv4 endpoint. Dùng -AutoDetectK8sApiIp hoặc -K8sApiEndpointIp ở script render.
kubectl get endpointslices -n default -l kubernetes.io/service-name=kubernetes -o wide

# 2. Kiểm tra và áp dụng nhóm allow trước.
kubectl diff -f reports/rendered-k8s/wave3-allow.yaml
kubectl apply --dry-run=server -f reports/rendered-k8s/wave3-allow.yaml
kubectl apply -f reports/rendered-k8s/wave3-allow.yaml
curl.exe --fail-with-body -sS https://tnvhoang.id.vn/api/health/ready
kubectl get cluster -n vleague

# 3. Khi API và CNPG đều ổn, áp dụng default-deny.
kubectl apply --dry-run=server -f reports/rendered-k8s/wave3-default-deny.yaml
kubectl apply -f reports/rendered-k8s/wave3-default-deny.yaml

# 4. Positive Test (phải trả về 200 OK và CNPG giữ trạng thái Healthy):
curl.exe --fail-with-body -sS https://tnvhoang.id.vn/api/health/ready
kubectl get cluster -n vleague

# 5. Negative Test (Pod ngoài chính sách phải bị TIMEOUT / EXIT_CODE=1 khi chạm DB 5432):
kubectl run netpol-probe -n vleague --rm -i --restart=Never `
  --image=busybox:1.36 `
  --overrides='{"spec":{"automountServiceAccountToken":false,"securityContext":{"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"netpol-probe","image":"busybox:1.36","command":["sh","-c","nc -zv -w 3 vleague-postgres-rw 5432; echo EXIT_CODE=$?"],"securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]}}}]}}'
```
