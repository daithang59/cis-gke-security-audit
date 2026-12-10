# Sơ Đồ Kiến Trúc Hạ Tầng & Bảo Mật — VLeague trên GKE Standard (`drawio-ai-kit`)

Toàn bộ 4 sơ đồ dưới đây được sinh tự động bằng công cụ **`drawio-ai-kit`** (không hardcode tọa độ thủ công), áp dụng đồng bộ font **`JetBrains Mono`** qua [font_helper.mjs](font_helper.mjs), đã vượt qua kiểm tra `drawio-ai validate` (**0 errors, 0 warnings**) và kiểm tra thị giác trực tiếp trên từng ảnh PNG sau khi đối chiếu với `terraform/` và `k8s/`.

| STT | File Draw.io (Chỉnh sửa trực tiếp) | Ảnh xem trước (PNG) | Script nguồn (`drawio-ai run`) | Nội dung chính |
| :---: |---|---|---|---|
| 1 | [vleague-gcp-gke-architecture.drawio](vleague-gcp-gke-architecture.drawio) | [PNG](vleague-gcp-gke-architecture.drawio.png) | [build_vleague_gcp_gke.mjs](build_vleague_gcp_gke.mjs) | Tổng thể hạ tầng GCP (`cis-gke-vleague-lab`: `bootstrap`/`shared`/`standard`), Cloudflare Full Strict (`tnvhoang.id.vn`), VPC/NAT, GKE Standard 4 tầng (`traefik`, `eso`, `cnpg`, `vleague`), GKE DNS-based endpoint (`IAM + RBAC`), AR (`5.1.1`), Secret Manager (`4.4.2`), KMS `pd-cmek` (`5.9.1`) và OIDC/WIF. |
| 2 | [vleague-baseline-vs-hardened.drawio](vleague-baseline-vs-hardened.drawio) | [PNG](vleague-baseline-vs-hardened.drawio.png) | [build_vleague_baseline_hardened.mjs](build_vleague_baseline_hardened.mjs) | Đối chiếu trực quan **Baseline (Before)** $\rightarrow$ **Hardened cuốn chiếu 3 Đợt (After)** trên namespace `vleague` (giữ nguyên Commit SHA `94a2bb7` và cùng 1 image digest `@sha256`). |
| 3 | [vleague-network-policy-matrix.drawio](vleague-network-policy-matrix.drawio) | [PNG](vleague-network-policy-matrix.drawio.png) | [build_vleague_netpol_matrix.mjs](build_vleague_netpol_matrix.mjs) | Ma trận luồng mạng **CIS `4.3.2`**: 5 luồng nét liền **ALLOW** (Traefik `8080`, API/Job $\rightarrow$ DB `5432`, CNPG Operator `8000/5432`, DNS `53`, CNPG $\rightarrow$ K8s API `/32` `443`) và luồng nét đứt **DENY** (`vleague-web` & `netpol-probe` $\not\rightarrow$ DB `5432`). |
| 4 | [vleague-iam-wif-topology.drawio](vleague-iam-wif-topology.drawio) | [PNG](vleague-iam-wif-topology.drawio.png) | [build_vleague_iam_wif.mjs](build_vleague_iam_wif.mjs) | Nguyên tắc **Zero Static Keys & Separation of Duties**: tách biệt 4 custom GCP Service Accounts (`sa-ci-builder`, `sa-cis-auditor` kèm `secretmanager.viewer` trên 4 secret & `k8s/ci-rbac`, `sa-eso-vleague`, `sa-gke-nodes`) + Google-managed `Compute Engine Service Agent` (CMEK) + hàng rào `master_authorized_networks` cấm `0.0.0.0/0` và GKE DNS-based endpoint (`*.gke.goog`, IAM + RBAC). |

## Cách chỉnh sửa & dựng lại sơ đồ
```powershell
drawio-ai run docs/architecture/build_vleague_gcp_gke.mjs
drawio-ai run docs/architecture/build_vleague_baseline_hardened.mjs
drawio-ai run docs/architecture/build_vleague_netpol_matrix.mjs
drawio-ai run docs/architecture/build_vleague_iam_wif.mjs
```
