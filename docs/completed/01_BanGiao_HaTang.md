# Bàn Giao Hạ Tầng GCP — Nhịp 1 (`terraform/bootstrap` + `terraform/shared`)

- **Người bàn giao:** Huỳnh Lê Đại Thắng (*Infra & App Deployment*)
- **Trạng thái:** Đã `terraform apply` thành công tầng `bootstrap/` (2/2) và `shared/` (47/47 tài nguyên), đồng thời đã nạp version `1` (`enabled`) cho cả 4 secret lab tổng hợp trên GCP Secret Manager.
- **Nhánh code:** `daithang59/cis-gke-security-audit` (`feat/thang-terraform` — commit `2fca610`)

---

## 1. Thông Số Cố Định Của Môi Trường GCP

| Tham số | Giá trị thực tế |
|---|---|
| `project_id` | `cis-gke-vleague-lab` |
| `project_number` | `263107396048` |
| `region` / `zone` | `asia-southeast1` / `asia-southeast1-a` |
| `tfstate_bucket` | `gs://cis-gke-vleague-lab-tfstate` |
| `cluster_name` *(dựng ở Nhịp 2)* | `vleague-gke-standard` |
| `vpc` / `subnet` | `vleague-vpc` / `vleague-subnet` (`10.10.0.0/20`, Pods `10.20.0.0/16`, Svcs `10.30.0.0/20`) |

---

## 2. Bàn Giao Cho Thái — Luồng 1 (Build Image) & Luồng 4 (OIDC/WIF + Remote Audit)

### 2.1. Thông số GitHub Actions OIDC/WIF & Artifact Registry
| Biến / Tham số CI | Giá trị thực tế | Ghi chú quyền hạn |
|---|---|---|
| `PROJECT_ID` | `cis-gke-vleague-lab` | GCP Project |
| `REGION` | `asia-southeast1` | Region Artifact Registry & GKE |
| `WIF_PROVIDER` | `projects/263107396048/locations/global/workloadIdentityPools/github-actions-pool/providers/github-oidc-provider` | Dùng cho `google-github-actions/auth` (0 JSON key tĩnh) |
| `CI_BUILDER_SA` | `sa-ci-builder@cis-gke-vleague-lab.iam.gserviceaccount.com` | **Chỉ** `roles/artifactregistry.writer` trên `vleague-images` |
| `CIS_AUDITOR_SA` | `sa-cis-auditor@cis-gke-vleague-lab.iam.gserviceaccount.com` | **Chỉ** 5 Viewer roles (`container.viewer`, `compute.viewer`, `artifactregistry.reader`, `serviceusage.serviceUsageViewer`, `cloudkms.viewer`) — không quyền ghi / không đọc Secret |
| `ARTIFACT_REGISTRY` | `asia-southeast1-docker.pkg.dev/cis-gke-vleague-lab/vleague-images` | Repo Docker bật sẵn Artifact Analysis (`CIS 5.1.1`) |

- **Điều kiện OIDC (`attribute_condition`) hiện tại:**
  - `github_repository`: `daithang59/cis-gke-security-audit`
  - `github_allowed_refs`: `["refs/heads/main"]`
  - `enable_self_hosted_runner`: `false` *(có thể bật `true` hoặc mở thêm nhánh `feat/thai-*` chỉ mất ~10s `terraform apply` lại)*

### 2.2. Nguồn build ứng dụng VLeague (Luồng 1)
- **Repository:** `https://github.com/daithang-organization/SE104_VLEAGUE`
- **Nhánh:** `feat/gke-prod-dockerfiles`
- **Commit SHA chốt:** `94a2bb7a41d6d5fcb160f9ef14d2aa267184af52`
- **Quy ước Docker Build Context:** Thư mục gốc monorepo (`.`)
  - Web Dockerfile: `apps/web/Dockerfile` (`nginxinc/nginx-unprivileged`, UID `101`, cổng `8080`, mặc định `VITE_API_BASE_URL=https://tnvhoang.id.vn`)
  - API Dockerfile: `apps/api/Dockerfile` (`node:22-slim`, UID `10001`, cổng `8080`, hỗ trợ dual secret loader `load-secrets.cjs` đọc `/run/secrets/vleague:ro` hoặc fallback `env`)

### 2.3. Cần Thái phản hồi & gửi lại (Luồng 2 & 4)
1. Xác nhận `enable_self_hosted_runner` (`false`/`true`) và danh sách `github_allowed_refs` cần mở cho quá trình test CI.
2. Chạy `build-push-vleague.yml` và gửi lại **2 chuỗi Image Digest bất biến (`@sha256:...`)**:
   - `asia-southeast1-docker.pkg.dev/cis-gke-vleague-lab/vleague-images/web@sha256:<64-hex>`
   - `asia-southeast1-docker.pkg.dev/cis-gke-vleague-lab/vleague-images/api@sha256:<64-hex>`
3. Manifest `ClusterRole` + `ClusterRoleBinding` **chỉ đọc** (không quyền đọc `secrets`) cho `sa-cis-auditor` để mình apply ngay khi dựng xong GKE ở Nhịp 2.

---

## 3. Bàn Giao Cho Hoàng — Luồng 3 (Thông Số Lab & `policy-context.yaml`)

### 3.1. Thông số thực tế để điền vào `policy-context.yaml`
- **Bản nháp đã soạn sẵn:** `k8s/handoff/policy-context.draft.yaml`
- **`project_id`:** `cis-gke-vleague-lab`
- **`location` / `cluster_name`:** `asia-southeast1-a` / `vleague-gke-standard`
- **`approved_kms_keys` (`CIS 5.9.1`):**
  `projects/cis-gke-vleague-lab/locations/asia-southeast1/keyRings/vleague-cmek-ring/cryptoKeys/vleague-pd-cmek`
- **`artifact_registry` (`CIS 5.1.1`):**
  `asia-southeast1-docker.pkg.dev/cis-gke-vleague-lab/vleague-images`
- **Namespace ứng dụng (`CIS 4.6.4`):** `vleague`
- **Database CNPG (`CIS 5.9.1`):** Cluster `vleague-postgres`, Service nội bộ `vleague-postgres-rw:5432`, StorageClass `pd-cmek`
- **ServiceAccounts chuẩn (`CIS 4.1.4 / 4.1.5`):** `vleague-web-sa`, `vleague-api-sa`, `vleague-migration-sa` (`automountServiceAccountToken: false`), và `vleague-eso-sa` (GKE WIF → `sa-eso-vleague@cis-gke-vleague-lab.iam.gserviceaccount.com`)
- **4 Secret Manager IDs (`CIS 4.4.2`, đã nạp version `1`):**
  `vleague-database-url`, `vleague-jwt-access-secret`, `vleague-jwt-refresh-secret`, `vleague-postgres-password`
- **Phiên bản Helm Addons đã ghim & kiểm chứng `helm template`:**
  - `traefik`: chart `43.1.0` (`ns: traefik`)
  - `external-secrets`: chart `2.15.0` (`ns: external-secrets`, GA `external-secrets.io/v1`)
  - `cnpg`: chart `0.29.2` (`ns: cnpg-system`)
- **Ma trận luồng mạng (`CIS 4.3.2`):** `k8s/workloads/hardened/wave3-network-policies/README.md` và sơ đồ `docs/architecture/vleague-network-policy-matrix.drawio.png`

### 3.2. Cần Hoàng phản hồi & gửi lại để vào Nhịp 2 (Dựng GKE Standard)
1. **IP public `/32` máy Hoàng** (lấy tại `https://api.ipify.org`) để mình thêm vào `master_authorized_networks` (tuyệt đối không mở `0.0.0.0/0`).
2. Xác nhận quyền thao tác **Cloudflare tên miền `tnvhoang.id.vn`** (tạo Origin Certificate cho TLS Secret `vleague-origin-tls` và trỏ bản ghi `A` về External IP của Traefik, bật SSL mode `Full (Strict)`).
3. Review giúp bản nháp `k8s/handoff/policy-context.draft.yaml` và PR `feat/thang-terraform` → `main`.