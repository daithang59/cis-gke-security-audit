# 01 · Tổng quan nội dung đồ án

**Nhóm 03 · Phạm vi triển khai chốt · Thời gian thực hiện: 1 tuần**

---

## 1. Mục tiêu và phạm vi bài toán

Nhóm triển khai website fullstack **VLeague** từ mã nguồn [daithang-organization/SE104_VLEAGUE](https://github.com/daithang-organization/SE104_VLEAGUE) (Frontend ReactJS/Vite, Backend NestJS/Prisma, Database PostgreSQL 16 quản lý qua CloudNativePG) lên **một cụm GKE Standard** bằng Terraform, Helm và manifest Kubernetes.

Trên nền ứng dụng thật này, nhóm xây dựng và đối chiếu **3 phương pháp đánh giá bảo mật** dựa theo **12 bài khuyến nghị** trích từ *CIS Google Kubernetes Engine (GKE) Benchmark v2.0.0* ([tài liệu PDF chuẩn](../pdf/CIS_Google_Kubernetes_Engine_(GKE)_Benchmark_v2.0.0_PDF.pdf)):
1. **Manual (Thủ công trên terminal):** Kiểm tra trực tiếp bằng `gcloud`, `kubectl`, `jq` và đối chiếu PDF CIS Benchmark.
2. **Automated (Cục bộ qua Python CLI):** Công cụ `cis-gke-audit` nhận định danh cụm, thu thập bằng chứng ở chế độ **chỉ đọc (read-only)** qua API và xuất báo cáo `report.json` / `report.html`.
3. **Remote Automated (Từ xa qua GitHub Actions):** Chạy chính công cụ Python CLI trên runner CI/CD bằng xác thực không khóa tĩnh (OIDC/WIF), xuất Artifacts và Job Summary.

### Ranh giới phạm vi (In-scope vs. Out-of-scope)
* **Trong phạm vi (In-scope):** Các workload VLeague, tài nguyên Kubernetes liên quan (ServiceAccount, RBAC, NetworkPolicy, PSS, Secret/ESO, StorageClass/PVC) và các dịch vụ GCP gắn trực tiếp với ứng dụng (GKE Dataplane V2, WIF, Artifact Registry scanning, Secret Manager, Cloud KMS CMEK).
* **Ngoài phạm vi (Out-of-scope):** Control plane (do Google quản lý theo *Shared Responsibility Model*), cấu hình tệp hệ điều hành Worker Node (Mục 3), chế độ GKE Autopilot và việc tuyên bố đạt chứng nhận toàn bộ CIS Benchmark.

> **Lưu ý tính trung thực:** Các thông số dưới đây là **kế hoạch và kỳ vọng thực nghiệm**. Bằng chứng thực tế và ảnh chụp chỉ được ghi nhận sau khi chạy thật trên cụm lab.

---

## 2. Kiến trúc triển khai ứng dụng VLeague trên GKE Standard

### 2.1. Luồng lưu lượng (Traffic Flow)
```text
Trình duyệt ──HTTPS──▶ Cloudflare (tnvhoang.id.vn, SSL Full Strict)
                           │
                           ▼ (TLS với Cloudflare Origin Cert)
                    Load Balancer của Traefik
                           │
             ┌─────────────┴─────────────┐
             ▼ (/)                       ▼ (/api)
       ReactJS (FE)                NestJS + Prisma (BE)
                                         │
                                         ▼ (Port 5432, nội bộ)
                              Dịch vụ vleague-postgres-rw
```
* Tên miền demo: **`tnvhoang.id.vn`** (FE và BE dùng chung tên miền thông qua đường dẫn `/api`).
* Cloudflare cấu hình chế độ **SSL/TLS Full (Strict)** kết hợp chứng chỉ Origin gắn trực tiếp tại Traefik.
* PostgreSQL (`vleague-postgres-rw`) chỉ mở kết nối nội bộ trong cụm, tuyệt đối không gắn IP public.

### 2.2. Kiến trúc 4 tầng Kubernetes

| Tầng | Thành phần & Cấu hình thống nhất |
|---|---|
| **1. Cluster** | • Cụm **GKE Standard** bật **Dataplane V2** (`ADVANCED_DATAPATH`) và **Workload Identity Federation for GKE**.<br>• **Artifact Registry** (`vleague-images`) bật Artifact Analysis scanning.<br>• **StorageClass `pd-cmek`** dùng CSI `pd.csi.storage.gke.io` gắn khóa Cloud KMS ngay từ lúc khởi tạo. |
| **2. Addons** *(Helm)* | • **Traefik**, **External Secrets Operator (ESO)**, **CloudNativePG (CNPG)**.<br>• Mỗi addon nằm ở một namespace riêng và dùng ServiceAccount/danh tính tách biệt. |
| **3. Platform** | • Namespace **`vleague`** chuyên biệt.<br>• **`SecretStore` / `ExternalSecret`**: Đồng bộ secret từ Google Cloud Secret Manager vào cụm qua WIF.<br>• **CNPG Cluster `vleague-postgres`** (PostgreSQL 16): Dùng Persistent Disk CMEK (`pd-cmek`) ngay từ đầu. |
| **4. Workloads** | • Image production non-root cho FE và BE, kéo theo **digest** từ Artifact Registry.<br>• Service, Traefik `IngressRoute`, và Job Prisma migration (nếu tách riêng).<br>• ServiceAccount riêng: `vleague-web-sa`, `vleague-api-sa`, `vleague-migration-sa`.<br>• Mount Secret dạng **file** (ở trạng thái Hardened); áp dụng **NetworkPolicy default-deny** và các allow rules tường minh. |

### 2.3. Ma trận luồng mạng bắt buộc trước khi bật Default-Deny (`4.3.2`)
Trước khi áp dụng chính sách chặn mặc định hai chiều (Ingress & Egress) trong namespace `vleague`, nhóm phải lập **ma trận Nguồn $\rightarrow$ Đích $\rightarrow$ Cổng** và kiểm tra tương thích theo đúng phiên bản addon (tham khảo [CloudNativePG Security](https://cloudnative-pg.io/docs/current/security/)):
1. **Traefik $\rightarrow$ FE / BE:** Cho phép Ingress từ namespace `traefik` tới Pod Web và API.
2. **BE / Job migration $\rightarrow$ PostgreSQL:** Cho phép BE và Job kết nối tới Pod/Service `vleague-postgres-rw` (cổng `5432`).
3. **Phân giải tên miền (DNS):** Cho phép Egress tới `kube-dns` (cổng `53` UDP/TCP).
4. **CloudNativePG nội bộ & API:** Cho phép lưu lượng giữa CNPG operator $\rightarrow$ instance manager, kết nối tới Kubernetes API đối với thành phần CNPG cần quyền, và lưu lượng replication nếu cụm DB chạy nhiều instance.

---

## 3. Ma trận 12 CIS Benchmark & Kỳ vọng Before $\rightarrow$ After

Tổng cộng **12 controls** trích từ *CIS GKE Standard Benchmark v2.0.0*: **4 Automated** và **8 Manual** (5 mục Level 1, 7 mục Level 2).

| CIS ID · Trang* | Cấp · Loại | Bằng chứng cần thu thập | Kỳ vọng **Baseline $\rightarrow$ Hardened** |
| :---: | :---: |---|---|
| **4.1.2 · 34** | L1 · Manual | Ánh xạ quyền đọc `secrets` qua `Role`/`ClusterRole` và `Binding` (xét cả wildcard `*`); xác nhận nhu cầu của CNPG, ESO, Traefik. | Rà soát quyền ở cả hai lần; loại bỏ quyền dư nếu phát hiện hoặc giữ kết luận có xác nhận. |
| **4.1.4 · 40** | L1 · Automated | Danh sách Pod, workload template, ServiceAccount và binding của `default` *(lưu ý: bản thân SA `default` tồn tại là bình thường)*. | **Baseline:** FE dùng SA `default` (trong phạm vi lab cô lập) (`FAIL`) $\rightarrow$ **Hardened:** Dùng SA riêng (`vleague-web-sa`, `vleague-api-sa`) và không có binding thừa (`PASS`). |
| **4.1.5 · 43** | L1 · Manual | Giá trị `automountServiceAccountToken` hiệu lực (Pod ghi đè SA, mặc định `true`) và volume projected token gắn tay; phân loại nhu cầu K8s API. | **Baseline:** FE có tự động gắn token dù không cần (`FAIL`/`REVIEW`) $\rightarrow$ **Hardened:** Tắt `automountServiceAccountToken: false` cho FE/BE; giữ token có kiểm soát cho CNPG/addon (`PASS`/`REVIEW` đã xác nhận). |
| **4.2.1 · 60** | L1 · Manual | Nhãn `pod-security.kubernetes.io/enforce` trên namespace `vleague` và bằng chứng chạy thử `kubectl apply --dry-run=server`. | **Baseline:** Namespace chưa bật `enforce` $\rightarrow$ **Hardened:** Bật `enforce=baseline` sau khi kiểm tra tương thích (nâng lên `restricted` nếu cả stack đáp ứng). |
| **4.3.1 · 64** | L1 · Manual | Đọc cấu hình cluster (`networkConfig.datapathProvider` hoặc nhánh Calico nếu dùng legacy datapath). | Cụm lab bật sẵn **Dataplane V2** ngay từ đầu $\rightarrow$ Kiểm tra đạt (`PASS`) ở cả hai lần. |
| **4.3.2 · 67** | L2 · Automated | **Tách 2 kết quả:** *(1) Enforcement* theo Audit Procedure PDF; *(2) Kiểm chứng mở rộng của nhóm* về default-deny hai hướng (1 policy 2 chiều hoặc 2 policy tách chiều) và phép thử traffic thật. | Enforcement đạt ở cả hai lần. Phần mở rộng chuyển từ **thiếu default-deny** $\rightarrow$ **có policy default-deny + allow rules và test traffic thật đạt**. |
| **4.4.1 · 72** | L2 · Automated | Quét `env[].valueFrom.secretKeyRef` và `envFrom[].secretRef` trong cả `containers` và `initContainers`; kiểm tra riêng secret ghi cứng plaintext trong manifest. | **Baseline:** BE đọc secret qua biến môi trường (`FAIL`) $\rightarrow$ **Hardened:** BE và Job migration đọc secret qua **file mount** (`PASS`). |
| **4.4.2 · 76** | L2 · Manual | Secret quản lý tại GCP Secret Manager, cluster bật WIF, ESO đồng bộ thành công và workload thực tế có tham chiếu tới Secret đích. | Kiểm tra cả hai lần. **ESO + WIF** là phương án tương đương do nhóm chọn nên cần người đánh giá xác nhận (`REVIEW` có bằng chứng đủ $\rightarrow$ xác nhận đạt); chỉ có WIF hoặc tên `ExternalSecret` là chưa đủ. |
| **4.6.3 · 89** | L2 · Manual | Hợp nhất `securityContext` cấp Pod và container (`containers`, `initContainers`, `ephemeralContainers`): `runAsNonRoot`, `privileged`, `allowPrivilegeEscalation`, `capabilities`, `seccompProfile`. | **Baseline:** Rà soát thực trạng còn thiếu thiết lập $\rightarrow$ **Hardened:** Siết `securityContext` cho FE/BE/Job và kiểm tra cả Pod PostgreSQL thực tế do CNPG sinh ra. |
| **4.6.4 · 92** | L2 · Manual | Liệt kê toàn bộ tài nguyên VLeague theo namespace, đối chiếu với `vleague` (bảo đảm không đặt ở `default`). | Triển khai vào namespace `vleague` ngay từ đầu $\rightarrow$ Đạt ở cả hai lần. |
| **5.1.1 · 95** | L2 · Automated | Trạng thái Service Usage API, Artifact Registry repo chứa image FE/BE và `enablementState == SCANNING_ACTIVE`; ghi rõ phạm vi loại trừ image bên thứ ba. | Bật và xác minh ngay từ đầu ở cả hai lần *(lưu ý: image có lỗ hổng CVE vẫn đạt tiêu chí "đã bật scanning")*. |
| **5.9.1 · 185** | L2 · Manual | Đối chiếu chuỗi `StorageClass` (`pd-cmek`) $\rightarrow$ `PVC`/`PV` của PostgreSQL $\rightarrow$ Compute Disk `kmsKeyName` và khóa KMS được duyệt. | Bật CMEK ngay từ lúc cấp volume cho PostgreSQL $\rightarrow$ Kiểm tra và giữ đạt ở cả hai lần ([GKE CMEK Docs](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/using-cmek)). |

*\*Số trang là số trang in ở chân trang của tài liệu PDF CIS GKE Standard Benchmark v2.0.0.*

---

## 4. Quy tắc đánh giá và kiểm thử vận hành

1. **Chuẩn 5 trạng thái của Audit Engine:**
   - **`PASS`:** Đủ bằng chứng cấu hình thỏa mãn tiêu chí an toàn.
   - **`FAIL`:** Có bằng chứng vi phạm trực tiếp.
   - **`REVIEW`:** Đã thu thập đầy đủ dữ liệu cấu hình nhưng còn thiếu ngữ cảnh nghiệp vụ, phép thử thực tế hoặc xác nhận ngoại lệ của con người (trọng tâm của *Assisted Automation*).
   - **`N/A`:** Tiêu chí thực sự không áp dụng cho đối tượng/chế độ đang xét (kèm lý do rõ ràng).
   - **`ERROR`:** Thất bại do lỗi kết nối, quyền IAM/RBAC, hoặc lỗi API — **tuyệt đối không đánh tráo thành `PASS` hoặc `FAIL`**.
2. **Kỷ luật so sánh Before $\rightarrow$ After:**
   - Sử dụng **dữ liệu lab tổng hợp** (không dùng dữ liệu thật) cho Baseline và giữ Baseline trong phạm vi mạng cô lập suốt phiên đo.
   - Giữ nguyên **commit Git, image digest và bộ dữ liệu thử** khi so sánh các phiên chạy nếu có thể; ghi rõ mọi thay đổi giữa lần đo trước và sau.
   - Lưu tách biệt: **(a)** Bằng chứng tuân thủ CIS, **(b)** Kết quả kiểm chứng mở rộng `4.3.2`, và **(c)** Kết quả kiểm thử chức năng ứng dụng.
3. **Danh sách kiểm thử chức năng ứng dụng bắt buộc (sau Baseline và sau mỗi nhóm Hardening):**
   - Mở giao diện FE qua `https://tnvhoang.id.vn` thành công.
   - Đăng nhập và gọi API (`/api`) đọc/ghi dữ liệu thử thành công.
   - Job migration (nếu dùng) hoàn tất; cụm CloudNativePG `vleague-postgres` ở trạng thái sẵn sàng (Healthy).
   - Luồng mạng hợp lệ hoạt động thông suốt; Pod test ngoài phạm vi allow bị NetworkPolicy chặn.

---

Đọc tiếp: **[02 · Phân công công việc & Bàn giao](02_PhanCong_CongViec.md)** | **[03 · Lộ trình triển khai 1 tuần](03_LoTrinh_ThucHien.md)**
