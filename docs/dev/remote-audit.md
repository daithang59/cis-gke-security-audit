# CI/CD, build image và Remote Audit

Tài liệu cho 3 workflow trong [`.github/workflows/`](../../.github/workflows/). Các workflow xác thực Google Cloud bằng GitHub OIDC và Workload Identity Federation, không dùng JSON key tĩnh. Các giá trị trong khối `env` (project, WIF provider, email service account) là định danh công khai, không phải bí mật.

| Workflow | Kích hoạt | Danh tính | Đầu ra |
| --- | --- | --- | --- |
| `ci.yml` | `push`/`pull_request` vào `main` | Không cần Google Cloud | Terraform fmt/validate, `kubectl kustomize` mọi thư mục `k8s/`, chặn RBAC auditor có quyền Secret hoặc verb ghi, actionlint, Ruff, Pytest |
| `build-push-vleague.yml` | `workflow_dispatch` | `sa-ci-builder` | 2 image `web` và `api` trên Artifact Registry, artifact `image-digests.json`, Job Summary |
| `remote-audit.yml` | `workflow_dispatch` (lịch chạy định kỳ đang tắt) | `sa-cis-auditor` | `report.json`, `report.html`, `run-metadata.json`, `diagnostics/`, Job Summary |

## Đường kết nối tới Kubernetes API

Nhóm chọn **GKE DNS-based endpoint** cùng GitHub-hosted runner (`ubuntu-latest`) thay cho self-hosted runner trong VPC.

- `master_authorized_networks` giữ nguyên, chỉ chứa IP của máy quản trị. Không thêm dải IP của GitHub và không mở `0.0.0.0/0`.
- Yêu cầu đi qua DNS endpoint phải mang token Google hợp lệ. Quyền vào được quyết định bởi IAM `container.clusters.connect` (có trong `roles/container.viewer`), sau đó tới Kubernetes RBAC ở [`k8s/ci-rbac/`](../../k8s/ci-rbac/README.md).
- Không cần duy trì VM runner, không phát sinh chi phí VM và không cần quyền admin repo để đăng ký runner.

Workflow lấy kubeconfig bằng `gcloud container clusters get-credentials --dns-endpoint` cùng `gke-gcloud-auth-plugin`.

## Điều kiện hạ tầng (Thắng apply qua Terraform)

1. `terraform/standard/gke.tf`: `control_plane_endpoints_config.dns_endpoint_config.allow_external_traffic = true`.
2. `terraform/shared`: cấp `roles/secretmanager.viewer` cho `sa-cis-auditor` trên 4 secret VLeague. Role này chỉ đọc metadata (`secretmanager.secrets.get`), không có `secretmanager.versions.access`. Collector cần quyền này cho CIS 4.4.2.
3. `github_allowed_refs`: tạm thêm `refs/heads/feat/thai-ci` để test trước khi merge, sau đó đóng lại chỉ còn `refs/heads/main`. CEL `assertion.ref in [...]` so khớp chính xác từng chuỗi nên không dùng được wildcard.
4. `kubectl apply -k k8s/ci-rbac` sau khi namespace `vleague` đã tồn tại.

## Build và push image

Actions → **Build and Push VLeague** → *Run workflow*. Nhập `app_commit` là SHA đầy đủ của `daithang-organization/SE104_VLEAGUE` (mặc định `94a2bb7…`).

- Build context là thư mục gốc monorepo, dùng `apps/web/Dockerfile` và `apps/api/Dockerfile`.
- Mỗi image nhận 2 tag `sha-<7 ký tự>` và `ci-<run_id>`. Tag `sha-*` có thể đã tồn tại do lần push tay; lần chạy CI ghi đè tag đó, còn tag `ci-*` giữ dấu vết lần chạy.
- `provenance` và `sbom` đang tắt để mỗi image chỉ có một manifest. Nhờ vậy digest trong Job Summary trùng với digest mà Deployment tham chiếu và CIS 5.1.1 tra cứu.
- Job Summary và artifact `image-digests.json` chứa 2 reference `…/web@sha256:…` và `…/api@sha256:…`. Truyền 2 reference này vào `render-manifests.ps1 -WebImageDigest/-ApiImageDigest` và cập nhật `policy-context.yaml`.

## Chạy Remote Audit

Actions → **Remote CIS Audit** → *Run workflow*.

| Input | Ý nghĩa |
| --- | --- |
| `phase` | `adhoc`, `before` hoặc `after`. Dùng để đặt tên artifact và ghi vào metadata. |
| `context_file` | Policy context đã xác nhận, mặc định `k8s/handoff/policy-context.yaml`. Tệp phải được commit trên ref đang chạy. Dùng **cùng tệp** với lần chạy Local để kết quả đối chiếu được. |
| `manifest_revision` | Revision bộ manifest đang chạy trên cụm, giống giá trị Local ghi trong `measurement`. |
| `app_commit` | Commit SE104_VLEAGUE của image đang chạy. |
| `fault_injection` | `none`, `wrong-cluster` hoặc `no-kube-credentials`. Xem phần ca lỗi bên dưới. |

Các bước: kiểm tra input và policy → OIDC/WIF → `get-credentials --dns-endpoint` → kiểm tra quyền bằng `kubectl auth can-i` → `cis-gke-audit audit --execution remote` → ghi metadata và Job Summary → upload artifact. Bước metadata, summary và upload có `if: always()`, nên artifact và chẩn đoán vẫn được lưu khi một bước trước đó lỗi.

### Artifact

```text
remote-audit-<phase>-<fault>-<run_id>/
├── report/report.json        # schema 1.0, đầu vào cho compare
├── report/report.html        # nhãn "Remote CLI"
├── policy-context.yaml       # bản policy đúng như lúc chạy, SHA-256 nằm trong metadata
├── run-metadata.json         # khối remote.measurement cho comparison.yaml
└── diagnostics/
    ├── cli.log               # trạng thái từng CIS ID, thao tác và loại lỗi
    ├── rbac-check.tsv        # kết quả kubectl auth can-i
    └── get-credentials.txt   # chỉ có khi lấy credentials lỗi
```

Tệp credentials do `google-github-actions/auth` tạo nằm ở gốc workspace, ngoài thư mục `out/` được upload. CLI chỉ in trạng thái và loại lỗi, không in giá trị Secret. Vẫn phải soát artifact trước khi đưa vào báo cáo (hợp đồng §3.3).

### Đưa kết quả Remote vào `compare`

Giải nén artifact vào `reports/after/remote/`, rồi sao chép khối `remote` trong `run-metadata.json` vào `reports/comparison.yaml`:

```yaml
after:
  remote:
    path: after/remote/report/report.json
    measurement: { ... }   # lấy nguyên từ run-metadata.json
```

`web_digest` và `api_digest` được đọc từ Deployment `vleague-web` và `vleague-api` trên cụm lúc audit. Nếu một trường trống (ví dụ chưa deploy, hoặc thiếu `manifest_revision`), điền tay trước khi chạy `compare` vì schema bắt buộc các trường này.

## Ca lỗi có kiểm soát

| `fault_injection` | Cách tạo lỗi | Kết quả mong đợi |
| --- | --- | --- |
| `wrong-cluster` | Gọi `get-credentials` với `vleague-gke-standard-missing` | Lỗi **trước khi CLI chạy**. Không có `report.json`. Job đỏ, Job Summary và `diagnostics/get-credentials.txt` ghi `NOT_FOUND`. |
| `no-kube-credentials` | Gỡ `exec` plugin khỏi user trong kubeconfig, nên Kubernetes API nhận yêu cầu ẩn danh | CLI vẫn chạy, Google Cloud API vẫn đọc được. Các finding phụ thuộc Kubernetes nhận `ERROR` kèm thao tác và loại lỗi, CLI trả mã `1`, job đỏ. **Không có finding nào bị tính thành `FAIL` vì lỗi thu thập.** |

FAIL tuân thủ không làm job đỏ, vì CLI trả `0` khi audit hoàn thành. Job chỉ đỏ khi có lỗi vận hành: input hoặc policy sai, OIDC, credentials, mã thoát `1` hoặc `2`.

## Bật chạy định kỳ

Sau khi chạy tay ổn định trên trạng thái Hardened, bỏ comment khối `schedule` trong `remote-audit.yml`. Lần chạy theo lịch dùng giá trị mặc định của input, nên ref `main` phải có `k8s/handoff/policy-context.yaml`.
