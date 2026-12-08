# Hợp đồng CLI audit GKE Standard — Giai đoạn 1

`list-rules` công bố 12 control trong [ma trận đồ án](target/01_TongQuan_NoiDung_DoAn.md). `audit` thực thi CIS 4.1.4 (Level 1, Automated, trang 40–41) bằng Kubernetes API chỉ đọc. Các control `NOT_IMPLEMENTED` xuất hiện trong danh mục và đứng ngoài `findings` và `summary`.

## Chạy Local

Cài package từ gốc repo. Dùng policy context mà nhóm đã xác nhận. Khi chuẩn bị smoke test, có thể lấy [bản nháp bàn giao](../k8s/handoff/policy-context.draft.yaml), thay placeholder project và kiểm tra `environment` trước khi chạy. Policy context chỉ chứa metadata phi nhạy cảm.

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
  --out-dir './artifacts/audit-output'
```

Nếu bỏ `--kubeconfig`, CLI dùng `KUBECONFIG` hoặc `~/.kube/config`. Context mặc định là `gke_<project>_<location>_<cluster>`. `--kube-context` có thể chọn tên context khác nếu context đó tham chiếu cùng tên cluster chuẩn của gcloud trong kubeconfig. Kubeconfig do gcloud tạo dùng `gke-gcloud-auth-plugin`.

| Mã thoát | Ý nghĩa |
| --- | --- |
| `0` | Audit hoàn thành và ghi báo cáo. Kết luận tuân thủ đọc từ `report.json`, kể cả `FAIL`. |
| `1` | Lỗi kết nối, thu thập hoặc xuất báo cáo. Khi API lỗi, CLI ghi finding `ERROR` và bằng chứng đã thu được nếu thư mục đầu ra ghi được. |
| `2` | Tham số CLI hoặc policy context không hợp lệ. |

## Đầu ra cho Thái

- `report.json` có `schema_version`, `cluster_info`, `summary` và `findings`. Schema hiện là `1.0`. `cluster_info` gồm `project_id`, `cluster_name`, `location`, `namespace`, `mode`, `benchmark_version`, `timestamp` và `tool_version`.
- `summary` đếm một lần mỗi finding cấp control. Luôn có đủ `PASS`, `FAIL`, `REVIEW`, `N/A`, `ERROR`. `findings` chứa `cis_id`, `title`, `level`, `assessment_type`, `resource`, `status`, `evidence`, `reason` và `timestamp`.
- `report.html` hiển thị cùng kết quả, mở được ngoại tuyến. Khi tích hợp CI, lưu cả hai tệp nếu chúng tồn tại, kể cả khi CLI thoát `1`. Đọc `.summary` để xác định số finding theo trạng thái.
- Khi triển khai `4.3.2`, dành `evidence.cis_enforcement` cho kết quả theo Audit Procedure và `evidence.lab_default_deny` cho kiểm chứng mở rộng của nhóm. Mỗi phần chứa `status`, `reason` và bằng chứng. Phần lab dùng `REVIEW` nếu còn thiếu phép thử traffic.

[JSON mẫu được tạo từ fixture](examples/phase1-report.json). Cụm, tài nguyên và mốc thời gian của mẫu là dữ liệu kiểm thử.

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
