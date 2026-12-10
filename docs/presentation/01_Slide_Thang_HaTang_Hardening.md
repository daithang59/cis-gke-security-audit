# Kịch bản thuyết trình phần Hạ tầng, Triển khai & Hardening (9 Slide — ~8 phút 20 giây)

- **Người trình bày:** Huỳnh Lê Đại Thắng — `23521422` *(Infra & App Deployment)*
- **Học phần:** Lập trình kịch bản tự động hóa cho quản trị và bảo mật mạng — **NT542.R11** *(GVHD: ThS. Trần Thị Dung — Nhóm 03)*
- **Phạm vi:** Dựng hạ tầng GCP/GKE Standard bằng Terraform, triển khai ứng dụng thật **VLeague** (`https://tnvhoang.id.vn`), gia cố bảo mật cuốn chiếu 3 đợt (`baseline@6bae343` → `hardened@2e2fff8`) và kiểm chứng vận hành trước khi bàn giao cho công cụ audit CIS.

| Slide | Chủ đề | Thời lượng | Hình ảnh chính |
| --- | --- | ---: | --- |
| 01 | Kiến trúc hệ thống VLeague & Hạ tầng 4 tầng | 0:50 | `vleague-gcp-gke-architecture.drawio.png` |
| 02 | Bảo mật nền dựng sẵn bằng Terraform (`4.3.1`, `4.4.2`, `5.1.1`, `5.9.1`) | 1:00 | `09`, `07`, `11`, `18` |
| 03 | VLeague vận hành thật & Nguyên tắc đối chứng công bằng | 0:50 | `01-vleague-https-dashboard.png` |
| 04 | Trạng thái Baseline (`Before` — `baseline@6bae343`) | 0:50 | `23-baseline-before-terminal.png` |
| 05 | Hardening Đợt 1 (`Wave 1`: `4.1.4`, `4.1.5`, `4.4.1`) | 0:55 | `24-wave1-identity-secrets.png` |
| 06 | Hardening Đợt 2 (`Wave 2 + PSS`: `4.6.3`, `4.2.1`) | 0:55 | `25-wave2-pss-securitycontext.png` |
| 07 | Hardening Đợt 3a (`Wave 3`: `4.3.2` & Sự cố thực tế `node-local-dns`) | 1:15 | `26-wave3-dns-troubleshooting.png` |
| 08 | Hardening Đợt 3b: Kiểm chứng Positive / Negative (`netpol-probe`) | 0:55 | `02-wave3-verify-netpol-probe.png` |
| 09 | Tổng kết chuyển đổi `Before → After` phía triển khai | 0:50 | `17-before-vs-after-k8s-diff.png` |

---

## Slide 01 — Kiến trúc hệ thống VLeague & Hạ tầng 4 tầng (0:50)

- **Trên slide:**
  - **GCP Project:** `cis-gke-vleague-lab` · **GKE Standard** `vleague-gke-standard` (`asia-southeast1-a`, 2 Private Nodes `e2-standard-2`).
  - **Luồng truy cập:** `Người dùng → Cloudflare Full (Strict) → Traefik Ingress → Web / API → PostgreSQL 16 (CNPG)`.
  - **Quản trị IaC:** Terraform 3 tầng (`bootstrap/`, `shared/`, `standard/`) + K8s 4 tầng (`cluster/`, `addons/`, `platform/`, `workloads/` quản lý bằng Kustomize).
- **Hình chèn:** `docs/architecture/vleague-gcp-gke-architecture.drawio.png` *(đặt chiếm 65–70% bên phải slide)*.
- **Lời trình bày:** «Em phụ trách dựng toàn bộ hạ tầng GCP bằng Terraform và triển khai ứng dụng VLeague lên cụm GKE Standard theo 4 tầng K8s. Lưu lượng người dùng đi qua Cloudflare SSL Full Strict vào Traefik, định tuyến tới Web/API và kết nối nội bộ tới cụm PostgreSQL 16 do CloudNativePG quản lý.»

---

## Slide 02 — Bảo mật nền dựng sẵn bằng Terraform (1:00)

- **Trên slide:**
  - **Mạng (`CIS 4.3.1`):** GKE Dataplane V2, Private Nodes, Authorized Networks (cấm `0.0.0.0/0`), DNS endpoint cho Remote Audit.
  - **Image (`CIS 5.1.1`):** Artifact Registry `vleague-images` bật Vulnerability Scanning (`SCANNING_ACTIVE`), ghim `@sha256`.
  - **Lưu trữ (`CIS 5.9.1`):** Cloud KMS `vleague-pd-cmek` → `StorageClass pd-cmek` → mã hóa ổ đĩa PostgreSQL (`10Gi`).
  - **Bí mật & TLS (`CIS 4.4.2`):** GCP Secret Manager + GKE Workload Identity + ESO (`SecretSynced`) và Cloudflare Full (Strict).
- **Hình chèn (lưới 2×2):**
  - `evidence/thang/screenshots/09-gcp-gke-dataplane-v2-wif.png`
  - `evidence/thang/screenshots/07-gcp-artifact-registry-api-scan.png`
  - `evidence/thang/screenshots/11-gcp-disk-cmek-encryption.png`
  - `evidence/thang/screenshots/18-cloudflare-ssl-full-strict.jpg`
- **Lời trình bày:** «Bốn lớp bảo mật nền được kích hoạt sẵn từ mã Terraform, nên các tiêu chí cấp hạ tầng như Dataplane V2, quét lỗ hổng image và mã hóa ổ đĩa CMEK đều đạt ngay từ mốc Baseline. Các ảnh trên được chụp trực tiếp từ GCP Console và Cloudflare của cụm thực nghiệm.»

---

## Slide 03 — VLeague vận hành thật & Nguyên tắc đối chứng công bằng (0:50)

- **Trên slide:**
  - **Vận hành thực tế:** `https://tnvhoang.id.vn` (`TLS 1.3`, `HTTP 200`), 9/9 kịch bản seed dữ liệu (14 CLB, 24 sân, 648 cầu thủ, 90 trận).
  - **Ghim cố định xuyên suốt Before → After:** cùng commit nguồn `94a2bb7`, cùng 2 image digest CI (`web@sha256:b0f52a...`, `api@sha256:377536...`), giữ nguyên volume DB trên `pd-cmek`.
  - **Bộ nạp bí mật kép (`load-secrets.cjs`):** cùng một image — Baseline đọc biến môi trường, Hardened tự chuyển sang đọc file `/run/secrets/vleague:ro`.
- **Hình chèn:** `evidence/thang/screenshots/01-vleague-https-dashboard.png`.
- **Lời trình bày:** «Để bảo đảm so sánh công bằng, nhóm giữ cố định mã nguồn, 2 image digest và dữ liệu PostgreSQL ở cả hai mốc. Nhờ cơ chế dual loader trong image API, mọi cải thiện từ Before sang After đến 100% từ việc gia cố cấu hình Kubernetes.»

---

## Slide 04 — Trạng thái Baseline (`Before` — `baseline@6bae343`) (0:50)

- **Trên slide:**
  - Ứng dụng hoạt động đầy đủ (`verify-vleague.ps1 -Stage baseline`: **`PASS=9 | FAIL=0`**), nhưng cố tình giữ **4 nhóm điểm yếu phổ biến**:
    - Dùng ServiceAccount `default`, chưa tắt `automountServiceAccountToken` (`4.1.4`, `4.1.5`).
    - Nạp bí mật qua biến môi trường `secretKeyRef` (`4.4.1`).
    - Chưa cấu hình `securityContext`, namespace `vleague` chưa có nhãn PSS `enforce` (`4.6.3`, `4.2.1`).
    - Không có `NetworkPolicy` (`4.3.2` — mọi Pod đều kết nối thẳng được tới PostgreSQL `5432`).
- **Hình chèn:** `evidence/thang/screenshots/23-baseline-before-terminal.png`.
- **Lời trình bày:** «Ở mốc Baseline, web và API chạy bình thường nhưng các trường bảo mật workload được để ở cấu hình mặc định chưa siết. Sau khi khóa bằng chứng mốc Before, nhóm tiến hành gia cố cuốn chiếu theo 3 đợt độc lập.»

---

## Slide 05 — Hardening Đợt 1 (`Wave 1`: Danh tính & Bí mật dạng file) (0:55)

- **Trên slide (`CIS 4.1.4`, `4.1.5`, `4.4.1`):**
  - Tạo **3 ServiceAccount riêng** (`vleague-web-sa`, `vleague-api-sa`, `vleague-migration-sa`) và đặt `automountServiceAccountToken: false`.
  - Giữ ngoại lệ có chủ đích cho `vleague-postgres` vì CloudNativePG cần gọi Kubernetes API quản lý trạng thái cụm.
  - Gỡ toàn bộ `secretKeyRef` khỏi `env`; mount Secret dạng file chỉ đọc tại `/run/secrets/vleague` (quyền `0440`).
  - **Xác minh:** `verify-vleague.ps1 -Stage wave1` → **`PASS=12 | FAIL=0`** (không còn thư mục SA token, `env` sạch secret).
- **Hình chèn:** `evidence/thang/screenshots/24-wave1-identity-secrets.png`.
- **Lời trình bày:** «Đợt 1 xử lý danh tính và cách truyền bí mật bằng Kustomize patch trên `wave1.yaml`. Kết quả kiểm chứng sau rollout đạt 12/12: Pod ứng dụng không còn token Kubernetes API, biến môi trường sạch bí mật và vẫn kết nối DB bình thường.»

---

## Slide 06 — Hardening Đợt 2 (`Wave 2 + PSS`: Bảo mật Pod & Admission) (0:55)

- **Trên slide (`CIS 4.6.3`, `4.2.1`):**
  - Siết đầy đủ **`securityContext`**: `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `seccompProfile: RuntimeDefault`, `readOnlyRootFilesystem: true` (kèm `emptyDir` cho `/tmp`, `/uploads`).
  - Chạy **`kubectl apply --dry-run=server -f pod-security.yaml`** trước khi áp nhãn thật → **0 cảnh báo**.
  - Bật nhãn Pod Security Admission trên `ns/vleague`: `enforce=baseline`, `warn=restricted`, `audit=restricted`.
  - **Xác minh:** `verify-vleague.ps1 -Stage wave2` → **`PASS=16 | FAIL=0 | WARN=0`**.
- **Hình chèn:** `evidence/thang/screenshots/25-wave2-pss-securitycontext.png`.
- **Lời trình bày:** «Đợt 2 siết quyền thực thi container và bật Pod Security Admission ở cấp namespace. Nhóm kiểm thử server-side dry-run đạt 0 cảnh báo trước khi áp nhãn thật; cả 16 hạng mục kiểm tra chức năng và bảo mật Đợt 2 đều xanh.»

---

## Slide 07 — Hardening Đợt 3a (`Wave 3`: NetworkPolicy & Sự cố `node-local-dns`) (1:15)

- **Trên slide (`CIS 4.3.2`):**
  - **Thứ tự áp dụng an toàn:** Áp **5 chính sách Allow** theo ma trận nguồn–đích–cổng trước → bật **`default-deny-all`** (Ingress + Egress) sau.
  - **Sự cố thực tế gặp phải:** Sau khi bật `default-deny-all`, `/api/teams` lỗi `getaddrinfo EAI_AGAIN` do GKE Dataplane V2 chuyển DNS `10.30.0.10` qua Pod **`node-local-dns`** (`k8s-app=node-local-dns`), không chỉ `kube-dns`.
  - **Khắc phục tối thiểu (`2e2fff8`):** Mở đúng `k8s-app in (kube-dns, node-local-dns)` trong `kube-system` cổng `53 UDP/TCP` → DNS thông (`10.30.11.37`) và **6/6 API HTTPS `200 OK` (250–694ms)**.
- **Hình chèn:** `evidence/thang/screenshots/26-wave3-dns-troubleshooting.png`.
- **Lời trình bày:** «Khi bật tường lửa mặc định hai chiều ở Đợt 3, kiểm thử đầu cuối phát hiện kết nối DB mới bị lỗi DNS vì GKE Dataplane V2 dùng NodeLocal DNSCache. Em đã khoanh vùng và mở đúng nhãn `node-local-dns` cổng 53 mà vẫn giữ nguyên `default-deny-all`; toàn bộ 6/6 API hoạt động lại dưới 700ms.»

---

## Slide 08 — Hardening Đợt 3b: Kiểm chứng Positive & Negative (`netpol-probe`) (0:55)

- **Trên slide (`CIS 4.3.2` — Kiểm chứng mở rộng của lab):**
  - **Positive Test (luồng hợp lệ):** `https://tnvhoang.id.vn` và `/api/health/ready` trả `HTTP 200`, CNPG giữ trạng thái `Cluster in healthy state`, `0 restarts`.
  - **Negative Test (luồng trái phép):** Dựng Pod kiểm thử ngoài chính sách `netpol-probe` thử chạm `vleague-postgres-rw:5432` → **bị chặn hoàn toàn (`EXIT_CODE=1`)**.
  - **Kết quả Đợt 3:** `verify-vleague.ps1 -Stage wave3` đạt **`PASS=18 | FAIL=0 | WARN=0`** trên đủ 6 NetworkPolicies.
- **Hình chèn:** `evidence/thang/screenshots/02-wave3-verify-netpol-probe.png`.
- **Lời trình bày:** «Để chứng minh `default-deny-all` có hiệu lực thật chứ không chỉ tồn tại trên YAML, nhóm chạy cả phép thử dương và phép thử âm: người dùng vẫn dùng web bình thường, còn Pod lạ ngoài danh sách Allow bị chặn đứng khi thử kết nối vào cổng 5432 của PostgreSQL.»

---

## Slide 09 — Tổng kết chuyển đổi `Before → After` phía triển khai (0:50)

- **Trên slide:**
  - **Triển khai ổn định:** 3 đợt cuốn chiếu hoàn tất với **0 downtime, 0 restart**, dữ liệu DB trên đĩa CMEK toàn vẹn.
  - **Tóm tắt chuyển đổi (`baseline@6bae343` → `hardened@2e2fff8`):**
    - `default` SA → SA riêng + tắt token · `secretKeyRef` → file mount `0440` · `PSS enforce=baseline` · `0 → 6 NetworkPolicies`.
  - **Bàn giao cho Audit:** Bộ cấu hình Hardened này giúp công cụ CIS của nhóm giảm **`4 FAIL → 0 FAIL`** (`4 → 8 PASS`, `4 REVIEW`).
- **Hình chèn:** `evidence/thang/screenshots/17-before-vs-after-k8s-diff.png`.
- **Lời trình bày:** «Đây là bản đối chiếu trực tiếp log Kubernetes trước và sau 3 đợt gia cố. Ngay sau khi em đóng băng trạng thái Hardened này, bạn Hoàng sẽ trình bày cách công cụ Python đánh giá độc lập cả 12 tiêu chí CIS và đọc bảng đối chiếu Before/After.»

---

## Phụ lục đồng bộ với kịch bản chung (`Presentation_Methods.md`)

Khi ghép phần này vào bộ slide chung 23 slide của nhóm, cần cập nhật 3 chi tiết sau để thống nhất 100% giữa các thành viên:
1. **Slide 16 (`4.2.1`):** Đã có bằng chứng `kubectl apply --dry-run=server` (0 cảnh báo) tại `evidence/thang/wave2-pss-dry-run.txt` và ảnh `25`.
2. **Slide 20 (`manifest_revision` After):** Chốt giá trị `hardened@2e2fff8` (đã gồm bản vá `node-local-dns`).
3. **Slide 21 (`4.3.2` Lab default-deny):** Đã có bằng chứng Negative Probe `netpol-probe → vleague-postgres-rw:5432` (`EXIT_CODE=1`) tại `evidence/thang/wave3-verify-netpol.txt` và ảnh `02`.
