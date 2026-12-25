---
name: bug-bounty-report-automation
description: Verify lỗi bug bounty trước, đẩy tới impact cao nhất, rồi viết báo cáo song ngữ (EN nộp + VI đọc) và tự động chụp bằng chứng. Dùng khi người dùng nói "viết báo cáo lỗi X", "tạo report finding X", "viết finding", "kiểm tra lỗi X còn tồn tại không", hoặc đưa note/finding bug bounty; cũng dùng khi người dùng nói tiếng Anh "verify finding", "write report", "create report for finding", "review report", "check finding". Bước đầu tiên là tự kiểm tra (verify) lỗi còn tái hiện được không bằng curl hoặc browser-use (in-app browser) — không cần qua Burp; nếu FAILED hoặc BLOCKED thì dừng, báo lý do và KHÔNG viết báo cáo. Nếu CONFIRMED thì tái hiện tiếp tới impact cao nhất (chain credential → replay → data → takeover) trên tài khoản self-owned, ghi bằng chứng, rồi gọi security-report-writer viết bản tiếng Việt (REPORT.vi.md) và bản English để nộp (REPORT.md), sau đó chụp ảnh PoC theo từng bước — ưu tiên browser-use (in-app browser) cho UI/XSS, Burp Suite (Repeater/HTTP history) cho các bước cần ảnh request/response, terminal chỉ là ngoại lệ bắt buộc — và ghép ảnh vào cả hai report. Reproduce phải Burp-first: bước khai thác chính có raw HTTP request + ảnh Burp, không có bước chạy script, không thay bằng ảnh terminal; báo cáo ngắn gọn, không dùng Phụ lục.
---

# Bug Bounty Report Automation

Lớp tự động hoá quanh skill `security-report-writer` theo thứ tự **Verify → Viết report → Chụp/kiểm ảnh → Ghép ảnh**. Nội dung và format báo cáo theo skill đó, riêng các bổ sung của automation layer — khối `Affected APIs` trước Description, luật "chỉ nội dung về lỗi đang tái hiện" và luật "báo cáo ngắn gọn" (payload/request chính inline trong Reproduce, không dùng Phụ lục, tóm tắt chi tiết kỹ thuật) — được ưu tiên áp dụng.

## Nguyên tắc
- **Verify trước, viết sau**: chưa `CONFIRMED` ở Bước 0 thì không viết report; ở bước verify chỉ lưu file ảnh evidence cần cho bước sau (chưa Read), chưa dựng ảnh cho report.
- **Burp-first reproduction (ưu tiên ảnh PoC thật, không thay bằng terminal)**: thứ tự công cụ — (1) UI/JS/XSS/zero-click → browser-use (in-app browser của ZCode); (2) các bước cần ảnh request/response/replay → Burp Suite (Repeater/HTTP history); (3) terminal (`terminal_shot`) chỉ là ngoại lệ khi thật sự không thể biểu diễn bằng request Burp/browser. **Bước 0 verify chỉ cần verdict: ưu tiên curl/requests trực tiếp, không bắt buộc qua Burp.** Quy tắc cứng:
  - Bước khai thác chính trong Reproduce có raw HTTP request đầy đủ (method, path, header kể cả `Authorization`, body) lấy từ `evidence/*_request.txt` của lần gửi qua Burp, không gõ tay; bước phụ/đối chứng có thể ghi gọn `METHOD /path` + body/header khác biệt (header chung đặt ở Chuẩn bị). Bằng chứng mặc định là ảnh Burp Repeater (bước chính) hoặc HTTP history (chuỗi/đối chứng); bước UI/JS dùng ảnh browser.
  - Script chỉ là công cụ sinh giá trị (JWT/payload/URL/encode) hoặc cho hành vi không thể biểu diễn bằng một request (race, timing, sequence); không phải bước tái hiện và không phải ảnh evidence cho bước request/response. Giá trị do script sinh ra được đưa vào request Burp Repeater, ảnh của bước là ảnh Repeater. Cấm tạo bước đánh số kiểu "Chạy script ..." và cấm ảnh terminal cho bước mà Burp/browser làm được.
  - Ngoại lệ terminal: lệnh trong ảnh phải self-contained (curl một dòng với full URL/header/body, không trỏ tới `evidence/...` hay `*.py` nội bộ), tối đa 1 ảnh terminal/report, ghi rõ lý do ngoại lệ trong manifest/caption.
  - Method/path/header/body trong block HTTP của report phải khớp từng ký tự với request trong ảnh Burp và file evidence (trừ phần đã redact theo quy tắc).
  - Nhiều biến thể trong một bước: biến thể chính chứng minh lỗi nằm ở bước khai thác chính; biến thể phụ nêu ngắn trong cùng bước hoặc tách bước nếu cần ảnh — không chụp một ảnh terminal gộp nhiều biến thể.
- **Báo cáo ngắn gọn (bám format gốc `security-report-writer`)**: Description 2-3 câu, Impact 2-3 bullet, Solution 3-5 bullet; Reproduce chỉ giữ các bước cần thiết của chain impact cao nhất; mỗi bước xác nhận thành công có 1 dòng `Kết quả:` ngắn (dấu hiệu chính + "instead of"), bước chuẩn bị/đối chứng không cần; full SQL error, stack trace, sha256, byte count, danh sách header để trong ảnh Burp, không chép lại vào text (nếu response text là bằng chứng chính thì trích đoạn quyết định, có `...`). **Không dùng Phụ lục/Appendix**: payload chính, full URL/path, raw HTTP request chính đặt trực tiếp trong bước Reproduce liên quan (1 lần, không lặp); script/evidence chỉ nằm trong thư mục report, không chép vào report. Ảnh đặt ở bước chứng minh chính, không bắt buộc mỗi bước đánh số có ảnh.
- **Không mở trình duyệt của người dùng**: dùng browser-use in-app browser (`agent.browsers.get("iab")`) thay vì Chrome/Edge cá nhân hay cửa sổ Playwright bật trên desktop (tránh làm phiền người dùng). `burp_browser.py` chỉ là fallback (ưu tiên headless) khi IAB không dùng được hoặc bước đó bắt buộc traffic qua Burp; không chọn backend `extension` của Chrome/Edge trừ khi người dùng yêu cầu rõ.
- Verify `FAILED` hoặc `BLOCKED` → dừng ngay, thông báo rõ lý do; không kết luận bừa.
- Chỉ dùng bằng chứng thật từ Burp / browser / output thật của script. Không vẽ lại nội dung, không bịa kết quả. Ảnh terminal từ `terminal_shot()` là ảnh render từ output đã capture (không phải screenshot): bắt buộc lấy `output_text` từ stdout đã lưu file (không gõ tay), caption ghi "rendered from captured output" + lý do ngoại lệ, hoặc chụp terminal thật.
- Chỉ gửi request tới host trong finding sau khi xác nhận asset thuộc scope chương trình; không chạm tài khoản/dữ liệu của người khác (chỉ self-owned/throwaway); ưu tiên request read-only hoặc đúng bước tái hiện trong note; không chạy exploit phá hoại; tôn trọng rate limit của chương trình.
- **Che dữ liệu trong evidence**: raw request/response (`evidence/*_request.txt`, `*_response.txt`) có thể chứa JWT/cookie/mật khẩu còn sống → redact (che phần signature/giá trị nhạy cảm, giữ prefix đủ chứng minh) trước khi share/nộp; không attach raw evidence chứa token sống; không đưa mật khẩu tài khoản test vào ảnh.
- Không tự bịa payload, endpoint, account. Thiếu dữ liệu chặn (URL/endpoint, payload, account/role) → hỏi người dùng **một lần** thật gọn rồi làm tiếp.
- Ảnh minh họa: đặt ở các bước chứng minh chính, số lượng đủ để chứng minh lỗi/impact (không đặt hạn mức cứng; ảnh không chứng minh thêm điều gì thì bỏ; không cắt ảnh chứng minh impact). Mỗi ảnh gắn với một bước trong Reproduce; ảnh đặt ở bước chứng minh chính, không bắt buộc mỗi bước đánh số có ảnh; không thay bằng ảnh terminal gộp biến thể.
- Ảnh nên **lưu file ở Bước 0 (nếu bước verify cần) hoặc chụp ở Bước 2 nhưng chưa Read**; chỉ Read/kiểm tra ảnh ở Bước 2 sau khi report text đã viết xong (tiết kiệm token) — **mỗi ảnh Read đúng 1 lần sau khi chụp**; Bước 3 chỉ Read lại ảnh vừa sửa/chụp lại.
- **Report tự đủ (self-contained), không dùng Phụ lục**: người đọc chỉ có `REPORT.md` (không có thư mục đính kèm) vẫn tái hiện được — payload chính, full URL/path và raw HTTP request của bước khai thác chính nằm trực tiếp trong bước Reproduce liên quan (1 lần, không lặp lại; payload/URL quá dài thì đặt trong code block ngay tại bước đó). Script/evidence nằm trong thư mục `reports/<slug>/`, không chép vào report; report không được yêu cầu triager phải có script mới tái hiện được.
- **Chứng minh impact cao nhất (highest-impact chain)**: sau khi xác nhận lỗi, không dừng ở bước chứng minh tồn tại (reflection/marker) — đẩy tiếp tới impact cao nhất mà finding mô tả (vd XSS → đọc JWT/token dài hạn → replay từ client độc lập → đọc PII/voucher → ghi dữ liệu → chiếm quyền tài khoản), tái hiện end-to-end trên tài khoản self-owned, lưu bằng chứng từng bước. Impact trong báo cáo chỉ nêu điều đã chứng minh thật; phần chưa chạy được ghi rõ là chưa chứng minh.
- **Báo cáo song ngữ**: `REPORT.md` = English (bản nộp cho triage), `REPORT.vi.md` = tiếng Việt (bản đọc hiểu) — cùng facts, cùng ảnh, cùng 4 phần.
- **Chỉ nội dung về lỗi đang tái hiện**: report chỉ mô tả đúng lỗi/chain đang được reproduce, không đưa thông tin bên lề của quá trình tìm lỗi — số finding khác (vd `(Đối chiếu finding #15)`), `cross-check`, `supersedes #X`, lịch sử gộp finding, ghi chú điều tra. Mọi bước trong Reproduce phải thuộc cùng lỗi đang chứng minh; cùng một bypass/endpoint trên repo khác thì viết như bước bình thường của lỗi, không nhắc finding khác.

## Scripts (trong `scripts/` cạnh file này)
| File | Tác dụng |
|---|---|
| `burp_ui.ps1` | Điều khiển cửa sổ Burp + chụp ảnh: `ensure`, `focus`, `history`, `repeater`, `batch`, `wheel`, `shot`, `click`, `rclick`; tuỳ chọn `-Search` (filter HTTP history: chỉ URL/host/header, KHÔNG tìm body), `-RowIndex` (dòng thứ n sau khi lọc), `-Find "<anchor>"` + `-Pane request|response` (gõ anchor vào ô Search của viewer → Burp highlight + cuộn tới dòng evidence), `-PlanFile` cho `batch`. Tự chọn profile toạ độ theo bề rộng cửa sổ (1366x768 / 1936x1048). |
| `report_render.py` | Render `REPORT.md` / `REPORT.vi.md` từ `REPORT.tpl.md` / `REPORT.vi.tpl.md` + `report_state.json` (vars, http block từ evidence kèm redact, images) → tự dựng `evidence/manifest.json`, preview `.md`/`.html`, và check placeholder/ảnh thiếu, Phụ lục, Affected APIs, manifest coverage, Burp-first gate. Lệnh: `python report_render.py <REPORT_DIR>`. |
| `burp_browser.py` | Fallback khi không dùng được browser-use IAB: Playwright Chromium đi qua Burp `127.0.0.1:8080`; `burp_browser(profile_dir=...)` giữ cookie/login |
| `evidence.py` | `send_via_burp()` (body dict/list tự serialize JSON + thêm `content-type` nếu thiếu; raw request lưu từ PreparedRequest nên khớp HTTP history), `read_http_request()` (đọc `evidence/*_request.txt`), `format_http_request()`, `shot_element()`, `annotate()`, `terminal_shot()`, `Manifest` |
| `burp-ca.pem` | CA Burp hiện tại (cho `requests` verify) |

Đường dẫn skill (dùng nguyên văn):
`C:\Users\Admin\.zcode\skills\bug-bounty-report-automation`

> Máy có user Windows khác `Admin`: thay `C:\Users\Admin` bằng `%USERPROFILE%` (PowerShell: `$env:USERPROFILE`).

**Môi trường**: Python 3 có `requests`, `Pillow`, `playwright` (+ Chromium: `python -m playwright install chromium`); PowerShell chạy `burp_ui.ps1` với `-ExecutionPolicy Bypass`. Dưới đây `burp_ui.ps1` là viết tắt của lệnh đầy đủ:
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\burp_ui.ps1" -Action ensure
```

## Quy trình

### Bước 0 — Verify lỗi (bắt buộc, chưa viết report)
- **Chế độ review report đã giao**: nếu `reports\<slug>\REPORT.md` đã tồn tại và người dùng nói "xem lại / review / check report" (không phải "kiểm tra lỗi còn không") → **không** chạy lại verify, không gửi request mới, không chụp lại: đọc `REPORT.md`/`REPORT.vi.md` đối chiếu với `evidence/` + `screenshots/` của chính nó, trả verdict (đạt / cần sửa) và danh sách sửa cụ thể (sai số liệu, claim quá bằng chứng, ảnh thiếu/lệch bước, placeholder còn sót, lệch EN-VI). Chỉ verify lại khi người dùng yêu cầu rõ.
- **Kiểm tra report trùng**: rà `reports\` hiện có trước khi tạo report mới; nếu finding cùng root cause/endpoint với report đã giao → gộp/cập nhật report đó (ghi rõ đang cập nhật report nào), không tạo report trùng. Cùng root cause ở nhiều finding → gộp thành một report.
- Đọc message người dùng; tìm note/artifact liên quan trong workspace (thư mục finding, `payload*.txt`, `carrier_url.txt`, `*.py`, `VALIDATION_REPORT.md`, report cũ...).
- Chốt: host/endpoint, method, payload, account/role, các bước tái hiện, kết quả mong đợi.
- Chạy **proof tối thiểu** theo loại lỗi — xem `references/verify-recipes.md`:
  - **Bước 0 chỉ cần verdict — ưu tiên curl/requests trực tiếp (nhanh, tiết kiệm token), không bắt buộc qua Burp.** Dùng `curl` trực tiếp hoặc `evidence.send_via_burp(...)` nếu tiện; có thể dùng script ngắn để kiểm nhiều biến thể. **Không cần replay qua Burp ở bước verify.** Khi chuyển sang viết report, các request chính (1-3 bước) được gửi qua Burp (`send_via_burp`) để lưu `evidence/stepN_*_request.txt` + lên HTTP history/Repeater; **request và ID dùng trong report phải lấy từ chính lần gửi Burp này** (stateful chain: xem Bước 0b), không lấy stdout của script. Verify-only dừng ở curl, không cần Burp.
  - Cần JS/UI → ưu tiên browser-use in-app browser (skill `browser-use:control-browser`, `mcp__node_repl__js`; kiểm marker JS bằng `evaluate` — `window.__marker`, `document.title`... — và trạng thái DOM/UI bằng `domSnapshot()`). Fallback Playwright headless qua `burp_browser` khi IAB không khả dụng hoặc khi cần HTTP history cho report. Ở bước verify chỉ cần marker chạy; khi cần ảnh report, request lẻ của IAB replay bằng `send_via_burp`/Repeater, còn chuỗi zero-click dùng fallback Playwright headless qua Burp để HTTP history ghi đúng chuỗi tự chạy — không kết luận zero-click từ replay thủ công.
  - Nếu Bước 0 có mở browser/terminal và chắc chắn cần ảnh cho bước đó: có thể **lưu file ảnh** luôn (PNG chụp từ browser-use IAB / `shot_element` / `terminal_shot` nếu là ngoại lệ hợp lệ) nhưng **chưa Read**.
- Chốt **verdict**:
  - `CONFIRMED` — proof tái hiện được. Ghi facts: request, status, độ dài, snippet khớp, payload, account/member, carrier.
  - `FAILED` — sink không còn lỗi (không reflect thô / không thực thi / 401-403-404 ở sink). **Dừng**: không viết report, không chụp ảnh; báo đã thử gì, expected vs observed, gợi ý nguyên nhân (đã fix, đổi endpoint/carrier, hết hạn session...).
  - `BLOCKED` — thiếu session/account, Burp không chạy, mạng/WAF chặn, không có dữ liệu vào... **Dừng**, báo thiếu gì; **không** kết luận bug đã fix.
- Nếu PoC gốc fail (vd carrier 404): thử sink trực tiếp hoặc carrier/tham số thay thế trong finding trước khi kết luận `FAILED`.
- **Verify-only**: nếu người dùng chỉ yêu cầu kiểm tra ("kiểm tra lỗi X còn không", "verify lỗi này"), dừng ở đây, báo verdict + facts, không viết report.

### Bước 0b — Đẩy tới impact cao nhất (sau khi `CONFIRMED` tối thiểu)
- Đọc lại Impact mà finding mô tả rồi tái hiện **chain cao nhất** có thể chứng minh an toàn trên tài khoản self-owned (throwaway), ví dụ theo thứ tự tăng dần:
  - XSS → đọc credential (JWT/token trả trong response).
    - Nếu impact là đánh cắp token: chứng minh exfil tới listener attacker kiểm soát (Burp Collaborator; fallback interactsh/webhook.site/self-host — xem `references/oast-collaborator.md`) trước khi replay, lưu callback làm bằng chứng (`kind: oast`); nếu chỉ claim đọc trong browser là đủ thì ghi rõ local read là đủ.
    - Replay chỉ với token/credential lấy được (header/cookie tùy target) từ client độc lập (khác UA, không cookie trình duyệt).
  - Replay → đọc dữ liệu nhạy cảm (hồ sơ/PII, voucher code, đơn hàng...).
  - Nếu được → thử ghi (PATCH field) → chiếm quyền: đổi email sang hộp thư attacker kiểm soát (Guerrilla Mail/webhook inbox) → gọi chức năng forgot-password của target → mở reset link → gọi endpoint đặt mật khẩu mới → login bằng email + mật khẩu mới → xác nhận định danh nạn nhân (vd `member_unique`).
- Ghi facts từng bước (request, status, response snippet, member, thời điểm) để đưa vào Impact + Reproduce; bước verify/khám phá chain có thể dùng curl/requests/script. Khi làm report, các request chính (1-3 bước) được gửi qua Burp (`send_via_burp`, `evidence/stepN_<slug>_request.txt`) ở cuối Bước 1 để lấy evidence, rồi chụp ảnh Repeater/HTTP history ở Bước 2; không lấy stdout của một script chạy nhiều request làm bằng chứng report. Script chỉ dùng để sinh giá trị (JWT/token/payload/URL).
  - **Chain stateful (POST tạo quote/cart/order...)**: nếu replay request chính qua Burp sinh ID/state mới thì dùng chính ID/state của lần Burp đó — cập nhật `report_state.json` và chạy lại các bước sau — không trộn ID của lần verify curl với ID trong ảnh Burp; chuỗi zero-click/stateful có thể chạy bằng Fallback Playwright qua Burp để HTTP history ghi đúng chuỗi tự chạy.
- Thay đổi trạng thái chỉ trên tài khoản throwaway tự sở hữu; mọi thay đổi trạng thái (kể cả chain dở dang hoặc lỗi giữa chừng) đều phải **khôi phục nguyên trạng** (email, mật khẩu) rồi kiểm tra lại login/session để xác nhận đã khôi phục trước khi kết thúc; ghi rõ trong report nếu có thay đổi chưa khôi phục được.
- Chain bị chặn một phần → ghi rõ đã chứng minh tới đâu, không suy diễn phần chưa chạy; không tuyên bố "chiếm quyền" nếu chưa login được bằng credential mới.
- Nếu finding chỉ là lỗi đọc/hiển thị không có chain leo thang: impact cao nhất = dữ liệu nhạy cảm đọc được bằng credential replay (kèm số lượng/loại dữ liệu thực tế).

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
- **Reproduce = chain impact cao nhất**: các bước phải đi hết chain đã verify ở Bước 0b (phản xạ → credential → replay độc lập → đọc dữ liệu → ghi/chiếm quyền nếu đã chứng minh), mỗi bước xác nhận thành công có dòng `Kết quả: ... thay vì ...` ngắn (dấu hiệu chính; EN: `Result: ... instead of ...`); bước chuẩn bị/đối chứng không cần dòng Kết quả. Impact chỉ nêu điều đã chứng minh.
- **Raw HTTP request cho bước khai thác chính**: trước khi viết block HTTP của bước, gửi request chính (1-3 bước) qua Burp (`send_via_burp`, lưu `evidence/stepN_*_request.txt`; stateful chain — xem Bước 0b); block raw HTTP request đầy đủ (method, path, header kể cả `Authorization`, body) chép từ file evidence đó (dùng `evidence.read_http_request(evidence/stepN_*_request.txt)` — file đã gồm cả header requests tự thêm như `User-Agent`, `Accept-Encoding`, `Connection`, `Content-Length`), khớp chính xác request trong ảnh Burp và file evidence (trừ phần đã redact). Bước phụ/đối chứng có thể ghi gọn `METHOD /path` + body/header khác biệt; header chung đặt ở Chuẩn bị. Không ghi "(see Appendix)" hay "xem Phụ lục" (không còn Phụ lục).
- **Không có bước chạy script**: cấm numbered step kiểu "Chạy các script tái hiện" / "Run the reproduction scripts"; script chỉ nằm trong thư mục report/evidence, không được tính là bước hay chép vào report. Biến thể phụ không gộp vào ảnh terminal mà nêu ngắn trong bước hoặc tách bước nếu cần ảnh.
- Ở các bước cần ảnh trong Reproduce, để placeholder `[Chèn hình ảnh minh họa bước X]` (bản EN: `[Insert screenshot for step X]`) (đúng quy tắc security-report-writer).
- **Report tự đủ, không dùng Phụ lục**: payload chính, full carrier URL và raw HTTP request chính của bước khai thác đặt trực tiếp trong bước Reproduce liên quan (1 lần); không tạo mục Phụ lục/Appendix và không chép script vào report. Bước nào chỉ ghi tên script (`python build_carrier.py`) mà thiếu payload/request là thiếu sót; payload/URL quá dài thì dùng code block ngay trong bước đó.
- **Một nguồn dữ liệu (`report_state.json` + template) — khuyến nghị**: đặt mọi giá trị động (offerId, cartId, dossierUUID, order no., ngày, status…) vào `report_state.json`; viết `REPORT.tpl.md` (EN) và `REPORT.vi.tpl.md` (VI) với `{{var:<name>}}`, `{{http:<name>}}` (chèn raw HTTP từ `evidence/...`), `{{img:<file>|<alt>}}`; khai `images[]` (`step`, `file`, `alt`, `caption`, `kind`) trong state. Chạy `python C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\report_render.py <REPORT_DIR>` → tự sinh `REPORT.md` + `REPORT.vi.md`, `evidence/manifest.json`, `REPORT_PREVIEW*.md/.html`, và báo lỗi nếu còn placeholder / thiếu ảnh / còn Phụ lục / thiếu Affected APIs / manifest lệch report / vi phạm Burp-first gate. Cú pháp placeholder là `{{var:...}}`, `{{http:...}}`, `{{img:...}}`; mọi `{{...}}` khác (vd payload SSTI `{{7*7}}`, `{{config}}`) được giữ nguyên literal. Khi phải chạy lại chuỗi (ID mới) chỉ sửa `report_state.json` rồi render lại — không sửa tay 2 báo cáo.
- **Raw HTTP block trong template**: đặt `{{http:step2}}` trên dòng riêng trong khối ```http; mục `http` trong `report_state.json` cho phép `redact: [[old, new]]` (che token/serial) và `indent` (mặc định 4). Không gõ tay raw request vào template.
- Lưu `C:\Users\Admin\Documents\Bug_bounty\reports\<slug>\REPORT.md` (EN) và `REPORT.vi.md` (VI).
- Lý do làm bước này trước: report dài, sinh xong trước để ảnh không nằm trong context lúc viết; nếu verify fail thì không tốn gì cho ảnh.

### Bước 2 — Chụp & kiểm ảnh theo bước report
Ứng với từng bước cần ảnh trong Reproduce, chụp đúng bước đó rồi **Read file PNG để kiểm tra** (không đen/trống, thấy URL/method/status + evidence) — **mỗi ảnh Read đúng 1 lần sau khi chụp**; Bước 3 chỉ Read lại ảnh vừa sửa/chụp lại. Chọn loại ảnh theo bảng trong `references/evidence-guide.md`.

**Thứ tự ưu tiên công cụ** (báo cáo trông như người dùng thật thực hiện, không giống bot chỉ render terminal):
1. **Browser-use (in-app browser ZCode)** — ảnh UI/JS/XSS/zero-click.
2. **Burp Suite** — các bước cần ảnh request/response/replay/HTTP history.
3. **Terminal** — chỉ là ngoại lệ khi thật sự không thể biểu diễn bằng request Burp/browser (race, timing, sequence) hoặc Burp/Cloudflare không khả dụng; không dùng terminal cho bước sinh JWT/payload/encode (giá trị sinh ra đưa vào Burp Repeater); tối đa 1 ảnh terminal/report, lệnh phải self-contained và ghi rõ lý do ngoại lệ.

- **Browser-use (ưu tiên)** — lỗi giao diện / XSS / UI / zero-click:
  - Gọi skill `browser-use:control-browser` và làm theo bootstrap của nó qua `mcp__node_repl__js`; chọn đúng in-app browser `const browser = await agent.browsers.get("iab")` (không dùng `getForUrl`/`getDefault` vì có thể trúng Chrome/Edge cá nhân của người dùng; không chọn backend `extension` trừ khi người dùng yêu cầu rõ).
  - `const tab = await browser.tabs.new(); await tab.goto(URL); await tab.playwright.waitForLoadState({ state: "domcontentloaded" });` rồi thao tác theo `domSnapshot()` (click/fill qua locator dựng từ snapshot).
  - Chụp ảnh vào `screenshots/buoc-<N>-<slug>.png`: trong cùng cell JS với `tab.screenshot()`, lưu PNG và emit ảnh:
```js
const fs = await import("node:fs/promises");
const png = await tab.screenshot();
await fs.writeFile(String.raw`C:\Users\Admin\Documents\Bug_bounty\reports\<slug>\screenshots\buoc-4-xss.png`, png);
nodeRepl.emitImage(png);
```
  - Khung đỏ: lấy rect của element bằng `locator.evaluate(el => { const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; })` rồi gọi `evidence.annotate(PNG, (x, y, w, h))` (helper sẵn có); nếu ảnh IAB có kích thước khác CSS px (DPR) thì nhân toạ độ với `image_width / window.innerWidth`.
  - Chưa đăng nhập trong IAB → đăng nhập bằng tài khoản self-owned (hoặc hỏi người dùng); không lấy phiên từ trình duyệt cá nhân của người dùng.
  - Request của IAB không đi qua Burp → request lẻ: replay qua `send_via_burp`/Repeater rồi chụp Burp như mục dưới; chuỗi zero-click (page load → API → callback): chạy bước đó bằng Fallback Playwright headless qua Burp để HTTP history ghi đúng chuỗi tự chạy — một replay thủ công không chứng minh zero-click.
- **Burp** (request/response chính, replay; HTTP history của chuỗi zero-click — traffic do Fallback Playwright headless tạo nếu IAB không qua Burp):
  - **Quy trình cho bước cần ảnh / bước khai thác chính**: request chính đã gửi qua Burp ở cuối Bước 1 (`send_via_burp`, lưu `evidence/stepN_*_request.txt`) → chọn đúng row trong HTTP history bằng `-Search "<giá trị unique trong header: substring JWT trong Authorization hoặc x-process-id/request-id>"`: request **idempotent** (GET, đối chứng) → `-Action repeater` (Repeater Send lại OK); request **stateful** (POST tạo quote/cart/order...) → `-Action history` (không Re-send, xem mục dưới) → Read ảnh kiểm Request+Response → ghi manifest `kind="burp"`. Block HTTP trong report chép từ file evidence này, không gõ tay.
  - **Header unique làm filter key (cho ảnh HTTP history)**: filter HTTP history chỉ tìm URL/host/header — body KHÔNG được tính. Mỗi request cần chụp nên có một giá trị unique trong header: GraphQL thêm `x-process-id: <uuid>` (header thật của web client), API shop đã có `request-id`/`correlation-id` — dùng chính UUID đó làm `-Search` để lọc còn đúng 1 row. Đừng dựa vào thứ tự row hay chuỗi trong body.
  - **Vị trí evidence trong viewer**: không cuộn tay từng nấc. Dùng `-Find "<anchor>"` (vd `dossierUUID`, `GA_2_KL`, `requiresPurchase`) + `-Pane response|request` — script gõ anchor vào ô Search dưới đáy viewer, Burp highlight và tự cuộn tới match đầu tiên, rồi chụp. Chọn anchor là dòng quyết định (field/giá trị cụ thể), không chọn từ chung.
  - **Batch nhiều ảnh trong 1 lần**: viết `plan.json` = danh sách `{"filter": "<uuid>", "row": 1, "find": "<anchor>", "pane": "response", "out": "<file>.png"}` rồi chạy `burp_ui.ps1 -Action batch -PlanFile plan.json` — 1 process PowerShell, 1 lần focus, không khởi động lại cho từng ảnh.
  - **Không Repeater "Send" cho request có side effect/state**: POST tạo quote/cart/order sẽ sinh ID mới khi re-send → số trong ảnh lệch với chuỗi đã verify. Với các bước đó dùng HTTP history (không re-send); Repeater chỉ dùng cho request idempotent (GET, đối chứng).
  - **Chốt danh sách ảnh trước khi chụp**: ~1 ảnh / bước chính (5–7 ảnh cho report thường); nhiều ảnh trong cùng bước chỉ khi mỗi ảnh chứng minh một ý khác nhau. Sau khi batch chạy, Read từng ảnh đúng 1 lần để xác nhận (đúng row, đúng anchor, không đen) + kiểm anchor bằng chữ trong `evidence/*_response.txt`; không Read lại lần 2.
  - Nhiều request cùng path/khác JWT hoặc body: đặt header unique (`x-process-id`/`request-id`, hoặc dùng substring JWT trong `Authorization`) rồi `-Search` theo giá trị đó — **không** dùng path chung hay chuỗi trong body (filter HTTP history không tìm body); kiểm ảnh đúng row, đúng JWT/body.
  - Ảnh HTTP history dùng cho chuỗi tự chạy/đối chứng (vd zero-click page load → API → callback) hoặc liệt kê biến thể phụ; ảnh Repeater dùng cho bước chính chứng minh lỗi.
  - **OAST / exfil**: dùng Burp Collaborator theo `references/oast-collaborator.md` — tạo subdomain unique, gửi payload exfil, bấm Poll now, mở interaction, chụp ảnh Collaborator có timestamp + path/query chứa dữ liệu; manifest `kind="oast"`. Fallback interactsh/webhook.site/self-host nếu chương trình cấm OAST/domain ngoài hoặc Collaborator bị chặn.
  - Nếu request chưa có trong HTTP history: gửi qua Burp (`send_via_burp` hoặc `curl -x http://127.0.0.1:8080 -k`) — nếu cần chụp nhiều request, gửi request cần chụp sau cùng.
  - Đảm bảo Burp chạy: `burp_ui.ps1 -Action ensure`
  - Chụp HTTP history: `burp_ui.ps1 -Action history -Search "<uuid trong header unique>" -RowIndex 1 -Find "<anchor>" -Pane response -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-history.png>"` (filter theo header unique; `-Find` tự cuộn tới dòng evidence).
  - Hoặc kiểu Repeater: `burp_ui.ps1 -Action repeater -Search "<uuid trong header unique>" -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-repeater.png>"` (chỉ dùng cho request idempotent).
  - Nhiều ảnh: `-Action batch -PlanFile plan.json` (mỗi task: filter/row/find/pane/out).
  - Nếu `-Find` không cuộn tới đúng chỗ (layout lạ): cuộn response pane bằng `burp_ui.ps1 -Action wheel -X 1000 -Y 800 -Delta -450 -Out "<file>"` rồi `-Action shot -Out "<file>"`.
  - Nếu Burp lệch tab/không thấy request → nhờ người dùng bấm đúng request trong Burp rồi chạy `-Action shot -Out "<file>"`.
  - `send_via_burp`/curl treo quá timeout → Intercept đang bật; nhắc người dùng tắt Intercept.
  - Trong lúc script chạy, chuột bị điều khiển — nhắc người dùng không dùng chuột.
  - Ảnh Burp phải đúng cửa sổ Burp: sau khi chụp, Read ảnh để xác nhận; nếu ảnh là cửa sổ khác (người dùng chuyển cửa sổ giữa lúc script chạy) → chạy `-Action focus` rồi chụp lại.
  - `-Search` phải là chuỗi unique trong URL/host/header (không dùng chuỗi match nhiều row; không dựa vào body); cùng một request có thể có row trùng (verify + script gọi 2 lần) — kiểm tra request trong ảnh có đúng cái cần chụp không.
- **Fallback Playwright** (chỉ khi IAB không dùng được hoặc bước đó bắt buộc traffic qua Burp; ưu tiên `headless=True` để không bật cửa sổ trên desktop người dùng):
```python
import sys
sys.path.insert(0, r"C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts")
from burp_browser import burp_browser
import evidence

with burp_browser(profile_dir=r"C:\Users\Admin\Documents\Bug_bounty\_burp_tools\profile", headless=True) as (page, ctx):
    page.goto(URL, wait_until="domcontentloaded")
    # thao tac: click / fill / wait...
    evidence.shot_element(page, OUT_PNG, selector="<selector>")  # chup viewport + khung do
```
  - Profile persistent giữ cookie/login; chưa đăng nhập → đăng nhập bằng thông tin người dùng cung cấp (hoặc hỏi). Để profile ngoài thư mục skill (chứa cookie/session, không đóng gói/share cùng skill).
  - Chưa biết selector → `page.locator(...).count()`/DOM, hoặc truyền `box={"x":..,"y":..,"width":..,"height":..}`.
  - Request của browser tự vào Burp HTTP history.
- **Script (ngoại lệ, chỉ khi thật sự bắt buộc)**: chỉ dùng khi lỗi có bản chất chạy script/timing/race/sequence không biểu diễn được bằng một request Burp, hoặc khi Burp/Cloudflare không khả dụng và đã ghi rõ lý do. Chạy lệnh thật, redirect/capture stdout vào `evidence/<name>_output.txt`, rồi truyền nội dung file đó (không gõ lại tay) vào `evidence.terminal_shot(cmd, output_text, OUT_PNG, cwd=...)`. `cmd` phải **self-contained** (curl một dòng đủ URL/header/body; không trỏ tới `evidence/...` hay `*.py` của workspace), sạch đúng lệnh đã chạy (không chèn chú thích kiểu `(log: stage1.log)`), `cwd` là thư mục thật nơi lệnh chạy, không truyền `title` (ảnh tự render kiểu Windows Terminal dark, không có header/title, prompt `PS <cwd>> <cmd>`); truyền 2-5 dòng output liên quan (từ file đã capture) để ảnh đủ ngữ cảnh, không chỉ 1 dòng; caption ghi rõ "rendered from captured output" + lý do ngoại lệ (hoặc chụp terminal thật thay thế). Tối đa 1 ảnh terminal/report; bước nào Burp/browser làm được thì không dùng terminal.
- **Manifest**: ghi từng ảnh theo bước:
```python
m = evidence.Manifest(REPORT_DIR / "evidence")
m.add(step=4, file="screenshots/buoc-4-xss.png", caption="...", kind="browser")
```
  `kind`: `burp` | `browser` | `script` | `oast`; entry `kind="script"` phải ghi rõ lý do ngoại lệ trong caption.
  **Nguồn duy nhất**: khi dùng `report_render.py` (Bước 1) thì khai ảnh trong `report_state.json` (`images[]`) — renderer tự ghi `evidence/manifest.json`; **không** gọi thêm `evidence.Manifest` cho cùng report (sẽ bị ghi đè). `evidence.Manifest` chỉ dùng cho luồng ghép tay không template.
- Nếu một ảnh không chụp được (màn hình khóa, UI lệch): giữ placeholder, ghi chú rõ trong trả lời; không bịa ảnh.

### Bước 3 — Ghép ảnh & tự kiểm
- Nếu dùng `report_render.py` (Bước 1): render lại sau khi có ảnh xong — script tự thay `{{img:...}}`, tạo `REPORT_PREVIEW*.md/.html`, manifest và check placeholder/ảnh; ảnh đã Read ở Bước 2 không cần Read lại, chỉ Read ảnh vừa chụp lại/sửa và rà text.
- Nếu ghép tay: thay `[Chèn hình ảnh minh họa bước X]` bằng `![Bước X](screenshots/buoc-X-<slug>.png)` (thụt lề 4 space) trong cả `REPORT.vi.md` và `REPORT.md` (EN dùng `![Step X](...)`).
- Kiểm tra: `REPORT.md` + `REPORT.vi.md` không còn placeholder (`[Chèn hình ảnh minh họa bước` / `[Insert screenshot for step`), mọi file ảnh được tham chiếu đều tồn tại, đúng format 4 phần, facts/số liệu/ảnh khớp nhau giữa hai bản.
- Kiểm tra **khối API bị ảnh hưởng**: cả `REPORT.md` và `REPORT.vi.md` có khối `**Affected APIs:**` / `**API bị ảnh hưởng:**` ngay sau `**Category:**`, trước `### Description`; mọi API trong khối khớp với request trong Reproduce.
- Kiểm tra **không có thông tin bên lề**: report không chứa số finding (`finding #`, `#15`...), `cross-check`, `supersedes`, lịch sử gộp finding hay ghi chú điều tra; Reproduce chỉ gồm các bước của đúng lỗi đang tái hiện.
- Kiểm tra **Burp-first gate**: đếm ảnh theo `kind` trong manifest; finding HTTP mặc định phải có 0 ảnh `script`; mọi entry `kind="script"` phải ghi rõ lý do ngoại lệ trong caption và lệnh trong ảnh self-contained (không trỏ tới `evidence/...`, `*.py` nội bộ); không có numbered step nào kiểu "chạy script"; ảnh đặt ở bước chứng minh chính (không bắt buộc mỗi bước đánh số có ảnh, bước không ảnh phải có text evidence đủ); bước khai thác chính có raw HTTP request đầy đủ khớp ảnh và `evidence/*_request.txt` (method/path/header/body, trừ phần đã redact).
- Kiểm tra **report ngắn gọn & tự đủ**: không có Phụ lục/Appendix; payload chính, full carrier URL, raw HTTP request chính nằm trực tiếp trong bước Reproduce (1 lần); không còn bước nào chỉ ghi tên script (`python ...py`) mà thiếu nội dung; text chỉ tóm tắt dấu hiệu chính, không chép full SQL error/stack trace/sha256/byte count/danh sách header đã có trong ảnh.
- Kiểm tra **OAST/exfil** (nếu finding có): có ảnh interaction Collaborator/listener (timestamp, subdomain, path/query chứa dữ liệu) và manifest `kind="oast"`; dữ liệu người dùng khác chỉ chứng minh tối thiểu.
- Kiểm tra **impact cao nhất**: Reproduce có các bước chứng minh impact cao nhất đã verify (credential → replay → data → takeover), Impact chỉ nêu điều đã chứng minh; nếu có thay đổi trạng thái thì đã khôi phục và xác nhận khôi phục.
- Kiểm tra **manifest**: `evidence/manifest.json` có entry cho mọi ảnh được tham chiếu trong report, đúng `step`/caption/file và file ảnh tồn tại; không có entry trỏ tới ảnh không dùng.
- **Re-check Gate sau khi ghép ảnh**: đối chiếu ảnh đã Read ở Bước 2 với text (status, byte count, member, payload); ảnh nào vừa chụp lại/sửa thì Read lại. Nếu nội dung ảnh khác text/số liệu → sửa text ở cả `REPORT.md` và `REPORT.vi.md` cho khớp ảnh (và cập nhật evidence nếu cần), rồi chạy lại self-check của `security-report-writer` trước khi trả lời.
- **Tạo bản xem trước hiển thị ảnh** (khi report có ảnh): `REPORT.md` bọc nội dung trong code fence 4 backtick nên ảnh chỉ hiện dạng text khi mở bằng Markdown viewer. Tạo `REPORT_PREVIEW.md` = bản EN bỏ các dòng fence 4 backtick (giữ nguyên nội dung), rồi chạy trong thư mục report (`cd <REPORT_DIR>`) để render HTML tự chứa ảnh: `pandoc REPORT_PREVIEW.md -f gfm -t html5 -s --embed-resources --resource-path=. -o REPORT_PREVIEW.html`. Tạo thêm bản VI: `REPORT_PREVIEW.vi.md` = bản `REPORT.vi.md` bỏ các dòng fence 4 backtick, rồi `pandoc REPORT_PREVIEW.vi.md -f gfm -t html5 -s --embed-resources --resource-path=. -o REPORT_PREVIEW.vi.html`. `REPORT.md` (fenced) vẫn là bản lưu/đính kèm; `REPORT_PREVIEW.html` là bản người dùng mở để xem ảnh; khi paste lên platform (Intigriti/HackerOne...) dùng nội dung `REPORT_PREVIEW.md` (fence-free) để ảnh render.
- Trả lời ngắn: verdict verify, đường dẫn `REPORT.md`, danh sách ảnh theo bước, điểm cần người dùng xem lại.

## Cấu trúc output
```
C:\Users\Admin\Documents\Bug_bounty\reports\<slug>\
  REPORT.md      (English - bản nộp cho triage; 4 phần, không Phụ lục)
  REPORT.vi.md   (Vietnamese - bản đọc hiểu; 4 phần, không Phụ lục)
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

## Lỗi thường gặp
- `Khong chup duoc man hinh ...` → Windows đang khóa màn hình (lock screen); nhờ người dùng mở khóa rồi chạy lại.
- `send_via_burp`/curl treo quá timeout → Intercept đang bật trong Burp; nhắc người dùng tắt Intercept.
- Burp chưa chạy → `-Action ensure` tự khởi động `BurpSuite.exe` và chờ port 8080.
- curl/requests qua Burp báo `Unsupported HTTP version (2.0)` → verify bằng curl trực tiếp/IAB (không cần Burp); khi viết report, replay các request chính qua Burp bằng browser-use IAB hoặc Playwright (Chromium) qua Burp (hoặc `curl --http1.1 -x ...`) để có evidence + ảnh Repeater.
- Browser-use/IAB không mở được hoặc không có trong session → fallback `burp_browser` với `headless=True`, hoặc báo người dùng; **không** tự mở Chrome/Edge cá nhân hay cửa sổ trình duyệt trên desktop của họ.
- `send_via_burp` báo lỗi SSL/CA (Burp cài lại hoặc đổi cert) → mở `http://burp` bằng browser đã qua proxy, tải cert và ghi đè `scripts\burp-ca.pem`; hoặc dùng `curl -x http://127.0.0.1:8080 -k` để ra verdict rồi gửi lại qua Burp khi chụp ảnh.
- `-Search "<chuỗi>"` không lọc được row → filter HTTP history chỉ tìm URL/host/header, **không tìm body**; đặt một header unique (vd `x-process-id`/`request-id` = UUID) cho request và lọc bằng UUID đó, hoặc chuyển sang `-Find` để tìm/cuộn trong viewer.
- `Burp dang chay nhung port 8080 chua listen` → Burp đang ở màn hình chọn project/chưa Start proxy; chọn Temporary project + Start Burp rồi chạy lại (script không tự mở thêm instance khi Burp đã chạy).
- Ảnh ra desktop trắng / "The handle is invalid" / `Khong dua duoc cua so Burp len foreground` → màn hình đang khoá hoặc cửa sổ khác đang focus; nhờ người dùng mở khoá/bấm vào Burp rồi chạy lại.

## Khi Burp UI automation lệch
`burp_ui.ps1` có 2 profile toạ độ (chọn theo bề rộng cửa sổ): 1936x1048 (đang dùng trên máy này) và 1366x768; các ô Search được tính theo kích thước cửa sổ. Khi layout khác (DPI/theme/cửa sổ/phiên bản Burp khác):
- `-Action click -X <x> -Y <y>` để bấm toạ độ tương đối đúng; `-Action shot` chụp cửa sổ hiện tại.
- Chắc chắn nhất: nhờ người dùng bấm đúng tab/request trong Burp rồi chạy `-Action shot -Out "<file>"`; **không** thay bằng ảnh terminal cho bước Burp làm được.
- Phần còn lại (references, `evidence.py`, `burp_browser.py`, `report_render.py`) không gắn máy/target: copy sang máy khác chỉ cần cài dependencies (mục Môi trường) và tạo lại profile.
- Lưu ý bảng HTTP history: có thể đang sort theo cột khác `#` (vd cột "Par..") → đừng giả định row đầu là mới nhất; luôn lọc bằng header unique rồi chọn `-RowIndex`.

## Tối ưu tốc độ (bài học 2026-12-25)
- **Verify nhanh**: dùng endpoint/body đã có trong finding text/card; chỉ chạy 1 chuỗi tươi; tránh dò lại JS bundle của SPA trừ khi thật sự chưa biết request.
- **Chuỗi có token hết hạn (quote/offer/cart)**: hoàn tất toàn bộ chuỗi trong ≤5 phút; ghi ngay ID vào `report_state.json`; nếu hết hạn thì lấy quote mới rồi chạy lại, không tái sử dụng offer cũ.
- **Mạng chặn/retry**: gom mọi request vào 1 script chạy nền có retry + sleep; tránh để foreground timeout 120s; tuỳ chọn chạy từ VPS/cloud nếu mạng nhà chặn target.
- **Một finding = một session**: tránh 2 session cùng verify/viết report (bản cũ sẽ phải làm lại khi fact đổi).
- **Screenshot**: lên danh sách ảnh trước; batch; header unique + `-Find`; không đọc lại toàn bộ ảnh.
- **Report**: 1 nguồn `report_state.json` + template + `report_render.py`; không sửa tay ID trong 2 bản.

## Tự kiểm skill (sau khi sửa)
Chạy các prompt trong `references/test-prompts.md` (verify-only, review, FAILED, non-XSS, nộp platform, ưu tiên chụp ảnh, Burp-first nhiều biến thể kiểu finding-157, ngoại lệ terminal, báo cáo ngắn gọn không Phụ lục, OAST/exfil Collaborator) trước khi dùng lại cho finding mới.
