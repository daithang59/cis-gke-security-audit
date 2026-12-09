# CIS GKE Security Audit

Đồ án **Lập trình kịch bản tự động hóa** triển khai **VLeague trên GKE Standard** và đánh giá cấu hình bảo mật theo **CIS Google Kubernetes Engine (GKE) Benchmark v2.0.0**. VLeague gồm frontend **ReactJS**, backend **NestJS** và **PostgreSQL 16** do CloudNativePG quản lý.

Phạm vi tập trung vào workload chạy trên worker node và các cấu hình, dịch vụ hỗ trợ ứng dụng. Nhóm đối chiếu bằng chứng kiểm tra thủ công, audit tự động trên máy local và luồng audit từ xa theo kế hoạch, rồi so sánh cấu hình trước và sau hardening. CLI thu thập bằng chứng chỉ đọc và xuất báo cáo HTML, JSON. [Hướng dẫn dùng công cụ Python](cis/README.md)

## Thành viên

| Thành viên | Phụ trách |
| --- | --- |
| Huỳnh Lê Đại Thắng | Hạ tầng Google Cloud, manifest Kubernetes, triển khai VLeague và kiểm thử sau hardening. |
| Trần Nguyễn Việt Hoàng | Công cụ audit Python, runbook kiểm tra thủ công, đối chiếu bằng chứng và báo cáo HTML/JSON. |
| Bùi Ngọc Thái | CI/CD, build và đẩy image, xác thực OIDC/WIF và tích hợp audit từ xa. |

[Phân công chi tiết](docs/target/02_PhanCong_CongViec.md) · [Lộ trình đồ án](docs/target/03_LoTrinh_ThucHien.md)

## Phạm vi 12 tiêu chí CIS

Danh mục gồm **4 tiêu chí Automated** và **8 tiêu chí Manual** theo nhãn chính thức của CIS. Bảng dưới đây mô tả phạm vi toàn đồ án. Tiến độ triển khai từng rule được ghi trong [README của CLI](cis/README.md#phạm-vi-đã-triển-khai).

| CIS ID | Nhãn CIS | Nội dung trong đồ án |
| --- | --- | --- |
| 4.1.2 | Level 1 · Manual | Giới hạn quyền đọc Kubernetes Secret qua RBAC. |
| 4.1.4 | Level 1 · Automated | Tránh dùng ServiceAccount mặc định cho workload. |
| 4.1.5 | Level 1 · Manual | Chỉ gắn ServiceAccount token khi workload cần Kubernetes API. |
| 4.2.1 | Level 1 · Manual | Áp dụng Pod Security Standards `baseline` hoặc `restricted` ở chế độ `enforce`. |
| 4.3.1 | Level 1 · Manual | Xác minh cơ chế thực thi NetworkPolicy qua GKE Dataplane V2 hoặc Calico. |
| 4.3.2 | Level 2 · Automated | Kiểm tra NetworkPolicy theo CIS và kiểm chứng thêm default-deny cùng luồng mạng thực tế của VLeague. |
| 4.4.1 | Level 2 · Automated | Ưu tiên gắn Secret dưới dạng tệp thay vì biến môi trường. |
| 4.4.2 | Level 2 · Manual | Kiểm tra lưu trữ Secret bên ngoài qua Google Secret Manager và cơ chế đồng bộ vào workload. |
| 4.6.3 | Level 2 · Manual | Kiểm tra security context của Pod và container. |
| 4.6.4 | Level 2 · Manual | Triển khai workload trong namespace riêng. |
| 5.1.1 | Level 2 · Automated | Xác minh quét lỗ hổng image tại Artifact Registry. |
| 5.9.1 | Level 2 · Manual | Xác minh Google Cloud KMS bảo vệ ổ đĩa PostgreSQL qua StorageClass dùng CMEK. |

[Ma trận bằng chứng và kỳ vọng Before/After](docs/target/01_TongQuan_NoiDung_DoAn.md)

## Kiến trúc hệ thống

- **Hạ tầng và ứng dụng.** Terraform quản lý VPC, GKE Standard và các dịch vụ Google Cloud. Kustomize tổ chức manifest theo tầng `cluster`, `platform` và `workloads`. Helm quản lý Traefik, External Secrets Operator và CloudNativePG.
- **Luồng phục vụ.** Cloudflare chuyển lưu lượng HTTPS qua Load Balancer đến Traefik. Traefik định tuyến tới frontend hoặc backend. Backend kết nối PostgreSQL qua Service do CloudNativePG quản lý.
- **Luồng đánh giá.** CLI Python chạy ngoài cụm, đọc Kubernetes API qua kubeconfig, chuẩn hóa dữ liệu, áp dụng rule CIS và xuất HTML/JSON. Luồng từ xa tái sử dụng CLI trên GitHub Actions, xác thực Google Cloud bằng OIDC/WIF và gọi Kubernetes API qua GKE DNS-based endpoint. [CI/CD và Remote Audit](docs/dev/remote-audit.md)

[Sơ đồ kiến trúc](docs/architecture/README.md) · [Hướng dẫn triển khai GKE](k8s/README.md)

## Cấu trúc thư mục

| Đường dẫn | Nội dung |
| --- | --- |
| [cis/](cis/) | Mã nguồn và cấu hình công cụ Python. |
| [k8s/](k8s/) | Manifest, Helm values, kịch bản thực nghiệm và script triển khai. |
| [terraform/](terraform/) | Mã nguồn hạ tầng Google Cloud. |
| [tests/](tests/) | Kiểm thử và fixture của audit engine. |
| [docs/](docs/) | Phạm vi, phân công, kiến trúc, bàn giao và tài liệu kỹ thuật. |
| [latex/](latex/) | Mã nguồn báo cáo đồ án. |
| [GitHub workflows](.github/workflows/) | Cấu hình CI của repo. |
| `reports/` | Báo cáo audit và manifest đã render trên máy local. |

## Quy trình đóng góp

1. Tạo issue và ghi mục tiêu, người phụ trách, CIS ID liên quan và điều kiện nghiệm thu.
2. Tạo nhánh theo phần việc với `feat/thang-*`, `feat/hoang-*`, `feat/thai-*`, `fix/*` hoặc `docs/*`.
3. Mở pull request theo mẫu. Ghi phạm vi thay đổi và bằng chứng kiểm thử. [Mẫu pull request](.github/pull_request_template.md)
4. Trước khi merge vào `main`, cần ít nhất một lượt review chéo và CI đạt. [Phân công và quy ước Git](docs/target/02_PhanCong_CongViec.md)
