# Hợp đồng CLI audit GKE Standard

`list-rules` công bố 12 control và `audit` đánh giá cả 12 qua Kubernetes và Google Cloud API chỉ đọc. [Ma trận đồ án](../target/01_TongQuan_NoiDung_DoAn.md) · [Runbook Giai đoạn 2](phase2-workload-audit.md) · [Runbook Giai đoạn 3](phase3-cloud-audit.md)

## Chạy Local

Cài package từ gốc repo. Dùng policy context mà nhóm đã xác nhận. Khi chuẩn bị smoke test, có thể lấy [bản nháp bàn giao](../../k8s/handoff/policy-context.draft.yaml), thay placeholder project và kiểm tra `environment` trước khi chạy. Policy context chỉ chứa metadata phi nhạy cảm.

```powershell
python -m pip install -e './cis[dev]'
cis-gke-audit list-rules
cis-gke-audit audit `
  --project cis-gke-vleague-lab `
  --cluster vleague-gke-standard `
  --location asia-southeast1-a `
  --namespace vleague `
  --kubeconfig 'C:\Users\Tnvho\.kube\config' `
  --context-file './policy-context.yaml' `
  --out-dir './reports/cis-phase2-smoke'
```

Nếu bỏ `--out-dir`, CLI ghi `report.json` và `report.html` vào `./reports/` tính từ thư mục đang chạy lệnh. Chọn một thư mục con như `./reports/before` hoặc `./reports/after` để lưu riêng từng lần đo.

Nếu bỏ `--kubeconfig`, CLI dùng `KUBECONFIG` hoặc `~/.kube/config`. Context mặc định là `gke_<project>_<location>_<cluster>`. `--kube-context` có thể chọn tên context khác nếu context đó tham chiếu cùng tên cluster chuẩn của gcloud trong kubeconfig. Kubeconfig do gcloud tạo dùng `gke-gcloud-auth-plugin`. Google Cloud API dùng ADC từ `gcloud auth application-default login` trên local hoặc credentials do bước WIF tạo trên runner.

| Mã thoát | Ý nghĩa |
| --- | --- |
| `0` | Audit hoàn thành và ghi báo cáo. Kết luận tuân thủ đọc từ `report.json`, kể cả `FAIL`. |
| `1` | Lỗi kết nối, thu thập hoặc xuất báo cáo. Finding phụ thuộc nguồn lỗi nhận `ERROR` và giữ bằng chứng đã thu được. Lỗi thu thập riêng trong `lab_default_deny` cũng trả mã thoát `1`. |
| `2` | Tham số CLI hoặc policy context không hợp lệ. |

## Đầu ra cho Thái

- `report.json` có `schema_version`, `cluster_info`, `summary` và `findings`. Schema hiện là `1.0`. `cluster_info` gồm `project_id`, `cluster_name`, `location`, `namespace`, `mode`, `benchmark_version`, `timestamp` và `tool_version`.
- `summary` đếm một lần mỗi finding cấp control, tổng bằng 12. Luôn có đủ `PASS`, `FAIL`, `REVIEW`, `N/A`, `ERROR`. `findings` chứa `cis_id`, `title`, `level`, `assessment_type`, `resource`, `status`, `evidence`, `reason` và `timestamp`. `assessment_type` giữ nguyên nhãn chính thức của CIS.
- `report.html` hiển thị cùng kết quả, mở được ngoại tuyến. Khi tích hợp CI, lưu cả hai tệp nếu chúng tồn tại, kể cả khi CLI thoát `1`. Đọc `.summary` để xác định số finding theo trạng thái.
- Runner dùng `audit --execution remote` để gắn nhãn Remote CLI trong HTML. Artifact bàn giao để đối chiếu gồm JSON schema 1.0 và metadata lần đo, trong đó có commit CLI, revision manifest, commit ứng dụng, digest FE/BE và SHA-256 của policy. [Hợp đồng nhập artifact và đối chiếu](phase4-comparison.md)
- `4.3.2` có `evidence.cis_enforcement` và `evidence.lab_default_deny`. Mỗi phần chứa `status`, `reason` và bằng chứng. Finding cấp control lấy trạng thái từ `cis_enforcement`. Phần lab có cấu hình đạt nhưng thiếu phép thử traffic phù hợp nhận `REVIEW`.

[JSON mẫu Giai đoạn 2](../examples/phase2-report.json) dùng dữ liệu kiểm thử và minh họa cấu trúc trước khi bổ sung sáu mục Giai đoạn 3.

## Quyền Kubernetes cho runner

| Cấp quyền | Verb | API group và tài nguyên |
| --- | --- | --- |
| Cấp cụm | `get` | Core `namespaces`. Có thể giới hạn vào namespace đích bằng `resourceNames`. |
| Cấp cụm | `list` | `rbac.authorization.k8s.io` — `clusterroles`, `clusterrolebindings`. |
| Cấp cụm | `get` | Core `persistentvolumes` và `storage.k8s.io` `storageclasses` được PVC/CNPG tham chiếu. |
| Namespace đích và `default` | `list` | Core — `pods`, `replicationcontrollers`, `services`, `configmaps`, `persistentvolumeclaims`, `serviceaccounts`, `resourcequotas`. |
| Namespace đích và `default` | `list` | `apps` — `deployments`, `replicasets`, `statefulsets`, `daemonsets`. `batch` — `jobs`, `cronjobs`. |
| Namespace đích và `default` | `list` | `networking.k8s.io` — `ingresses`, `networkpolicies`. `rbac.authorization.k8s.io` — `rolebindings`. |
| Namespace đích và `default` | `list` | `traefik.io` — `ingressroutes`. `postgresql.cnpg.io` — `clusters`. |
| Namespace đích | `list` | `rbac.authorization.k8s.io` — `roles`. |
| Namespace đích | `list` | `external-secrets.io` — `secretstores`, `externalsecrets`. |

CLI dùng `PartialObjectMetadataList` để kiểm kê tài nguyên, gồm cả ConfigMap. Kubernetes RBAC cấp quyền theo tài nguyên và verb, vì vậy danh tính có quyền `list configmaps` vẫn có thể dùng quyền đó bằng yêu cầu API thông thường. Danh tính CLI không cần quyền đọc Secret. 4.1.2 xét Kubernetes RBAC trong namespace đích và các binding cấp cụm.

## Quyền Google Cloud cho runner

| Nguồn | Quyền cần có |
| --- | --- |
| GKE configuration | `container.clusters.get` |
| Trạng thái API | `serviceusage.services.get` trên project của image repository |
| Artifact Registry | `artifactregistry.repositories.get`, `artifactregistry.dockerimages.get` |
| Secret Manager | `secretmanager.secrets.get` cho các secret mà ESO tham chiếu. Có thể cấp `roles/secretmanager.viewer` trên từng secret để đọc metadata. |
| Compute Disk | `compute.disks.get` cho Persistent Disk zonal hoặc regional |

Runner dùng danh tính `sa-cis-auditor` qua GitHub OIDC/WIF. Phần Secret Manager yêu cầu bổ sung quyền metadata cho runner nếu cấu hình IAM hiện tại chưa cấp quyền này. [Secret Manager IAM](https://docs.cloud.google.com/secret-manager/docs/access-control)

## Xác nhận trong policy context

Policy cũ vẫn đọc được. Mục thiếu xác nhận có thể nhận `REVIEW` khi không có lỗi thu thập hoặc vi phạm xác định. Mỗi xác nhận chứa `approved_by`, `reason` và `evidence_ref` trỏ tới biên bản hoặc bằng chứng đã làm sạch.

| CIS ID | Trường xác nhận trong `controls_context` |
| --- | --- |
| 4.1.2 | `approved_grants[]` đối chiếu binding, role, subject và bộ `api_groups/resources/verbs/resource_names`. Namespace của đối tượng cấp cụm để trống. `identity_review` lưu biên bản xác minh thành viên các group và nhu cầu truy cập trong phạm vi audit. |
| 4.1.5 | `approved_api_access[]` xác nhận RBAC tối thiểu theo `kind/namespace/name/service_account`. Dùng `kind: Cluster` và tên cụm PostgreSQL cho Pod thuộc CNPG. Có thể khai báo `audiences` cụ thể cho workload cần Kubernetes API. |
| 4.2.1 | `dry_run` chứa `namespace`, `profile`, `enforce_version` (mặc định `latest`), `manifest_revision` và `result`. Điền cùng revision bộ manifest vào `source_control.manifest_revision`. Finding chính phản ánh enforcement CIS. Kết quả riêng của lab ở `evidence.lab_dry_run`. |
| 4.6.3 | `approved_exceptions[]` xác nhận theo tài nguyên, loại/tên container, `check` và `observed_value`. Sao chép chuỗi `approval_value` từ evidence để ràng buộc duyệt theo giá trị quan sát. Cấu hình đã xác định vi phạm vẫn ra `FAIL`. |
| 4.6.4 | `secret_inventory[]` theo từng namespace được kiểm và `governance` cho namespace đích. Cả hai lưu `namespace` và `result` là `PASS` hoặc `FAIL`. |

## Quyết định đánh giá 4.1.4

- Phạm vi output là namespace được yêu cầu. Tài nguyên đọc gồm Pod đang hoạt động, template Deployment, StatefulSet, DaemonSet, ReplicaSet, ReplicationController, Job và CronJob, ServiceAccount và RoleBinding của namespace, cùng ClusterRoleBinding. Bỏ Pod đã kết thúc và ReplicaSet cũ thuộc Deployment khi đã scale về 0. Job template đã tồn tại vẫn được đánh giá.
- Tính ServiceAccount mặc định khi workload bỏ `serviceAccountName`. Kiểm tra subject trực tiếp kiểu `ServiceAccount` hoặc tên User Kubernetes tương ứng. Collector không suy diễn quyền qua group. Với Pod do controller sinh, tra nhu cầu token theo chuỗi owner nếu tìm được workload trong policy. Pod CNPG được đối chiếu theo nhãn cụm và namespace đã khai báo.
- Dùng `workloads.application[].requires_k8s_api_token` và khai báo tương ứng của database để diễn giải nhu cầu. Với workload đã xác nhận không cần token, audit kiểm tra `automountServiceAccountToken: false` trên Pod spec hoặc template. Khi thông tin nhu cầu còn thiếu và Pod spec chưa tắt tự gắn token, dùng `REVIEW` nếu không có vi phạm xác định khác.
- Nếu có ngoại lệ, thêm `controls_context.'4.1.4'.approved_default_bindings` với `kind`, `namespace`, `name`, `reason`, `approved_by`. Để `namespace` trống cho ClusterRoleBinding. `default_token_disable_required: true` yêu cầu ServiceAccount `default` đặt `automountServiceAccountToken: false` theo policy của lab.

Đối chiếu nhanh cấu hình trên cụm bằng phép đọc `kubectl get`, ví dụ

```powershell
kubectl -n vleague get deployment,job -o 'custom-columns=NAME:.metadata.name,SA:.spec.template.spec.serviceAccountName,AUTOMOUNT:.spec.template.spec.automountServiceAccountToken'
kubectl -n vleague get pods -o 'custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken,PHASE:.status.phase'
kubectl -n vleague get serviceaccount default -o 'custom-columns=NAME:.metadata.name,AUTOMOUNT:.automountServiceAccountToken'
kubectl -n vleague get rolebinding
kubectl get clusterrolebinding
```

Ở hai lệnh binding, kiểm tra `subjects` của binding liên quan để đối chiếu định danh `default` trong `vleague`. Kết quả smoke test chỉ trở thành mốc Before hoặc After khi nhóm xác nhận trạng thái triển khai tương ứng.
