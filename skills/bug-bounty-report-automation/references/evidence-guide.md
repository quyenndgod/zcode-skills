# Evidence Guide — ảnh minh họa cho báo cáo bug bounty

> Thứ tự: **Bước 0 Verify (CONFIRMED)** → **Bước 1 viết report text (placeholder ảnh)** → **Bước 2 chụp + Read kiểm ảnh** → **Bước 3 ghép ảnh**.
> Chỉ chụp ảnh sau khi verify `CONFIRMED`; ảnh có thể lưu file sớm nhưng chỉ Read/kiểm tra sau khi report text đã viết xong.

## Thứ tự ưu tiên công cụ

Ảnh PoC nên trông như người dùng thật thực hiện — ưu tiên ảnh browser/Burp thật, không thay bằng ảnh terminal render:

1. **Browser-use (in-app browser ZCode)** — UI/JS/XSS/zero-click: `tab.screenshot()` qua `mcp__node_repl__js` (skill `browser-use:control-browser`, `agent.browsers.get("iab")`), khung đỏ bằng `evidence.annotate()`.
2. **Burp Suite** — các bước cần ảnh request/response/replay/HTTP history: `burp_ui.ps1 -Action repeater/history/shot` (Repeater cho bước chính idempotent; HTTP history cho bước stateful/chuỗi/đối chứng/biến thể phụ). **Bước 0 verify chỉ cần verdict: ưu tiên curl/requests trực tiếp, không bắt buộc qua Burp.**
3. **Terminal** — chỉ là ngoại lệ khi thật sự không thể biểu diễn bằng request Burp/browser (race, timing, sequence) hoặc Burp/Cloudflare không khả dụng: `evidence.terminal_shot()`.

**Luật cứng Burp-first:**
- Bước khai thác chính trong Reproduce có raw HTTP request đầy đủ (method, path, header kể cả `Authorization`, body) chép từ `evidence/stepN_*_request.txt` của lần gửi qua Burp, không gõ tay, không ghi "xem Phụ lục" (không còn Phụ lục), và phải khớp ảnh (method/path/header/body, trừ phần đã redact). Bước phụ/đối chứng có thể ghi gọn `METHOD /path` + body/header khác biệt; header chung đặt ở Chuẩn bị. Evidence Burp chỉ tạo khi làm report (gửi request chính 1-3 bước qua Burp); Bước 0 verify dùng curl/requests trực tiếp, không cần Burp; request stateful phải lấy ID/state từ chính lần gửi Burp (xem SKILL Bước 0b).
- Script chỉ là công cụ sinh giá trị (JWT/payload/URL/encode) hoặc cho hành vi không biểu diễn được bằng một request; giá trị sinh ra đưa vào Burp Repeater và ảnh của bước là ảnh Repeater. Cấm bước đánh số kiểu "Chạy script ..." và cấm ảnh terminal cho bước Burp/browser làm được. Script/evidence nằm trong thư mục report, không chép vào report.
- Biến thể phụ không gộp vào một ảnh terminal: nêu ngắn trong bước hoặc tách bước nếu cần ảnh.
- Ngoại lệ terminal: tối đa 1 ảnh/report, lệnh trong ảnh **self-contained** (curl một dòng đủ URL/header/body; không trỏ tới `evidence/...` hay `*.py` nội bộ), caption/manifest ghi rõ lý do ngoại lệ.
- **Không dùng Phụ lục/Appendix**: payload chính, full URL/path, raw HTTP request chính đặt trực tiếp trong bước Reproduce liên quan (1 lần, không lặp); report ngắn gọn: chi tiết dài (SQL error, stack trace, sha256, byte count, header) để trong ảnh, text chỉ tóm tắt dấu hiệu chính.
- Ảnh đặt ở bước chứng minh chính; **không bắt buộc mỗi bước đánh số có ảnh**; bước không ảnh cần text evidence đủ rõ.

Không mở Chrome/Edge cá nhân của người dùng hay cửa sổ Playwright trên desktop; `burp_browser.py` chỉ là fallback (ưu tiên `headless=True`) khi IAB không dùng được hoặc bước đó bắt buộc traffic qua Burp.

## Chọn loại ảnh theo bước

| Bước trong Reproduce | Ảnh cần chụp | Công cụ | Chứng minh |
|---|---|---|---|
| Request/response chính (PoC) | Repeater: Request Raw + Response Raw (hoặc HTTP history có filter) | `burp_ui.ps1 -Action repeater/history -Search ...` | Request gửi đi + phản hồi thực tế (200/302 + dữ liệu/payload) |
| Giá trị sinh bởi script (JWT/payload/encode) | Repeater chứa đúng giá trị đã sinh (JWT trong `Authorization`, payload trong body) — **không dùng ảnh terminal** | `send_via_burp` + `burp_ui.ps1 -Action repeater -Search "<substring JWT trong Authorization hoặc x-process-id/request-id trong header>"` | Request thật với giá trị sinh ra + response tương ứng |
| Zero-click / browser flow | Ảnh browser-use in-app browser (marker/UI) + HTTP history chuỗi request đúng thứ tự (page load → API → callback) | Browser-use IAB (`tab.screenshot()`) + `burp_ui.ps1 -Action history -Search <host/path>`; chuỗi tự chạy cần HTTP history thì dùng fallback Playwright headless qua Burp (`send_via_burp` chỉ cho request lẻ) | Chuỗi tự chạy, không cần click |
| Lỗi giao diện / XSS / UI | Ảnh browser + khung đỏ quanh vùng chứng minh | Browser-use IAB (`tab.screenshot()` + `evidence.annotate()`); fallback Playwright `shot_element()` | Payload/field/response hiển thị hoặc thực thi trên UI |
| Ngoại lệ terminal (race/timing/sequence hoặc Burp/Cloudflare không khả dụng) | Ảnh terminal: lệnh self-contained (curl một dòng đủ URL/header/body) + output đã capture; tối đa 1 ảnh/report, ghi rõ lý do ngoại lệ | `evidence.terminal_shot(cwd=...)` (Windows Terminal dark, không header/title, prompt `PS <cwd>> <cmd>`, `cmd` sạch, không trỏ tới `evidence/...`/`*.py`) | Hành vi không thể biểu diễn bằng một request Burp (hoặc lý do Burp không khả dụng đã ghi) |
| OAST / exfil (XSS, SSRF, blind XSS/RCE) | Collaborator interaction mở chi tiết (timestamp, subdomain, path/query chứa dữ liệu) hoặc HTTP history request callback; manifest `kind="oast"` | Burp Collaborator → Poll now → chụp tab Collaborator; xem `references/oast-collaborator.md` | Callback có timestamp, subdomain/URL đã inject và dữ liệu exfil |
| Dữ liệu nhạy cảm bị lộ | Response có JWT/PII (highlight) | `burp_ui.ps1 -Action repeater/history` | Impact thực tế |

**Ảnh đặt ở các bước chứng minh chính**, số lượng đủ để chứng minh lỗi/impact (không đặt hạn mức cứng); ảnh không chứng minh thêm điều gì thì bỏ; không cắt ảnh chứng minh impact. Mỗi ảnh gắn với một bước trong Reproduce; không bắt buộc mỗi bước đánh số có ảnh.

## Đặt tên file
- `screenshots/buoc-<N>-<slug>.png` — `N` là số bước trong Reproduce, `slug` ngắn mô tả (`burp-repeater`, `burp-history`, `browser-xss`...).
- `evidence/<name>_request.txt`, `evidence/<name>_response.txt`, `evidence/<name>_output.txt`, `evidence/manifest.json`.

## Tiêu chuẩn ảnh đạt
- **Đủ ngữ cảnh**: method + URL đầy đủ (kể cả query/path chứa payload) + HTTP status + header/dòng evidence.
- **Đọc được**: ảnh Burp chụp ở cửa sổ maximize (kích thước thật tùy màn; máy hiện tại 1936x1048); ảnh browser đủ khung (IAB 1280x720, Playwright 1366x768); không crop mất tiêu đề/status.
- **Đúng cửa sổ**: ảnh Burp phải là cửa sổ Burp; nếu chụp ra cửa sổ khác (foreground đổi giữa lúc script chạy) → chạy `-Action focus` rồi chụp lại; `-Search` phải là chuỗi unique để tránh chọn nhầm row trùng.
- **Đánh dấu**: khung đỏ quanh đúng vùng chứng minh (browser/script dùng helper tự vẽ; Burp dùng filter `-Search` để bảng chỉ còn request cần chụp).
- **Ảnh terminal**: chỉ dùng cho ngoại lệ (race/timing/sequence hoặc Burp/Cloudflare không khả dụng), tối đa 1 ảnh/report; render kiểu Windows Terminal (Campbell dark), không có thanh tiêu đề/header hay chú thích kiểu `(log: ...)`; prompt thật `PS <cwd>> <cmd>`, lệnh self-contained (không trỏ tới `evidence/...` hay `*.py` nội bộ); caption trong manifest vẫn ghi "rendered from captured output" + lý do ngoại lệ.
- **Ảnh browser từ browser-use IAB**: ảnh phải chụp từ in-app browser của ZCode (khung trình duyệt thật), không mở cửa sổ Chrome/Edge cá nhân hay cửa sổ Playwright trên desktop người dùng; không dùng ảnh terminal thay cho bước chụp được bằng browser/Burp.
- **Trung thực**: ảnh Burp/browser là screenshot thật; ảnh terminal từ `terminal_shot()` là render từ output đã capture (phải lấy từ file `_output.txt`, không gõ lại tay, caption ghi "rendered from captured output"), hoặc chụp terminal thật thay thế. Không chỉnh nội dung. Ảnh terminal cần 2-5 dòng output liên quan của bước để đủ ngữ cảnh, không chỉ 1 dòng.
- **Che dữ liệu**: token/cookie còn sống thì che phần signature (giữ prefix đủ chứng minh) trong cả ảnh lẫn `evidence/*_request.txt`/`*_response.txt`; không để lộ PII người khác ngoài mức cần thiết; không đưa mật khẩu tài khoản test vào ảnh; redact trước khi share/nộp và không attach raw evidence chứa token sống.
- **Chú thích**: `caption` trong manifest ngắn gọn: "Bước 4: payload thực thi trong modal <tên chức năng> (khung đỏ)".

## Bảng kiểm trước khi nộp
- [ ] Bước 0 đã `CONFIRMED` (có request/status/snippet); nếu `FAILED`/`BLOCKED` thì không có report
- [ ] Có ảnh Burp cho request/response chính (thấy URL + status + evidence)
- [ ] Burp-first gate: ảnh đặt ở bước chứng minh chính (không bắt buộc mỗi bước đánh số có ảnh; bước không ảnh có text evidence đủ); bước khai thác chính có raw HTTP request đầy đủ khớp ảnh và `evidence/*_request.txt` (method/path/header/body, trừ phần đã redact)
- [ ] Không dùng Phụ lục/Appendix; payload chính, full URL/path, raw HTTP request chính nằm trực tiếp trong bước Reproduce (1 lần), không chép script vào report
- [ ] Text tóm tắt dấu hiệu chính; không chép full SQL error, stack trace, sha256, byte count, danh sách header đã có trong ảnh
- [ ] Không có numbered step kiểu "Chạy script ..." / "Run the reproduction scripts"; finding HTTP mặc định có 0 ảnh `script`
- [ ] Nếu có ảnh `script` (ngoại lệ): tối đa 1 ảnh/report, lý do ngoại lệ ghi trong caption/manifest, lệnh self-contained (không trỏ tới `evidence/...`/`*.py` nội bộ)
- [ ] Biến thể phụ không gộp vào ảnh terminal: nêu ngắn hoặc tách bước nếu cần ảnh
- [ ] Có ảnh browser + khung đỏ cho bước UI/JS từ browser-use in-app browser (nếu finding có); không mở trình duyệt cá nhân của người dùng
- [ ] Nếu có OAST/exfil: có ảnh Collaborator/interaction (timestamp, subdomain, dữ liệu) + manifest `kind="oast"`; dữ liệu người dùng khác chỉ chứng minh tối thiểu
- [ ] Ảnh đặt tên theo bước, caption trong `manifest.json` khớp bước trong `REPORT.md`
- [ ] `manifest.json` có entry cho mọi ảnh được tham chiếu (step/caption/file khớp), không entry thừa
- [ ] Ảnh terminal ghi rõ "rendered from captured output" + lý do ngoại lệ (hoặc là screenshot terminal thật)
- [ ] Đã Read từng ảnh 1 lần sau khi chụp (ảnh chụp lại/sửa thì Read lại), không ảnh nào đen/trống/cắt mất nội dung; nội dung ảnh khớp số liệu trong text
- [ ] Ảnh Burp là đúng cửa sổ Burp (không phải cửa sổ khác); request trong ảnh đúng cái cần chụp
- [ ] `REPORT.md` không còn placeholder `[Chèn hình ảnh minh họa bước ...]` / `[Insert screenshot for step ...]`
- [ ] Đã tạo `REPORT_PREVIEW.md` + `REPORT_PREVIEW.html` và `REPORT_PREVIEW.vi.md` + `REPORT_PREVIEW.vi.html` (khi report có ảnh)
