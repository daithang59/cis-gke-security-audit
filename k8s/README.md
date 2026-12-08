# Triển khai VLeague trên GKE Standard

Kustomize dựng manifest cho StorageClass, platform và các trạng thái workload. Helm quản lý Traefik, External Secrets Operator (ESO) và CloudNativePG (CNPG). PowerShell điền các thông số của lab và xuất YAML để nhóm xem trước khi tự áp dụng.

## Cấu trúc

```text
k8s/
├── cluster/                 StorageClass pd-cmek
├── addons/                  Helm values và hướng dẫn cài CRD
├── platform/
│   ├── namespace/           Namespace vleague ở trạng thái Before
│   ├── external-secrets/    ESO ServiceAccount, SecretStore, ExternalSecret
│   ├── database/            CNPG Cluster PostgreSQL 16
│   └── pod-security/        Overlay namespace cho Pod Security Admission
├── workloads/
│   ├── base/                Web, API, Job migration, ConfigMap, Services, IngressRoute
│   ├── baseline/            Trạng thái Before
│   └── hardened/
│       ├── wave1-identity-secrets/   Overlay từ baseline
│       ├── wave2-pod-security/       Overlay từ wave1
│       └── wave3-network-policies/   Hai bước allow/ và default-deny/
└── scripts/                 Render, kiểm thử, thu bằng chứng, teardown
```

## Render và xem trước

Chạy [script render](scripts/README.md) từ thư mục gốc. Cung cấp Project ID, hai image digest từ luồng build và IPv4 của Kubernetes API endpoint để dựng đủ 10 tệp. Hai digest được dùng xuyên suốt Before/After. Nếu chỉ có Project ID, script dựng bốn tệp đầu để chuẩn bị cluster và platform. Các tệp nguồn chứa placeholder, vì vậy dùng YAML đã render trong `artifacts/rendered-k8s/` để thao tác với cụm.

## Thứ tự áp dụng thủ công

1. Cài các [Helm add-on](addons/README.md) và xác nhận các CRD đã sẵn sàng. Áp dụng `cluster.yaml` rồi `namespace.yaml`. Tạo TLS Secret `vleague-origin-tls` trong namespace `vleague` nếu cụm chưa có. Giữ chứng chỉ và khóa riêng ngoài Git.
2. Áp dụng `external-secrets.yaml`. Chờ cả hai `ExternalSecret` báo `SecretSynced` rồi áp dụng `database.yaml`. Kiểm tra CNPG healthy và Persistent Disk dùng khóa CMEK đã chọn.
3. Áp dụng `baseline.yaml`. Chờ Job migration `Complete`, Web/API `Ready` và kiểm thử đăng nhập, gọi API và đọc/ghi DB. Thu bằng chứng **Before** trước khi sang wave 1.
4. Trước mỗi lần chuyển sang wave 1 hoặc wave 2, kiểm tra diff và xóa Job `vleague-migration` cũ để tạo Job với Pod template mới. Áp dụng `wave1.yaml`, chờ rollout và Job hoàn thành rồi smoke test. Sau đó lặp lại với `wave2.yaml`. Hai tệp chứa trạng thái workload tích lũy, nên Service và IngressRoute có mặt ở cả hai.
5. Chạy `kubectl apply --dry-run=server -f artifacts/rendered-k8s/pod-security.yaml`. Xem cảnh báo về Pod hiện hành trước khi áp dụng thật `pod-security.yaml`. Namespace sẽ có `enforce=baseline`, `warn=restricted` và `audit=restricted`. Chạy kiểm thử wave 2 sau khi bật nhãn. Dùng `namespace.yaml` cho giai đoạn bootstrap; áp dụng lại tệp này sau bước PSS có thể gỡ nhãn hardening.
6. Xem [ma trận luồng mạng](workloads/hardened/wave3-network-policies/README.md). Áp dụng `wave3-allow.yaml` và kiểm tra Web/API/CNPG. Sau đó áp dụng `wave3-default-deny.yaml`, kiểm thử luồng được phép và bị chặn, rồi thu bằng chứng **After**.

Kiểm tra `kubectl config current-context` trước khi dùng các lệnh dưới đây. Chọn đúng **một tệp** cho giai đoạn đang thực hiện.

```powershell
$manifest = 'artifacts/rendered-k8s/baseline.yaml'
kubectl diff -f $manifest
kubectl apply --dry-run=server -f $manifest
kubectl apply -f $manifest
```

`kubectl diff` trả mã `1` khi phát hiện khác biệt. Khi dry-run cho wave 1 hoặc wave 2 báo `Job.spec.template` bất biến, xem riêng diff của các tài nguyên còn lại, xử lý Job cũ theo bước 4 rồi thử lại. Áp dụng một overlay cũ trên namespace đã hardened không tự xóa các ServiceAccount hoặc NetworkPolicy đã tạo ở đợt sau. Dùng trạng thái cụm phù hợp trước khi đo lại Before.
