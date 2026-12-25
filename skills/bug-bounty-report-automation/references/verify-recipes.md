# Verify Recipes — proof tối thiểu theo loại lỗi (Bước 0)

Mục tiêu: chứng minh lỗi **còn tồn tại** bằng ít request nhất, ưu tiên read-only/no-op; ghi lại facts để viết report (không cần ảnh ở bước này).

## Nguyên tắc chung
- Dùng payload marker ngắn, an toàn trước (`window.__xss=1`, `document.title='XSS'`); chỉ dùng payload đầy đủ (lấy JWT/PII) khi cần chứng minh impact.
- **XSS: CONFIRMED = marker JS thực thi trong browser** (browser-use IAB, kiểm `window.__xss`/title) — reflection thô nguyên văn chỉ là candidate; nếu chưa chạy được browser thì cần context HTML + CSP cho phép + xác nhận thực thi ở Bước 0b.
- **Bước 0 chỉ cần verdict:** ưu tiên curl/requests trực tiếp (nhanh, tiết kiệm token), không bắt buộc qua Burp; có thể dùng `evidence.send_via_burp(...)` nếu tiện hoặc script ngắn để kiểm nhiều biến thể. Khi chuyển sang viết report, các request chính (1-3 bước) được gửi qua Burp (`send_via_burp`) ở cuối Bước 1 để lưu `evidence/stepN_*_request.txt` + lên HTTP history, rồi chụp ảnh Repeater/HTTP history ở Bước 2; report dùng request và ID từ chính lần Burp này (stateful chain: xem SKILL Bước 0b), không lấy stdout của script. Verify-only dừng ở curl, không cần Burp.
- Verify chain có thể dùng curl/script; khi làm report, các request chính (1-3 bước) được gửi riêng qua Burp (`send_via_burp`, tên `stepN_<slug>`) để lấy evidence + ảnh cho bước cần ảnh; không gom nhiều request vào một script rồi lấy stdout làm bằng chứng report. Script chỉ dùng để sinh giá trị (JWT/token/payload/URL).
- Cần JS/UI → ưu tiên browser-use in-app browser (skill `browser-use:control-browser`, `mcp__node_repl__js`; kiểm marker JS bằng `evaluate`, trạng thái DOM/UI bằng `domSnapshot()`). Fallback Playwright headless qua `burp_browser` + `page.evaluate` khi IAB không khả dụng hoặc cần HTTP history ghi chuỗi tự chạy; không mở Chrome/Edge cá nhân của người dùng.
- Ghi facts: method, URL, headers chính, payload, status, độ dài, snippet khớp, timestamp, account/member, file `evidence/stepN_*_request.txt`/`*_response.txt` tương ứng.
- Exfil/OAST: dùng Burp Collaborator theo `references/oast-collaborator.md` (fallback interactsh/webhook.site/self-host nếu chương trình cấm OAST/domain ngoài hoặc Collaborator bị chặn); dữ liệu từ tài khoản test của mình được exfil thoải mái, dữ liệu người dùng khác chỉ chứng minh tối thiểu; callback = bằng chứng exfil, replay token = bằng chứng impact.
- Nếu PoC gốc fail (vd carrier 404): thử sink trực tiếp với marker, thử tham số/carrier thay thế trong finding, rồi mới kết luận `FAILED`.
- Kết luận:
  - `CONFIRMED` — proof tái hiện được.
  - `FAILED` — sink không còn lỗi; dừng, báo expected vs observed.
  - `BLOCKED` — thiếu session/account/Burp/mạng; dừng, báo thiếu gì, không kết luận bug đã fix.

## Bảng recipe
| Loại | Proof tối thiểu | CONFIRMED khi | FAILED khi |
|---|---|---|---|
| Reflected XSS | Gửi marker `"><img src=x onerror=window.__xss=1>` (hoặc theo context) tới endpoint/param, mở URL/trang chứa reflection bằng browser-use IAB | Marker JS chạy trong browser (`window.__xss=1`/title đổi); reflection thô nguyên văn chỉ là candidate | Marker bị encode/biến mất; JS không chạy (CSP/sanitize); 404/403/401 |
| Stored XSS | Gửi payload lưu; mở trang/API hiển thị bằng browser-use IAB | Browser: marker JS chạy trên trang hiển thị (response chứa payload nguyên văn chỉ là bước đầu) | Không thấy payload sau khi lưu / bị sanitize / JS không chạy |
| Zero-click XSS | Mở carrier URL bằng browser-use in-app browser, không click; kiểm `window.__marker`/title; xem request nội bộ tương ứng (vd `/api/...`; cần ảnh Burp chuỗi tự chạy thì dùng fallback Playwright headless qua Burp — replay `send_via_burp` chỉ chứng minh endpoint, không chứng minh zero-click) | Marker JS chạy + request nội bộ xuất hiện | Không có request/marker; carrier 404 |
| IDOR / BAC | Gọi object/API bằng session A và B (hoặc không auth) | 200 + dữ liệu chủ thể khác / vượt quyền | 403/404 hoặc chỉ dữ liệu của chính mình |
| Missing auth | Gọi API không cookie | 200 + dữ liệu | 401/403/redirect login |
| Open redirect | Gọi endpoint với URL ngoài | 3xx Location trỏ domain ngoài | Không redirect hoặc bị chặn |
| SSRF / OAST | Gửi URL callback tới Burp Collaborator (subdomain unique; xem `references/oast-collaborator.md`) hoặc fallback interactsh/webhook.site/self-host | Có interaction/callback chứa URL/payload | Không có interaction |
| XSS exfil token/PII | Payload XSS gửi dữ liệu tới Collaborator (Image GET; kiểm CSP `img-src`/`connect-src`) rồi replay token | Callback interaction chứa token/dữ liệu; replay token còn sống | Không có callback hoặc dữ liệu rỗng |
| Token/JWT replay | Gọi API bằng token lấy được từ client khác | 200 + dữ liệu thành viên | 401 |
| Cấu hình (headers, Swagger, .git...) | GET đường dẫn/tài nguyên | 200 + nội dung nhạy cảm | 404/403 |
| CSRF | Gửi request state-changing từ trang attacker (self-owned) không kèm/không đúng CSRF token | Server vẫn thực hiện thay đổi trạng thái | 400/403 hoặc yêu cầu token hợp lệ |
| SQL Injection | So sánh cặp payload boolean (`' AND '1'='1` vs `' AND '1'='2`) hoặc time-based (`SLEEP(5)`) tại tham số nghi ngờ | Response khác nhau theo điều kiện / thời gian trễ đúng mức | Kết quả giống nhau hoặc bị escape |
| CORS | Gửi `Origin: https://attacker.example` tới API trả dữ liệu nhạy cảm | `Access-Control-Allow-Origin` phản chiếu Origin + `Access-Control-Allow-Credentials: true` | Không phản chiếu / không credentials |
| Path Traversal | `../../etc/passwd` hoặc `..%2f..%2f` tại tham số đường dẫn/tên file | 200 + nội dung file ngoài phạm vi | 400/403/404, path bị normalize |
| File Upload | Upload file test (self-owned) sai extension/content-type | File được lưu và truy cập được | Bị từ chối theo whitelist |
| Race Condition | Gửi song song nhiều request dùng cùng resource một lần (self-owned) | Nhiều hơn 1 request thành công | Chỉ 1 request thành công |

Bảng trên phủ các loại thường gặp; gặp loại khác (host header injection, subdomain takeover...) → tự viết proof tối thiểu theo nguyên tắc chung (read-only/no-op, self-owned, marker an toàn).

## Mẫu ghi facts (đưa vào report ở Bước 1)
```
verdict: CONFIRMED | FAILED | BLOCKED
endpoint: GET /api/<endpoint>?<param>=<payload>
status: 200 (2971 bytes)
evidence_snippet: <a href="/<path>/...?<param>="><img src=x onerror=window.__xss=1>" ...>
account: <member/role>
note: ...
```
