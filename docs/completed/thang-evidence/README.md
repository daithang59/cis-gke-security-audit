# Bằng Chứng Hạ Tầng & Vận Hành Đã Làm Sạch (Huỳnh Lê Đại Thắng)

Toàn bộ tệp log dưới đây đã được quét sạch bí mật/token và ẩn địa chỉ IP cá nhân (<REDACTED_ADMIN_IP_*>) trước khi đưa lên Git để Hoàng và Thái đối chiếu trực tiếp:

- efore-20261210-164305/ — 9 tệp bằng chứng mốc **Before (Baseline aseline@6bae343)** thu lúc 16:43 ngày 10/12/2026.
- fter-20261210-165103/ — 9 tệp bằng chứng mốc **After (Hardened hardened@2e2fff8)** thu lúc 16:51 ngày 10/12/2026 sau đủ 3 đợt Wave 1 → 2 → 3 (kèm bản vá 
ode-local-dns).
- wave2-pss-dry-run.txt — Bằng chứng kubectl apply --dry-run=server -f pod-security.yaml (0 cảnh báo) cho **CIS 4.2.1** (lab_dry_run).
- wave3-verify-netpol.txt — Bằng chứng erify-vleague.ps1 -Stage wave3 (**PASS=18 | FAIL=0 | WARN=0**) kèm Negative Probe 
etpol-probe -> vleague-postgres-rw:5432 bị chặn (EXIT_CODE=1) cho **CIS 4.3.2** (lab_default_deny).
- Toàn bộ 26 ảnh chụp màn hình đi kèm nằm tại docs/screenshots/.