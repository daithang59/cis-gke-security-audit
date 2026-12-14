# Bản Dàn Nội Dung & Hình Ảnh Slide — Huỳnh Lê Đại Thắng (9 Slide + 2 Backup)

> **Cách dùng:** Copy thẳng mục **Chữ lên slide** vào PowerPoint/Canva. Tất cả chữ đã được rút gọn để chiếu máy chiếu sắc nét; phần ảnh có sẵn theo đúng thứ tự `slide01` → `slide09` tại `evidence/thang/slide-images/` và bản gốc tại `docs/screenshots/`.

---

## Slide 01 — Kiến trúc VLeague & Hạ tầng 4 tầng
- **Bố cục:** Trái 35% chữ · Phải 65% sơ đồ
- **Chữ lên slide:**
  - **Cụm:** GKE Standard `vleague-gke-standard` (`asia-southeast1-a`, 2 Private Nodes)
  - **Luồng truy cập:** `User → Cloudflare Full (Strict) → Traefik → Web/API → PostgreSQL 16`
  - **IaC:** Terraform 3 tầng (`bootstrap`, `shared`, `standard`) · K8s 4 tầng (Kustomize)
- **Ảnh chèn:** `docs/architecture/vleague-gcp-gke-architecture.drawio.png` *(file kéo thả: `slide01_architecture.png`)*

![Kiến trúc VLeague trên GKE Standard](../architecture/vleague-gcp-gke-architecture.drawio.png)

---

## Slide 02 — 4 Lớp bảo mật nền dựng sẵn bằng Terraform
- **Bố cục:** Lưới 2×2 ảnh to — **chỉ đặt nhãn ngắn phía dưới mỗi ảnh**, không viết đoạn dài
- **Chữ lên slide (4 nhãn dưới 4 ảnh):**
  1. **`CIS 4.3.1 / 4.4.2`** — GKE Dataplane V2 · Private Nodes · Workload Identity
  2. **`CIS 5.1.1`** — Artifact Registry `vleague-images` (`SCANNING_ACTIVE`, `@sha256`)
  3. **`CIS 5.9.1`** — Compute Disk `vleague-postgres-1` mã hóa KMS `vleague-pd-cmek`
  4. **TLS Edge–Origin** — Cloudflare SSL `Full (strict)` · `TLS v1.3` (`tnvhoang.id.vn`)
- **Ảnh chèn:**
  - `docs/screenshots/09-gcp-gke-dataplane-v2-wif.png` (`slide02a_gke_dataplane_wif.png`)
  - `docs/screenshots/07-gcp-artifact-registry-api-scan.png` (`slide02b_artifact_scan.png`)
  - `docs/screenshots/11-gcp-disk-cmek-encryption.png` (`slide02c_cmek_disk.png`)
  - `docs/screenshots/18-cloudflare-ssl-full-strict.jpg` (`slide02d_cloudflare_tls.jpg`)

![Dataplane V2 và Workload Identity](../screenshots/09-gcp-gke-dataplane-v2-wif.png)
![Artifact Registry Scanning](../screenshots/07-gcp-artifact-registry-api-scan.png)
![Compute Disk CMEK](../screenshots/11-gcp-disk-cmek-encryption.png)
![Cloudflare SSL Full Strict](../screenshots/18-cloudflare-ssl-full-strict.jpg)

---

## Slide 03 — VLeague vận hành thật & Nguyên tắc đối chứng công bằng
- **Bố cục:** Trái 38% chữ · Phải 62% ảnh web live
- **Chữ lên slide:**
  - **Web live:** `https://tnvhoang.id.vn` (`HTTP 200`, 14 CLB, 24 sân, 648 cầu thủ)
  - **Cố định Before → After:** cùng commit `94a2bb7` · cùng 2 image digest `@sha256` · giữ nguyên DB CMEK
  - **Dual loader (`load-secrets.cjs`):** 1 image — Baseline đọc `env`, Hardened đọc file `/run/secrets/vleague`
- **Ảnh chèn:** `docs/screenshots/01-vleague-https-dashboard.png` (`slide03_vleague_live.png`)

![VLeague Dashboard HTTPS](../screenshots/01-vleague-https-dashboard.png)

---

## Slide 04 — Trạng thái Baseline (`Before` · `baseline@6bae343`)
- **Bố cục:** Trên 25% (4 thẻ/bullet ngắn) · Dưới 75% ảnh terminal lớn
- **Chữ lên slide:**
  - Web/API chạy ổn định (`verify baseline`: **`PASS 9/9`**), cố tình giữ 4 nhóm lỗi:
    - `4.1.4 / 4.1.5` — Dùng SA `default`, chưa tắt `automountServiceAccountToken`
    - `4.4.1` — Nạp Secret qua `env` (`secretKeyRef`)
    - `4.6.3 / 4.2.1` — Chưa siết `securityContext`, chưa gắn nhãn PSS `enforce`
    - `4.3.2` — Chưa có `NetworkPolicy` (0 policy trong `vleague`)
- **Ảnh chèn:** `docs/screenshots/23-baseline-before-terminal.png` (`slide04_baseline.png`)
- **Khoanh nổi trên ảnh:** cột `default` / `<none>`, 3 dòng `secretKeyRef`, và `No resources found in vleague namespace`.

![Baseline Before Terminal](../screenshots/23-baseline-before-terminal.png)

---

## Slide 05 — Hardening Đợt 1 (`Wave 1`: `4.1.4`, `4.1.5`, `4.4.1`)
- **Bố cục:** Trên 22% (3 bullet ngắn) · Dưới 78% ảnh terminal lớn
- **Chữ lên slide:**
  - Gán **3 SA riêng** (`web-sa`, `api-sa`, `migration-sa`), đặt `automountServiceAccountToken: false`
  - Gỡ toàn bộ `secretKeyRef` → mount file chỉ đọc `/run/secrets/vleague` (`0440`)
  - **Kết quả:** `verify-vleague -Stage wave1` → **`PASS 12/12`** · 0 downtime
- **Ảnh chèn:** `docs/screenshots/24-wave1-identity-secrets.png` (`slide05_wave1.png`)
- **Khoanh nổi trên ảnh:** 3 dòng `[PASS]` của `4.1.4`, `4.1.5`, `4.4.1` và `PASS=12 | FAIL=0`.

![Wave 1 Identity and Secrets](../screenshots/24-wave1-identity-secrets.png)

---

## Slide 06 — Hardening Đợt 2 (`Wave 2 + PSS`: `4.6.3`, `4.2.1`)
- **Bố cục:** Trên 22% (3 bullet ngắn) · Dưới 78% ảnh terminal lớn
- **Chữ lên slide:**
  - Siết **`securityContext`**: `runAsNonRoot`, `drop: [ALL]`, `RuntimeDefault`, `readOnlyRootFilesystem`
  - Kiểm thử **`kubectl apply --dry-run=server`** trước khi áp nhãn → **0 cảnh báo**
  - Bật PSS `enforce=baseline, warn/audit=restricted` · `verify wave2` → **`PASS 16/16`**
- **Ảnh chèn:** `docs/screenshots/25-wave2-pss-securitycontext.png` (`slide06_wave2_pss.png`)
- **Khoanh nổi trên ảnh:** dòng `(server dry run)`, dòng `[PASS] 4.2.1 / 4.6.3`, và `PASS=16 | FAIL=0 | WARN=0`.

![Wave 2 SecurityContext and PSS](../screenshots/25-wave2-pss-securitycontext.png)

---

## Slide 07 — Hardening Đợt 3a (`Wave 3`: `4.3.2` & Xử lý `node-local-dns`)
- **Bố cục:** Trên 24% (3 bullet ngắn) · Dưới 76% ảnh terminal lớn
- **Chữ lên slide:**
  - Áp **5 luật Allow** trước → bật **`default-deny-all`** (Ingress + Egress) sau
  - **Sự cố thực tế:** `/api/teams` lỗi `EAI_AGAIN` vì GKE Dataplane V2 route DNS qua **`node-local-dns`**
  - **Khắc phục (`2e2fff8`):** mở đúng `k8s-app in (kube-dns, node-local-dns)` cổng `53` → **6/6 API `200 OK`**
- **Ảnh chèn:** `docs/screenshots/26-wave3-dns-troubleshooting.png` (`slide07_wave3_dns_fix.png`)
- **Khoanh nổi trên ảnh:** dòng đỏ `EAI_AGAIN`, dòng `node-local-dns`, và `DNS OK -> 10.30.11.37` + 6 dòng `OK`.

![Wave 3 DNS Troubleshooting](../screenshots/26-wave3-dns-troubleshooting.png)

---

## Slide 08 — Hardening Đợt 3b: Kiểm chứng Positive & Negative (`netpol-probe`)
- **Bố cục:** Trên 22% (3 bullet ngắn) · Dưới 78% ảnh terminal lớn
- **Chữ lên slide:**
  - **Positive Test:** `https://tnvhoang.id.vn` & `/api/health/ready` `HTTP 200` · CNPG Healthy (`0 restarts`)
  - **Negative Test:** Pod lạ `netpol-probe → vleague-postgres-rw:5432` bị chặn (**`EXIT_CODE=1`**)
  - **Kết quả Đợt 3:** `verify-vleague -Stage wave3` → **`PASS 18/18`** trên đủ 6 NetworkPolicies
- **Ảnh chèn:** `docs/screenshots/02-wave3-verify-netpol-probe.png` (`slide08_wave3_netpol_probe.png`)
- **Khoanh nổi trên ảnh:** dòng `Negative NetworkPolicy Probe ... EXIT_CODE=1` và `PASS=18 | FAIL=0 | WARN=0`.

![Wave 3 Verify and Netpol Probe](../screenshots/02-wave3-verify-netpol-probe.png)

---

## Slide 09 — Tổng kết chuyển đổi `Before → After` phía triển khai
- **Bố cục:** Trên 18% (3 thẻ số liệu lớn) · Dưới 82% ảnh Split Diff
- **Chữ lên slide (3 thẻ KPI ngang đầu slide):**
  - **`0 downtime · 0 restart`** *(cuốn chiếu 3 đợt, giữ nguyên dữ liệu DB)*
  - **`baseline@6bae343 → hardened@2e2fff8`** *(cùng 2 digest CI `@sha256`)*
  - **`4 FAIL → 0 FAIL`** *(kết quả chấm độc lập: `4 → 8 PASS`, `4 REVIEW`)*
- **Ảnh chèn:** `docs/screenshots/17-before-vs-after-k8s-diff.png` (`slide09_before_after_diff.png`)

![Before vs After Kubernetes Split Diff](../screenshots/17-before-vs-after-k8s-diff.png)

---

## 2 Slide Backup (Chỉ bật khi giảng viên hỏi sâu)

### Backup 01 — Ma trận 5 luật Allow & `default-deny-all` (`CIS 4.3.2`)
- **Ảnh chèn:** `docs/architecture/vleague-network-policy-matrix.drawio.png`

![NetworkPolicy Matrix](../architecture/vleague-network-policy-matrix.drawio.png)

### Backup 02 — Phân tách danh tính OIDC / WIF & Quyền tối thiểu (`CIS 4.1.2 / 4.4.2`)
- **Ảnh chèn:** `docs/architecture/vleague-iam-wif-topology.drawio.png`

![IAM and WIF Topology](../architecture/vleague-iam-wif-topology.drawio.png)
