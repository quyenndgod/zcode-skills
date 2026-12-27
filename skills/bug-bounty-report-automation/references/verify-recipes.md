# Verify Recipes — proof tối thiểu theo loại lỗi (Bước 0)

Mục tiêu: chứng minh lỗi **còn tồn tại** bằng ít request nhất, ưu tiên read-only/no-op; ghi lại facts để viết report (không cần ảnh ở bước này).

## Nguyên tắc chung
- Dùng payload marker ngắn, an toàn trước (`window.__xss=1`, `document.title='XSS'`); chỉ dùng payload đầy đủ (lấy JWT/PII) khi cần chứng minh impact.
- **XSS: CONFIRMED = marker JS thực thi trong browser** (browser-use IAB, kiểm `window.__xss`/title) — reflection thô nguyên văn chỉ là candidate; nếu chưa chạy được browser thì cần context HTML + CSP cho phép + xác nhận thực thi ở Bước 0b.
- **Bước 0 chỉ cần verdict:** ưu tiên curl/requests trực tiếp (nhanh, tiết kiệm token), không bắt buộc qua Burp; có thể dùng `evidence.send_via_burp(...)` nếu tiện hoặc script ngắn để kiểm nhiều biến thể; verify-only dừng ở curl. Luật Burp-first khi làm report (gửi request chính qua Burp ở cuối Bước 1, lấy request/ID từ chính lần gửi Burp, không lấy stdout script): xem SKILL "Luật cứng" + Bước 0b/Bước 1.
- Cần JS/UI → ưu tiên browser-use in-app browser (skill `browser-use:control-browser`, `mcp__node_repl__js`; kiểm marker JS bằng `evaluate`, trạng thái DOM/UI bằng `domSnapshot()`). Fallback Playwright headless qua `burp_browser` + `page.evaluate` khi IAB không khả dụng hoặc cần HTTP history ghi chuỗi tự chạy; không mở Chrome/Edge cá nhân của người dùng.
- Ghi facts: method, URL, headers chính, payload, status, độ dài, snippet khớp, timestamp, account/member, file `evidence/stepN_*_request.txt`/`*_response.txt` tương ứng.
- Hạn chế trigger OTP/email code: mỗi lần gửi OTP có thể bị IdP rate-limit (trang lỗi chung kiểu `VIEW_GENERIC_ERROR_PAGE`) — gom các bước cần OTP vào 1 lượt, không retry dồn; nếu bị chặn thì chờ (chi tiết `evidence-guide.md` mục "Chuỗi nhiều bước").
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

## Chain impact cao nhất (Bước 0b)
Sau khi `CONFIRMED` tối thiểu, đọc lại Impact mà finding mô tả rồi tái hiện **chain cao nhất** có thể chứng minh an toàn trên tài khoản self-owned (throwaway), ví dụ theo thứ tự tăng dần:
- XSS → đọc credential (JWT/token trả trong response).
  - Nếu impact là đánh cắp token: chứng minh exfil tới listener attacker kiểm soát (Burp Collaborator; fallback interactsh/webhook.site/self-host — xem `references/oast-collaborator.md`) trước khi replay, lưu callback làm bằng chứng (`kind: oast`); nếu chỉ claim đọc trong browser là đủ thì ghi rõ local read là đủ.
  - Replay chỉ với token/credential lấy được (header/cookie tùy target) từ client độc lập (khác UA, không cookie trình duyệt).
- Replay → đọc dữ liệu nhạy cảm (hồ sơ/PII, voucher code, đơn hàng...).
- Nếu được → thử ghi (PATCH field) → chiếm quyền: đổi email sang hộp thư attacker kiểm soát (Guerrilla Mail/webhook inbox) → gọi chức năng forgot-password của target → mở reset link → gọi endpoint đặt mật khẩu mới → login bằng email + mật khẩu mới → xác nhận định danh nạn nhân (vd `member_unique`).

Ghi facts từng bước (request, status, response snippet, member, thời điểm) để đưa vào Impact + Reproduce; bước verify/khám phá chain có thể dùng curl/requests/script. Khi làm report, các request chính (1-3 bước) gửi qua Burp (`send_via_burp`, `evidence/stepN_<slug>_request.txt`) ở cuối Bước 1 để lấy evidence, rồi chụp ảnh Burp (crop phần Request + Response) ở Bước 2; không lấy stdout của một script chạy nhiều request làm bằng chứng report. Script chỉ dùng để sinh giá trị (JWT/token/payload/URL).
- **Chain stateful (POST tạo quote/cart/order...)**: nếu replay request chính qua Burp sinh ID/state mới thì dùng chính ID/state của lần Burp đó — cập nhật `report_state.json` và chạy lại các bước sau — không trộn ID của lần verify curl với ID trong ảnh Burp; chuỗi zero-click/stateful có thể chạy bằng Fallback Playwright qua Burp để HTTP history ghi đúng chuỗi tự chạy.
- **Khôi phục trạng thái**: thay đổi trạng thái chỉ trên tài khoản throwaway tự sở hữu; mọi thay đổi (kể cả chain dở dang/lỗi giữa chừng) phải khôi phục nguyên trạng (email, mật khẩu) rồi kiểm tra lại login/session xác nhận đã khôi phục trước khi kết thúc. Đây là bước nội bộ — không ghi vào report; chưa khôi phục được thì báo người dùng trong câu trả lời cuối.
- Chain bị chặn một phần → ghi rõ đã chứng minh tới đâu, không suy diễn phần chưa chạy; không tuyên bố "chiếm quyền" nếu chưa login được bằng credential mới.
- Nếu finding chỉ là lỗi đọc/hiển thị không có chain leo thang: impact cao nhất = dữ liệu nhạy cảm đọc được bằng credential replay (kèm số lượng/loại dữ liệu thực tế).
