# Bàn giao báo cáo và đối chiếu 12 tiêu chí

**CIS Manual / Automated** là nhãn của benchmark. **Manual Audit / Local CLI / Remote CLI** là cách thu thập và đánh giá bằng chứng. Cùng một control có thể xuất hiện trong cả ba nguồn kết quả.

## Chốt mốc đo và nguồn bằng chứng

1. Thắng xác nhận cấu hình Baseline hoặc Hardened. Ghi revision manifest, commit ứng dụng, digest FE/BE và tham chiếu bằng chứng FE/API/DB. Hoàng thực hiện Manual Audit rồi chạy Local trên cùng cấu hình ổn định.
2. Lưu `report.json`, `report.html`, biên bản `manual.yaml` và bản policy dùng trong lần đo ở `reports/before/` hoặc `reports/after/`. Chụp digest từ image được triển khai, SHA-256 từ tệp policy thực tế và thời điểm đo có múi giờ. Thắng và Hoàng xác nhận mốc trước khi điền `confirmed_by`.
3. Soát bằng chứng trước khi chia sẻ. Lưu danh tính, cấu hình và tham chiếu đã làm sạch. Giữ token, mật khẩu, Secret payload và bản dump chưa lọc bên ngoài bộ bàn giao. Dùng smoke/fixture để diễn tập. Một mốc thiếu xác nhận có thể để trống và báo cáo sẽ hiển thị phần còn thiếu.

## Runbook Manual và trường quyết định

| CIS ID | Đối chiếu quyết định |
| --- | --- |
| 4.1.2 | Binding, role, subject, verb và phạm vi grant đọc Secret, cùng xác nhận nhu cầu và danh tính. |
| 4.1.4 | ServiceAccount hiệu lực của workload, automount và binding tới `default`. |
| 4.1.5 | Automount hiệu lực, projected token và nhu cầu Kubernetes API của workload. |
| 4.2.1 | Nhãn PSS `enforce` và phiên bản. Ghi thêm dry-run đại diện dưới dạng bằng chứng lab nếu có. |
| 4.3.1 | Dataplane V2 hoặc các điều kiện Calico trong cấu hình GKE. |
| 4.3.2 | Enforcement theo CIS và default-deny hai chiều cùng phép thử traffic của lab. Ghi cả hai kết quả. |
| 4.4.1 | `secretKeyRef`, `secretRef`, literal nhạy cảm và Secret volume được mount, theo workload/container. |
| 4.4.2 | WIF, danh tính ESO, SecretStore, đồng bộ, Secret đích, workload tham chiếu và sign-off. |
| 4.6.3 | Security context hiệu lực và ngoại lệ đã xác nhận của từng container. |
| 4.6.4 | Inventory VLeague tại namespace đích và `default`, xác nhận quản trị và metadata Secret. |
| 5.1.1 | Image digest, repository chứa image, API scanning, trạng thái repository và ngoại lệ bên thứ ba. |
| 5.9.1 | Chuỗi CNPG, PVC, PV, StorageClass, disk và khóa CMEK được duyệt. |

Lấy bằng chứng bằng lệnh gốc và ghi nhận kết luận Manual trước khi dùng kết quả Local để đối chiếu. [Lệnh kiểm tra quyền và workload](phase2-workload-audit.md) · [Lệnh kiểm tra mạng, Secret, image và lưu trữ](phase3-cloud-audit.md)

Biên bản `manual.yaml` dùng `schema_version: "1.0"`, đối tượng `target` có cùng cấu trúc với manifest bên dưới, và danh sách `findings` theo mẫu sau. Hoàn thành đủ 12 mục trước khi bàn giao mốc. Biên bản đang chuẩn bị có thể chứa ít hơn 12 mục.

```yaml
findings:
  - cis_id: "4.3.2"
    resource: {kind: Namespace, name: vleague}
    checked_by: "Tên người kiểm tra"
    status: PASS
    conclusion: "Dataplane V2 hoạt động; lab thiếu default-deny hai chiều."
    evidence_ref: "evidence/network.txt"
    cis_enforcement: {status: PASS, evidence_ref: "evidence/datapath.txt"}
    lab_default_deny: {status: FAIL, evidence_ref: "evidence/network.txt"}
```

Trường `resource` là phạm vi cấp control, ví dụ `{kind: GKE Cluster, name: vleague-gke-standard}` cho 4.3.1 và `{kind: Namespace, name: vleague}` cho các finding có phạm vi namespace. Ghi tài nguyên chi tiết trong kết luận hoặc bằng chứng tham chiếu.

Để xác nhận đối chiếu, mở chi tiết dòng tương ứng trong `comparison.html`, kiểm tra bằng chứng Local với biên bản Manual rồi thêm `evidence_review` vào dòng Manual. Trường này gồm `reviewer`, `local_evidence_sha256` sao chép từ kết quả Local, `result` là `match` hoặc `different`, và `note` giải thích kết luận. Chạy lại `compare` sau khi điền. Thay đổi bằng chứng quyết định của Local sẽ yêu cầu xác nhận mới.

## Chạy compare

Sao chép [manifest bắt đầu](../examples/phase4-comparison.yaml) sang `reports/comparison.yaml`. Khai báo mỗi nguồn ngay dưới `before` hoặc `after` theo cấu trúc dưới đây. Đường dẫn tương đối được tính từ nơi chứa manifest. Các giá trị dưới đây minh họa cấu trúc.

```yaml
before:
  confirmed_by: "Tên người xác nhận Baseline"
  operation_evidence_refs: ["before/evidence/app-check.md"]
  local:
    path: before/report.json
    measurement:
      measured_at: "2026-01-01T09:00:00+07:00"
      confirmed_by: "Tên người chạy Local"
      cli_commit: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      manifest_revision: "baseline-revision"
      app_commit: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
      web_digest: "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
      api_digest: "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
      policy_sha256: "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
```

`manual` dùng đường dẫn biên bản và cùng cấu trúc `measurement`, với thời điểm và người đo riêng. `remote` là tùy chọn, nhận `report.json` schema 1.0 và metadata từ workflow run của Thái. Khi tạo artifact Remote, dùng `audit --execution remote` để HTML ghi **Remote CLI**. Mỗi phương thức dùng cùng commit CLI, revision, digest và policy cho mốc tương ứng.

```powershell
Get-FileHash -Algorithm SHA256 ./reports/before/policy-context.yaml
cis-gke-audit compare --input ./reports/comparison.yaml --out-dir ./reports/comparison
```

`compare` chạy ngoại tuyến. Mã thoát `0` cho biết đã ghi đầu ra, kể cả khi còn chênh lệch hoặc thiếu mốc. Mã `1` là lỗi ghi báo cáo, mã `2` là đầu vào không hợp lệ. Báo cáo xuất đủ 12 dòng, giữ kết quả lab 4.3.2 trong dòng CIS tương ứng và ghi thay đổi metadata giữa Before/After. Dùng `purpose: fixture` cho dữ liệu kiểm thử để HTML tự đánh dấu.
