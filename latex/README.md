# Báo cáo XeLaTeX — CIS GKE Security Audit

Thư mục này chứa mã nguồn báo cáo đồ án, biên dịch bằng XeLaTeX.

## Yêu cầu

- **TeX distribution**: MiKTeX hoặc TeX Live (cần có `xelatex` và `biber`)
- **Font**: Latin Modern (Computer Modern) — đi kèm mọi bản TeX
- Không cần cài thêm font hệ thống

## Biên dịch

```powershell
cd report

# Tạo thư mục build nếu chưa có
mkdir build -ErrorAction SilentlyContinue

# Chuỗi biên dịch đầy đủ (cross-references + bibliography)
xelatex -interaction=nonstopmode -halt-on-error -output-directory=build main.tex
biber --input-directory=build --output-directory=build main
xelatex -interaction=nonstopmode -halt-on-error -output-directory=build main.tex
xelatex -interaction=nonstopmode -halt-on-error -output-directory=build main.tex
```

PDF đầu ra: **`build/main.pdf`** (12 trang A4, thư mục `build/` đã loại khỏi Git).

> **Lưu ý**: Nếu có `latexmk` và Perl, có thể thay bằng `latexmk -xelatex -outdir=build main.tex`.

## Cấu trúc thư mục

```
report/
├── main.tex              # File chính, metadata trang bìa
├── preamble.tex          # Font, layout, macro, placeholder figure
├── references.bib        # Tài liệu tham khảo (BibLaTeX)
├── latexmkrc             # Cấu hình latexmk (nếu dùng)
├── chapters/
│   ├── chapter01.tex     # Chương I — Giới thiệu đề tài
│   ├── chapter02.tex     # Chương II — Phương pháp thực hiện
│   ├── chapter03.tex     # Chương III — Thiết kế và kiến trúc (placeholder)
│   └── chapter04.tex     # Chương IV — Thực nghiệm và kết quả (placeholder)
├── tables/
│   ├── selected-manual.tex       # Bảng 1.1 — 3 control Manual
│   ├── selected-automated.tex    # Bảng 1.2 — 3 control Automated
│   ├── audit-outputs.tex         # Bảng 2.1 — Đầu ra Audit Engine
│   ├── control-inventory.csv     # Danh mục đối chiếu CIS đầy đủ
│   └── *.tex                     # Bảng Level 1 tham khảo (không in)
├── figures/
│   ├── *.drawio                  # Nguồn 14 sơ đồ (Hình 2.1–2.3, 3.1–3.10, A.1), mở bằng draw.io
│   ├── *.pdf                     # Bản xuất từ .drawio, được chèn vào báo cáo
│   └── ch4-*.png                 # Ảnh chụp bằng chứng Chương IV
└── build/                        # (gitignored) Chứa PDF đầu ra
```

## Bật Chương III–IV

Chương III (Kiến trúc) và IV (Thực nghiệm) đã có file nguồn với placeholder nhưng đang tắt.  
Để bật, bỏ comment 2 dòng trong `main.tex`:

```latex
% --- Bật chương III–IV khi nhóm bắt đầu viết nội dung chính thức ---
\include{chapters/chapter03}
\include{chapters/chapter04}
```

## Sửa sơ đồ draw.io

Quy chuẩn chung: khổ ngang 594 px, font Times New Roman, tên khối 14 px đậm cùng màu với viền, mô tả 13 px màu xám.
Tên khối ngắn; mô tả nói khối đó dùng để làm gì, không liệt kê lệnh hay tham số. Vùng (zone) dùng viền nét đứt.

| Màu | Viền / nền | Vai trò |
|-----|------------|---------|
| Xanh dương | `#1B4D89` / `#F0F7FF` | Đánh giá, CI/CD |
| Cam | `#C2410C` / `#FFF7ED` | Google Cloud, Kubernetes, mạng |
| Xanh ngọc | `#0D8282` / `#F0FDFA` | Dữ liệu, lưu trữ, báo cáo |
| Tím | `#6D28D9` / `#F5F3FF` | Danh tính, quyền, bí mật (và trạng thái ERROR) |
| Xanh lá | `#15803D` / `#F0FDF4` | Ứng dụng VLeague (và trạng thái PASS, cho phép) |
| Vàng | `#B45309` / `#FEF3C7` | Con người xem xét, phê duyệt (và trạng thái REVIEW) |
| Đỏ | `#B91C1C` / `#FEF2F2` | Rủi ro, bị chặn (và trạng thái FAIL) |
| Xám, nét đứt | `#475569` / `#F8FAFC` | Người dùng, thành phần bên ngoài (và trạng thái N/A) |

Mũi tên lấy màu của khối nguồn. Nét liền là luồng bình thường; nét đứt đỏ là bị chặn, nét đứt vàng là thay đổi cần duyệt.

1. Mở `figures/<tên>.drawio`, sửa và giữ nguyên khổ ngang 594 px.
2. Xuất PDF có crop: `draw.io -x -f pdf --crop -o figures/<tên>.pdf figures/<tên>.drawio`
3. Build lại báo cáo.

## Sáu CIS Controls trong phạm vi

| CIS ID | Tên | Phân loại |
|--------|-----|-----------|
| 4.1.4 | Default ServiceAccount | Level 1, Automated |
| 4.1.5 | SA Token mount | Level 1, Manual |
| 4.1.9 | RBAC `system:authenticated` | Level 1, Automated |
| 4.2.1 | Pod Security Standards | Level 1, Manual |
| 4.3.1 | NetworkPolicy enforcement | Level 1/2, Manual |
| 4.3.2 | Default-deny NetworkPolicy | Level 2, Automated |

## Quy ước

- **Nguồn CIS**: Đối chiếu theo CIS GKE Benchmark v2.0.0 (Standard) và CIS GKE Autopilot Benchmark v2.0.0. PDF CIS nằm trong `../references/private/`, không đưa vào Git.
- **Trang bìa**: Thay các trường `[Bổ sung ...]` bằng thông tin trường/khoa và nhóm trước khi nộp.
- **Build artifacts**: Thư mục `build/` và file `*.pdf` đã nằm trong `.gitignore`.
