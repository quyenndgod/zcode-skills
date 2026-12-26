# Report template — `report_state.json` + `report_render.py`

Khuyến nghị dùng một nguồn dữ liệu duy nhất cho cả hai bản báo cáo (Bước 1).

## Cấu trúc
- `report_state.json`: `vars` (giá trị động: offerId, cartId, dossierUUID, order no., ngày, status…), `http` (block raw HTTP: `path`, `redact`, `indent`), `images[]` (`step`, `file`, `caption`, `kind` — alt lấy từ `{{img:<file>|<alt>}}` trong template).
- `REPORT.tpl.md` (EN) và `REPORT.vi.tpl.md` (VI): nội dung báo cáo với placeholder `{{var:<name>}}`, `{{http:<name>}}` (chèn raw HTTP từ `evidence/...`), `{{img:<file>|<alt>}}`.
- Mọi `{{...}}` khác (vd payload SSTI `{{7*7}}`, `{{config}}`) được giữ nguyên literal.
- `images[]` trong state là nguồn duy nhất cho `evidence/manifest.json` — không gọi thêm `evidence.Manifest` cho cùng report.

## Lệnh render
```powershell
python C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\report_render.py <REPORT_DIR>
```
→ sinh `REPORT.md` + `REPORT.vi.md`, `evidence/manifest.json`, `REPORT_PREVIEW*.md/.html`; báo lỗi nếu còn placeholder / thiếu ảnh / còn Phụ lục / thiếu Affected APIs hoặc sai thứ tự (phải sau `**Category:**`, trước `### Description`) / thiếu hoặc sai thứ tự 4 phần / lệch số bước EN-VI / manifest lệch report / vi phạm Burp-first gate (có ảnh `burp` nhưng thiếu raw HTTP block) / còn bước Dọn dẹp-Cleanup / bản EN còn khối Cần pentester; cảnh báo (không fail) nếu thiếu dòng `Kết quả:`/`Result:`, API trong Affected APIs không có trong report, hoặc còn JWT sống.

## Quy tắc
- Ảnh trong Reproduce: đặt `{{img:<file>|<alt>}}` trực tiếp tại bước cần ảnh; chỉ ghép tay không template mới để placeholder `[Chèn hình ảnh minh họa bước X]` (EN: `[Insert screenshot for step X]`).
- Raw HTTP block: đặt `{{http:step2}}` trên dòng riêng trong khối mã HTTP (ngôn ngữ `http`); mục `http` cho phép `redact: [[old, new]]` (che token/serial) và `indent` (mặc định 4). Không gõ tay raw request vào template.
- Khối "Cần pentester kiểm tra trước khi nộp": chỉ để trong `REPORT.vi.tpl.md` / `REPORT.vi.md`; `REPORT.tpl.md` / `REPORT.md` (EN) và `REPORT_PREVIEW.md` không chứa (renderer báo lỗi nếu bản EN còn).
- Chạy lại chuỗi (ID mới): chỉ sửa `report_state.json` rồi render lại — không sửa tay 2 báo cáo.
- Schema đầy đủ xem docstring `scripts/report_render.py`.
