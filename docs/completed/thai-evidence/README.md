# Bằng chứng Remote CIS Audit (Ngọc Thái)

Artifact của workflow **Remote CIS Audit** (`.github/workflows/remote-audit.yml`, nhánh `main`), chạy bằng `sa-cis-auditor` (chỉ đọc) qua GKE DNS endpoint. Nội dung lấy nguyên từ artifact ZIP của GitHub Actions; đã kiểm tra không có token, khóa hay địa chỉ IP.

| Thư mục | Run | Mốc | `fault_injection` | Kết quả |
|---|---|---|---|---|
| `before-remote-48351388743/` | [48351388743](https://github.com/daithang59/cis-gke-security-audit/actions/runs/48351388743) | Before · `baseline@6bae343` | `none` | 4 PASS · 4 FAIL · 4 REVIEW |
| `after-remote-48566350258/` | [48566350258](https://github.com/daithang59/cis-gke-security-audit/actions/runs/48566350258) | After · `hardened@2e2fff8` | `none` | 8 PASS · 0 FAIL · 4 REVIEW |
| `after-no-kube-credentials-48566368460/` | [48566368460](https://github.com/daithang59/cis-gke-security-audit/actions/runs/48566368460) | After · `hardened@2e2fff8` | `no-kube-credentials` | 2 PASS · 0 FAIL · 10 ERROR (HTTP 403), CLI exit 1 |

Mỗi thư mục gồm:

- `report/report.json`, `report/report.html`: báo cáo của CLI.
- `run-metadata.json`: mốc đo (`measured_at`, `cli_commit`, `manifest_revision`, `app_commit`, digest web/api, `policy_sha256`).
- `diagnostics/cli.log`, `diagnostics/rbac-check.tsv`: log CLI và kết quả `kubectl auth can-i` (preflight quyền chỉ đọc).
- `policy-context.yaml`: file chính sách dùng khi chấm.
- `report-html.png`: ảnh chụp `report.html`.
- `job-summary.png` (hai run After): ảnh chụp GitHub Actions Job Summary.

Ghi chú:

- Hai run After dùng cùng CLI `38ecb965`, app `94a2bb7a`, policy sha256 `06dd0f14…c77c78`. Kết quả run After khớp After Manual và After Local ở cả 12 tiêu chí.
- Run `no-kube-credentials` cố ý gỡ credential Kubernetes: các tiêu chí cần Kubernetes API báo **ERROR**, không bị tính là **FAIL**. 4.3.1 và phần CIS của 4.3.2 chỉ cần Google Cloud API nên vẫn PASS (phần lab default-deny của 4.3.2 là ERROR). Báo cáo vẫn được lưu dù workflow kết thúc `failure`. Trong Job Summary của run này, bước Preflight RBAC là `failure` và cột "Thực tế" hiện chữ `Please…` (đầu câu báo lỗi yêu cầu đăng nhập của `kubectl`), đúng với ca lỗi được dựng.
- Lượt tùy chọn `wrong-cluster` chưa chạy.
