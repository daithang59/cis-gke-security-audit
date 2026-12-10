# Kịch Bản Lời Nói & Phản Biện — Huỳnh Lê Đại Thắng (9 Slide · ~8 phút 20 giây)

> **Cách dùng:** Mở file này trên màn hình phụ / điện thoại khi thuyết trình. Mỗi slide gồm **1 ý chốt phải nhớ**, **lời nói tự nhiên (không đọc vẹt)**, và **câu chuyển mượt sang slide sau**.

---

## Slide 01 — Kiến trúc VLeague & Hạ tầng 4 tầng (0:50)
- **Ý chốt:** Toàn bộ hạ tầng GCP + K8s được dựng lặp lại bằng mã (IaC), không bấm tay rời rạc.
- **Lời nói gợi ý:**
  > «Em là Đại Thắng, phụ trách dựng hạ tầng GCP và triển khai ứng dụng VLeague lên cụm GKE Standard. Toàn bộ hạ tầng được quản lý bằng Terraform theo 3 tầng và Kubernetes theo 4 tầng Kustomize. Như trên sơ đồ, lưu lượng người dùng đi qua Cloudflare SSL Full Strict vào Traefik Ingress, định tuyến tới Web React và API NestJS, rồi kết nối nội bộ vào cụm PostgreSQL 16 do CloudNativePG quản lý.»
- **Chuyển slide:** «Ngay từ bước khởi tạo bằng Terraform, em đã bật sẵn các lớp bảo mật nền ở cấp hạ tầng — thể hiện ở slide tiếp theo.»

---

## Slide 02 — 4 Lớp bảo mật nền dựng sẵn bằng Terraform (1:00)
- **Ý chốt:** 4 tiêu chí cấp hạ tầng đã ĐẠT ngay từ đầu (nhìn thẳng trên GCP Console thật).
- **Lời nói gợi ý:**
  > «Ở tầng hạ tầng, 4 lớp bảo mật nền được kích hoạt ngay từ đầu: thứ nhất, cụm GKE bật Dataplane V2, Private Nodes và Workload Identity cho mục 4.3.1 và 4.4.2; thứ hai, Artifact Registry bật quét lỗ hổng Vulnerability Scanning cho mục 5.1.1; thứ ba, đĩa dữ liệu PostgreSQL được mã hóa bằng khóa Cloud KMS `vleague-pd-cmek` do nhóm quản lý cho mục 5.9.1; và cuối cùng, tên miền `tnvhoang.id.vn` chạy Cloudflare Full Strict kết cuối TLS 1.3. Tất cả đều có bằng chứng chụp trực tiếp từ GCP Console.»
- **Chuyển slide:** «Trên nền hạ tầng đó, em triển khai ứng dụng VLeague thật và thiết kế cơ chế đối chứng công bằng giữa Before và After.»

---

## Slide 03 — VLeague vận hành thật & Nguyên tắc đối chứng công bằng (0:50)
- **Ý chốt:** **1 cặp image digest duy nhất** cho cả Before & After → cải thiện 100% đến từ cấu hình K8s.
- **Lời nói gợi ý:**
  > «Đây là giao diện ứng dụng VLeague vận hành thật trên `https://tnvhoang.id.vn` với đầy đủ dữ liệu đã seed gồm 14 câu lạc bộ, 24 sân và 648 cầu thủ. Điểm quan trọng trong thiết kế thực nghiệm là nhóm ghim cố định cùng 1 commit nguồn và cùng 2 image digest `@sha256` cho cả mốc Before và After. Nhờ bộ nạp kép `load-secrets.cjs` trong API, cùng một image có thể đọc biến môi trường ở Baseline và tự chuyển sang đọc file mount ở Hardened mà không cần build lại code.»
- **Chuyển slide:** «Em bắt đầu từ mốc Baseline để tạo hiện trường Before cho công cụ audit chấm.»

---

## Slide 04 — Trạng thái Baseline (`Before`) (0:50)
- **Ý chốt:** Web chạy bình thường (`PASS 9/9`), nhưng cố tình mở 4 nhóm lỗ hổng kinh điển của K8s.
- **Lời nói gợi ý:**
  > «Ở trạng thái Baseline, `verify-vleague` xác nhận 9/9 kiểm tra vận hành đều xanh, web và DB chạy bình thường. Tuy nhiên như cô thấy trên log `kubectl`, cả Web và API đều đang dùng ServiceAccount `default`, chưa tắt automount token, API nạp 3 bí mật qua `secretKeyRef` biến môi trường, namespace `vleague` chưa bật nhãn Pod Security Standards, và chưa có bất kỳ NetworkPolicy nào.»
- **Chuyển slide:** «Sau khi nhóm khóa đủ bằng chứng mốc Before, em không áp dụng dồn một lần mà gia cố cuốn chiếu qua 3 đợt để khoanh vùng lỗi chính xác.»

---

## Slide 05 — Hardening Đợt 1 (`Wave 1`: Danh tính & Bí mật) (0:55)
- **Ý chốt:** Tách SA riêng, xóa token K8s API khỏi Pod app, chuyển Secret sang file mount chỉ đọc.
- **Lời nói gợi ý:**
  > «Đợt 1 tập trung vào 3 tiêu chí 4.1.4, 4.1.5 và 4.4.1. Em tạo 3 ServiceAccount riêng cho Web, API, Migration Job và tắt `automountServiceAccountToken` — riêng Pod PostgreSQL của CNPG giữ ngoại lệ vì operator bắt buộc gọi K8s API. Đồng thời toàn bộ `secretKeyRef` được gỡ khỏi biến môi trường và chuyển sang mount volume chỉ đọc tại `/run/secrets/vleague`. Kiểm chứng ngay sau rollout đạt 12/12 PASS, không còn thư mục token trong container và biến môi trường hoàn toàn sạch bí mật.»
- **Chuyển slide:** «Khi Đợt 1 ổn định, em tiếp tục sang Đợt 2 siết quyền thực thi ở cấp container và namespace.»

---

## Slide 06 — Hardening Đợt 2 (`Wave 2 + PSS`) (0:55)
- **Ý chốt:** Siết full `securityContext` + **chạy `--dry-run=server` 0 cảnh báo** trước khi bật PSS `enforce`.
- **Lời nói gợi ý:**
  > «Đợt 2 xử lý mục 4.6.3 và 4.2.1. Em siết đầy đủ `securityContext` cho tất cả workload ứng dụng gồm `runAsNonRoot`, tắt leo thang đặc quyền, `drop: [ALL]` capabilities, seccomp `RuntimeDefault`, và `readOnlyRootFilesystem` kèm `emptyDir` cho thư mục tạm. Trước khi gắn nhãn Pod Security Admission cho namespace `vleague`, em chạy `kubectl apply --dry-run=server` xác nhận 0 cảnh báo, sau đó mới bật `enforce=baseline`, `warn` và `audit=restricted`. Kết quả kiểm thử Đợt 2 đạt 16/16 PASS.»
- **Chuyển slide:** «Đợt cuối cùng và dễ phát sinh sự cố nhất trong thực tế là Đợt 3: bật tường lửa nội bộ NetworkPolicy.»

---

## Slide 07 — Hardening Đợt 3a (`Wave 3` & Sự cố thực tế `node-local-dns`) (1:15)
- **Ý chốt:** Kể rõ **bắt & vá lỗi `node-local-dns`** trên GKE Dataplane V2 *(điểm cộng thực chiến rất lớn!)*.
- **Lời nói gợi ý:**
  > «Ở Đợt 3 cho mục 4.3.2, em áp 5 chính sách Allow theo ma trận luồng mạng trước rồi mới bật `default-deny-all` chặn mặc định cả hai chiều Ingress và Egress. Trong lúc kiểm thử đầu cuối sau khi bật chặn, API `/api/teams` báo lỗi `EAI_AGAIN` không phân giải được tên miền DB. Khi kiểm tra trực tiếp trong `kube-system`, em phát hiện trên GKE Dataplane V2 bật NodeLocal DNSCache, DNS `10.30.0.10` được định tuyến thẳng tới Pod `node-local-dns` chứ không chỉ `kube-dns`. Sau khi bổ sung đúng nhãn `node-local-dns` cổng 53 UDP/TCP mà vẫn giữ chặt `default-deny-all`, DNS phân giải ngay về `10.30.11.37` và cả 6/6 API phản hồi 200 OK trong 250 đến 694 mili-giây.»
- **Chuyển slide:** «Tiếp theo, em chạy kiểm thử cả hai chiều được phép và bị chặn để chứng minh tường lửa hoạt động thật.»

---

## Slide 08 — Hardening Đợt 3b: Positive & Negative Test (`netpol-probe`) (0:55)
- **Ý chốt:** Positive test `HTTP 200` + Negative test `netpol-probe` bị chặn DB `5432` (`EXIT_CODE=1`).
- **Lời nói gợi ý:**
  > «Trên màn hình là kết quả chạy `verify-vleague` cho Đợt 3. Về chiều hợp lệ, trang chủ `tnvhoang.id.vn`, API readiness và cụm PostgreSQL CNPG đều hoạt động ổn định với 0 lần restart. Về chiều chặn, em dựng một Pod kiểm thử ngoài chính sách tên là `netpol-probe` thử kết nối tới dịch vụ cơ sở dữ liệu `vleague-postgres-rw` cổng 5432 — kết nối bị chặn hoàn toàn và trả về mã thoát `EXIT_CODE=1`. Tổng kết toàn bộ 18/18 kiểm tra Đợt 3 đều PASS.»
- **Chuyển slide:** «Slide cuối của phần em tổng hợp lại toàn bộ sự thay đổi trước và sau 3 đợt gia cố.»

---

## Slide 09 — Tổng kết chuyển đổi `Before → After` phía triển khai (0:50)
- **Ý chốt:** Chốt gọn **0 downtime · 0 restart · `4 FAIL → 0 FAIL`** và chuyền mic mượt sang Hoàng.
- **Lời nói gợi ý:**
  > «Đây là bảng Split Diff trực tiếp từ log cụm thật giữa mốc Baseline và mốc Hardened. Cả 3 đợt gia cố hoàn tất với 0 downtime, giữ nguyên dữ liệu DB trên đĩa CMEK và giúp toàn bộ 4 lỗi FAIL ở mốc Before biến mất hoàn toàn khi đánh giá lại. Sau khi em đóng băng cụm ở trạng thái `hardened@2e2fff8` này, mời bạn Hoàng trình bày phần công cụ đánh giá CIS độc lập và bảng đối chiếu chi tiết 12 tiêu chí.»

---

## Bộ 6 Câu Hỏi Vặn Hay Gặp (Ôn Nhanh Trước Khi Bảo Vệ)

1. **Hỏi: Tại sao `vleague-postgres-1` vẫn còn `automountServiceAccountToken` (mục `4.1.5` còn `REVIEW`)?**
   - *Đáp gọn:* Vì instance manager của CloudNativePG bắt buộc gọi Kubernetes API để cập nhật trạng thái cụm PostgreSQL và quản trị vòng đời Pod/PVC. Nhóm ghi nhận đây là ngoại lệ hợp lệ có cơ sở kỹ thuật thay vì tắt mù làm hỏng DB.
2. **Hỏi: Tại sao bật `enforce=baseline` chứ chưa bật `enforce=restricted` cho namespace `vleague`?**
   - *Đáp gọn:* Theo CIS 4.2.1, mức `baseline` hoặc `restricted` đều đạt yêu cầu CIS. Nhóm đặt `enforce=baseline` và bật `warn=restricted`, `audit=restricted` để bảo đảm tương thích an toàn với các Pod phụ trợ của CloudNativePG trong cùng namespace, trong khi 3 workload tự viết (Web/API/Migration) đều đã siết đạt chuẩn `restricted`.
3. **Hỏi: Tại sao phải chạy 5 rule Allow trước rồi mới chạy `default-deny-all`?**
   - *Đáp gọn:* Nếu áp `default-deny-all` trước, mọi luồng DNS, Traefik và kết nối giữa CNPG Operator với PostgreSQL sẽ bị cắt ngay lập tức gây gián đoạn dịch vụ trước khi các rule Allow kịp có hiệu lực.
4. **Hỏi: Nếu tắt cụm trước khi bảo vệ thì làm sao chứng minh đã chạy thật?**
   - *Đáp gọn:* Nhóm đã thu trọn bộ log sạch `before`/`after` (có timestamp, UID tài nguyên, digest `@sha256`), 26 ảnh chụp HiDPI trực tiếp từ GCP Console/Cloudflare/Web/Terminal, và lịch sử chạy thật trên GitHub Actions (run `48351388743`).
5. **Hỏi: Tại sao chuyển Secret từ `env` sang file mount (`/run/secrets/vleague`) lại an toàn hơn (`4.4.1`)?**
   - *Đáp gọn:* Biến môi trường dễ bị rò rỉ vô tình qua crash dump, log debug hoặc tiến trình con kế thừa môi trường; file mount chỉ đọc với quyền `0440` và `fsGroup` cụ thể giúp kiểm soát chặt tiến trình nào được đọc bí mật.
6. **Hỏi: `node-local-dns` trong sự cố Wave 3 có làm yếu `default-deny-all` không?**
   - *Đáp gọn:* Không, vì rule vẫn khóa chặt 3 lớp: chỉ chiều Egress, chỉ tới namespace `kube-system` với đúng 2 nhãn `kube-dns` và `node-local-dns`, và chỉ đúng cổng `53 UDP/TCP` — mọi kết nối trái phép khác (như `netpol-probe` tới DB `5432`) vẫn bị chặn tuyệt đối.
