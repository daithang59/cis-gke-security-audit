# TỔNG HỢP KỸ THUẬT ĐỒ ÁN: HỆ THỐNG ĐÁNH GIÁ VÀ TĂNG CƯỜNG BẢO MẬT GKE THEO CIS BENCHMARK v2.0.0

| Thông tin | Chi tiết |
|---|---|
| **Trường / Khoa** | Trường Đại học Công nghệ Thông tin (ĐHQG-HCM) — Khoa Mạng máy tính và Truyền thông dữ liệu |
| **Môn học** | Lập trình kịch bản tự động hóa |
| **Đề tài** | Hệ thống đánh giá và tăng cường bảo mật Google Kubernetes Engine theo CIS Benchmark v2.0.0 |
| **Giảng viên hướng dẫn** | Trần Thị Dung |
| **Nhóm thực hiện** | **Nhóm 03** — Huỳnh Lê Đại Thắng (`23521422`), Trần Nguyễn Việt Hoàng (`23520541`), Bùi Ngọc Thái (`23521412`) |
| **Thời gian** | Thành phố Hồ Chí Minh, 2026 |

---

## 1. Mô hình Project

Đồ án triển khai ứng dụng web fullstack **VLeague** (ReactJS + NestJS + PostgreSQL) lên cụm **GKE Standard**, đồng thời xây dựng công cụ đánh giá bảo mật theo chuẩn **CIS GKE Standard Benchmark v2.0.0**. Hệ thống đối chiếu nhất quán **3 phương pháp đánh giá** (**Manual** thủ công, **Local CLI** tự động cục bộ, và **Remote CI** từ xa) giữa hai trạng thái **Before (Baseline)** và **After (Hardened)**.

- **Luồng phục vụ người dùng:** `Trình duyệt → Cloudflare (HTTPS) → Traefik Load Balancer → Frontend / Backend → PostgreSQL nội bộ` (cơ sở dữ liệu không mở IP công khai).
- **Mô hình triển khai 4 tầng trên Kubernetes:**
  1. **Cluster:** Cụm GKE Standard bật Dataplane V2, Workload Identity và StorageClass mã hóa CMEK.
  2. **Addons:** Traefik (Ingress), External Secrets Operator (đồng bộ bí mật), CloudNativePG (quản trị DB) — tách riêng namespace và quyền.
  3. **Platform:** Namespace riêng cho ứng dụng, cấu hình đồng bộ bí mật từ GCP và cụm PostgreSQL nội bộ.
  4. **Workloads:** Frontend, Backend và Job migration chạy non-root, trải qua **3 đợt tăng cường bảo mật cuốn chiếu**: *(Đợt 1)* Tách ServiceAccount & chuyển Secret sang mount tệp; *(Đợt 2)* Siết `securityContext` & bật Pod Security Standards; *(Đợt 3)* Áp NetworkPolicy chặn mặc định hai chiều (`default-deny`) kèm các luồng cho phép tường minh.

![Kiến trúc tổng thể hệ thống trên GCP và GKE Standard](architecture/vleague-gcp-gke-architecture.drawio.png)
*Hình 1: Mô hình tổng thể triển khai VLeague 4 tầng trên GKE Standard cùng hạ tầng GCP và luồng đánh giá Local/Remote.*

---

## 2. Các thành phần sử dụng trên Google Cloud Platform (GCP)

Toàn bộ hạ tầng GCP được khởi tạo tự động bằng **Terraform** theo nguyên tắc phân tách đặc quyền và không dùng khóa tĩnh:

| Nhóm dịch vụ | Thành phần sử dụng | Vai trò chính trong đồ án |
|---|---|---|
| **Compute & Kubernetes** | **GKE Standard** (Private Nodes, Dataplane V2, Shielded Nodes) | Nền tảng chạy ứng dụng; thực thi NetworkPolicy bằng eBPF và bật sẵn các cơ chế bảo vệ node. |
| **Mạng (Networking)** | **VPC-native**, **Cloud NAT**, **External Load Balancer**, **Authorized Networks**, **GKE DNS Endpoint** | Tách mạng nội bộ cho Pod/Service; node không có Public IP (đi internet qua NAT); kiểm soát chặt truy cập vào Kubernetes API. |
| **Định danh & Bảo mật** | **Cloud IAM** (4 Service Account tách quyền), **Workload Identity Federation (WIF)**, **Secret Manager**, **Cloud KMS** | Cấp quyền tối thiểu riêng cho node, ESO, CI build và CI audit (không dùng JSON key tĩnh); lưu bí mật ngoài cụm và mã hóa đĩa dữ liệu DB bằng khóa CMEK. |
| **Supply Chain & Lưu trữ** | **Artifact Registry** (bật quét lỗ hổng), **Cloud Storage (GCS)**, **Persistent Disk** | Lưu trữ và quét lỗ hổng CVE cho container image; lưu Terraform remote state; cung cấp ổ đĩa bền vững cho PostgreSQL. |
| **Giám sát & Biên** | **Cloud Logging & Monitoring** · *(Ngoài GCP: **Cloudflare DNS & SSL Full Strict**)* | Ghi nhận nhật ký/chỉ số cụm GKE; chấm dứt kết nối HTTPS an toàn tại biên cho tên miền ứng dụng. |

---

## 3. Phương pháp giao tiếp giữa GKE với Máy Local và Remote

Hệ thống áp dụng cơ chế xác thực bằng **token ngắn hạn** và phòng vệ hai lớp (**GCP IAM + Kubernetes RBAC**) cho từng đường kết nối:

| Tiêu chí | Máy Local (Quản trị & Local Audit) | Máy Remote (GitHub Actions CI/CD) |
|---|---|---|
| **Đường kết nối K8s API** | Kết nối qua Control Plane Endpoint, bị giới hạn bởi **Authorized Networks** (chỉ mở cho IP của quản trị viên, không mở công khai). | Kết nối qua **GKE DNS-based Endpoint** — không cần mở công khai IP quản trị và không phải thuê máy chủ self-hosted runner. |
| **Cơ chế xác thực** | Đăng nhập tài khoản GCP (`gcloud`) sinh OAuth2 token ngắn hạn cho `kubectl`/CLI, kết hợp **ADC** để đọc GCP API. | **GitHub OIDC → GCP Workload Identity Federation**, khóa chặt đúng repository và nhánh chính, đổi token tạm không cần lưu JSON key tĩnh. |
| **Phân quyền truy cập** | Quyền quản trị khi triển khai hạ tầng; chế độ chỉ đọc khi chạy công cụ audit. | **2 lớp độc lập chỉ đọc:** GCP IAM chỉ xem metadata (cấm đọc giá trị Secret) + Kubernetes RBAC chỉ đọc (chặn truy cập `secrets` và mọi thao tác ghi, có kiểm tra quyền tự động trước khi chạy). |
| **Mục đích & Đầu ra** | Triển khai, kiểm thử trực tiếp (dùng `port-forward` khi cần debug nội bộ) và xuất báo cáo cục bộ. | Tự động hóa build/push image, chạy audit bảo mật từ xa và lưu báo cáo HTML/JSON dưới dạng Artifact. |

- **Giao tiếp nội bộ trong cụm:** External Secrets Operator dùng **GKE Workload Identity** để đồng bộ bí mật từ GCP Secret Manager về cụm; giao tiếp giữa các Pod bị kiểm soát chặt bằng **NetworkPolicy** (chỉ cho phép lưu lượng hợp lệ: Ingress → Web/API, API → DB, DNS và operator quản trị DB; chặn mọi kết nối trái phép vào PostgreSQL).

---

## 4. Công cụ và Framework sử dụng

| Nhóm | Công cụ / Framework | Mục đích sử dụng |
|---|---|---|
| **Ứng dụng mẫu (VLeague)** | ReactJS, NestJS, Prisma, PostgreSQL 16, Docker | Website fullstack thực tế đóng gói container non-root để triển khai và kiểm chứng sau hardening. |
| **Hạ tầng & Triển khai** | Terraform, Helm (Traefik, ESO, CloudNativePG), Kustomize, PowerShell | Quản lý hạ tầng GCP bằng mã (IaC), đóng gói manifest theo tầng và tự động hóa triển khai/kiểm thử. |
| **Công cụ Audit tự phát triển** | Python CLI (`Typer`, `kubernetes`, `google-auth`, `Pydantic`, `Jinja2`, `Pytest`) | Thu thập bằng chứng chỉ đọc qua Kubernetes & GCP API, chấm điểm theo rule CIS và xuất báo cáo HTML/JSON (có đối chiếu Before–After). |
| **CI/CD & Vận hành** | GitHub Actions, `gcloud CLI`, `kubectl` | Kiểm tra chất lượng mã nguồn/manifest, build image và chạy đánh giá CIS tự động từ xa. |
| **Tài liệu & Trực quan hóa** | Draw.io, LaTeX | Dựng sơ đồ kiến trúc hệ thống và biên soạn báo cáo khoa học. |

---

## 5. Mức độ triển khai CIS GKE Standard Benchmark v2.0.0

### 5.1. Phạm vi trên tổng thể 54 tiêu chí của chuẩn CIS
Theo mô hình trách nhiệm chung của Google Cloud, Control Plane (Mục 1–2) do Google quản lý; người dùng chịu trách nhiệm **54 tiêu chí** (Mục 3–5):

| Phân nhóm | Số lượng | Nội dung tóm tắt |
|---|---:|---|
| **Triển khai đầy đủ trong công cụ CLI (Before → After)** | **12** | Trọng tâm đồ án (**4 Automated + 8 Manual**; **5 Level 1 + 7 Level 2**): có rule đánh giá tự động/bán tự động, runbook kiểm tra thủ công và đối chiếu kết quả trước–sau. |
| **Đã cấu hình sẵn trên hạ tầng Terraform** | **19** | Các thực hành tốt nền tảng của Mục 5 (Private Nodes, VPC-native, Shielded Nodes, Secure Boot, WIF, Node SA tối thiểu, Logging/Monitoring, Authorized Networks...) nhưng không viết rule riêng trong CLI. |
| **Ngoài phạm vi trọng tâm** | **13** | Một số mục RBAC/mạng nâng cao hoặc không áp dụng cho kiến trúc Traefik + Cloudflare. |
| **Không thực hiện (giới hạn môi trường/chi phí)** | **10** | Các mục yêu cầu truy cập OS trực tiếp trên node (Mục 3), dịch vụ phát sinh chi phí ngoài lab (Binary Authorization, etcd KMS), Google Workspace hoặc gVisor Sandbox. |

### 5.2. Cơ chế đánh giá & Kết quả thực nghiệm 12 tiêu chí trọng tâm
Công cụ sử dụng **5 trạng thái chuẩn** (`PASS`, `FAIL`, `REVIEW`, `N/A`, `ERROR`): tự động kết luận với nhóm *Automated*, thu thập sẵn bằng chứng và trả `REVIEW` ở các mục *Manual* cần con người xác nhận ngoại lệ, đồng thời tách biệt lỗi kỹ thuật (`ERROR`) khỏi vi phạm bảo mật.

| CIS ID | Loại CIS | Nội dung chính | Before | After | Ghi nhận chuyển đổi |
| :---: | :---: |---| :---: | :---: |---|
| **4.1.2** | L1 · Manual | Giới hạn quyền đọc Secret qua RBAC | `REVIEW` | `REVIEW` | Không có quyền đọc Secret cho ứng dụng; chỉ còn quyền hệ thống/addon chờ xác nhận. |
| **4.1.4** | L1 · Auto | Không dùng ServiceAccount `default` | `FAIL` | **`PASS`** | Gán ServiceAccount riêng cho từng thành phần ứng dụng. |
| **4.1.5** | L1 · Manual | Tắt tự động gắn token khi không cần K8s API | `FAIL` | **`REVIEW`** | Đã tắt hoàn toàn trên ứng dụng; chỉ còn 1 ngoại lệ DB operator chờ phê duyệt. |
| **4.2.1** | L1 · Manual | Bật Pod Security Standards (`enforce`) | `FAIL` | **`PASS`** | Áp dụng chính sách `enforce=baseline` và cảnh báo `restricted` cho namespace. |
| **4.3.1** | L1 · Manual | Cơ chế thực thi NetworkPolicy | `PASS` | **`PASS`** | Cụm bật sẵn GKE Dataplane V2 từ đầu. |
| **4.3.2** | L2 · Auto | Chính sách NetworkPolicy & `default-deny` | CIS: `PASS`<br>Lab: `FAIL` | CIS: **`PASS`**<br>Lab: **`REVIEW`** | Đã áp `default-deny` hai chiều + các luồng cho phép; chặn thành công kết nối thử trái phép vào DB. |
| **4.4.1** | L2 · Auto | Gắn Secret dạng tệp thay biến môi trường | `FAIL` | **`PASS`** | Gỡ Secret khỏi biến môi trường, chuyển sang gắn tệp chỉ đọc. |
| **4.4.2** | L2 · Manual | Quản lý Secret bên ngoài cụm | `REVIEW` | `REVIEW` | Đồng bộ qua GCP Secret Manager + WIF + ESO hoạt động xanh; chờ xác nhận giải pháp tương đương. |
| **4.6.3** | L2 · Manual | Cấu hình `securityContext` an toàn | `REVIEW` | **`PASS`** | Siết đủ non-root, bỏ quyền thừa, root filesystem chỉ đọc và seccomp chuẩn. |
| **4.6.4** | L2 · Manual | Không triển khai trong namespace `default` | `REVIEW` | `REVIEW` | Toàn bộ ứng dụng nằm trong namespace riêng; chờ xác nhận quản trị. |
| **5.1.1** | L2 · Auto | Quét lỗ hổng image tại Artifact Registry | `PASS` | **`PASS`** | Đã bật quét tự động và kéo image theo digest cố định từ CI. |
| **5.9.1** | L2 · Manual | Mã hóa ổ đĩa DB bằng Cloud KMS (CMEK) | `PASS` | **`PASS`** | Ổ đĩa PostgreSQL được mã hóa bằng khóa KMS tự quản lý. |

**Kết quả tổng quát:** Mốc Before ghi nhận **`4 PASS | 4 FAIL | 4 REVIEW | 0 ERROR`** → Mốc After đạt **`8 PASS | 0 FAIL | 4 REVIEW | 0 ERROR`** (xử lý dứt điểm **4/4 lỗi `FAIL`**, Manual, Local CLI và Remote CLI cho cùng trạng thái ở **12/12 tiêu chí**, ứng dụng VLeague vẫn hoạt động ổn định qua HTTPS).
