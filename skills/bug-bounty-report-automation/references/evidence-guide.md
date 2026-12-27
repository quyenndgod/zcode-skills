# Evidence Guide — ảnh minh họa cho báo cáo bug bounty

> Thứ tự: **Bước 0 Verify (CONFIRMED)** → **Bước 1 viết report text (ảnh trong template / placeholder)** → **Bước 2 chụp + Read kiểm ảnh** → **Bước 3 ghép ảnh**.
> Chỉ chụp ảnh sau khi verify `CONFIRMED`; ảnh có thể lưu file sớm nhưng chỉ Read/kiểm tra sau khi report text đã viết xong.
> Luật chung (ảnh nguyên bản không chữ, thứ tự ưu tiên công cụ, Burp-first, không mở trình duyệt người dùng) ở `SKILL.md` "Luật cứng"; file này hướng dẫn chọn/chụp/kiểm ảnh.

## Thứ tự ưu tiên công cụ
Ảnh PoC phải trông như người dùng thật thực hiện — ưu tiên ảnh browser/Burp thật, không thay bằng ảnh terminal:

1. **Browser-use (in-app browser ZCode)** — UI/JS/XSS/zero-click: `tab.screenshot()` qua `mcp__node_repl__js` (skill `browser-use:control-browser`, `agent.browsers.get("iab")`), khung đỏ bằng `evidence.annotate()` (chỉ khung, không chữ).
2. **Burp Suite** — các bước cần ảnh request/response/replay: ưu tiên **Computer Use** (plugin `computer-use`) điều hướng đúng request rồi chụp full-res bằng `shot_window.ps1 -ProcessName BurpSuite`, sau đó **crop lấy phần Request + Response** (`evidence.crop_shot`); fallback/batch `burp_ui.ps1 -Action repeater/history/shot` (Repeater hoặc HTTP history — đúng request, đúng response). Chi tiết thao tác + crop: `references/burp-ui.md`. **Bước 0 verify chỉ cần verdict: ưu tiên curl/requests trực tiếp, không bắt buộc qua Burp.**
3. **Terminal** — chỉ là ngoại lệ khi thật sự không thể biểu diễn bằng request Burp/browser (race, timing, sequence) hoặc Burp/Cloudflare không khả dụng: chụp ảnh thật cửa sổ terminal bằng `scripts/shot_window.ps1` (không render/vẽ chữ); xem mục Terminal.

## Chọn loại ảnh theo bước

| Bước trong Reproduce | Ảnh cần chụp | Công cụ | Chứng minh |
|---|---|---|---|
| Request/response chính (PoC) | **Crop 2 pane Request + Response** của đúng request (chụp từ Repeater hoặc HTTP history rồi crop) | CUA + `shot_window.ps1 -ProcessName BurpSuite` (full-res) → `evidence.crop_shot(src, "history"|"repeater", out)`; hoặc `burp_ui.ps1 -Action repeater/history -Search "<URL/path substring>"` (`references/burp-ui.md`) | Request gửi đi + phản hồi thực tế (200/302 + dữ liệu/payload) |
| Giá trị sinh bởi script (JWT/payload/encode) | Repeater chứa đúng giá trị đã sinh (JWT trong `Authorization`, payload trong body) — **không dùng ảnh terminal** — rồi crop Request + Response | `send_via_burp` + CUA / `burp_ui.ps1 -Action repeater -Search "<URL/path hoặc Host substring>"` + `evidence.crop_shot` | Request thật với giá trị sinh ra + response tương ứng |
| Zero-click / browser flow | Ảnh browser-use in-app browser (marker/UI) + HTTP history chuỗi request đúng thứ tự (page load → API → callback) | Browser-use IAB (`tab.screenshot()`) + CUA / `burp_ui.ps1 -Action history -Search <URL/path substring>`; chuỗi tự chạy cần HTTP history thì dùng fallback Playwright headless qua Burp (`send_via_burp` chỉ cho request lẻ) | Chuỗi tự chạy, không cần click |
| Lỗi giao diện / XSS / UI | Ảnh browser + khung đỏ quanh vùng chứng minh (không chữ) | Browser-use IAB (`tab.screenshot()` + `evidence.annotate()`); fallback Playwright `shot_element()` | Payload/field/response hiển thị hoặc thực thi trên UI |
| Ngoại lệ terminal (race/timing/sequence hoặc Burp/Cloudflare không khả dụng) | Ảnh chụp thật cửa sổ terminal (Windows Terminal/cmd/PowerShell) đang hiện lệnh self-contained (curl một dòng đủ URL/header/body) + output; tối đa 1 ảnh/report, ghi rõ lý do ngoại lệ | `scripts/shot_window.ps1 -Out <png> -ProcessName WindowsTerminal` (hoặc `-TitleLike "PowerShell"` / `-Hwnd`; người dùng chụp) — không render/vẽ chữ | Hành vi không thể biểu diễn bằng một request Burp (hoặc lý do Burp không khả dụng đã ghi) |
| OAST / exfil (XSS, SSRF, blind XSS/RCE) | Collaborator interaction mở chi tiết (timestamp, subdomain, path/query chứa dữ liệu) hoặc HTTP history request callback; manifest `kind="oast"` | Burp Collaborator: poll interaction qua MCP (`get_collaborator_interactions`, nếu bật) hoặc Poll now → mở interaction → chụp tab Collaborator; xem `references/oast-collaborator.md` | Callback có timestamp, subdomain/URL đã inject và dữ liệu exfil |
| Dữ liệu nhạy cảm bị lộ | Response có JWT/PII (highlight) | CUA + `shot_window.ps1 -ProcessName BurpSuite` hoặc `burp_ui.ps1 -Action repeater/history` | Impact thực tế |

**Vị trí ảnh**: đặt ở bước chứng minh chính, số lượng đủ để chứng minh lỗi/impact (không đặt hạn mức cứng); ảnh không chứng minh thêm điều gì thì bỏ; không cắt ảnh chứng minh impact. Mỗi ảnh gắn với một bước trong Reproduce; không bắt buộc mỗi bước đánh số có ảnh; bước không ảnh phải có text evidence đủ.

## Quy trình chụp theo công cụ

### Browser-use (in-app browser ZCode) — ưu tiên cho UI/JS/XSS/zero-click
- Gọi skill `browser-use:control-browser` và làm theo bootstrap của nó qua `mcp__node_repl__js`; chọn đúng in-app browser `const browser = await agent.browsers.get("iab")` (không dùng `getForUrl`/`getDefault` vì có thể trúng Chrome/Edge cá nhân của người dùng; không chọn backend `extension` trừ khi người dùng yêu cầu rõ).
- `const tab = await browser.tabs.new(); await tab.goto(URL); await tab.playwright.waitForLoadState({ state: "domcontentloaded" });` rồi thao tác theo `domSnapshot()` (click/fill qua locator dựng từ snapshot).
- Chụp ảnh vào `screenshots/buoc-<N>-<slug>.png`: trong cùng cell JS với `tab.screenshot()`, lưu PNG và emit ảnh:
```js
const fs = await import("node:fs/promises");
const png = await tab.screenshot();
await fs.writeFile(String.raw`C:\Users\Admin\Documents\Bug bounty\reports\<slug>\screenshots\buoc-4-xss.png`, png);
nodeRepl.emitImage(png);
```
- Khung đỏ (chỉ khung, không chữ): lấy rect của element bằng `locator.evaluate(el => { const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; })` rồi gọi `evidence.annotate(PNG, (x, y, w, h))` (helper sẵn có); nếu ảnh IAB có kích thước khác CSS px (DPR) thì nhân toạ độ với `image_width / window.innerWidth`.
- Chưa đăng nhập trong IAB → đăng nhập bằng tài khoản self-owned (hoặc hỏi người dùng); không lấy phiên từ trình duyệt cá nhân của người dùng.
- Request của IAB không đi qua Burp → request lẻ: replay qua `send_via_burp`/Repeater rồi chụp Burp như mục dưới; chuỗi zero-click (page load → API → callback): chạy bước đó bằng Fallback Playwright headless qua Burp để HTTP history ghi đúng chuỗi tự chạy — một replay thủ công không chứng minh zero-click.

### Burp Suite — request/response/replay/HTTP history
- Chi tiết thao tác (CUA, `burp_ui.ps1`, filter URL-only, `-Find`, batch, toạ độ, lỗi, Burp MCP Server): `references/burp-ui.md`.
- Ưu tiên **Computer Use** (plugin `computer-use`) để điều hướng đúng request (Proxy → HTTP history → URL filter → row → response Search) rồi chụp full-res 1936x1048 bằng `shot_window.ps1 -ProcessName BurpSuite -Out <png>`; `burp_ui.ps1` (đã chỉnh toạ độ 1936x1048) là fallback/batch khi CUA không có (session chưa reload sau khi bật plugin) hoặc cần chụp nhiều ảnh một lần.
- Điểm cốt lõi: request chính đã gửi qua Burp ở cuối Bước 1 (`send_via_burp`, lưu `evidence/stepN_*_request.txt`) → chọn đúng row bằng `-Search "<URL/path hoặc Host substring>"` (ô Search HTTP history khớp **URL/path + Host** — không khớp header khác/body; filter khớp nhiều row vẫn được: `-RowIndex` = vị trí trong danh sách đã lọc sort `#` tăng dần, `burp_ui.ps1` chọn dòng bằng keyboard) hoặc CUA; request **idempotent** (GET, đối chứng) → `-Action repeater`; request **stateful** (POST tạo quote/cart/order...) → `-Action history` (không Re-send); Read ảnh kiểm Request+Response → manifest `kind="burp"`. Block HTTP trong report chép từ file evidence này, không gõ tay.
- **Verify ảnh Burp bắt buộc**: Read ảnh và đối chiếu đúng request — method, path, `x-request-id`/header đặc trưng, status, anchor — khớp `evidence/*_request.txt`; ảnh "trông ổn" (có 200, có highlight) nhưng sai request thì chụp lại (CUA hoặc chỉnh toạ độ), không nhận.
- **Không Repeater "Send" cho request có side effect/state**: POST tạo quote/cart/order sẽ sinh ID mới khi re-send → số trong ảnh lệch với chuỗi đã verify. Với các bước đó dùng HTTP history (không re-send); Repeater chỉ dùng cho request idempotent (GET, đối chứng).
- **Chốt danh sách ảnh trước khi chụp**: ~1 ảnh / bước chính (5–7 ảnh cho report thường); nhiều ảnh trong cùng bước chỉ khi mỗi ảnh chứng minh một ý khác nhau. Sau khi batch chạy, Read từng ảnh đúng 1 lần để xác nhận (đúng row, đúng anchor, không đen) + kiểm anchor bằng chữ trong `evidence/*_response.txt`; không Read lại lần 2.
- Nguồn chụp: Repeater hoặc HTTP history (đúng request) — **ảnh cuối luôn là crop phần Request + Response** (bỏ bảng history/tab/Inspector); chuỗi tự chạy/đối chứng cũng chọn đúng row/pane rồi crop.
- OAST/exfil: dùng Burp Collaborator theo `references/oast-collaborator.md` — tạo subdomain unique (`generate_collaborator_payload` qua MCP hoặc nút trong Burp), gửi payload exfil, poll interaction (`get_collaborator_interactions` qua MCP hoặc Poll now), mở interaction, chụp ảnh Collaborator có timestamp + path/query chứa dữ liệu; manifest `kind="oast"`. Fallback interactsh/webhook.site/self-host nếu chương trình cấm OAST/domain ngoài hoặc Collaborator bị chặn.

### Chuỗi nhiều bước: giữ HTTP history nhỏ & không mất ảnh (tránh Burp OOM)
- **Không cho cả trình duyệt đi qua proxy Burp cho cả chuỗi**: mỗi trang load kéo theo hàng trăm request (JS/CSS/ảnh/font) → HTTP history phình hàng nghìn dòng, Burp có thể OOM crash (`hs_err_pid*.log` trong thư mục cài Burp) và mất history.
- Cách nhẹ: browser chạy **trực tiếp** (không proxy); các request API chính gửi bằng `send_via_burp` với cookie lấy từ CDP (`Network.getAllCookies`) — cookie gửi kèm trong header `Cookie`; session thường chỉ vài cookie (vd JSESSIONID + XSRF-TOKEN).
- Nếu cần request do browser phát (POST form, redirect chain) xuất hiện trong HTTP history: dùng **PAC** chỉ route host cần qua Burp + **warm disk cache** để static assets không đi qua Burp:
  - PAC serve qua HTTP nội bộ (vd `python -m http.server 8765` → `http://127.0.0.1:8765/x.pac`); Chrome bỏ qua PAC `file://`. `FindProxyForURL` nhận host (URL https thường bị cắt path) → khớp theo host, không theo path.
  - Warm: mở 1 lần **trực tiếp** (cùng `--user-data-dir`) trang có static assets (max-age lớn) → cache đĩa; lần chạy PAC dùng cùng profile → static lấy từ cache, chỉ HTML/redirect/form-POST vào Burp (3–5 request/luồng thay vì ~hàng trăm).
  - Mỗi luồng dùng `--user-data-dir` mới (profile cũ còn cookie → form login không hiện / đã đăng nhập sẵn).
- Restart Burp trước lượt chụp cuối để có HTTP history sạch (temp project: history mất khi restart) — đừng restart sau khi đã chụp.
- Hạn chế trigger OTP/email code: mỗi lần gửi OTP có thể bị IdP rate-limit (trang lỗi chung kiểu `VIEW_GENERIC_ERROR_PAGE`) — gom các bước cần OTP vào 1 lượt, không retry dồn; nếu bị chặn thì chờ, đừng đốt thêm attempt.
- **Không ghi đè ảnh đã đạt**: script chỉ `save_screenshot` sau khi kiểm tra đúng trạng thái (pid/marker/text); ảnh của lần lỗi lưu tên khác hoặc xoá; backup `screenshots/` trước khi chạy lại chuỗi.

### Crop ảnh Burp — Request + Response
- Ảnh Burp đưa vào report là **vùng 2 pane Request + Response** của đúng request: gồm tiêu đề `Request`/`Response`, thanh tab Pretty/Raw/Hex và nội dung (request line + headers + body; status line + response headers + body chứng minh). Bỏ: bảng HTTP history/Repeater tab bar, cột Inspector, thanh status bar.
- Cách làm: chụp full-res cửa sổ Burp như trên (1936x1048) → xác định box `(x1, y1, x2, y2)` của vùng 2 pane → `evidence.crop_shot(src_png, box, out_png)` (PIL crop). Chụp trực tiếp vùng pane: `shot_window.ps1 -ProcessName BurpSuite -Rect "x1,y1,x2,y2"` (cùng box; khỏi crop sau) hoặc `CopyFromScreen` với rect.
- Nhanh: preset `evidence.crop_shot(src, "history" | "repeater", out)` (`evidence.CROP_BOXES`, ảnh 1936x1048) hoặc `shot_window.ps1 -ProcessName BurpSuite -Rect "4,250,1570,990"` (chụp thẳng vùng pane, khỏi crop sau) — box đo trên Burp Pro 2026.7.3 maximized, xem `references/burp-ui.md`.
- `crop_shot` raise `ValueError` nếu box vượt biên ảnh hoặc vùng crop quá nhỏ (< 300×150) — không clamp âm thầm. `burp_capture.py` giữ raw ở `evidence/raw/`: crop lỗi/đổi box thì `--recrop` (không chụp lại); ảnh chỉ vào `screenshots/` sau `--approve` (Read-verify).
- **OCR pre-check (tuỳ chọn, Tesseract)**: `burp_capture.py` tự chạy `ocr_check.py` sau crop (nếu có `tesseract.exe`): bắt buộc thấy `Request`/`Response` + method + path base; status/anchor chỉ cảnh báo. OCR thiếu → vẫn là `cropped` chờ duyệt (không auto-approve, không thay Read-verify); `--ocr-strict` để coi thiếu là lỗi (dừng batch), `--no-ocr` để tắt; **`--approve` bị chặn khi `ocr_ok=False`** cho tới khi Read-verify + `--ocr-allow-missing`.
- Không crop mất nội dung chứng minh (status/header/body/anchor); ảnh crop xong vẫn Read-verify 1 lần (method/path/status/anchor khớp `evidence/*_request.txt`).
- **Body / `Location` phải nhìn thấy trong ảnh**: header `Cookie`/`Set-Cookie` dài (vd form login IdP) đẩy body / `Location` xuống dưới phần cuộn của pane → dùng `-Find "<anchor>" -Pane request|response` để Burp cuộn tới trước khi chụp (vd anchor `email_otp`, `Location`, `openid_connect_login`). Ảnh không thấy field chứng minh = chưa đạt.
- Ảnh toàn cửa sổ chỉ là bước trung gian (không đưa vào report, không cần lưu lại trừ khi muốn backup).

### Fallback Playwright (chỉ khi IAB không dùng được hoặc bước đó bắt buộc traffic qua Burp)
Ưu tiên `headless=True` để không bật cửa sổ trên desktop người dùng:
```python
import sys
sys.path.insert(0, r"C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts")
from burp_browser import burp_browser
import evidence

with burp_browser(profile_dir=r"C:\Users\Admin\Documents\Bug bounty\_burp_tools\profile", headless=True) as (page, ctx):
    page.goto(URL, wait_until="domcontentloaded")
    # thao tac: click / fill / wait...
    evidence.shot_element(page, OUT_PNG, selector="<selector>")  # chup viewport + khung do
```
- Profile persistent giữ cookie/login; chưa đăng nhập → đăng nhập bằng thông tin người dùng cung cấp (hoặc hỏi). Để profile ngoài thư mục skill (chứa cookie/session, không đóng gói/share cùng skill).
- Chưa biết selector → `page.locator(...).count()`/DOM, hoặc truyền `box={"x":..,"y":..,"width":..,"height":..}`.
- Request của browser tự vào Burp HTTP history.

### Terminal (ngoại lệ) — chụp thật, không render
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\shot_window.ps1" -Out "<REPORT_DIR>\screenshots\buoc-<N>-terminal.png" -ProcessName WindowsTerminal
```
- Chọn cửa sổ bằng `-ProcessName WindowsTerminal` (không dùng `-TitleLike "Windows Terminal"`: tiêu đề cửa sổ Windows Terminal là tiêu đề tab đang active, vd `Windows PowerShell`, nên dễ không khớp). Cửa sổ console thường → `-TitleLike "PowerShell"`; nhiều cửa sổ cùng loại → truyền `-Hwnd`; hoặc nhờ người dùng chụp.
- Chỉ khi race/timing/sequence không biểu diễn được bằng một request Burp, hoặc Burp/Cloudflare không khả dụng và đã ghi rõ lý do.
- Mở cửa sổ terminal thật, chạy lệnh self-contained (curl một dòng đủ URL/header/body; không trỏ tới `evidence/...` hay `*.py` nội bộ), sạch đúng lệnh đã chạy (không chèn chú thích kiểu `(log: stage1.log)`), để output liên quan (2-5 dòng) hiện trên màn hình, rồi chụp bằng `shot_window.ps1` (hoặc nhờ người dùng chụp). Lưu output thật vào `evidence/<name>_output.txt` nếu cần đối chiếu.
- Ảnh là screenshot thật của cửa sổ terminal — **không** thêm thanh nhãn/chữ chú thích, **không** render lại bằng Pillow. Tối đa 1 ảnh terminal/report; bước nào Burp/browser làm được thì không dùng terminal.
- Caption trong manifest ghi rõ lý do ngoại lệ (kèm chữ "ngoại lệ"/"exception").

### Manifest
```python
m = evidence.Manifest(REPORT_DIR / "evidence")
m.add(step=4, file="screenshots/buoc-4-xss.png", caption="...", kind="browser")
```
- `kind`: `burp` | `browser` | `terminal` | `oast` (`script` là alias cũ của `terminal`); entry `kind="terminal"` phải ghi rõ lý do ngoại lệ trong caption (kèm chữ "ngoại lệ"/"exception").
- **Nguồn duy nhất**: khi dùng `report_render.py` (Bước 1) thì khai ảnh trong `report_state.json` (`images[]`) — renderer tự ghi `evidence/manifest.json`; **không** gọi thêm `evidence.Manifest` cho cùng report (sẽ bị ghi đè). `evidence.Manifest` chỉ dùng cho luồng ghép tay không template.

## Đặt tên file
- `screenshots/buoc-<N>-<slug>.png` — `N` là số bước trong Reproduce, `slug` ngắn mô tả (`burp-req-resp`, `burp-repeater`, `browser-xss`, `terminal-race`...). Ảnh Burp là ảnh đã crop Request + Response (không phải ảnh toàn cửa sổ).
- `evidence/<name>_request.txt`, `evidence/<name>_response.txt`, `evidence/<name>_output.txt`, `evidence/manifest.json`.

## Tiêu chuẩn ảnh đạt
- **Nguyên bản**: ảnh là screenshot thật của cửa sổ/trang, giữ nguyên nội dung gốc. Không thanh nhãn/label bar, caption bar, mũi tên, chữ chú thích, watermark; không ghép ảnh rồi dán nhãn; không vẽ chữ bằng Pillow/ImageDraw (kể cả ảnh terminal). Chỉ được vẽ khung đỏ không chữ. Cần diễn giải → text bước Reproduce / `caption` manifest; cần 2 cửa sổ → 2 ảnh riêng hoặc chụp màn hình thật có cả hai.
- **Đủ ngữ cảnh**: method + URL đầy đủ (kể cả query/path chứa payload) + HTTP status + header/dòng evidence.
- **Đọc được**: ảnh Burp chụp ở cửa sổ maximize (kích thước thật tùy màn; máy hiện tại 1936x1048); ảnh CUA là JPEG 1280x688 (DPI 150%) — đọc được nhưng nếu cần nét 1936x1048 thì sau khi CUA chọn đúng request, chụp lại bằng `shot_window.ps1 -ProcessName BurpSuite`; ảnh browser đủ khung (IAB 1280x720, Playwright 1366x768); không crop mất tiêu đề/status.
- **Kiểm nhanh trước khi Read**: gọi `evidence.check_shot(png)` (bytes/mean/std) — ok=False (ảnh đen/trống/trắng/quá nhỏ) thì chụp lại, không tốn 1 lượt Read; ảnh vẫn phải Read 1 lần để verify nội dung.
- **Đúng cửa sổ**: ảnh Burp phải là cửa sổ Burp; nếu chụp ra cửa sổ khác (foreground đổi giữa lúc script chạy) → chạy `-Action focus` rồi chụp lại; `-Search` là URL/path hoặc Host substring (ô Search HTTP history khớp URL/path + Host); filter khớp nhiều row vẫn được nếu `-RowIndex` đúng (row = vị trí trong danh sách đã lọc sort `#` tăng dần; precheck MCP trước).
- **Đánh dấu**: khung đỏ quanh đúng vùng chứng minh (browser/script dùng helper tự vẽ; Burp dùng filter `-Search` theo URL/path để bảng chỉ còn request cần chụp).
- **Ảnh terminal**: chỉ dùng cho ngoại lệ (race/timing/sequence hoặc Burp/Cloudflare không khả dụng), tối đa 1 ảnh/report; ảnh là screenshot thật của cửa sổ terminal hiển thị lệnh self-contained + output liên quan, không render/vẽ chữ; lệnh không trỏ tới `evidence/...` hay `*.py` nội bộ; caption trong manifest ghi rõ lý do ngoại lệ (kèm chữ "ngoại lệ"/"exception").
- **Ảnh browser từ browser-use IAB**: ảnh phải chụp từ in-app browser của ZCode (khung trình duyệt thật), không mở cửa sổ Chrome/Edge cá nhân hay cửa sổ Playwright trên desktop người dùng; không dùng ảnh terminal thay cho bước chụp được bằng browser/Burp.
- **Trung thực**: ảnh Burp/browser/terminal là screenshot thật; không chỉnh sửa nội dung ảnh.
- **Che dữ liệu**: chỉ che secret/PII thật của người khác hoặc token của tài khoản thật. Mật khẩu/token/cookie của tài khoản test tự sở hữu (throwaway) **không cần che `***` trong ảnh** (tài khoản test, không nhạy cảm); raw HTTP text/evidence có thể để giá trị thật cho khớp ảnh (hoặc `***` tuỳ chọn). Không để lộ PII người khác ngoài mức cần thiết.
- **Chú thích**: `caption` trong manifest ngắn gọn: "Bước 4: payload thực thi trong modal <tên chức năng> (khung đỏ)". Caption chỉ nằm trong manifest, không vẽ lên ảnh.

## Bảng kiểm trước khi nộp
- [ ] Bước 0 đã `CONFIRMED` (có request/status/snippet); nếu `FAILED`/`BLOCKED` thì không có report
- [ ] `REPORT.md` + `REPORT.vi.md` không còn placeholder (`[Chèn hình ảnh minh họa bước` / `[Insert screenshot for step`); mọi file ảnh được tham chiếu đều tồn tại; đúng format 4 phần; facts/số liệu/ảnh khớp nhau giữa hai bản
- [ ] Cả hai bản có khối `**Affected APIs:**` / `**API bị ảnh hưởng:**` ngay sau `**Category:**`, trước `### Description`; mọi API trong khối khớp với request trong Reproduce
- [ ] Không có thông tin bên lề: không số finding (`finding #`, `#15`...), `cross-check`, `supersedes`, lịch sử gộp finding hay ghi chú điều tra; Reproduce chỉ gồm các bước của đúng lỗi đang tái hiện
- [ ] Không có bước/bullet/heading `Dọn dẹp`/`Cleanup`; report không ghi "đã khôi phục trạng thái"
- [ ] `REPORT.md` (EN) + `REPORT_PREVIEW.md` không chứa khối `Cần pentester kiểm tra trước khi nộp` / `Notes for the pentester` (khối chỉ ở `REPORT.vi.md`)
- [ ] Có ảnh Burp cho request/response chính (thấy URL + status + evidence)
- [ ] Ảnh Burp được verify đúng request: method, path, `x-request-id`/header đặc trưng, status, anchor khớp `evidence/*_request.txt` (không chỉ kiểm tra "thấy 200")
- [ ] Ảnh Burp thấy đủ field chứng minh (body / `Location` / status) — không bị cuộn khuất; ảnh chụp lại đã Read-verify
- [ ] Burp-first gate: ảnh đặt ở bước chứng minh chính (không bắt buộc mỗi bước đánh số có ảnh; bước không ảnh có text evidence đủ); bước khai thác chính có raw HTTP request đầy đủ khớp ảnh và `evidence/*_request.txt` (method/path/header/body, trừ phần đã redact)
- [ ] Không dùng Phụ lục/Appendix; payload chính, full URL/path, raw HTTP request chính nằm trực tiếp trong bước Reproduce (1 lần), không chép script vào report; không còn bước nào chỉ ghi tên script (`python ...py`) mà thiếu nội dung
- [ ] Text tóm tắt dấu hiệu chính; không chép full SQL error, stack trace, sha256, byte count, danh sách header đã có trong ảnh
- [ ] Không có numbered step kiểu "Chạy script ..." / "Run the reproduction scripts"; finding HTTP mặc định có 0 ảnh `terminal` (legacy `script`)
- [ ] Nếu có ảnh `terminal` (ngoại lệ): tối đa 1 ảnh/report, caption nêu rõ lý do ngoại lệ ("ngoại lệ"/"exception"), ảnh là screenshot thật cửa sổ terminal (không render/vẽ chữ), lệnh self-contained (không trỏ tới `evidence/...`/`*.py` nội bộ)
- [ ] Biến thể phụ không gộp vào ảnh terminal: nêu ngắn hoặc tách bước nếu cần ảnh
- [ ] Có ảnh browser + khung đỏ cho bước UI/JS từ browser-use in-app browser (nếu finding có); không mở trình duyệt cá nhân của người dùng
- [ ] Nếu có OAST/exfil: có ảnh Collaborator/interaction (timestamp, subdomain, dữ liệu) + manifest `kind="oast"`; dữ liệu người dùng khác chỉ chứng minh tối thiểu
- [ ] Reproduce có các bước chứng minh impact cao nhất đã verify (credential → replay → data → takeover); Impact chỉ nêu điều đã chứng minh; nếu có thay đổi trạng thái thì đã khôi phục và xác nhận khôi phục (nội bộ, không ghi vào report)
- [ ] Ảnh đặt tên theo bước, caption trong `manifest.json` khớp bước trong `REPORT.md`; `manifest.json` có entry cho mọi ảnh được tham chiếu (step/caption/file khớp), không entry thừa
- [ ] Không có thanh nhãn/chữ chú thích/mũi tên/watermark trên ảnh; chỉ khung đỏ không chữ; ảnh terminal là screenshot thật (không render/vẽ chữ)
- [ ] Đã Read từng ảnh 1 lần sau khi chụp (ảnh chụp lại/sửa thì Read lại), không ảnh nào đen/trống/cắt mất nội dung; nội dung ảnh khớp số liệu trong text
- [ ] Ảnh Burp là ảnh crop đúng vùng Request + Response của đúng request (không phải cửa sổ khác); request trong ảnh đúng cái cần chụp; nếu ảnh CUA 1280x688 thì chữ vẫn đọc rõ (hoặc chụp lại full-res bằng `shot_window.ps1`)
- [ ] Đã tạo `REPORT_PREVIEW.md` + `REPORT_PREVIEW.html` và `REPORT_PREVIEW.vi.md` + `REPORT_PREVIEW.vi.html` (khi report có ảnh)
