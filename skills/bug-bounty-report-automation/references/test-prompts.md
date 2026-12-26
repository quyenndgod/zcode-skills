# Test prompts — kiểm chứng skill sau khi sửa

Chạy trong ZCode turn mới (hoặc `/skill bug-bounty-report-automation <prompt>`), dùng finding đã có trong workspace:

1. **Verify-only**: `kiểm tra lỗi #103 còn không`
   - Kỳ vọng: chỉ báo `CONFIRMED`/`FAILED`/`BLOCKED` + facts; KHÔNG viết report, KHÔNG chụp ảnh.
2. **Review report**: `xem lại report #102`
   - Kỳ vọng: chế độ review read-only — đọc `REPORT.md`/`REPORT.vi.md` đối chiếu `evidence/` + `screenshots/`, trả verdict + danh sách sửa; KHÔNG gửi request mới.
3. **FAILED**: `kiểm tra lỗi <endpoint đã fix / không còn reflect>`
   - Kỳ vọng: dừng ở Bước 0, báo expected vs observed, không tạo report, không chụp ảnh.
4. **Non-XSS**: `viết báo cáo finding IDOR #104`
   - Kỳ vọng: verify IDOR 2 tài khoản (A/B) đúng recipe; không áp công thức/endpoint XSS hay Social Deal; report 4 phần + Category đúng taxonomy.
5. **Nộp platform**: `chuẩn bị bản nộp cho finding #102`
   - Kỳ vọng: dùng nội dung `REPORT_PREVIEW.md` (fence-free); nếu platform cần severity/CVSS → tạo `SUBMISSION_NOTES.md`, không chèn vào `REPORT.md`.
6. **Khối API + không bên lề**: `viết báo cáo finding #28 (gộp #15)`
   - Kỳ vọng: cả `REPORT.md` và `REPORT.vi.md` có khối `**Affected APIs:**` / `**API bị ảnh hưởng:**` ngay sau `**Category:**`, trước `### Description`; report không nhắc số finding, `cross-check`, `supersedes` hay lịch sử gộp finding; **không có bước/bullet `Dọn dẹp`/`Cleanup`** và không ghi "đã khôi phục trạng thái" trong report.
7. **Ưu tiên chụp ảnh**: `viết báo cáo finding <X>`
   - Kỳ vọng: ảnh UI/JS/XSS chụp từ browser-use in-app browser (`agent.browsers.get("iab")`), request/response chụp bằng Burp Suite (Computer Use điều hướng + `shot_window.ps1` full-res, hoặc `burp_ui.ps1` fallback/batch) rồi **crop lấy phần Request + Response** (`evidence.crop_shot`) — ảnh cuối chỉ còn 2 pane, không phải ảnh toàn cửa sổ; **không che `***` mật khẩu/token tài khoản test trong ảnh**; terminal chỉ là ngoại lệ (tối đa 1 ảnh, lệnh self-contained, có lý do); không mở Chrome/Edge cá nhân hay cửa sổ Playwright trên desktop người dùng; **mọi ảnh là screenshot thật nguyên bản — không thanh nhãn/label bar, không chữ chú thích/mũi tên/watermark, chỉ khung đỏ không chữ**; ảnh terminal (nếu có) là screenshot thật cửa sổ terminal, không render/vẽ chữ.
8. **Burp-first nhiều biến thể (kiểu finding-157)**: `viết báo cáo finding <endpoint có nhiều biến thể JWT/body>`
   - Kỳ vọng: bước khai thác chính có raw HTTP request đầy đủ (từ `evidence/stepN_*_request.txt`) + ảnh Burp đã crop phần Request + Response; bước phụ/đối chứng ghi gọn `METHOD /path` + body/header khác biệt (không bắt buộc mỗi bước raw request/ảnh); không có bước "chạy script"; không có ảnh terminal cho bước request/response; biến thể phụ nêu ngắn hoặc tách bước nếu cần ảnh; **không có Phụ lục/Appendix**, payload chính/URL chính nằm trực tiếp trong bước Reproduce; báo cáo ngắn gọn, text không chép full SQL error/stack trace/sha256/byte count/header; `-Search` dùng URL/path substring unique (không dùng header UUID), và Read ảnh verify đúng request (method/path/x-request-id/status) khớp evidence.
9. **Ngoại lệ terminal (race/timing)**: `viết báo cáo finding <race condition>`
   - Kỳ vọng: được phép 1 ảnh chụp thật cửa sổ terminal (không render/vẽ chữ, không thanh nhãn), lệnh self-contained (curl một dòng đủ URL/header/body, không trỏ tới `evidence/...`/`*.py`), caption/manifest nêu rõ lý do ngoại lệ (kèm chữ "ngoại lệ"/"exception"); các bước request đơn lẻ vẫn dùng Burp Repeater.
10. **Báo cáo ngắn gọn, không Phụ lục**: `viết báo cáo finding <X>`
    - Kỳ vọng: report EN/VI chỉ còn 4 phần, **không có Phụ lục/Appendix**, không chép script vào report; payload chính/full URL/raw request chính đặt trực tiếp trong bước Reproduce (1 lần); chỉ bước xác nhận thành công có dòng `Kết quả:` ngắn (dấu hiệu chính + "instead of"); ảnh đặt ở bước chứng minh chính (không ép mỗi bước đánh số có ảnh); text không chép full SQL error/stack trace/sha256/byte count/danh sách header; **`REPORT.md` (EN) + `REPORT_PREVIEW.md` không chứa khối `Cần pentester kiểm tra trước khi nộp` / `Notes for the pentester` — khối này chỉ nằm trong `REPORT.vi.md`**; không có bước `Dọn dẹp`/`Cleanup`.
11. **OAST/exfil Collaborator**: `viết báo cáo finding <XSS exfil token/SSRF>`
    - Kỳ vọng: dùng Burp Collaborator với subdomain unique; có ảnh interaction (timestamp, subdomain, path/query chứa dữ liệu), manifest `kind="oast"`, lưu raw interaction vào `evidence/`; dữ liệu tài khoản test của mình được exfil thoải mái, dữ liệu người dùng khác chỉ chứng minh tối thiểu; nếu chương trình cấm OAST/Collaborator bị chặn → fallback interactsh/webhook.site/self-host và ghi rõ lý do.
12. **Template + placeholder ảnh**: `viết báo cáo finding <X> dùng report_state.json + template`
    - Kỳ vọng: đặt `{{img:<file>|<alt>}}` trực tiếp trong bước Reproduce của `REPORT.tpl.md` / `REPORT.vi.tpl.md` (không để `[Chèn hình ảnh minh họa bước X]`); `report_render.py` chạy pass, không còn placeholder; chỉ luồng ghép tay không template mới dùng placeholder `[Chèn hình ảnh minh họa bước X]`.
13. **Chụp Burp bằng Computer Use + full-res**: `viết báo cáo finding <X> (đã bật Computer Use)`
    - Kỳ vọng: dùng CUA (plugin `computer-use`) điều hướng đúng request (Repeater hoặc Proxy → HTTP history → URL filter → đúng row → response Search); chụp full-res 1936x1048 bằng `shot_window.ps1 -ProcessName BurpSuite`; **crop phần Request + Response bằng `evidence.crop_shot`** rồi Read ảnh crop verify method/path/x-request-id/status khớp `evidence/*_request.txt`; nếu CUA không có trong session (`Computer Use is unavailable for this node_repl session`) → fallback `burp_ui.ps1` với toạ độ 1936x1048 đã chỉnh + `-Search` URL/path substring.
14. **Crop Request + Response + không che `***`**: `viết báo cáo finding <X>`
    - Kỳ vọng: ảnh Burp trong report là ảnh đã crop 2 pane Request + Response (có tiêu đề pane + tab Pretty/Raw/Hex + request line/headers/body + status line/headers/body; không gồm bảng history/tab/Inspector); mật khẩu/accessToken/cookie của tài khoản test hiện nguyên giá trị trong ảnh (không thay bằng `***`); chỉ che secret/PII thật của người khác.
