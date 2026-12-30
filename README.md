# CIS GKE Security Audit — Hệ thống Đánh giá & Tăng cường Bảo mật GKE Standard v2.0.0

![CIS Benchmark](https://img.shields.io/badge/CIS_GKE_Standard-v2.0.0-1a73e8?style=flat-square)
![After Result](https://img.shields.io/badge/After_Audit-8_PASS_%7C_0_FAIL_%7C_4_REVIEW-16a34a?style=flat-square)
![Parity](https://img.shields.io/badge/Manual_%E2%86%94_Local_%E2%86%94_Remote-12%2F12_Match-0d9488?style=flat-square)
![Auth](https://img.shields.io/badge/CI%2FCD_Auth-OIDC%2FWIF_Zero_Static_Keys-7c3aed?style=flat-square)
![Tests](https://img.shields.io/badge/Pytest-50_Unit_Tests_PASS-2563eb?style=flat-square)
![Status](https://img.shields.io/badge/Project_Status-Completed_%26_GCP_Cleaned-334155?style=flat-square)

> **Đồ án môn học:** Lập trình kịch bản tự động hóa — Trường Đại học Công nghệ Thông tin (ĐHQG-HCM), Khoa Mạng máy tính và Truyền thông dữ liệu  
> **Giảng viên hướng dẫn:** Trần Thị Dung · **Nhóm thực hiện:** Nhóm 03 (2026)

Hệ thống triển khai ứng dụng web fullstack thực tế **VLeague** (`ReactJS` + `NestJS/Prisma` + `PostgreSQL 16` quản trị bởi CloudNativePG) trên cụm **Google Kubernetes Engine (GKE Standard)** qua **Terraform** và **Kustomize/Helm**, xây dựng công cụ kiểm toán bảo mật Python CLI **`cis-gke-audit`** theo **12 tiêu chí trọng tâm của CIS GKE Standard Benchmark v2.0.0**, đồng thời đối chiếu nhất quán **3 phương pháp đánh giá** (**Manual**, **Local CLI**, **Remote GitHub Actions OIDC/WIF**) giữa hai mốc **Before (Baseline)** và **After (Hardened — cuốn chiếu 3 đợt không gián đoạn dịch vụ)**.

**[Báo cáo Đồ án PDF (5 chương, 48 trang)](latex/main.pdf)** · **[Tóm tắt Kỹ thuật (PDF 3 trang)](docs/TongHop_DuAn_CIS_GKE_TomTat.pdf)** · **[Bảng đối chiếu Final HTML](docs/completed/comparison-final/comparison.html)** · **[Bằng chứng Hạ tầng](docs/completed/thang-evidence/README.md)** · **[Bằng chứng Remote CI](docs/completed/thai-evidence/README.md)** · **[Bộ 26 Ảnh Minh chứng](docs/screenshots/)**

---

## 1. Thành viên Nhóm 03 & Phân công

| Thành viên | MSSV | Phạm vi phụ trách chính |
| --- | :---: | --- |
| **Huỳnh Lê Đại Thắng** | `23521422` | Hạ tầng GCP bằng Terraform (`bootstrap`, `shared`, `standard`), triển khai ứng dụng VLeague 4 tầng, thực hiện Hardening cuốn chiếu 3 đợt, kiểm thử chức năng đầu cuối, xử lý sự cố `node-local-dns`, sơ đồ kiến trúc, hoàn thiện báo cáo & dọn hạ tầng. |
| **Trần Nguyễn Việt Hoàng** | `23520541` | Kiến trúc & phát triển Python CLI `cis-gke-audit` (collectors, normalizers, 12 rule CIS v2.0.0, 50 unit tests, báo cáo JSON/HTML & lệnh `compare`), biên soạn `policy-context.yaml`, cấu hình Cloudflare HTTPS (`tnvhoang.id.vn`) và chạy Manual + Local Audit. |
| **Bùi Ngọc Thái** | `23521412` | Thiết kế & vận hành CI/CD GitHub Actions (`ci.yml`, `build-push-vleague.yml`, `remote-audit.yml`) bằng OIDC/WIF không khóa tĩnh, RBAC chỉ đọc `k8s/ci-rbac/`, chạy Remote CIS Audit mốc Before/After & ca kiểm thử lỗi `no-kube-credentials`. |

---

## 2. Kết quả Thực nghiệm Nổi bật

### 2.1. Tổng quan Chuyển đổi Before → After (12 tiêu chí trọng tâm)

Tất cả phép đo sử dụng cố định cùng commit ứng dụng (`94a2bb7`), 2 container image digest build từ CI (`build-push-vleague.yml` run `48339149531`) và cùng tệp chính sách [`k8s/handoff/policy-context.yaml`](k8s/handoff/policy-context.yaml) (`SHA-256: 06dd0f14...`):

- **Before (`baseline@6bae343`):** **`4 PASS · 4 FAIL · 4 REVIEW · 0 ERROR`** *(Lab 4.3.2: `FAIL`)*
- **After (`hardened@2e2fff8`):** **`8 PASS · 0 FAIL · 4 REVIEW · 0 ERROR`** *(xử lý dứt điểm **4/4 lỗi `FAIL`**, nâng `4.6.3` lên `PASS`, đạt toàn bộ kiểm thử chức năng sau mỗi đợt Hardening, bảo toàn 9/9 tập dữ liệu seed trên đĩa CMEK)*
- **Độ nhất quán 3 phương pháp (After):** **Manual**, **Local CLI** và **Remote CLI** khớp **12/12 tiêu chí** (`Manual ↔ Local` được người kiểm tra đối chiếu bằng chứng và xác nhận từng mục trong [`manual-after.yaml`](docs/completed/comparison-final/manual-after.yaml); `Local ↔ Remote` qua `cis-gke-audit compare` đạt **`Khớp 12/12`** trên cả 4 trường: trạng thái, phạm vi tài nguyên, lý do và mã băm bằng chứng).

| CIS ID | Nhãn CIS | Nội dung kiểm tra | Before (Remote) | After (Manual) | After (Local) | After (Remote) | Chuyển đổi chính |
| :---: | :---: | --- | :---: | :---: | :---: | :---: | --- |
| **4.1.2** | L1 · Manual | Giới hạn quyền đọc Secret qua RBAC | `REVIEW` | `REVIEW` | `REVIEW` | `REVIEW` | 0 grant cho app VLeague; 21 grant hệ thống/addon chờ sign-off. |
| **4.1.4** | L1 · Auto | Không dùng ServiceAccount `default` | `FAIL` | **`PASS`** | **`PASS`** | **`PASS`** | Đợt 1 gán SA riêng (`vleague-web/api/migration-sa`). |
| **4.1.5** | L1 · Manual | Chỉ gắn SA token khi cần K8s API | `FAIL` | **`REVIEW`** | **`REVIEW`** | **`REVIEW`** | Web/API/Migration đã tắt automount (0 vi phạm); còn 1 ngoại lệ CNPG chờ duyệt. |
| **4.2.1** | L1 · Manual | Thực thi Pod Security Standards | `FAIL` | **`PASS`** | **`PASS`** | **`PASS`** | Đợt 2 bật `enforce=baseline`, `warn/audit=restricted` (`dry-run` 0 cảnh báo). |
| **4.3.1** | L1 · Manual | Cơ chế thực thi NetworkPolicy | `PASS` | `PASS` | `PASS` | `PASS` | GKE Dataplane V2 (`ADVANCED_DATAPATH`) bật sẵn bằng Terraform. |
| **4.3.2** | L2 · Auto | NetworkPolicy & `default-deny` | CIS: `PASS`<br>Lab: `FAIL` | CIS: `PASS`<br>Lab: `REVIEW` | CIS: `PASS`<br>Lab: `REVIEW` | CIS: `PASS`<br>Lab: `REVIEW` | Đợt 3 áp 5 Allow + `default-deny-all`; chặn `netpol-probe → :5432` (`exit 1`). |
| **4.4.1** | L2 · Auto | Secret dạng tệp thay biến môi trường | `FAIL` | **`PASS`** | **`PASS`** | **`PASS`** | Đợt 1 gỡ `secretKeyRef`, mount `/run/secrets/vleague:ro` (`0440`). |
| **4.4.2** | L2 · Manual | Quản lý bí mật bằng Secret Manager | `REVIEW` | `REVIEW` | `REVIEW` | `REVIEW` | GCP Secret Manager + WIF + ESO `SecretSynced` (0 vi phạm); chờ sign-off. |
| **4.6.3** | L2 · Manual | Tăng cường `securityContext` | `REVIEW` | **`PASS`** | **`PASS`** | **`PASS`** | Đợt 2 siết `runAsNonRoot`, `drop:[ALL]`, `RuntimeDefault`, `readOnlyRootFS`. |
| **4.6.4** | L2 · Manual | Tránh triển khai trong namespace `default` | `REVIEW` | `REVIEW` | `REVIEW` | `REVIEW` | `default` sạch 0 workload VLeague; chờ xác nhận quản trị & Secret. |
| **5.1.1** | L2 · Auto | Quét lỗ hổng Artifact Analysis | `PASS` | `PASS` | `PASS` | `PASS` | Kho `vleague-images` `SCANNING_ACTIVE` + 2 digest CI `@sha256`. |
| **5.9.1** | L2 · Manual | StorageClass mã hóa bằng CMEK | `PASS` | `PASS` | `PASS` | `PASS` | Đĩa PostgreSQL `vleague-postgres-1` dùng Cloud KMS `vleague-pd-cmek`. |

> **Ghi nhận thực tế nổi bật ở Đợt 3:** Trên GKE Dataplane V2 có bật NodeLocal DNSCache, khi siết `default-deny-all`, truy vấn DNS nội bộ tới `10.30.0.10` định tuyến vào Pod `node-local-dns` nên bị chặn nếu chỉ mở `k8s-app=kube-dns` (`getaddrinfo EAI_AGAIN`). Nhóm đã mở rộng tối thiểu [`allow-dns-egress.yaml`](k8s/workloads/hardened/wave3-network-policies/allow/allow-dns-egress.yaml) cho `k8s-app in (kube-dns, node-local-dns)` cổng `53 UDP/TCP` → **6/6 API HTTPS** trả `200 OK` (250–694 ms) trong khi `netpol-probe` vẫn bị chặn hoàn toàn cổng PostgreSQL `5432`.

![Bảng đối chiếu kết quả CIS GKE Before và After đủ 3 nguồn](latex/figures/ch4-report-comparison-html.png)

### 2.2. Kết quả Remote Audit (GitHub Actions OIDC/WIF) & Ca kiểm thử lỗi `ERROR`

| GitHub Actions Run | Mốc đo | `fault_injection` | Kết quả CIS | Xác minh kỹ thuật |
| --- | --- | --- | --- | --- |
| [`48351388743`](docs/completed/thai-evidence/before-remote-48351388743/) | Before (`baseline@6bae343`) | `none` | **4 PASS · 4 FAIL · 4 REVIEW · 0 ERROR** | Exit `0`; Preflight RBAC `8/8` (`sa-cis-auditor` bị chặn đọc Secret & quyền ghi). |
| [`48566350258`](docs/completed/thai-evidence/after-remote-48566350258/) | After (`hardened@2e2fff8`) | `none` | **8 PASS · 0 FAIL · 4 REVIEW · 0 ERROR** | Exit `0`; **khớp 12/12** với Local CLI trên cả 4 trường nghiệp vụ. |
| [`48566368460`](docs/completed/thai-evidence/after-no-kube-credentials-48566368460/) | After (`hardened@2e2fff8`) | `no-kube-credentials` | **2 PASS · 0 FAIL · 0 REVIEW · 10 ERROR** | Exit `1`; K8s API trả `HTTP 403`; **tách bạch `ERROR` khỏi `FAIL`** (`4.3.1`, `4.3.2` CIS vẫn `PASS` qua GCP API). |

---

## 3. Kiến trúc Hệ thống & Bộ Sơ đồ Kỹ thuật

Toàn bộ sơ đồ được dựng bằng Draw.io (`docs/architecture/`, kèm tệp nguồn `.drawio` và script dựng `.mjs`).

### 3.1. Hạ tầng Google Cloud & Ứng dụng VLeague 4 tầng trên GKE Standard
![Kiến trúc hạ tầng GCP và GKE Standard 4 tầng](docs/architecture/vleague-gcp-gke-architecture.drawio.png)

- **Luồng người dùng:** `Client → Cloudflare (HTTPS Full Strict) → Traefik External LB → Frontend (nginx-unprivileged) / Backend (NestJS) → CloudNativePG PostgreSQL 16 (ClusterIP nội bộ, ổ đĩa pd-cmek)`.
- **4 tầng Kubernetes (`k8s/`):** (1) `cluster/` StorageClass `pd-cmek`; (2) `addons/` Helm Traefik `43.1.0`, ESO `2.15.0`, CNPG `0.29.2`; (3) `platform/` namespace `vleague`, `SecretStore`, `ExternalSecret`, CNPG Cluster; (4) `workloads/` tách riêng `baseline/` và `hardened/` (Wave 1–3).

### 3.2. Phân quyền IAM, OIDC/WIF Không Khóa Tĩnh & GKE DNS-based Endpoint
![Kiến trúc IAM OIDC WIF và GKE DNS Endpoint](docs/architecture/vleague-iam-wif-topology.drawio.png)

- Tách biệt **4 GCP Service Accounts** (`sa-gke-nodes`, `sa-eso-vleague`, `sa-ci-builder`, `sa-cis-auditor`) không dùng JSON key tĩnh.
- Remote Audit kết nối qua **GKE DNS-based endpoint** (`*.gke.goog`) với phòng vệ 2 lớp độc lập (**GCP IAM chỉ đọc metadata** + **Kubernetes RBAC [`k8s/ci-rbac/`](k8s/ci-rbac/)**), giữ nguyên `master_authorized_networks` chỉ mở IP quản trị (cấm `0.0.0.0/0`).

### 3.3. Lộ trình Tăng cường Bảo mật Cuốn chiếu 3 Đợt (Baseline → Hardened)
![Lộ trình Hardening cuốn chiếu 3 đợt](docs/architecture/vleague-baseline-vs-hardened.drawio.png)

### 3.4. Ma trận Luồng mạng NetworkPolicy (CIS 4.3.2)
![Ma trận NetworkPolicy ALLOW DENY](docs/architecture/vleague-network-policy-matrix.drawio.png)

---

## 4. Hướng dẫn Tái lập & Sử dụng Nhanh

### 4.1. Chạy công cụ Python CLI (`cis-gke-audit`) & Unit Tests
```powershell
# Cài đặt trong virtualenv (Python 3.12+)
python -m venv .venv
.\.venv\Scripts\pip install -e ./cis[dev]

# Chạy toàn bộ 50 unit tests & lint ngoại tuyến
.\.venv\Scripts\pytest cis/tests
.\.venv\Scripts\ruff check cis/src cis/tests

# Chạy Local Audit trên cụm GKE Standard
.\.venv\Scripts\cis-gke-audit audit `
  --project cis-gke-vleague-lab `
  --cluster vleague-gke-standard `
  --location asia-southeast1-a `
  --context-file k8s/handoff/policy-context.yaml `
  --namespace vleague --execution local --out-dir reports/after

# Đối chiếu Before <-> After (Manual / Local / Remote) ngoại tuyến
.\.venv\Scripts\cis-gke-audit compare `
  --input comparison/comparison-input.yaml `
  --out-dir reports/comparison
```
Chi tiết xem tại [`cis/README.md`](cis/README.md) và [`docs/dev/phase4-comparison.md`](docs/dev/phase4-comparison.md).

### 4.2. Khởi tạo Hạ tầng Terraform, Triển khai VLeague & Dọn tài nguyên
```powershell
# 1. Hạ tầng GCP theo đúng 3 lớp state độc lập: bootstrap -> shared -> standard
#    (Xem hướng dẫn đầy đủ tại terraform/README.md)
terraform -chdir=terraform/bootstrap apply
terraform -chdir=terraform/shared apply
terraform -chdir=terraform/standard apply

# 2. Render & triển khai 4 tầng K8s + kiểm chứng từng đợt Hardening (Wave 1 -> 2 -> 3)
.\k8s\scripts\render-manifests.ps1 -AutoDetectK8sApiIp
.\k8s\scripts\verify-vleague.ps1 -Stage wave3 -ProjectId cis-gke-vleague-lab

# 3. Tạm dừng node về 0 khi nghỉ / Dọn sạch hoàn toàn hạ tầng sau khi lưu đủ bằng chứng
.\k8s\scripts\scale-gke.ps1 -Action pause
.\k8s\scripts\teardown-lab.ps1 -ProjectId cis-gke-vleague-lab
```
Chi tiết xem tại [`terraform/README.md`](terraform/README.md), [`k8s/README.md`](k8s/README.md) và [`docs/dev/remote-audit.md`](docs/dev/remote-audit.md).

---

## 5. Sản phẩm Bàn giao & Cấu trúc Kho mã nguồn

| Đường dẫn | Mô tả nội dung |
| --- | --- |
| [`latex/main.pdf`](latex/main.pdf) · [`latex/`](latex/) | **Báo cáo đồ án chính thức** (5 chương, 48 trang, 14 tài liệu tham khảo, biên dịch XeLaTeX). |
| [`docs/TongHop_DuAn_CIS_GKE_TomTat.pdf`](docs/TongHop_DuAn_CIS_GKE_TomTat.pdf) | Bản tóm tắt kỹ thuật cô đọng (3 trang A4) theo 5 yêu cầu của GVHD ([bản Markdown](docs/TongHop_KyThuat_DuAn_CIS_GKE.md)). |
| [`docs/architecture/`](docs/architecture/README.md) | 4 sơ đồ kiến trúc Draw.io (`.drawio`, `.drawio.png` và script dựng `.mjs`). |
| [`docs/completed/`](docs/completed/) | Toàn bộ bằng chứng đã làm sạch: [Hạ tầng & Hardening](docs/completed/thang-evidence/README.md), [Remote Audit & ca lỗi ERROR](docs/completed/thai-evidence/README.md), [Đối chiếu Final](docs/completed/comparison-final/comparison.html). |
| [`docs/screenshots/`](docs/screenshots/) | 26 ảnh chụp màn hình HiDPI (VLeague HTTPS, Wave 1–3, sự cố DNS, GCP Console, Cloudflare, GitHub Actions, HTML reports). |
| [`docs/presentation/`](docs/presentation/) | Nội dung slide thuyết trình ([`01_Slide_Content_Thang.md`](docs/presentation/01_Slide_Content_Thang.md)) và kịch bản nói + Q&A ([`02_Speaker_Notes_Thang.md`](docs/presentation/02_Speaker_Notes_Thang.md)). |
| [`cis/`](cis/) | Mã nguồn Python CLI `cis-gke-audit` (12 quy tắc CIS v2.0.0, 50 unit tests, báo cáo JSON/HTML & `compare`). |
| [`terraform/`](terraform/) | Hạ tầng GCP theo 3 root modules độc lập (`bootstrap/`, `shared/`, `standard/`). |
| [`k8s/`](k8s/) | Manifest 4 tầng (`cluster/`, `addons/`, `platform/`, `workloads/baseline/` & `hardened/` Wave 1–3), `ci-rbac/`, `handoff/`, `scripts/`. |
| [`.github/workflows/`](.github/workflows/) | 3 workflow GitHub Actions (`ci.yml`, `build-push-vleague.yml`, `remote-audit.yml`). |

---

## 6. Trạng thái Dự án

- [x] Hoàn tất hạ tầng GCP/GKE Standard bằng Terraform và triển khai ứng dụng fullstack VLeague live HTTPS (`tnvhoang.id.vn`).
- [x] Hoàn tất công cụ `cis-gke-audit` (12/12 quy tắc CIS v2.0.0, 50/50 unit tests, đối chiếu Before → After).
- [x] Hoàn tất Hardening cuốn chiếu 3 đợt (`4 FAIL → 0 FAIL`, kiểm thử chức năng sau từng đợt) và kiểm chứng đối chiếu 3 phương pháp (`Manual ↔ Local ↔ Remote` khớp 12/12) cùng ca kiểm thử lỗi `ERROR`.
- [x] Hoàn thiện báo cáo đồ án LaTeX 5 chương ([`latex/main.pdf`](latex/main.pdf)), bản tóm tắt kỹ thuật 3 trang và bộ bằng chứng ngoại tuyến.
- [x] Đã dọn sạch 100% tài nguyên phát sinh phí trên GCP (`terraform/standard` 3/3 + `terraform/shared` 51/51 destroyed, 6/6 kiểm tra tài nguyên `[SẠCH]`, Cloud KMS key `DESTROY_SCHEDULED`).
