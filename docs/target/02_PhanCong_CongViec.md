# 02 · Phân công công việc và Hợp đồng bàn giao

> **Nguyên tắc làm việc:** Ba thành viên làm việc song song dựa trên các **Hợp đồng giao tiếp (Handoff Contracts)** chốt từ Ngày 1. Mọi thay đổi ảnh hưởng chéo đều phải mở Pull Request (PR) và có người nhận bàn giao review chéo trước khi merge.

---

## 1. Bảng phân vai, Quyền sở hữu & Người xác nhận

| Thành viên | Khu vực sở hữu trong Repo | Trách nhiệm đầu ra chính | Người review / xác nhận |
|---|---|---|---|
| **Huỳnh Lê Đại Thắng**<br>*(Infra & App Deployment)* | `terraform/`<br>`k8s/` (4 tầng)<br>Dockerfiles sản xuất tại `SE104_VLEAGUE` | • Hạ tầng GKE Standard (Dataplane V2, WIF, Artifact Registry, Secret Manager, Cloud KMS `pd-cmek`).<br>• Dockerfile non-root & đọc file secret cho VLeague.<br>• Helm addons (Traefik, ESO, CNPG) + TLS Origin Cert `tnvhoang.id.vn`.<br>• Hai trạng thái manifest (`baseline/` và `hardened/`), ma trận luồng mạng, kết quả test chức năng FE/API/DB và dọn hạ tầng. | • **Hoàng** đối chiếu YAML với 12 tiêu chí CIS.<br>• **Thái** xác nhận build context, image digest và đường kết nối cho CI runner. |
| **Trần Nguyễn Việt Hoàng**<br>*(Audit Engine & Manual)* | `cis/src/cis_gke_audit/`<br>`tests/`<br>`docs/dev/` (runbook) | • Runbook Manual 12 controls (`gcloud`, `kubectl`, `jq`).<br>• Python CLI `cis-gke-audit` (`K8sCollector`, `GcpCollector`, Normalizers, Rule Registry 12 controls, Assisted Automation `REVIEW`).<br>• File ngữ cảnh `policy-context.yaml` và bộ fixtures unit tests (`pytest`).<br>• Xuất báo cáo JSON/HTML và đối chiếu Manual vs. Local. | • **Thắng** xác nhận ngữ cảnh workload và ngoại lệ trong `policy-context.yaml`.<br>• **Thái** tích hợp và chạy CLI từ xa theo hợp đồng. |
| **Bùi Ngọc Thái**<br>*(Remote CI/CD & WIF)* | `.github/workflows/`<br>Cấu hình OIDC/WIF & IAM/RBAC cho Runner | • Workflow `ci.yml` (Quality gate: Ruff, Pytest, Terraform, YAML).<br>• Workflow `build-push-vleague.yml` (checkout `SE104_VLEAGUE`, build & push lên Artifact Registry).<br>• Workflow `remote-audit.yml` (OIDC/WIF auth, chạy `cis-gke-audit`, upload Artifacts & Job Summary).<br>• Thiết lập 2 danh tính tách biệt `sa-ci-builder` và `sa-cis-auditor`, đối chiếu Local vs. Remote và test ca lỗi `ERROR`. | • **Thắng** tích hợp cấu hình IAM/RBAC do Thái đề xuất vào hạ tầng.<br>• **Hoàng** xác nhận `sa-cis-auditor` đủ quyền đọc cho mọi collector và không có quyền ghi. |

---

## 2. Chi tiết 4 luồng bàn giao giữa 3 thành viên

### Luồng 1: Thắng $\longrightarrow$ Thái (Mã nguồn & Build Docker Image VLeague)
* **Kho nguồn:** [daithang-organization/SE104_VLEAGUE](https://github.com/daithang-organization/SE104_VLEAGUE) (monorepo).
* **Yêu cầu bàn giao:** Thắng đẩy commit chứa production Dockerfile lên nhánh remote trước lần build tích hợp đầu tiên (không dùng đường dẫn cục bộ trên máy cá nhân).
* **Quy ước Build Context:** GitHub Actions checkout cả monorepo, dùng **thư mục gốc repo** làm Docker build context cho cả 2 image và trỏ rõ `apps/web/Dockerfile` (ReactJS/Vite + Nginx unprivileged) và `apps/api/Dockerfile` (NestJS/Prisma non-root, hỗ trợ đọc secret từ file mount).
* **Kiểm soát phiên bản:** Workflow nhận đầu vào **Git commit SHA** cụ thể và ghi lại SHA đó vào kết quả chạy. Nếu cấu trúc Dockerfile thay đổi, Thắng và Thái cập nhật tham số CI trong cùng một PR.

### Luồng 2: Thái $\longrightarrow$ Thắng & Hoàng (Image Digest trên Artifact Registry)
* Workflow `build-push-vleague.yml` đẩy image FE/BE lên **`asia-southeast1-docker.pkg.dev/<PROJECT_ID>/vleague-images`** bằng danh tính `sa-ci-builder`.
* Đầu ra của workflow là **2 image reference theo digest (`@sha256:...`)**.
* **Thắng** gắn chính xác 2 digest này vào manifest Kubernetes (`Deployment`).
* **Hoàng** dùng digest này để kiểm tra repository thực tế, xác nhận `SCANNING_ACTIVE` (CIS `5.1.1`) và đối chiếu bằng chứng Before/After.

### Luồng 3: Thắng $\longrightarrow$ Hoàng (Thông số Lab & Ngữ cảnh Ngoại lệ)
* Thắng bàn giao đầy đủ thông số cố định của môi trường thực nghiệm:
  - `project_id`, `location`, `cluster_name`.
  - Namespace ứng dụng: **`vleague`**; Cụm DB CNPG: **`vleague-postgres`**; Dịch vụ DB: **`vleague-postgres-rw`**.
  - StorageClass CMEK: **`pd-cmek`** và KMS key URI được duyệt (`approved_kms_keys`).
  - Danh sách ServiceAccount chuẩn: **`vleague-web-sa`**, **`vleague-api-sa`**, **`vleague-migration-sa`** (nếu dùng Job).
  - Phiên bản các Helm addons (Traefik, ESO, CNPG) và **ma trận luồng mạng** (kèm danh sách thành phần CNPG cần K8s API/Secrets).
* Hai bên thống nhất nội dung tệp **`policy-context.yaml`** (chỉ chứa metadata phi nhạy cảm): định nghĩa scope namespace, danh sách workload cần/không cần token (`4.1.5`), chủ thể hợp lệ đọc Secrets (`4.1.2`), danh sách image bên thứ ba (`5.1.1`), và người xác nhận ngoại lệ.

### Luồng 4: Thái $\longleftrightarrow$ Thắng (Đường kết nối Kubernetes API & Quyền Runner)
* **Chốt đường mạng ngay Ngày 1:**
  - Nếu Kubernetes API endpoint cho phép truy cập hợp lệ từ dải mạng CI $\rightarrow$ dùng GitHub-hosted runner (`ubuntu-latest`).
  - Nếu endpoint đặt ở chế độ Private / chỉ truy cập từ mạng nội bộ $\rightarrow$ dùng runner do nhóm tự quản lý (Self-hosted runner) có đường mạng vào VPC.
  - **Nguyên tắc an toàn:** Tuyệt đối **không mở rộng** quy tắc truy cập cụm (ví dụ mở `0.0.0.0/0`) chỉ để runner chạy được.
* **Tách biệt 2 danh tính CI & Least Privilege (Thái thiết kế $\rightarrow$ Thắng áp dụng vào hạ tầng):**
  1. **`sa-ci-builder`:** Chỉ có quyền push image vào đúng Artifact Registry repository `vleague-images`.
  2. **`sa-cis-auditor`:** Chỉ có quyền đọc metadata GCP (`container.viewer`, `compute.viewer`, `artifactregistry.reader`, `serviceusage.serviceUsageViewer`, `cloudkms.viewer`) và K8s RBAC chỉ đọc (`get`, `list` trên các tài nguyên audit). **Không được đọc giá trị Kubernetes Secrets hoặc Secret Manager, và không có bất kỳ quyền ghi/sửa đổi cụm nào.**
  - Ràng buộc điều kiện GitHub OIDC đúng repository và branch/ref được phép; tách hoàn toàn khỏi WIF của ESO trong GKE.

---

## 3. Hợp đồng giao diện & Quy chuẩn Audit (`cis-gke-audit`)

### 3.1. Cú pháp CLI chuẩn (Hoàng bàn giao cho Thái cuối Ngày 2)
```bash
cis-gke-audit audit \
  --project <PROJECT_ID> \
  --cluster <CLUSTER_NAME> \
  --location <LOCATION> \
  --namespace vleague \
  --context-file policy-context.yaml \
  --out-dir ./reports
```
* **Local & Remote:** Dùng chung một phiên bản CLI, cùng `rule_registry` và cùng `policy-context.yaml`.
* **Phạm vi truy vấn:** `--namespace vleague` giới hạn phạm vi đánh giá các workload ứng dụng, nhưng Collector vẫn đọc metadata cấp cụm và các tài nguyên cluster-scoped cần thiết (`ClusterRole`, `ClusterRoleBinding`, `StorageClass`, `PV`, `ClusterSecretStore` nếu có).

### 3.2. Cấu trúc đầu ra (`report.json` & `report.html`)
* `report.json` bắt buộc chứa:
  - `cluster_info`: `project_id`, `cluster_name`, `location`, `mode` (`STANDARD`), `timestamp`, `tool_version`.
  - `summary`: Số lượng theo 5 trạng thái (`PASS`, `FAIL`, `REVIEW`, `N/A`, `ERROR`).
  - `findings[]`: Một kết quả cho mỗi control đã triển khai (6 ở Giai đoạn 2, 12 khi hoàn thiện), mỗi phần tử gồm `cis_id`, `title`, `level`, `assessment_type` (`Automated`/`Manual`), `resource`, `status`, `evidence` *(đã làm sạch, không lộ bí mật)*, `reason`, `timestamp`.
  - **Riêng mục `4.3.2`:** Phải tách rõ 2 kết quả con trong cấu trúc dữ liệu: `cis_enforcement` (theo PDF) và `lab_default_deny` (kiểm chứng mở rộng của nhóm; nếu chưa chạy phép thử traffic thì ghi rõ trạng thái chờ xác minh, không suy diễn từ cấu hình).
* **Quy ước xử lý lỗi (`ERROR`):**
  - Khi thiếu quyền hoặc mất kết nối API/k8s, CLI ghi trạng thái `ERROR` kèm giai đoạn/tài nguyên bị lỗi và xuất các bằng chứng đã thu thập được trước đó.
  - Trên GitHub Actions (`remote-audit.yml`), nếu lệnh audit thất bại hoặc lỗi xảy ra trước khi CLI chạy (lỗi OIDC/network), workflow vẫn phải lưu log chẩn đoán đã làm sạch vào Artifacts và báo rõ nguyên nhân tại **Job Summary**.

### 3.3. Quy tắc đối chiếu Manual $\leftrightarrow$ Local $\leftrightarrow$ Remote
* Khi đối chiếu trên cùng một trạng thái cụm ổn định, so sánh 4 trường nghiệp vụ: **`cis_id`**, **`resource`**, **`status`**, và **`evidence` quyết định** (bỏ qua `timestamp`, `run_id` và thứ tự phần tử).
* Nếu kết quả **Manual** đã có xác nhận ngữ cảnh của con người mà CLI chạy tự động chưa nạp ngữ cảnh đó (nên CLI ra `REVIEW`), phải ghi chú rõ lý do khác biệt.
* **Kiểm soát an toàn dữ liệu:** Thắng, Hoàng và Thái phải rà soát tất cả Artifacts trước khi đưa vào báo cáo hoặc commit mẫu để chắc chắn không lọt token, password hay thông tin xác thực.

### 3.4. Quy trình Git & Thứ tự kích hoạt Workflow
* Nhánh làm việc theo quy ước: `feat/thang-*`, `feat/hoang-*`, `feat/thai-*`, `fix/*`, `docs/*`.
* Mọi PR vào `main` cần tối thiểu **1 review chéo** và `ci.yml` phải đạt xanh.
* **Thứ tự triển khai CI:** Chạy `remote-audit.yml` bằng tay (`workflow_dispatch`) thành công và ổn định hoàn toàn trước rồi mới bật chạy định kỳ (`schedule`).
