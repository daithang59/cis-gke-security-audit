# Tài Liệu Bàn Giao Luồng 3 (Thắng $\longrightarrow$ Hoàng)

File [policy-context.draft.yaml](policy-context.draft.yaml) chứa bản nháp đầy đủ thông số hạ tầng cố định và các ngoại lệ hợp lệ của workload VLeague/Addons để **Hoàng** đối chiếu và nạp vào `policy-context.yaml` của `cis-gke-audit`.

## Checklist hoàn tất bàn giao với Hoàng
- [x] Chốt Commit SHA ứng dụng `SE104_VLEAGUE`: `96cfe3e88b9bbd94cc9c1ee426367d2e23d57aa6` (nhánh `feat/gke-prod-dockerfiles`).
- [x] Chốt tên cố định: namespace `vleague`, CNPG `vleague-postgres` (1 instance) / `vleague-postgres-rw`, StorageClass `pd-cmek`, 3 SA (`vleague-web-sa`, `vleague-api-sa`, `vleague-migration-sa`).
- [x] Liệt kê đầy đủ ngoại lệ hợp lệ cho `4.1.2`, `4.1.5`, `4.4.2`, `5.1.1` (image bên thứ ba), `5.9.1`.
- [ ] Sau khi `terraform apply` (Ngày 3): điền `project_id` thật và danh sách phiên bản Helm chart đã cài.
- [ ] Sau khi Thái chạy `build-push-vleague.yml` (Ngày 3): điền 2 image digest `@sha256:...` thật.
- [ ] Ngày 6: Thắng & Hoàng cùng ký xác nhận (`status: APPROVED`) sau khi kiểm tra kết quả chạy thật.
