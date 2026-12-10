# Ảnh chụp minh chứng triển khai & Hardening (GKE Standard — VLeague)

Bộ 16 ảnh chụp HiDPI (2x, 1440px) phục vụ báo cáo LaTeX và slide bảo vệ đồ án. Toàn bộ ảnh đã được kiểm tra làm sạch (không lộ giá trị Secret; IP cá nhân trong `Authorized networks` ở ảnh `10` đã được che `<REDACTED>/32`).

| # | File | Nội dung minh chứng |
|---|---|---|
| 01 | `01-vleague-https-dashboard.png` | Web thật `https://tnvhoang.id.vn` sau đăng nhập (V.League 2024–2025, 14 CLB, 648 cầu thủ, 90 trận). |
| 02 | `02-wave3-verify-netpol-probe.png` | Kiểm thử Đợt 3 `verify-vleague.ps1 -Stage wave3` (**PASS 18/18**), `netpol-probe` bị chặn DB 5432 (`EXIT_CODE=1`). |
| 03 | `03-gcp-cmek-ar-eso-cnpg-terminal.png` | Tổng hợp bằng chứng thực tế `CIS 5.1.1`, `5.9.1`, `4.4.2`, `4.4.1`, `4.2.1`, CNPG Healthy, 6/6 API 200 OK. |
| 04 | `04-report-html-preview.png` | Giao diện báo cáo HTML `report.html` (preview từ smoke test Baseline). |
| 05 | `05-comparison-html-preview.png` | Giao diện bảng đối chiếu `comparison.html` (preview từ fixture). |
| 06 | `06-gcp-artifact-registry-repo.png` | GCP Console — Artifact Registry `asia-southeast1/vleague-images`. |
| 07 | `07-gcp-artifact-registry-api-scan.png` | GCP Console — Digests `api` hiển thị Vulnerability Scanning (`ci-48339149531`). |
| 08 | `08-gcp-gke-cluster-basics.png` | GCP Console — GKE Standard `vleague-gke-standard` (2 nodes, `v1.36.4`, COS). |
| 09 | `09-gcp-gke-dataplane-v2-wif.png` | GCP Console — `Dataplane V2`, `NodeLocal DNSCache`, `Private Nodes`, `Shielded Nodes`, `Workload Identity`. |
| 10 | `10-gcp-gke-control-plane-networking.png` | GCP Console — DNS endpoint, Private endpoint `172.16.0.2`, `Authorized networks` (đã che IP cá nhân), `vleague-vpc`. |
| 11 | `11-gcp-disk-cmek-encryption.png` | GCP Console — Compute Disk `pvc-d3703321-...` mã hóa Cloud KMS `vleague-pd-cmek`. |
| 12 | `12-gcp-kms-vleague-pd-cmek.png` | GCP Console — Cloud KMS `vleague-pd-cmek` Version 1 Enabled, xoay khóa 90 ngày. |
| 13 | `13-gcp-secret-manager-metadata.png` | GCP Console — Danh sách metadata 4 secret VLeague (không mở payload). |
| 14 | `14-gcp-wif-pool-oidc-provider.png` | GCP Console — Workload Identity Pool `github-actions-pool` & GitHub OIDC Provider. |
| 15 | `15-gcp-wif-connected-service-accounts.png` | GCP Console — 2 ServiceAccount tách quyền `sa-ci-builder` và `sa-cis-auditor`. |
| 16 | `16-github-actions-workflows.png` | GitHub Actions — Lịch sử chạy xanh `CI`, `Build and Push VLeague`, `Remote CIS Audit`. |