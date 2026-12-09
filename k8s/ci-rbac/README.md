# RBAC chỉ đọc cho Remote Audit

Kustomization này cấp quyền Kubernetes cho danh tính `sa-cis-auditor@cis-gke-vleague-lab.iam.gserviceaccount.com`. Workflow [`remote-audit.yml`](../../.github/workflows/remote-audit.yml) dùng danh tính này qua GitHub OIDC/WIF. Bộ quyền bám theo bảng *Quyền Kubernetes cho runner* trong [hợp đồng CLI](../../docs/dev/contracts.md).

| Tài nguyên | Phạm vi | Quyền |
| --- | --- | --- |
| `ClusterRole` + `ClusterRoleBinding` `cis-auditor-cluster-read` | Cấp cụm | `get` Namespace `vleague`, `list` ClusterRole/ClusterRoleBinding, `get` PersistentVolume và StorageClass |
| `ClusterRole` `cis-auditor-inventory-read` + 2 `RoleBinding` | `vleague` và `default` | `list` workload, Service, ConfigMap, PVC, ServiceAccount, ResourceQuota, Ingress, NetworkPolicy, RoleBinding, IngressRoute, CNPG Cluster |
| `Role` + `RoleBinding` `cis-auditor-target-read` | `vleague` | `list` Role, SecretStore, ExternalSecret |

Danh tính này **không có quyền đọc `secrets`** và không có verb ghi nào (`create`, `update`, `patch`, `delete`). `ClusterRole` inventory chỉ là khuôn quyền: nó chỉ có hiệu lực trong 2 namespace được gắn `RoleBinding`.

## Áp dụng

Chỉ áp dụng sau khi addon Traefik, ESO và CNPG đã cài xong, vì namespace `vleague` phải tồn tại trước. RBAC tham chiếu CRD theo tên nên không cần CRD có sẵn.

```powershell
kubectl config current-context
kubectl diff -k k8s/ci-rbac
kubectl apply -k k8s/ci-rbac
```

## Kiểm tra quyền

```powershell
$sa = 'sa-cis-auditor@cis-gke-vleague-lab.iam.gserviceaccount.com'
kubectl auth can-i list pods -n vleague --as $sa                 # yes
kubectl auth can-i list externalsecrets.external-secrets.io -n vleague --as $sa   # yes
kubectl auth can-i get secrets -n vleague --as $sa               # phải là no
kubectl auth can-i list secrets -n vleague --as $sa              # phải là no
kubectl auth can-i delete pods -n vleague --as $sa               # phải là no
```

Workflow remote audit cũng chạy các phép kiểm tra `can-i` này trước khi audit và ghi kết quả vào Job Summary.

## Quan hệ với IAM

GKE cộng quyền IAM và RBAC: một yêu cầu được chấp nhận nếu **một trong hai** cho phép. `sa-cis-auditor` đang có `roles/container.viewer` ở cấp project. Role này vốn đã cho đọc phần lớn đối tượng Kubernetes (trừ Secret), nên RBAC ở đây là lớp khai báo tường minh theo hợp đồng chứ chưa phải giới hạn chặt nhất. Muốn RBAC là nguồn quyền duy nhất, có thể thay `roles/container.viewer` bằng một custom role chỉ gồm `container.clusters.get` và `container.clusters.connect`. Thay đổi đó thuộc `terraform/shared` và cần Thắng duyệt.
