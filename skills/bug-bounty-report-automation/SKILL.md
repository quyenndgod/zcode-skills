---
name: bug-bounty-report-automation
description: Verify lỗi bug bounty rồi viết báo cáo song ngữ (EN nộp + VI đọc) kèm ảnh PoC. Dùng khi người dùng nói "viết báo cáo lỗi X", "tạo report finding X", "viết finding", "kiểm tra lỗi X còn tồn tại không", "xem lại report", hoặc đưa note/finding bug bounty; cũng dùng khi nói tiếng Anh "verify finding", "write report", "create report for finding", "review report", "check finding". Đầu tiên tự verify lỗi còn tái hiện được không bằng curl hoặc browser-use (in-app browser), không cần qua Burp; FAILED/BLOCKED thì dừng, báo lý do và không viết báo cáo. CONFIRMED thì đẩy tới impact cao nhất (credential → replay → data → takeover) trên tài khoản self-owned, ghi bằng chứng, gọi security-report-writer viết REPORT.vi.md + REPORT.md, rồi chụp ảnh PoC theo từng bước (browser-use cho UI/XSS, Burp Repeater/HTTP history cho request/response rồi crop lấy phần Request + Response, terminal chỉ là ngoại lệ) và ghép ảnh vào cả hai report. Reproduce Burp-first: bước khai thác chính có raw HTTP request + ảnh Burp, không có bước chạy script, không thay bằng ảnh terminal; báo cáo ngắn gọn, không dùng Phụ lục.
---

# Bug Bounty Report Automation

Lớp tự động hoá quanh skill `security-report-writer` theo thứ tự **Verify → Viết report → Chụp/kiểm ảnh → Ghép ảnh**. Nội dung và format báo cáo theo skill đó; các bổ sung của automation layer dưới đây — khối `Affected APIs` trước Description, luật "chỉ nội dung về lỗi đang tái hiện", luật "báo cáo ngắn gọn" (payload/request chính inline trong Reproduce, không dùng Phụ lục, tóm tắt chi tiết kỹ thuật), ảnh evidence nguyên bản và khối "Cần pentester kiểm tra" chỉ ở bản VI — được ưu tiên áp dụng.

## Luật cứng

### Verify & phạm vi
- **Verify trước, viết sau**: chưa `CONFIRMED` ở Bước 0 thì không viết report. Ở bước verify chỉ lưu file ảnh evidence cần cho bước sau (chưa Read), chưa dựng ảnh cho report.
- Verify `FAILED` hoặc `BLOCKED` → dừng ngay, thông báo rõ lý do; không kết luận bừa.
- Chỉ gửi request tới host trong finding sau khi xác nhận asset thuộc scope chương trình; không chạm tài khoản/dữ liệu của người khác (chỉ self-owned/throwaway); ưu tiên request read-only hoặc đúng bước tái hiện trong note; không chạy exploit phá hoại; tôn trọng rate limit của chương trình.
- Chỉ dùng bằng chứng thật từ Burp / browser / output thật của script. Không vẽ lại nội dung, không bịa kết quả, không chỉnh sửa nội dung ảnh.
- Không tự bịa payload, endpoint, account. Thiếu dữ liệu chặn (URL/endpoint, payload, account/role) → hỏi người dùng **một lần** thật gọn rồi làm tiếp.
- **Chứng minh impact cao nhất**: sau khi xác nhận lỗi, không dừng ở bước chứng minh tồn tại (reflection/marker) — đẩy tiếp tới impact cao nhất mà finding mô tả (vd XSS → đọc JWT/token dài hạn → replay từ client độc lập → đọc PII/voucher → ghi dữ liệu → chiếm quyền tài khoản), tái hiện end-to-end trên tài khoản self-owned, lưu bằng chứng từng bước. Impact trong báo cáo chỉ nêu điều đã chứng minh thật; phần chưa chạy được ghi rõ là chưa chứng minh.
- **Khôi phục trạng thái (nội bộ)**: thay đổi trạng thái chỉ trên tài khoản throwaway tự sở hữu; mọi thay đổi (kể cả chain dở dang/lỗi giữa chừng) phải khôi phục nguyên trạng (email, mật khẩu) rồi kiểm tra lại login/session xác nhận đã khôi phục trước khi kết thúc. Không đưa bước dọn dẹp/khôi phục vào report (xem "Nội dung report"); chưa khôi phục được thì báo người dùng trong câu trả lời cuối.

### Reproduce & bằng chứng (Burp-first)
- **Thứ tự ưu tiên công cụ** (ảnh PoC phải trông như người dùng thật thực hiện, không thay bằng ảnh terminal):
  1. UI/JS/XSS/zero-click → browser-use (in-app browser của ZCode).
  2. Bước cần ảnh request/response/replay → Burp Suite (Repeater hoặc HTTP history) — chụp xong **crop lấy phần Request + Response** (2 pane) làm ảnh evidence (xem "Ảnh evidence").
  3. Terminal → chỉ ngoại lệ khi thật sự không thể biểu diễn bằng request Burp/browser (race, timing, sequence) hoặc Burp/Cloudflare không khả dụng; không dùng terminal cho bước sinh JWT/payload/encode (giá trị sinh ra đưa vào Burp Repeater); tối đa 1 ảnh terminal/report; lệnh self-contained (curl một dòng đủ URL/header/body, không trỏ tới `evidence/...` hay `*.py` nội bộ); ảnh là screenshot thật của cửa sổ terminal, không render/vẽ chữ; caption ghi rõ lý do ngoại lệ (kèm chữ "ngoại lệ"/"exception").
- **Bước khai thác chính** trong Reproduce có raw HTTP request đầy đủ (method, path, header kể cả `Authorization`, body) chép từ `evidence/stepN_*_request.txt` của lần gửi qua Burp (`send_via_burp` ở cuối Bước 1), không gõ tay; khớp từng ký tự với request trong ảnh Burp và file evidence (trừ phần đã redact). Bước phụ/đối chứng có thể ghi gọn `METHOD /path` + body/header khác biệt (header chung đặt ở Chuẩn bị). Ảnh Burp = phần Request + Response của đúng request (chụp từ Repeater hoặc HTTP history rồi crop — không cần ảnh toàn cửa sổ); bước UI/JS dùng ảnh browser.
- **Script chỉ là công cụ sinh giá trị** (JWT/payload/URL/encode) hoặc cho hành vi không biểu diễn được bằng một request (race, timing, sequence); không phải bước tái hiện và không phải ảnh evidence cho bước request/response. Giá trị sinh ra đưa vào request Burp Repeater, ảnh của bước là ảnh Repeater. Cấm numbered step kiểu "Chạy script ..." và cấm ảnh terminal cho bước Burp/browser làm được.
- **Nhiều biến thể trong một bước**: biến thể chính chứng minh lỗi nằm ở bước khai thác chính; biến thể phụ nêu ngắn trong cùng bước hoặc tách bước nếu cần ảnh — không gộp nhiều biến thể vào một ảnh terminal.
- **Giữ HTTP history nhỏ — không đẩy cả trình duyệt qua Burp**: không cho Selenium/Playwright đi qua proxy Burp cho cả chuỗi nhiều trang (mỗi trang kéo hàng trăm request JS/CSS/ảnh → HTTP history phình hàng nghìn dòng → Burp OOM crash, mất history). Browser chạy trực tiếp; request chính gửi qua `send_via_burp` (kèm cookie lấy từ CDP `Network.getAllCookies`). Nếu bắt buộc cần request của browser trong history: PAC chỉ route host cần + warm disk cache — recipe ở `references/evidence-guide.md`.
- **Không ghi đè ảnh đã đạt**: chỉ lưu ảnh sau khi xác nhận đúng trạng thái (pid/marker/text); ảnh của lần lỗi lưu tên khác hoặc xoá; backup `screenshots/` trước khi chạy lại chuỗi.
- **Che dữ liệu trong evidence**: chỉ che secret/PII thật của người khác hoặc token của tài khoản thật. Mật khẩu/token/cookie của tài khoản test tự sở hữu (throwaway) **không cần che `***` trong ảnh** (tài khoản test, không nhạy cảm); raw HTTP text/evidence có thể để giá trị thật cho khớp ảnh (hoặc `***` tuỳ chọn).

### Ảnh evidence
- **Ảnh Burp = crop Request + Response**: sau khi chụp cửa sổ Burp (full-res), crop chỉ còn 2 pane Request + Response của đúng request (tiêu đề `Request`/`Response` + tab Pretty/Raw/Hex + nội dung) — bỏ bảng HTTP history/tab/Inspector/status bar; giữ method + path, headers, body, status line + response headers/body chứng minh. Ảnh toàn cửa sổ chỉ là bước trung gian trước khi crop; ảnh cuối đưa vào report là ảnh đã crop (không cắt mất nội dung chứng minh). Dùng `evidence.crop_shot(src, "history"|"repeater"|(x1,y1,x2,y2), out)`. Crop phải thấy field chứng minh (body / header `Location`); nếu Cookie/Set-Cookie dài đẩy body/`Location` xuống dưới phần cuộn → dùng `-Find "<anchor>" -Pane request|response` để Burp cuộn tới trước khi chụp — ảnh cắt mất field chứng minh = chụp lại.
- **Ảnh nguyên bản, không thêm chữ**: ảnh evidence là screenshot thật của cửa sổ/trang, giữ nguyên nội dung gốc. Cấm thanh nhãn/label bar, caption bar, mũi tên, chữ chú thích, watermark, ghép ảnh rồi dán nhãn, vẽ chữ bằng Pillow/ImageDraw (kể cả ảnh terminal); chỉ được vẽ khung đỏ **không kèm chữ** (`evidence.annotate()` / `shot_element()`). Cần diễn giải → text bước Reproduce hoặc `caption` manifest (nội bộ, triager không thấy); cần 2 cửa sổ → 2 ảnh riêng hoặc chụp màn hình thật có cả hai. Lý do: thanh nhãn/chữ làm bằng chứng trông như dựng lại/AI; triager cần ảnh gốc.
- **Vị trí & số lượng**: ảnh đặt ở bước chứng minh chính, đủ để chứng minh lỗi/impact (không hạn mức cứng; ảnh không chứng minh thêm gì thì bỏ; không cắt ảnh chứng minh impact). Mỗi ảnh gắn một bước trong Reproduce; không bắt buộc mỗi bước đánh số có ảnh; bước không ảnh phải có text evidence đủ.
- **Thời điểm Read**: lưu file ở Bước 0 (nếu verify cần) hoặc chụp ở Bước 2 nhưng **chưa Read**; chỉ Read/kiểm tra ảnh ở Bước 2 sau khi report text viết xong (tiết kiệm token) — **mỗi ảnh Read đúng 1 lần sau khi chụp**; Bước 3 chỉ Read lại ảnh vừa sửa/chụp lại.
- **Không mở trình duyệt của người dùng**: dùng browser-use in-app browser (`agent.browsers.get("iab")`) thay vì Chrome/Edge cá nhân hay cửa sổ Playwright bật trên desktop (tránh làm phiền người dùng). `burp_browser.py` chỉ là fallback (ưu tiên headless) khi IAB không dùng được hoặc bước đó bắt buộc traffic qua Burp; không chọn backend `extension` của Chrome/Edge trừ khi người dùng yêu cầu rõ.

### Nội dung report
- **Báo cáo ngắn gọn (bám format gốc `security-report-writer`)**: Description 2-3 câu, Impact 2-3 bullet, Solution 3-5 bullet; Reproduce chỉ giữ các bước cần thiết của chain impact cao nhất; mỗi bước xác nhận thành công có 1 dòng `Kết quả:` ngắn (dấu hiệu chính + "instead of"), bước chuẩn bị/đối chứng không cần; full SQL error, stack trace, sha256, byte count, danh sách header để trong ảnh Burp, không chép lại vào text (nếu response text là bằng chứng chính thì trích đoạn quyết định, có `...`).
- **Không dùng Phụ lục/Appendix**: payload chính, full URL/path, raw HTTP request chính đặt trực tiếp trong bước Reproduce liên quan (1 lần, không lặp); script/evidence chỉ nằm trong thư mục report, không chép vào report. Report tự đủ: người đọc chỉ có `REPORT.md` (không có thư mục đính kèm) vẫn tái hiện được — không được yêu cầu triager phải có script mới tái hiện được. Bước nào chỉ ghi tên script (`python build_carrier.py`) mà thiếu payload/request là thiếu sót; payload/URL quá dài thì dùng code block ngay trong bước đó.
- **Chỉ nội dung về lỗi đang tái hiện**: report chỉ mô tả đúng lỗi/chain đang được reproduce, không đưa thông tin bên lề của quá trình tìm lỗi — số finding khác (vd `(Đối chiếu finding #15)`), `cross-check`, `supersedes #X`, lịch sử gộp finding, ghi chú điều tra. Mọi bước trong Reproduce thuộc cùng lỗi đang chứng minh; cùng một bypass/endpoint trên repo khác viết như bước bình thường, không nhắc finding khác.
- **Không có bước dọn dẹp trong report**: Reproduce không có bước/bullet/heading "Dọn dẹp"/"Cleanup"; report không ghi "đã khôi phục trạng thái" (việc khôi phục là nội bộ — xem Luật cứng).
- **Khối "Cần pentester kiểm tra trước khi nộp" chỉ ở bản VI**: `REPORT.vi.md` (bản đọc nội bộ) giữ khối này; `REPORT.md` (EN nộp) và `REPORT_PREVIEW.md` (bản paste platform) **không** chứa khối này (không có `**Cần pentester kiểm tra trước khi nộp:**` / `Notes for the pentester`).
- **Báo cáo song ngữ**: `REPORT.md` = English (bản nộp cho triage), `REPORT.vi.md` = tiếng Việt (bản đọc hiểu) — cùng facts, cùng ảnh, cùng 4 phần.

## Scripts (trong `scripts/` cạnh file này)
| File | Tác dụng |
|---|---|
| `burp_ui.ps1` | Điều khiển cửa sổ Burp + chụp ảnh (fallback/batch): `ensure`, `focus`, `history`, `repeater`, `batch`, `wheel`, `shot`, `click`, `rclick`; `-Search` (ô Search HTTP history **chỉ khớp URL/path** — không khớp header/body), `-RowIndex`, `-Find "<anchor>"` + `-Pane request|response`, `-PlanFile` cho `batch`. `-Action repeater -SkipSend`: chỉ sang tab Repeater hiện tại + Find + chụp, **không Ctrl+R/Send** (chụp lại không re-send). `Save-Shot` bắt buộc Burp là foreground + cửa sổ đúng 1936x1048 (sai → throw, không lưu ảnh). Profile toạ độ 1936x1048 đã chỉnh cho Burp 2026.7.3; 1366x768 chưa calibrate lại. Chi tiết + quy trình CUA: `references/burp-ui.md`. |
| `report_render.py` | Render `REPORT.md` / `REPORT.vi.md` từ `REPORT.tpl.md` / `REPORT.vi.tpl.md` + `report_state.json` (vars, http block từ evidence kèm redact, images) → tự dựng `evidence/manifest.json`, preview `.md`/`.html`, và check placeholder/ảnh thiếu, Phụ lục, Affected APIs (+ thứ tự sau Category/trước Description), 4 phần + thứ tự, parity số bước EN-VI, manifest coverage, bước Dọn dẹp/Cleanup, khối pentester ở bản EN, Burp-first gate (terminal/raw HTTP); cảnh báo thiếu `Kết quả:`/`Result:`, API không có trong report, JWT sống. Lệnh: `python report_render.py <REPORT_DIR>`. |
| `burp_browser.py` | Fallback khi không dùng được browser-use IAB: Playwright Chromium đi qua Burp `127.0.0.1:8080`; `burp_browser(profile_dir=...)` giữ cookie/login; mặc định `headless=True` (không bật cửa sổ trên desktop người dùng) |
| `evidence.py` | `send_via_burp()` (body dict/list tự serialize JSON + thêm `content-type` nếu thiếu; raw request lưu từ PreparedRequest nên khớp HTTP history; response đã giải nén thì bỏ `Content-Encoding`/`Transfer-Encoding` và tính lại `Content-Length`), `read_http_request()` (đọc `evidence/*_request.txt`), `format_http_request()`, `shot_element()`, `annotate()` (chỉ khung đỏ, không chữ), `crop_shot()` (crop ảnh Burp lấy phần Request + Response; preset `CROP_BOXES` `"history"`/`"repeater"` cho ảnh 1936x1048 hoặc tuple; box vượt biên / vùng < 300×150 → `ValueError`, **không clamp âm thầm**), `check_shot()` (kiểm nhanh ảnh đen/trống trước khi Read), `Manifest` |
| `shot_window.ps1` | Chụp ảnh thật của một cửa sổ Windows (terminal, ứng dụng native, cửa sổ Burp full-res) theo `-TitleLike` / `-ProcessName` / `-Hwnd`; `-Rect "x1,y1,x2,y2"` chụp thẳng vùng pane (cùng box với `CROP_BOXES`, khỏi crop sau); `-ExpectSize "1936x1048"` từ chối nếu cửa sổ khác size; xác minh cửa sổ đích là foreground trước/sau `CopyFromScreen` (sai → lỗi, **không lưu PNG**); không vẽ thêm gì lên ảnh |
| `preflight.py` | Trước lượt chụp: `python preflight.py <REPORT_DIR>` — check Burp/port 8080/CA `burp-ca.pem`/MCP 9876/cửa sổ Burp 1936x1048/RAM + backup `screenshots/` (exit 1 nếu FAIL) |
| `burp_capture.py` | Chụp theo spec JSON: `python burp_capture.py <spec.json>` — state từng ảnh ở `evidence/capture_state.json`: **pending → captured** (raw `evidence/raw/<stem>_raw.png`) **→ cropped** (crop `evidence/crops/<stem>.png`, `check_shot` OK) **→ verified** (`--approve <số/tên>` sau Read-verify mới copy vào `screenshots/`). MCP precheck chỉ trên task cần chụp (đếm row khớp URL/path, lỗi nếu `row` > số row, in method/status) → `burp_ui.ps1 -Action batch`/`repeater` ghi raw → crop preset → `check_shot`; **batch dừng ngay khi 1 task lỗi crop/check** (giữ ảnh đã đạt, task sau ở `pending`); >1 task thì **dừng sau ảnh đầu** (gate Read-verify); crop lỗi lần sau tự `[resume]` từ raw (không chụp lại); `--recrop` crop lại từ raw (xoá ảnh cũ khỏi `screenshots/` tới khi approve lại); `--list` chỉ xem row khớp; `--no-mcp`; `--force` xoá state+raw/crop/out làm lại; `--run-all` bỏ gate |
| `burp-ca.pem` | CA Burp hiện tại (cho `requests` verify) |

Đường dẫn skill (dùng nguyên văn):
`C:\Users\Admin\.zcode\skills\bug-bounty-report-automation`

> Máy có user Windows khác `Admin`: thay `C:\Users\Admin` bằng `%USERPROFILE%` (PowerShell: `$env:USERPROFILE`).

**Môi trường**: Python 3 có `requests`, `Pillow`, `playwright` (+ Chromium: `python -m playwright install chromium`); PowerShell chạy script với `-ExecutionPolicy Bypass`. Chụp/thao tác cửa sổ bằng **Computer Use** cần bật plugin `computer-use` (Settings → Plugin Management → Discover) và **session mở sau khi bật** (session cũ báo `Computer Use is unavailable for this node_repl session`); ảnh CUA trên máy này (DPI 150%) là JPEG 1280x688 — muốn PNG 1936x1048 thì sau khi CUA chọn đúng request, chụp lại bằng `shot_window.ps1 -ProcessName BurpSuite`. Dưới đây `burp_ui.ps1` là viết tắt của lệnh đầy đủ:
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\burp_ui.ps1" -Action ensure
```

## Tài liệu tham khảo
- `references/verify-recipes.md` — proof tối thiểu theo loại lỗi (Bước 0) + chain impact cao nhất (Bước 0b).
- `references/evidence-guide.md` — chọn loại ảnh theo bước, quy trình chụp từng công cụ, tiêu chuẩn ảnh, bảng kiểm trước khi nộp.
- `references/burp-ui.md` — chụp Burp: Computer Use (ưu tiên) + `burp_ui.ps1` (fallback/batch), filter HTTP history URL-only, `-Find`, toạ độ, crop Request + Response, Burp MCP Server (`mcp__burp__*`: đọc history/precheck dòng, tạo Repeater tab), lỗi thường gặp khi chụp ảnh.
- `references/report-template.md` — `report_state.json` + `REPORT*.tpl.md` (placeholder, `{{http}}` block + redact, lệnh render, check của renderer).
- `references/oast-collaborator.md` — OAST/exfil bằng Burp Collaborator.
- `references/test-prompts.md` — prompt kiểm chứng skill sau khi sửa.

## Quy trình

### Bước 0 — Verify lỗi (bắt buộc, chưa viết report)
- **Chế độ review report đã giao**: nếu `reports\<slug>\REPORT.md` đã tồn tại và người dùng nói "xem lại / review / check report" (không phải "kiểm tra lỗi còn không") → **không** chạy lại verify, không gửi request mới, không chụp lại: đọc `REPORT.md`/`REPORT.vi.md` đối chiếu với `evidence/` + `screenshots/` của chính nó, trả verdict (đạt / cần sửa) và danh sách sửa cụ thể (sai số liệu, claim quá bằng chứng, ảnh thiếu/lệch bước, placeholder còn sót, lệch EN-VI). Chỉ verify lại khi người dùng yêu cầu rõ.
- **Kiểm tra report trùng**: rà `reports\` hiện có trước khi tạo report mới; nếu finding cùng root cause/endpoint với report đã giao → gộp/cập nhật report đó (ghi rõ đang cập nhật report nào), không tạo report trùng. Cùng root cause ở nhiều finding → gộp thành một report.
- Đọc message người dùng; tìm note/artifact liên quan trong workspace (thư mục finding, `payload*.txt`, `carrier_url.txt`, `*.py`, `VALIDATION_REPORT.md`, report cũ...).
- Chốt: host/endpoint, method, payload, account/role, các bước tái hiện, kết quả mong đợi.
- Chạy **proof tối thiểu** theo loại lỗi — xem `references/verify-recipes.md`:
  - **Bước 0 chỉ cần verdict — ưu tiên curl/requests trực tiếp (nhanh, tiết kiệm token), không bắt buộc qua Burp**: dùng `curl` hoặc `evidence.send_via_burp(...)` nếu tiện; script ngắn được phép để kiểm nhiều biến thể. Khi chuyển sang viết report, request chính (1-3 bước) gửi qua Burp ở cuối Bước 1 (`send_via_burp`, `evidence/stepN_*_request.txt`); **request và ID trong report lấy từ chính lần gửi Burp này** (stateful chain: xem Bước 0b), không lấy stdout của script. Verify-only dừng ở curl.
  - Cần JS/UI → ưu tiên browser-use in-app browser (skill `browser-use:control-browser`, `mcp__node_repl__js`; kiểm marker JS bằng `evaluate` — `window.__marker`, `document.title`... — và trạng thái DOM/UI bằng `domSnapshot()`). Fallback Playwright headless qua `burp_browser` khi IAB không khả dụng hoặc khi cần HTTP history cho report. Ở bước verify chỉ cần marker chạy; khi cần ảnh report, request lẻ của IAB replay bằng `send_via_burp`/Repeater, còn chuỗi zero-click dùng fallback Playwright headless qua Burp để HTTP history ghi đúng chuỗi tự chạy — không kết luận zero-click từ replay thủ công.
  - Nếu Bước 0 có mở browser/terminal và chắc chắn cần ảnh cho bước đó: có thể **lưu file ảnh** luôn (PNG chụp từ browser-use IAB / `shot_element` / ảnh chụp thật cửa sổ terminal bằng `shot_window.ps1` nếu là ngoại lệ hợp lệ) nhưng **chưa Read**.
- Chốt **verdict**:
  - `CONFIRMED` — proof tái hiện được. Ghi facts: request, status, độ dài, snippet khớp, payload, account/member, carrier.
  - `FAILED` — sink không còn lỗi (không reflect thô / không thực thi / 401-403-404 ở sink). **Dừng**: không viết report, không chụp ảnh; báo đã thử gì, expected vs observed, gợi ý nguyên nhân (đã fix, đổi endpoint/carrier, hết hạn session...).
  - `BLOCKED` — thiếu session/account, Burp không chạy, mạng/WAF chặn, không có dữ liệu vào... **Dừng**, báo thiếu gì; **không** kết luận bug đã fix.
- Nếu PoC gốc fail (vd carrier 404): thử sink trực tiếp hoặc carrier/tham số thay thế trong finding trước khi kết luận `FAILED`.
- **Verify-only**: nếu người dùng chỉ yêu cầu kiểm tra ("kiểm tra lỗi X còn không", "verify lỗi này"), dừng ở đây, báo verdict + facts, không viết report.

### Bước 0b — Đẩy tới impact cao nhất (sau khi `CONFIRMED` tối thiểu)
- Đọc lại Impact mà finding mô tả rồi tái hiện **chain cao nhất** có thể chứng minh an toàn trên tài khoản self-owned (throwaway) — hướng chain, thứ tự leo thang (credential → replay → data → ghi/chiếm quyền), cách ghi facts và xử lý chain stateful: xem `references/verify-recipes.md` mục "Chain impact cao nhất (Bước 0b)".
- Khi làm report, các request chính (1-3 bước) gửi qua Burp (`send_via_burp`, `evidence/stepN_<slug>_request.txt`) ở cuối Bước 1 để lấy evidence, rồi chụp ảnh Burp (crop phần Request + Response) ở Bước 2; không lấy stdout của một script chạy nhiều request làm bằng chứng report. Script chỉ dùng để sinh giá trị (JWT/token/payload/URL).
- **Khôi phục trạng thái** sau khi kiểm thử (xem Luật cứng — nội bộ, không ghi vào report; chưa khôi phục được thì báo người dùng trong câu trả lời cuối).
- Chain bị chặn một phần → ghi rõ đã chứng minh tới đâu, không suy diễn phần chưa chạy; không tuyên bố "chiếm quyền" nếu chưa login được bằng credential mới. Finding chỉ đọc/hiển thị: impact cao nhất = dữ liệu nhạy cảm đọc được bằng credential replay (kèm số lượng/loại dữ liệu thực tế).

### Bước 1 — Viết report text trước (chưa cần ảnh)
- Dùng skill `security-report-writer` với facts từ Bước 0 + Bước 0b (các bổ sung của automation layer được ưu tiên); làm đúng quy tắc của nó: 1 tiêu đề, `**Category:**`, đủ 4 phần Description/Impact/Reproduce/Solution trong code fence 4 backtick, Verification Gate phải pass → lưu bản tiếng Việt `REPORT.vi.md`.
- **Khối `Affected APIs` trước Description**: ngay sau dòng `**Category:**` và trước `### Description` (ngoài mọi codeblock), thêm khối liệt kê các API trực tiếp mang lỗi — mỗi dòng một API dạng `- ` + `METHOD /path` trong inline code, dùng đúng method + path như trong Reproduce; không liệt kê API phụ trợ không bị lỗi (đăng nhập, lấy token...). Bản EN dùng nhãn `**Affected APIs:**`, bản VI dùng `**API bị ảnh hưởng:**`. Ví dụ:
    ```markdown
    **Affected APIs:**
    - `GET /v1/repositories/<namespace>/<repo>/tags`
    - `GET /v1/repositories/<namespace>/<repo>/images`
    - `GET /v1/images/<image_id>/json`
    - `GET /v1/images/<image_id>/ancestry`
    - `GET /v1/images/<image_id>/layer`
    ```
- Tạo bản English từ cùng facts/cấu trúc/ảnh (dịch sát bản tiếng Việt, giữ nguyên endpoint, tham số, payload, số liệu) → lưu `REPORT.md` (bản nộp cho triage). Bản English dùng đúng Output Contract (title, `**Category:**`, khối `**Affected APIs:**`, Description/Impact/Reproduce/Solution trong 4-backtick fences). Trong Reproduce, dùng `### **Preparation:**` và `### **Steps:**` (tương ứng `### **Chuẩn bị:**` / `### **Các bước thực hiện:**` của bản VI).
- **Tiêu đề bản EN**: viết tự nhiên theo văn phong bug bounty `[Vulnerability] in [Feature] leading to [impact]`, **không** dịch máy móc công thức VI "tại chức năng ... dẫn đến ...". Ví dụ: `## Reflected XSS in Account Information leading to member account takeover`. Vị trí chỉ nêu tên chức năng (không kèm `(METHOD API)`), endpoint nêu ở câu đầu Description; không severity, một hậu quả ngắn; dùng đúng bộ định danh (tên chức năng, `[METHOD] [API]`, tham số) như bản VI.
- **Reproduce = chain impact cao nhất**: đi hết chain đã verify ở Bước 0b; mỗi bước xác nhận thành công có dòng `Kết quả: ... thay vì ...` ngắn (EN: `Result: ... instead of ...`); bước chuẩn bị/đối chứng không cần. Impact chỉ nêu điều đã chứng minh.
- **Raw HTTP request cho bước khai thác chính**: gửi request chính (1-3 bước) qua Burp (`send_via_burp`, lưu `evidence/stepN_*_request.txt`; stateful chain — xem Bước 0b); chép block raw HTTP từ file đó bằng `evidence.read_http_request(...)` (file đã gồm header requests tự thêm: `User-Agent`, `Accept-Encoding`, `Connection`, `Content-Length`). Không ghi "(see Appendix)" / "xem Phụ lục".
- **Ảnh trong Reproduce**: dùng template thì đặt `{{img:<file>|<alt>}}` trực tiếp tại bước cần ảnh; chỉ ghép tay không template mới để placeholder `[Chèn hình ảnh minh họa bước X]` (EN: `[Insert screenshot for step X]`) theo quy tắc security-report-writer.
- **Template (`report_state.json` + `REPORT*.tpl.md`) — khuyến nghị**: xem `references/report-template.md` (schema, placeholder `{{var}}`/`{{http}}`/`{{img}}`, `{{http}}` block + redact, lệnh render, các check của renderer, chạy lại chuỗi). Luồng template: viết `REPORT.tpl.md` (EN) + `REPORT.vi.tpl.md` (VI) rồi render ra `REPORT.md` + `REPORT.vi.md` (không sửa tay bản render); nếu không dùng template thì viết trực tiếp `REPORT.md`/`REPORT.vi.md`. Khối "Cần pentester kiểm tra trước khi nộp" chỉ ở bản VI (`REPORT.vi.*`); bản EN không chứa.
- Lưu `C:\Users\Admin\Documents\Bug bounty\reports\<slug>\REPORT.md` (EN) và `REPORT.vi.md` (VI).
- Lý do làm bước này trước: report dài, sinh xong trước để ảnh không nằm trong context lúc viết; nếu verify fail thì không tốn gì cho ảnh.

### Bước 2 — Chụp & kiểm ảnh theo bước report
- **Preflight (nên chạy trước lượt chụp, nhanh)**: `python scripts/preflight.py <REPORT_DIR>` — check Burp/8080/CA/MCP 9876/cửa sổ Burp 1936x1048/RAM + backup `screenshots/` (chi tiết `references/burp-ui.md`).
- Ứng với từng bước cần ảnh trong Reproduce, chụp đúng bước đó rồi **Read file PNG để kiểm tra** (không đen/trống, thấy URL/method/status + evidence) — **mỗi ảnh Read đúng 1 lần sau khi chụp**; Bước 3 chỉ Read lại ảnh vừa sửa/chụp lại. Có thể gọi `evidence.check_shot(png)` (bytes/mean/std) để loại nhanh ảnh đen/trống/trắng trước khi Read.
- Chọn loại ảnh theo bảng "Chọn loại ảnh theo bước" + làm theo quy trình từng công cụ (Browser-use IAB, Burp Suite, Fallback Playwright, Terminal ngoại lệ, Manifest) trong `references/evidence-guide.md`; chi tiết thao tác Burp (CUA, `burp_ui.ps1`, filter URL-only, `-Find`/batch, lỗi) ở `references/burp-ui.md`.
- Thứ tự ưu tiên công cụ: theo Luật cứng — browser-use IAB → Burp Suite → terminal ngoại lệ (tối đa 1 ảnh/report).
- **Chụp Burp**: ưu tiên **Computer Use** (plugin `computer-use`) để điều hướng đúng request (Repeater hoặc Proxy → HTTP history → URL filter → row → response Search) rồi chụp full-res cửa sổ Burp bằng `shot_window.ps1 -ProcessName BurpSuite -Out <png>` (1936x1048); `burp_ui.ps1` (đã chỉnh toạ độ 1936x1048) là fallback/batch khi CUA không có hoặc cần chụp nhiều ảnh một lần. **Chọn cách chụp**: nhiều ảnh / đã có spec → `scripts/burp_capture.py` (batch + MCP precheck + crop preset + gate Read-verify); 1 ảnh, layout lạ hoặc batch lỗi → CUA. Sau khi chụp: **crop lấy phần Request + Response** (`evidence.crop_shot(src, "history"|"repeater", out)` — preset box 1936x1048, hoặc tuple `(x1,y1,x2,y2)`; xem `references/burp-ui.md`) rồi mới Read/manifest ảnh crop. Có thể chạy cả lượt bằng `scripts/burp_capture.py <spec.json>` (MCP precheck → batch ghi raw `evidence/raw/` → crop `evidence/crops/` → `check_shot` → dừng sau ảnh đầu để Read-verify → `--approve <số/tên>` mới copy ảnh vào `screenshots/`; `--recrop` crop lại từ raw, không chụp lại). Nếu Burp MCP bật (`mcp__burp__*`): precheck trước khi chụp — `get_proxy_http_history_regex` (regex URL/path; mỗi item bị cắt ~5k; cũ→mới) cho biết số row khớp filter + method/status/anchor; `create_repeater_tab` mở tab Repeater từ đúng raw request (request idempotent). Bảng HTTP history có thể chỉ hiện vài dòng (splitter) và sort có thể bị đổi (click cột `#`); `-RowIndex` vượt quá số dòng hiển thị sẽ click trượt im lặng (giữ selection cũ) → luôn verify nội dung ảnh; chi tiết ở `references/burp-ui.md`.
- **Verify ảnh Burp bắt buộc**: sau khi chụp, Read ảnh và đối chiếu đúng request — method, path, `x-request-id`/header đặc trưng, status, anchor — khớp `evidence/*_request.txt`; ảnh "trông ổn" nhưng sai request thì chụp lại (CUA hoặc chỉnh toạ độ), không nhận. Batch nhiều ảnh: Read-verify **ảnh đầu tiên** ngay khi có ảnh — sai thì sửa filter/index/`-Find` rồi mới chạy tiếp.
- Nếu một ảnh không chụp được (màn hình khóa, UI lệch): giữ placeholder, ghi chú rõ trong trả lời; không bịa ảnh.

### Bước 3 — Ghép ảnh & tự kiểm
- Nếu dùng `report_render.py` (Bước 1): render lại sau khi có ảnh xong — script tự thay `{{img:...}}`, tạo `REPORT_PREVIEW*.md/.html`, manifest và check placeholder/ảnh; ảnh đã Read ở Bước 2 không cần Read lại, chỉ Read ảnh vừa chụp lại/sửa và rà text.
- Nếu ghép tay: thay `[Chèn hình ảnh minh họa bước X]` bằng `![Bước X](screenshots/buoc-X-<slug>.png)` (thụt lề 4 space) trong cả `REPORT.vi.md` và `REPORT.md` (EN dùng `![Step X](...)`).
- **Chạy toàn bộ "Bảng kiểm trước khi nộp"** trong `references/evidence-guide.md` (placeholder, 4 phần, Affected APIs, không bên lề, không Dọn dẹp/Cleanup, bản EN không khối pentester, Burp-first gate, ảnh nguyên bản, report ngắn gọn/tự đủ, OAST, impact cao nhất, manifest).
- **Re-check Gate sau khi ghép ảnh**: đối chiếu ảnh đã Read ở Bước 2 với text (status, byte count, member, payload); ảnh nào vừa chụp lại/sửa thì Read lại. Nếu nội dung ảnh khác text/số liệu → sửa text ở cả `REPORT.md` và `REPORT.vi.md` cho khớp ảnh (và cập nhật evidence nếu cần), rồi chạy lại self-check của `security-report-writer` trước khi trả lời.
- **Tạo bản xem trước hiển thị ảnh** (khi report có ảnh; **chỉ làm tay khi KHÔNG dùng `report_render.py`** — script ở Bước 1 đã tự sinh `REPORT_PREVIEW*.md` + `.html` bằng pandoc, không cần chạy lại): `REPORT.md` bọc nội dung trong code fence 4 backtick nên ảnh chỉ hiện dạng text khi mở bằng Markdown viewer. Tạo `REPORT_PREVIEW.md` = bản EN bỏ các dòng fence 4 backtick (giữ nguyên nội dung), rồi chạy trong thư mục report (`cd <REPORT_DIR>`) để render HTML tự chứa ảnh: `pandoc REPORT_PREVIEW.md -f gfm -t html5 -s --embed-resources --resource-path=. -o REPORT_PREVIEW.html`. Tạo thêm bản VI: `REPORT_PREVIEW.vi.md` = bản `REPORT.vi.md` bỏ các dòng fence 4 backtick, rồi `pandoc REPORT_PREVIEW.vi.md -f gfm -t html5 -s --embed-resources --resource-path=. -o REPORT_PREVIEW.vi.html`. `REPORT.md` (fenced) vẫn là bản lưu/đính kèm; `REPORT_PREVIEW.html` là bản người dùng mở để xem ảnh; khi paste lên platform (Intigriti/HackerOne...) dùng nội dung `REPORT_PREVIEW.md` (fence-free) để ảnh render.
- Trả lời ngắn: verdict verify, đường dẫn `REPORT.md`, danh sách ảnh theo bước, điểm cần người dùng xem lại.

## Cấu trúc output
```
C:\Users\Admin\Documents\Bug bounty\reports\<slug>\
  REPORT.md      (English - bản nộp cho triage; 4 phần, không Phụ lục)
  REPORT.vi.md   (Vietnamese - bản đọc hiểu; 4 phần, không Phụ lục; có khối Cần pentester kiểm tra trước khi nộp)
  REPORT_PREVIEW.md    (EN, bỏ fence 4 backtick để ảnh hiển thị trong Markdown viewer)
  REPORT_PREVIEW.html  (HTML tự chứa ảnh base64, mở bằng browser để xem ảnh)
  REPORT_PREVIEW.vi.md    (VI, bỏ fence 4 backtick để ảnh hiển thị)
  REPORT_PREVIEW.vi.html  (HTML tự chứa ảnh base64 cho bản VI)
  SUBMISSION_NOTES.md  (tùy chọn - severity/CVSS/asset cho platform; không nằm trong REPORT.md)
  screenshots\buoc-<N>-<slug>.png
  evidence\manifest.json, *_request.txt, *_response.txt, *_output.txt
```

## Khi nộp report (platform)
- Paste nội dung `REPORT_PREVIEW.md` (fence-free) vào form nộp để ảnh render; `REPORT.md` (fenced) giữ làm bản lưu/đính kèm file.
- Report theo `security-report-writer` không gắn severity/CVSS. Nếu platform yêu cầu, ghi riêng `SUBMISSION_NOTES.md` cạnh report (severity đề xuất, CVSS, asset, tóm tắt impact) - không chèn vào `REPORT.md`.

## Tối ưu tốc độ
- **Verify nhanh**: dùng endpoint/body đã có trong finding text/card; chỉ chạy 1 chuỗi tươi; tránh dò lại JS bundle của SPA trừ khi thật sự chưa biết request.
- **Chuỗi có token hết hạn (quote/offer/cart)**: hoàn tất toàn bộ chuỗi trong ≤5 phút; ghi ngay ID vào `report_state.json`; nếu hết hạn thì lấy quote mới rồi chạy lại, không tái sử dụng offer cũ.
- **Mạng chặn/retry**: gom mọi request vào 1 script chạy nền có retry + sleep; tránh để foreground timeout 120s; tuỳ chọn chạy từ VPS/cloud nếu mạng nhà chặn target.
- **Một finding = một session**: tránh 2 session cùng verify/viết report (bản cũ sẽ phải làm lại khi fact đổi).
- **Screenshot**: lên danh sách ảnh trước; batch; URL/path substring unique + `-Find`; ưu tiên CUA + `shot_window.ps1` full-res cho ảnh Burp; crop Request + Response (`evidence.crop_shot`) trước khi Read; không đọc lại toàn bộ ảnh. Nếu Burp MCP bật: precheck dòng/anchor bằng `get_proxy_http_history_regex` trước khi chụp.
- **Report**: 1 nguồn `report_state.json` + template + `report_render.py`; không sửa tay ID trong 2 bản.

## Tự kiểm skill (sau khi sửa)
Chạy các prompt trong `references/test-prompts.md` (verify-only, review, FAILED, non-XSS, nộp platform, khối API + không bên lề, ưu tiên chụp ảnh, Burp-first nhiều biến thể kiểu finding-157, ngoại lệ terminal, báo cáo ngắn gọn không Phụ lục, OAST/exfil Collaborator, template + placeholder ảnh, chụp Burp bằng Computer Use + full-res, crop Request + Response không che `***`, chuỗi nhiều bước giữ history nhỏ) trước khi dùng lại cho finding mới.
