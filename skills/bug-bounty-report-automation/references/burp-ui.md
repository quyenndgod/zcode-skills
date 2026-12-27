# Burp UI automation & chụp ảnh Burp

Chi tiết thao tác Burp và chụp ảnh evidence. Luật chung (ảnh nguyên bản không chữ, Burp-first, không Repeater Send cho request stateful, verify ảnh khớp evidence) ở `SKILL.md` "Luật cứng" + Bước 2.

## Hai cách chụp Burp (ưu tiên → fallback)

1. **Computer Use (CUA) + chụp full-res** — ổn định nhất khi Burp đổi layout/version:
   - Điều hướng bằng Computer Use (plugin `computer-use`, skill `computer-use:computer-use`, qua `mcp__node_repl__js`).
   - Chụp ảnh cửa sổ Burp full-res 1936x1048 bằng `shot_window.ps1 -ProcessName BurpSuite -Out <png>` (script tự đưa Burp lên foreground; nếu dùng `burp_ui.ps1` thì chạy `-Action focus` trước rồi `-Action shot`).
2. **`burp_ui.ps1`** — fallback/batch khi CUA không có (session chưa reload sau khi bật plugin) hoặc cần chụp nhiều ảnh một lần; toạ độ profile 1936x1048 đã chỉnh cho Burp 2026.7.3 (xem cuối file).

## Crop ảnh Burp — Request + Response

Ảnh Burp đưa vào report là **vùng 2 pane Request + Response** của đúng request (không phải ảnh toàn cửa sổ). Chụp full-res như trên rồi crop:

```python
import sys; sys.path.insert(0, r"C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts")
import evidence
evidence.crop_shot(RAW_PNG, (x1, y1, x2, y2), OUT_PNG)   # PIL crop
```

- Vùng giữ: tiêu đề `Request`/`Response` + thanh tab Pretty/Raw/Hex + nội dung request (request line, headers, body) và response (status line, headers, body). Bỏ: bảng HTTP history/Repeater tab bar, cột Inspector, thanh status bar.
- Cách xác định box: trên ảnh full-res 1936x1048, đo vùng pane (Repeater: pane bắt đầu dưới thanh Send; HTTP history: viewer ở dưới bảng; cạnh trái = mép trái pane Request, cạnh phải = mép phải pane Response). Chụp trực tiếp vùng pane: `shot_window.ps1 -ProcessName BurpSuite -Rect "x1,y1,x2,y2"` (cùng box; khỏi crop sau) hoặc `CopyFromScreen` với rect.
- Ảnh crop phải còn method + path, status, body chứng minh; ảnh crop xong mới Read-verify 1 lần.
- Ảnh toàn cửa sổ chỉ là bước trung gian (không đưa vào report).
- **Preset crop sẵn (ảnh full-res 1936x1048)**: `evidence.CROP_BOXES` = `history` `(4,250,1570,990)` → 1566x740 | `repeater` `(4,180,1570,968)` → 1566x788 → `evidence.crop_shot(src, "history", out)` hoặc `"repeater"` (sai kích thước ảnh sẽ raise — chụp full-res/maximize hoặc truyền tuple). `shot_window.ps1 -ProcessName BurpSuite -Rect "4,250,1570,990"` chụp thẳng vùng pane, khỏi crop sau. Đo trên Burp Pro 2026.7.3 maximized 1936x1048 (27/12/2026).

## Computer Use (CUA) — điều hướng Burp

### Chuẩn bị
- Bật plugin `computer-use` (Settings → Plugin Management → Discover). **Session phải mở sau khi bật**; session đang chạy từ trước sẽ báo `Computer Use is unavailable for this node_repl session` → mở session mới.
- Trong `mcp__node_repl__js`, bootstrap theo skill `computer-use` (root từ `ZCODE_CUA_PLUGIN_ROOT ?? ZCODE_PLUGIN_ROOT`; nếu `ZCODE_CUA_PLUGIN_ROOT` chưa set và `ZCODE_PLUGIN_ROOT` trỏ sang plugin khác — vd `browser-use` — thì dùng skill base dir của plugin computer-use: lấy thư mục version mới nhất trong `%USERPROFILE%\.zcode\cli\plugins\cache\zcode-plugins-official\computer-use\` — vd `...\computer-use\<version>`), rồi:
  - `agent.computerUse.listApps()` → tìm app `"Burp Suite"` (tên OS liệt kê; `getApp("Burp Suite")`).
  - `const app = await agent.computerUse.getApp("Burp Suite")`.
  - `app.getScreenshot({ emit: false })` trả **JPEG 1280x688** (logical raster, DPI 150%) → lưu rồi convert PNG bằng PIL (~44 ms) nếu cần file PNG; ảnh đọc được nhưng nhỏ hơn 1936x1048 của `shot_window.ps1`.
  - Burp là Java Swing → không có AX tree; chọn toạ độ từ raster hiện tại (theo skill computer-use), dùng `app.click([x, y])`, `app.pressKey(...)`, `app.typeText(...)` (hoặc `app.paste(...)` nhanh hơn cho chuỗi dài).

### Flow đã verify (Burp Professional 2026.7.3, 1936x1048 → raster 1280x688)
> Nguồn có thể là **Repeater** (click tab Repeater → chọn tab → click Send → screenshot) hoặc **HTTP history** (flow dưới đây); ảnh cuối luôn crop Request + Response.

1. Click tab **Proxy** → **HTTP history**.
2. Click ô **Search** (góc phải trên HTTP history) → `Ctrl+A` → gõ/paste **URL/path hoặc Host substring** (vd `6206ed20-…/exemption?dependent_id=b4d11440`; xem mục filter bên dưới).
3. Click đúng row trong bảng (row khớp duy nhất) → Request/Response hiện request cần chụp.
4. Click ô **Search** dưới đáy **Response** (hoặc Request) → gõ anchor (vd `X-Amz-Expires=30`) → `Enter` → Burp highlight + báo `1 match`.
5. Chụp: `shot_window.ps1 -ProcessName BurpSuite -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-history.png"` để có PNG 1936x1048 (khuyến nghị), hoặc `app.getScreenshot()` (1280x688) nếu chỉ cần nhanh.
6. Read ảnh verify: method, path, `x-request-id`/header đặc trưng, status, anchor khớp `evidence/*_request.txt`.

### Tối ưu tốc độ CUA
- Chỉ chụp ảnh **cuối** (không chụp ảnh kiểm tra giữa chừng) — mỗi `getScreenshot` ~0,4–2s.
- Dùng `paste` hoặc URL/path substring ngắn thay `typeText` dài (typeText ~1,6–2,7s/lần).
- Đo thực tế: cold ~4,2s (listApps/getApp/getScreenshot); warm flow đầy đủ ~14s gồm 5 ảnh kiểm tra + 1 lần filter sai ~3s → production ~6–7s.

## `burp_ui.ps1` (fallback/batch)

- Lệnh đầy đủ: `powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\burp_ui.ps1" -Action ...`
- Action: `ensure`, `focus`, `history`, `repeater`, `batch`, `wheel`, `shot`, `click`, `rclick`; tuỳ chọn `-Search`, `-RowIndex`, `-Find "<anchor>"` + `-Pane request|response`, `-PlanFile`, `-Out <file.png>`.
- Toạ độ profile theo bề rộng cửa sổ: 1936x1048 (đã chỉnh cho Burp 2026.7.3: `SearchBoxY=132`, `RowY=190`) và 1366x768 (chưa calibrate lại — kiểm tra nếu dùng).

### Filter HTTP history (Burp 2026.7.3): khớp URL/path + Host
- Ô Search trên HTTP history khớp **URL/path và Host** — nhập header khác (`x-request-id`, `x-process-id`) hay chuỗi trong body đều ra **0 dòng**. (Đã kiểm 27/12/2026: filter `gw.webinar.ru` ra 59 row của host đó với các path khác nhau.)
- Ưu tiên substring unique (path + tham số) nếu có; nếu nhiều row cùng path (vd các bước stateful trên `gw.webinar.ru`) → filter theo host + dùng `-RowIndex` (row = vị trí trong danh sách đã lọc, sort cột `#` tăng dần; `burp_ui.ps1` tự sort + chọn bằng keyboard — xem mục dưới).
- Muốn kiểm header đặc trưng (`x-request-id`): dùng `-Find "<giá trị>" -Pane request` hoặc đọc Request pane trong ảnh; không dựa vào ô Search HTTP history để lọc theo header.
- Muốn lọc theo header/body thật sự: thử Filter settings của Burp (chưa test trên Burp 2026.7.3) hoặc dùng CUA / `-Find` trong viewer — ô Search không làm được.
- `-Find "<anchor>"` + `-Pane response|request`: gõ anchor vào ô Search của viewer → Burp highlight + cuộn tới match đầu tiên; chọn anchor là dòng quyết định (field/giá trị cụ thể), không chọn từ chung.
- Nếu `-Find` không cuộn tới đúng chỗ (layout lạ): `burp_ui.ps1 -Action wheel -X 1000 -Y 800 -Delta -450 -Out "<file>"` rồi `-Action shot -Out "<file>"`.

### Chọn đúng dòng (RowIndex) & sort — bẫy thường gặp
- **`-RowIndex` = vị trí trong danh sách đã lọc, sort theo cột `#` TĂNG DẦN (cũ nhất trước) = thứ tự MCP `get_proxy_http_history`.** `burp_ui.ps1` (`Do-HistoryShot` + `repeater`) chọn dòng bằng keyboard: click header URL rồi header `#` (sort `#` asc — đã đo 27/12/2026: click cột khác rồi `#` cho arrow `^`), wheel-up bảng về top, click dòng đầu, rồi `Down (row-1)` lần. Nhờ vậy `row > 3` vẫn chọn đúng dù bảng HTTP history chỉ hiện ~3 dòng (splitter).
- Bẫy cũ (đã gặp 27/12/2026 với filter `gw.webinar.ru` 59 row): click toạ độ `RowY+(row-1)*RowStep` cho row>3 sẽ trúng viewer → **selection cũ giữ nguyên (im lặng, ảnh sai dòng)**; `Clear-HistoryFilter` + nhập lại đúng filter cũ **không reset scroll**; `Ctrl+Home` chỉ về dòng đầu *đang thấy* (không về đầu danh sách); thao tác trước đó có thể đổi sort sang cột khác (vd `URL`). Vì vậy luôn Read-verify method/path/status/anchor sau khi chụp (OCR pre-check chỉ bổ trợ, không thay Read).
- HTTP history có thể được session/process khác ghi thêm row trong lúc chụp (27/12/2026: COMDI rows mới xuất hiện sau run webinar); cứ đếm row trong danh sách filter hiện tại + precheck MCP lại ngay trước khi chụp.
- Cần cuộn pane tới body/`Location`: dùng `-Find "<anchor>" -Pane request|response` (gõ vào ô Search của viewer → Burp highlight + cuộn tới match) — áp dụng khi Cookie/Set-Cookie dài đẩy body/`Location` xuống dưới.
- Trước khi chọn dòng/chụp: nên precheck bằng Burp MCP (mục dưới) để biết số row khớp filter và method/path/status/anchor của từng row.
- Toạ độ profile 1936x1048 (đo 27/12/2026): header `#` ≈ `(22,168)`, header URL ≈ `(170,168)`, dòng đầu bảng ≈ `(600,190)`, response search ≈ `(w*0.52, h-68)`, request search ≈ `(w*0.16, h-68)`. Profile 1366x768: `SortNumX/SortOtherX/SortColY` chưa calibrate.

### Batch nhiều ảnh
Viết `plan.json` = danh sách `{"filter": "<URL/path hoac Host substring>", "row": 1, "find": "<anchor>", "pane": "response", "out": "<file>.png"}` (row = vị trí trong danh sách đã lọc, sort `#` tăng dần / cũ nhất trước) rồi chạy:
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\burp_ui.ps1" -Action batch -PlanFile plan.json
```
— 1 process PowerShell, 1 lần focus, không khởi động lại cho từng ảnh.
- Chạy batch nhiều ảnh thì **Read-verify ảnh đầu tiên ngay** (trước khi tin các ảnh còn lại): tách task đầu ra plan riêng hoặc chạy `-Action history` cho ảnh đầu; sai thì sửa filter/index/`-Find` rồi mới chạy phần còn lại.
- Restart Burp (temp project: history mất khi restart) **trước** lượt chụp cuối để history sạch & giải phóng bộ nhớ — đừng restart sau khi đã chụp.
- (Tuỳ chọn) `scripts/burp_capture.py <spec.json>` — spec list task `{"out","filter","row"?,"find"?,"pane"?,"source"?,"crop"?}` (out/filter tính từ thư mục spec; row = vị trí trong danh sách đã lọc sort `#` tăng dần): MCP precheck chỉ trên task cần chụp (đếm row khớp URL/path+Host giống UI Search — lỗi nếu 0 row hoặc `row` > số row — in method/status) → `burp_ui.ps1 -Action batch`/`repeater` ghi raw `evidence/raw/<stem>_raw.png` (batch dừng ngay nếu 1 task lỗi crop/check) → crop preset `evidence/crops/<stem>.png` → `check_shot`; state `evidence/capture_state.json` (pending → captured → cropped → verified); ảnh chỉ được copy vào `screenshots/` khi `--approve <số/tên>` sau Read-verify; **`--approve` bị chặn nếu OCR báo thiếu token bắt buộc (`ocr_ok=False`), trừ khi thêm `--ocr-allow-missing`**; `--recrop` crop lại từ raw (xoá ảnh cũ khỏi screenshots/, không chụp lại); >1 task thì **dừng sau ảnh đầu** (gate Read-verify); `--list` chỉ in row khớp; `--no-mcp` bỏ precheck; `--force` xoá state+file làm lại; `--after-first-verify` là alias cũ (bỏ gate); sau crop tự chạy **OCR pre-check** (Tesseract, nếu có): bắt buộc thấy `Request`/`Response` + method + path base, optional status/anchor → `ocr_ok`/`ocr_missing` trong state; `--ocr-strict` coi thiếu là lỗi (dừng batch), mặc định chỉ cảnh báo nhưng vẫn chặn `--approve`; Read-verify là quyết định cuối.
- **Preflight (nên chạy) trước lượt chụp**: `python scripts/preflight.py <REPORT_DIR>` — check Burp/8080/CA/MCP 9876/cửa sổ 1936x1048/RAM + backup `screenshots/`.

### Lệnh mẫu
- Đảm bảo Burp chạy: `burp_ui.ps1 -Action ensure`
- Chụp HTTP history: `burp_ui.ps1 -Action history -Search "<URL/path hoặc Host substring>" -RowIndex 1 -Find "<anchor>" -Pane response -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-history.png"` (filter khớp nhiều row → tăng `-RowIndex`, row = vị trí trong danh sách sort `#` tăng dần).
- Kiểu Repeater (chỉ request idempotent): `burp_ui.ps1 -Action repeater -Search "<URL/path hoặc Host substring>" -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-repeater.png"`.
- Chụp lại tab Repeater đã có response (không Send): `burp_ui.ps1 -Action repeater -SkipSend -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-repeater.png"`.
- Nhiều ảnh: `-Action batch -PlanFile plan.json`.
- Request chưa có trong HTTP history: gửi qua Burp (`send_via_burp` hoặc `curl -x http://127.0.0.1:8080 -k`) — nếu cần chụp nhiều request, gửi request cần chụp sau cùng.
- Nguồn chụp: Repeater hoặc HTTP history (đúng request); ảnh cuối luôn **crop Request + Response** (xem mục Crop).

### Burp MCP Server — đọc HTTP history & tạo Repeater tab bằng dữ liệu (không cuộn UI)
Extension chính thức **MCP Server** (BApp Store) chạy HTTP endpoint cho Burp; ZCode nối vào qua `mcp.servers.burp`.
- Bật 1 lần: Burp → Extensions → BApp Store → **MCP Server** → Install → tab **MCP** → server bật (mặc định `127.0.0.1:9876`). ZCode: trong `%USERPROFILE%\.zcode\cli\config.json` thêm `"mcp": {"servers": {"burp": {"type": "http", "url": "http://127.0.0.1:9876/mcp"}}}`, reload MCP → tools `mcp__burp__*`. Kiểm tra sống: `get_proxy_http_history(count=1, offset=0)`.
- Approval (tab MCP): "Require approval for project data access" + "Always allow HTTP history access" (đã tick → đọc history không bị hỏi); "Require approval for HTTP requests" — target lạ sẽ bị hỏi, thêm host vào **Auto-Approved HTTP Targets** nếu muốn tự động (vd host target).
- **`get_proxy_http_history(count, offset)` / `get_proxy_http_history_regex(regex, count, offset)`** — đọc HTTP history dạng text:
  - Mỗi item chỉ `{request, response, notes}`, **bị cắt còn ~5.000 ký tự** (`... (truncated)`), **không có index/total**; thứ tự **cũ→mới** (offset 0 = cũ nhất); hết item trả `Reached end of items`.
  - Regex match **cả request + response** (khác ô Search UI khớp URL/path + Host) → dùng URL/path/host substring đủ hẹp; `burp_capture.py` tự lọc lại giống UI (`_ui_match`: request line + Host).
  - Không gọi `count` lớn (không bị chặn: count=100000 trả ~460 KB) — dùng `count` 1–5, tăng `offset` để đếm/định vị; muốn biết tổng thì binary-search offset tới `Reached end of items`.
  - Dùng để **precheck trước khi chụp**: biết số row khớp filter (chọn `-RowIndex` trong số đó) + method/path/status/anchor của từng row → tránh ảnh sai dòng. Raw đầy đủ vẫn chép từ `evidence/*_request.txt` (MCP bị cắt 5k, không làm evidence text).
- **`create_repeater_tab` / `create_repeater_tab_http2`** — tạo tab Repeater (đặt tên bằng `tabName`) với đúng raw request (`content` HTTP/1.1; hoặc `pseudoHeaders`+`headers`+`requestBody` cho HTTP/2) — **không Send**, body tab trống tới khi bấm Send, không tự chuyển main tab (bấm tab Repeater là tab vừa tạo đang được chọn sẵn). **Chỉ dùng cho request idempotent** (Send lại được); request stateful vẫn chụp từ HTTP history (không Re-send).
- **`send_http1_request` / `send_http2_request`** — Burp gửi request kiểu Repeater Send, trả response text; **không vào Proxy HTTP history** (đã test) → chỉ để check nhanh/verify, không thay `send_via_burp` khi làm evidence.
- **Collaborator**: `generate_collaborator_payload(customData)` (`customData` ≤16 ký tự alphanumeric) → payload + payloadId; `get_collaborator_interactions(payloadId)` → interaction text (type/timestamp/client IP/data) — verify OAST bằng text trước khi chụp tab Collaborator (ảnh vẫn chụp UI).
- **`set_proxy_intercept_state(false)`** — tắt Intercept trước `send_via_burp` (khỏi treo). **`get_active_editor_contents`** — đọc text editor đang focus (thường `<No active editor>`; phụ thuộc focus — không bắt buộc).
- Không làm được: đặt selection/row trong UI (Montoya không có API) → ảnh vẫn phải click chọn dòng bằng CUA/`burp_ui.ps1` rồi `shot_window.ps1` + crop; crop; chống OOM; rate-limit.
- Burp 2026.7.3 có báo "now has a built-in MCP server" (banner trong tab MCP, "Agents tab"): bản built-in ("Burp MCP") chỉ nghe localhost, **mỗi agent một token** lấy từ tab setup client, cần đăng nhập PortSwigger + bật AI features, chọn tool theo agent (có Script mode, Read/Write/Edit), tạo được Organizer collections / Repeater tab groups (tab của agent thì không sửa tay được); **không có API chọn dòng HTTP history**. Ghi chú ở trên ứng với extension MCP Server (port 9876, `mcp__burp__*`, không cần login) — dùng built-in chỉ khi muốn tool set rộng hơn.

### Xử lý tình huống
- **Ảnh chụp ra sai request** (filter trống/chọn nhầm row): Read ảnh verify (method/path/x-request-id) → chụp lại bằng CUA (ổn định hơn) hoặc chỉnh toạ độ profile; không nhận ảnh chỉ vì thấy status 200.
- `Save-Shot`/`shot_window` báo `khong phai foreground` hoặc `!= 1936x1048`: cửa sổ Burp bị cua so khac che / chưa maximize — đưa Burp lên foreground + maximize rồi chạy lại; script **không lưu ảnh sai**.
- Chụp lại ảnh Repeater đã có response mà không muốn re-send: `burp_ui.ps1 -Action repeater -SkipSend -Out ...` (chỉ sang tab Repeater hiện tại + Find + chụp, không Ctrl+R/Send) hoặc `burp_capture.py --recrop` từ raw.
- Ảnh ra trùng dòng trước / không đổi selection: `burp_ui.ps1` hiện chọn dòng bằng keyboard (sort `#` asc → wheel top → dòng đầu → `Down row-1`), hết cảnh click trượt; nếu vẫn lệch: kiểm tra sort arrow header `#` có `^` không, filter có khớp đúng host/path không, chạy `burp_capture.py --list` để đối chiếu row; chụp lại bằng CUA nếu layout khác.
- Ảnh thiếu body / `Location` (pane bị cuộn vì Cookie/Set-Cookie dài): `-Find "<anchor>" -Pane request|response` trước khi chụp (vd `email_otp`, `Location`).
- Burp treo/crash OOM khi HTTP history lớn (hàng nghìn dòng): restart Burp (temp project mất history) → chụp lại; phòng ngừa: không cho browser đi qua Burp cả chuỗi (xem `evidence-guide.md` mục "Chuỗi nhiều bước: giữ HTTP history nhỏ").
- MCP không có trong tool list / lỗi kết nối: kiểm tra tab MCP server đang bật + đúng port trong `config.json` (`127.0.0.1:9876`), reload MCP; đọc history bị hỏi approval → tick "Always allow HTTP history access" trong tab MCP.
- Burp lệch tab/không thấy request → nhờ người dùng bấm đúng request trong Burp rồi chạy `-Action shot -Out "<file>"`, hoặc dùng CUA.
- Trong lúc script chạy, chuột bị điều khiển — nhắc người dùng không dùng chuột.
- Ảnh Burp phải đúng cửa sổ Burp: sau khi chụp, Read ảnh để xác nhận; nếu ảnh là cửa sổ khác (người dùng chuyển cửa sổ giữa lúc script chạy) → chạy `-Action focus` rồi chụp lại.
- `-Search` là URL/path hoặc Host substring (không dùng header khác/chuỗi body — ra 0 dòng). Filter khớp nhiều row OK nếu `-RowIndex` đúng (precheck MCP `--list` trước; row = vị trí trong danh sách sort `#` tăng dần).

### Khi Burp UI automation lệch
- `burp_ui.ps1` có 2 profile toạ độ (chọn theo bề rộng cửa sổ): 1936x1048 (đã chỉnh cho Burp 2026.7.3) và 1366x768; các ô Search được tính theo kích thước cửa sổ. Khi layout khác (DPI/theme/cửa sổ/phiên bản Burp khác):
  - Ưu tiên chuyển sang **Computer Use** (mục trên) — không phụ thuộc toạ độ cứng.
  - Hoặc `-Action click -X <x> -Y <y>` để bấm toạ độ tương đối đúng; `-Action shot` chụp cửa sổ hiện tại.
  - Chắc chắn nhất: nhờ người dùng bấm đúng tab/request trong Burp rồi chạy `-Action shot -Out "<file>"`; **không** thay bằng ảnh terminal cho bước Burp làm được.
- Phần còn lại (references, `evidence.py`, `burp_browser.py`, `report_render.py`, `shot_window.ps1`) không gắn máy/target: copy sang máy khác chỉ cần cài dependencies (mục Môi trường trong SKILL) và tạo lại profile.
- Lưu ý bảng HTTP history: có thể đang sort theo cột khác `#` (vd cột "Par..") → `burp_ui.ps1` tự sort lại `#` tăng dần trước khi chọn dòng; nếu tự click tay thì kiểm tra arrow `^` trên header `#`.

### Lỗi thường gặp
- `Khong chup duoc man hinh ...` → Windows đang khóa màn hình (lock screen); nhờ người dùng mở khóa rồi chạy lại.
- `send_via_burp`/curl treo quá timeout → Intercept đang bật trong Burp; nhắc người dùng tắt Intercept.
- Burp chưa chạy → `-Action ensure` tự khởi động `BurpSuite.exe` và chờ port 8080.
- curl/requests qua Burp báo `Unsupported HTTP version (2.0)` → verify bằng curl trực tiếp/IAB (không cần Burp); khi viết report, replay các request chính qua Burp bằng browser-use IAB hoặc Playwright (Chromium) qua Burp (hoặc `curl --http1.1 -x ...`) để có evidence + ảnh Repeater.
- Browser-use/IAB không mở được hoặc không có trong session → fallback `burp_browser` với `headless=True`, hoặc báo người dùng; **không** tự mở Chrome/Edge cá nhân hay cửa sổ trình duyệt trên desktop của họ.
- `send_via_burp` báo lỗi SSL/CA (Burp cài lại hoặc đổi cert) → mở `http://burp` bằng browser đã qua proxy, tải cert và ghi đè `scripts\burp-ca.pem`; hoặc dùng `curl -x http://127.0.0.1:8080 -k` để ra verdict rồi gửi lại qua Burp khi chụp ảnh.
- `-Search "<chuỗi>"` không lọc được row → ô Search HTTP history khớp URL/path + Host (không khớp header khác/body); dùng URL/path hoặc Host substring (khớp nhiều row thì `-RowIndex`), hoặc `-Find` trong viewer.
- `Computer Use is unavailable for this node_repl session` → session đang chạy được mở trước khi bật plugin `computer-use`; mở session mới (hoặc reload ZCode) rồi thử lại.
- `Burp dang chay nhung port 8080 chua listen` → Burp đang ở màn hình chọn project/chưa Start proxy; chọn Temporary project + Start Burp rồi chạy lại (script không tự mở thêm instance khi Burp đã chạy).
- Ảnh ra desktop trắng / "The handle is invalid" / `Khong dua duoc cua so Burp len foreground` → màn hình đang khoá hoặc cửa sổ khác đang focus; nhờ người dùng mở khoá/bấm vào Burp rồi chạy lại.
- `shot_window.ps1` báo `no window matching title ...` → mở đúng cửa sổ rồi truyền `-ProcessName WindowsTerminal` / `-ProcessName BurpSuite` (hoặc `-Hwnd`); tiêu đề Windows Terminal là tiêu đề tab đang active nên đừng dùng `-TitleLike "Windows Terminal"`; nhớ không vẽ thêm chữ lên ảnh sau khi chụp.
