# Đối chiếu thủ công Giai đoạn 3

Dùng cùng project, cluster, kubeconfig, namespace và policy của lần chạy CLI. Các lệnh dưới đây đọc bằng chứng trên cụm VLeague. [Hướng dẫn chạy audit](../../cis/README.md#chạy-audit-và-xuất-báo-cáo-trên-máy-local) · [Hợp đồng CLI](contracts.md)

```powershell
$project = 'cis-gke-vleague-lab'
$cluster = 'vleague-gke-standard'
$location = 'asia-southeast1-a'
$namespace = 'vleague'
$kube = @('--context', "gke_${project}_${location}_${cluster}", '-n', $namespace)
```

## Mạng — 4.3.1 và 4.3.2

```powershell
gcloud container clusters describe $cluster --project $project --location $location --format='yaml(networkConfig.datapathProvider,networkPolicy,addonsConfig.networkPolicyConfig)'
kubectl @kube get networkpolicies -o yaml
```

Đối chiếu Dataplane V2 hoặc các điều kiện Calico với `evidence.cis_enforcement`. Với lab, tìm policy có `podSelector: {}` và danh sách rule trống cho từng chiều. Chấm `PASS` cho luồng được phép nếu thử kết nối thành công và cho luồng ngoài ma trận nếu phép thử xác nhận bị chặn. Probe cần khởi chạy và phân giải được đích trước khi thử kết nối DB. [Ma trận và quy trình thử traffic](../../k8s/workloads/hardened/wave3-network-policies/README.md)

Nhập kết quả vào `controls_context."4.3.2".traffic_test` với `approved_by`, `reason`, `evidence_ref`, `manifest_revision`, `policy_fingerprint` và `flows`. Lấy revision từ manifest đã triển khai, điền cùng giá trị vào `source_control.manifest_revision` và sao chép fingerprint từ `evidence.lab_default_deny.policy_fingerprint`. `flows` có bảy khóa dưới đây, mỗi giá trị là `PASS` hoặc `FAIL`.

| Khóa | Phép đối chiếu |
| --- | --- |
| `dns` | Pod phân giải được Service nội bộ qua DNS. |
| `traefik-to-app` | Traefik truy cập được FE và API. |
| `api-to-postgres` | API tới được PostgreSQL. |
| `migration-to-postgres` | Job migration tới được PostgreSQL. |
| `cnpg-operator-to-postgres` | CNPG Operator tới được Pod PostgreSQL theo ma trận. |
| `postgres-to-kubernetes-api` | CNPG instance manager liên lạc được với Kubernetes API. |
| `unapproved-to-postgres` | Pod ngoài chính sách phân giải được đích nhưng bị chặn khi kết nối DB. |

## Secret — 4.4.1 và 4.4.2

```powershell
$workloads = (kubectl @kube get deploy,sts,ds,job,cronjob,pod -o json | ConvertFrom-Json).items
foreach ($workload in $workloads) {
    $spec = $workload.spec
    if ($workload.kind -eq 'CronJob') { $spec = $spec.jobTemplate.spec.template.spec }
    elseif ($workload.kind -ne 'Pod') { $spec = $spec.template.spec }
    foreach ($container in (@($spec.containers) + @($spec.initContainers))) {
        foreach ($envEntry in $container.env) {
            if ($envEntry.valueFrom.secretKeyRef) {
                Write-Output "$($workload.kind)/$($workload.metadata.name) $($container.name) secretKeyRef $($envEntry.name)"
            }
        }
        foreach ($source in $container.envFrom) {
            if ($source.secretRef) {
                Write-Output "$($workload.kind)/$($workload.metadata.name) $($container.name) secretRef $($source.secretRef.name)"
            }
        }
    }
}
Remove-Variable workloads, workload, spec, container, envEntry, source -ErrorAction SilentlyContinue

gcloud container clusters describe $cluster --project $project --location $location --format='value(workloadIdentityConfig.workloadPool)'
kubectl @kube get secretstore,externalsecret
kubectl @kube get externalsecret -o 'custom-columns=NAME:.metadata.name,STORE:.spec.secretStoreRef.name,TARGET:.spec.target.name,REFRESH:.status.refreshTime'
gcloud secrets describe vleague-database-url --project $project --format='value(name)'
```

Với `4.4.1`, đối chiếu tham chiếu env và các mount của volume có nguồn Secret. CLI kiểm tra literal ở `DATABASE_URL`, `JWT_ACCESS_SECRET`, `JWT_REFRESH_SECRET` và `POSTGRES_PASSWORD` và ghi tên biến vào báo cáo. Với `4.4.2`, chạy `gcloud secrets describe` cho từng tên Secret Manager trong kết quả. Đối chiếu annotation GSA trên KSA, trạng thái `Ready` của ESO, Secret đích được API và migration tham chiếu, và Secret bootstrap của CNPG. Người duyệt kiểm tra thêm các binding IAM/RBAC và phạm vi truy cập của danh tính ESO.

Khi hoàn tất, điền `controls_context."4.4.2".signoff` gồm `approved_by`, `reason`, `evidence_ref`, `result` (`PASS` hoặc `FAIL`) và `chain_fingerprint` từ `evidence.chain_fingerprint`. Kết quả có thể trở lại `REVIEW` khi chuỗi cấu hình thay đổi và cần xác nhận lại.

## Image — 5.1.1

```powershell
kubectl @kube get pods -o 'custom-columns=NAME:.metadata.name,IMAGE:.spec.containers[*].image,IMAGE_ID:.status.containerStatuses[*].imageID'
gcloud services list --enabled --project $project --filter='config.name:artifactregistry.googleapis.com OR config.name:containerscanning.googleapis.com' --format='value(config.name)'
gcloud artifacts repositories describe vleague-images --project $project --location asia-southeast1 --format='table(format,vulnerabilityScanningConfig.enablementState)'
```

Đối chiếu thêm image trong Deployment, Job migration và init container với `evidence.images`. Dùng `gcloud artifacts docker images describe` với tham chiếu `IMAGE@sha256:…` để kiểm tra digest. Nếu image ở project khác, kiểm tra API tại project chứa image. `5.1.1` phản ánh việc bật scanning ở repository.

## Lưu trữ — 5.9.1

```powershell
kubectl @kube get pvc -l cnpg.io/cluster=vleague-postgres -o 'custom-columns=NAME:.metadata.name,CLASS:.spec.storageClassName,PV:.spec.volumeName,STATUS:.status.phase'
kubectl @kube get storageclass pd-cmek -o yaml
# Thay PV_NAME, DISK_NAME và vị trí bằng giá trị của từng PVC/PV.
kubectl @kube get pv PV_NAME -o 'custom-columns=CLASS:.spec.storageClassName,DRIVER:.spec.csi.driver,DISK:.spec.csi.volumeHandle'
gcloud compute disks describe DISK_NAME --project $project --zone $location --format='value(diskEncryptionKey.kmsKeyName)'
```

Với disk regional, thay `--zone` bằng `--region` và dùng project/vị trí trong `volumeHandle`. Kiểm tra mọi PVC dữ liệu và WAL của CNPG. Đối chiếu khóa StorageClass và khóa trên từng disk với `controls_context."5.9.1".approved_kms_keys`. Khóa StorageClass xác nhận cấu hình cấp disk mới. Khóa trả về từ Compute Engine xác nhận CMEK của volume đang dùng.
