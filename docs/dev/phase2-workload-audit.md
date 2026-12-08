# Runbook kiểm tra sáu tiêu chí quyền và workload VLeague

Đối chiếu trên cùng context, namespace, policy và trạng thái cụm với CLI. Ghi CIS ID, tài nguyên, cấu hình quyết định, kết luận và người xác nhận. Dùng [hợp đồng policy](contracts.md#xác-nhận-trong-policy-context) để lưu xác nhận.

```powershell
$ns = 'vleague'
kubectl config current-context
kubectl get namespace $ns -o name
```

## 4.1.2 · Quyền đọc Secret · Manual

```powershell
kubectl -n $ns get role,rolebinding -o yaml
kubectl get clusterrole,clusterrolebinding -o yaml
```

Đối chiếu rule thuộc core API hoặc wildcard có quyền `get/list/watch` lên `secrets`. Xem wildcard, `resourceNames` và rule hiệu lực của aggregated ClusterRole. Ánh xạ `roleRef` tới subject, kể cả User biểu diễn ServiceAccount và group mặc định. RoleBinding giới hạn quyền theo namespace dù tham chiếu ClusterRole. ClusterRoleBinding có phạm vi toàn cụm. SA `default` có quyền đọc Secret hoặc app SA có wildcard trái policy thì `FAIL`. Với grant chưa xác nhận nhu cầu, phạm vi hoặc thành viên group, ghi `REVIEW`.

## 4.1.4 · ServiceAccount mặc định · Automated

```powershell
kubectl -n $ns get pod,deployment,statefulset,daemonset,replicaset,rc,job,cronjob -o yaml
kubectl -n $ns get sa default -o yaml
kubectl -n $ns get rolebinding -o yaml
kubectl get clusterrolebinding -o yaml
```

Kiểm tra `serviceAccountName` và `automountServiceAccountToken` ở Pod và template. Với CronJob, đọc `spec.jobTemplate.spec.template.spec`. SA để trống tương ứng `default`. Loại Pod đã kết thúc và ReplicaSet cũ thuộc Deployment đã scale về 0. Dùng SA `default`, binding trực tiếp thiếu ngoại lệ hoặc workload không cần token mà Pod spec chưa tắt automount thì `FAIL`. Kiểm tra thêm chính SA mặc định nếu policy yêu cầu tắt automount trên SA.

## 4.1.5 · Gắn token theo nhu cầu · Manual

```powershell
kubectl -n $ns get sa -o yaml
kubectl -n $ns get pod,deployment,statefulset,daemonset,replicaset,rc,job,cronjob -o yaml
```

Tính automount theo trường Pod, rồi trường SA, rồi mặc định `true`. Đối chiếu projected volume có `serviceAccountToken` với `volumeMounts` của regular, init và ephemeral container. Web, API và migration không cần Kubernetes API theo policy VLeague. Với CNPG, kiểm tra SA riêng và quyền của instance manager. Nhu cầu chưa rõ hoặc mục đích của audience riêng chưa xác nhận thì `REVIEW`.

## 4.2.1 · Pod Security Admission · Manual

```powershell
kubectl get namespace $ns --show-labels
```

Ghi `enforce` và `enforce-version`. `baseline` hoặc `restricted` đạt phần CIS. Khi thực hiện kiểm chứng lab, người có quyền submit có thể dùng `kubectl create --dry-run=server -f <pod-test.yaml>` với Pod spec đại diện và namespace kiểm thử có profile tương ứng. Ghi revision bộ manifest, profile và namespace mà bằng chứng xác nhận. Dry-run trên controller có thể chỉ cảnh báo ở template. Dùng dry-run trên Pod để quan sát quyết định admission. Khi thiếu bằng chứng, phần lab giữ `REVIEW`.

## 4.6.3 · Security context · Manual

```powershell
kubectl -n $ns get pod,deployment,statefulset,daemonset,replicaset,rc,job,cronjob -o yaml
kubectl -n $ns get pod -l cnpg.io/cluster=vleague-postgres -o name
```

Xem regular, init và ephemeral container. Trường `runAsNonRoot`, `runAsUser` và `seccompProfile` ở container ghi đè trường tương ứng ở Pod. Đọc `privileged`, `allowPrivilegeEscalation` và capability `add/drop` trực tiếp trên container. Kiểm tra `runAsNonRoot: true`, `privileged: false`, `allowPrivilegeEscalation: false`, `drop: [ALL]` và `RuntimeDefault` hoặc profile được duyệt. Ghi cấu hình dựa vào mặc định cần xác minh và ngoại lệ theo container cùng giá trị quan sát.

## 4.6.4 · Namespace riêng · Manual

```powershell
foreach ($scope in @($ns, 'default')) {
    kubectl -n $scope get pod,deployment,statefulset,daemonset,replicaset,rc,job,cronjob,svc,cm,pvc,ingress,sa,networkpolicy,rolebinding,resourcequota,ingressroute,clusters.postgresql.cnpg.io --show-labels
}
```

Nhận diện VLeague qua nhãn `app.kubernetes.io/part-of=vleague`, danh mục workload, owner và nhãn CNPG. Tài nguyên VLeague ở `default` thì `FAIL`. Đối tượng chưa rõ chủ sở hữu cần rà soát. Người có thẩm quyền đối chiếu riêng inventory Secret tại hai namespace qua metadata đã làm sạch và xác nhận quản trị namespace dựa trên RoleBinding, quota, NetworkPolicy, PSS và quyền sở hữu. Policy chỉ lưu kết quả và tham chiếu.
