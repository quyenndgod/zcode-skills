# Burp UI automation & chụp ảnh Burp

Chi tiết thao tác `burp_ui.ps1` và chụp ảnh evidence từ Burp Suite. Luật chung (ảnh nguyên bản không chữ, Burp-first, không Repeater Send cho request stateful) ở `SKILL.md` "Luật cứng" + Bước 2.

## Công cụ
- `burp_ui.ps1` (trong `scripts/`): điều khiển cửa sổ Burp + chụp ảnh — action `ensure`, `focus`, `history`, `repeater`, `batch`, `wheel`, `shot`, `click`, `rclick`.
- Tuỳ chọn: `-Search` (filter HTTP history: chỉ URL/host/header, **KHÔNG tìm body**), `-RowIndex` (dòng thứ n sau khi lọc), `-Find "<anchor>"` + `-Pane request|response` (gõ anchor vào ô Search của viewer → Burp highlight + cuộn tới dòng evidence), `-PlanFile` cho `batch`, `-Out <file.png>`.
- Script tự chọn profile toạ độ theo bề rộng cửa sổ: 1936x1048 (đang dùng trên máy này) và 1366x768; các ô Search tính theo kích thước cửa sổ.
- Lệnh đầy đủ: `powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\burp_ui.ps1" -Action ...`

## Header unique làm filter key (cho ảnh HTTP history)
Filter HTTP history chỉ tìm URL/host/header — body KHÔNG được tính. Mỗi request cần chụp nên có một giá trị unique trong header:
- GraphQL: thêm `x-process-id: <uuid>` (header thật của web client).
- API shop: đã có `request-id`/`correlation-id` — dùng chính UUID đó.
- Dùng UUID/substring JWT trong `Authorization` làm `-Search` để lọc còn đúng 1 row. Đừng dựa vào thứ tự row hay chuỗi trong body.
- Nhiều request cùng path/khác JWT hoặc body: đặt header unique rồi `-Search` theo giá trị đó — **không** dùng path chung hay chuỗi trong body; kiểm ảnh đúng row, đúng JWT/body.
- Cùng một request có thể có row trùng (verify + script gọi 2 lần) — kiểm tra request trong ảnh có đúng cái cần chụp không.

## Vị trí evidence trong viewer
Không cuộn tay từng nấc. Dùng `-Find "<anchor>"` (vd `dossierUUID`, `GA_2_KL`, `requiresPurchase`) + `-Pane response|request` — script gõ anchor vào ô Search dưới đáy viewer, Burp highlight và tự cuộn tới match đầu tiên, rồi chụp. Chọn anchor là dòng quyết định (field/giá trị cụ thể), không chọn từ chung.
Nếu `-Find` không cuộn tới đúng chỗ (layout lạ): cuộn response pane bằng `burp_ui.ps1 -Action wheel -X 1000 -Y 800 -Delta -450 -Out "<file>"` rồi `-Action shot -Out "<file>"`.

## Batch nhiều ảnh trong 1 lần
Viết `plan.json` = danh sách `{"filter": "<uuid>", "row": 1, "find": "<anchor>", "pane": "response", "out": "<file>.png"}` rồi chạy:
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.zcode\skills\bug-bounty-report-automation\scripts\burp_ui.ps1" -Action batch -PlanFile plan.json
```
— 1 process PowerShell, 1 lần focus, không khởi động lại cho từng ảnh.

## Lệnh mẫu
- Đảm bảo Burp chạy: `burp_ui.ps1 -Action ensure`
- Chụp HTTP history: `burp_ui.ps1 -Action history -Search "<uuid trong header unique>" -RowIndex 1 -Find "<anchor>" -Pane response -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-history.png"` (filter theo header unique; `-Find` tự cuộn tới dòng evidence).
- Kiểu Repeater (chỉ request idempotent): `burp_ui.ps1 -Action repeater -Search "<uuid trong header unique>" -Out "<REPORT_DIR>\screenshots\buoc-<N>-burp-repeater.png"`.
- Nhiều ảnh: `-Action batch -PlanFile plan.json` (mỗi task: filter/row/find/pane/out).
- Request chưa có trong HTTP history: gửi qua Burp (`send_via_burp` hoặc `curl -x http://127.0.0.1:8080 -k`) — nếu cần chụp nhiều request, gửi request cần chụp sau cùng.
- Ảnh HTTP history dùng cho chuỗi tự chạy/đối chứng (vd zero-click page load → API → callback) hoặc liệt kê biến thể phụ; ảnh Repeater dùng cho bước chính chứng minh lỗi.

## Xử lý tình huống
- Burp lệch tab/không thấy request → nhờ người dùng bấm đúng request trong Burp rồi chạy `-Action shot -Out "<file>"`.
- Trong lúc script chạy, chuột bị điều khiển — nhắc người dùng không dùng chuột.
- Ảnh Burp phải đúng cửa sổ Burp: sau khi chụp, Read ảnh để xác nhận; nếu ảnh là cửa sổ khác (người dùng chuyển cửa sổ giữa lúc script chạy) → chạy `-Action focus` rồi chụp lại.
- `-Search` phải là chuỗi unique trong URL/host/header (không dùng chuỗi match nhiều row; không dựa vào body).

## Khi Burp UI automation lệch
- `burp_ui.ps1` có 2 profile toạ độ (chọn theo bề rộng cửa sổ): 1936x1048 (đang dùng trên máy này) và 1366x768; các ô Search được tính theo kích thước cửa sổ. Khi layout khác (DPI/theme/cửa sổ/phiên bản Burp khác):
  - `-Action click -X <x> -Y <y>` để bấm toạ độ tương đối đúng; `-Action shot` chụp cửa sổ hiện tại.
  - Chắc chắn nhất: nhờ người dùng bấm đúng tab/request trong Burp rồi chạy `-Action shot -Out "<file>"`; **không** thay bằng ảnh terminal cho bước Burp làm được.
- Phần còn lại (references, `evidence.py`, `burp_browser.py`, `report_render.py`, `shot_window.ps1`) không gắn máy/target: copy sang máy khác chỉ cần cài dependencies (mục Môi trường trong SKILL) và tạo lại profile.
- Lưu ý bảng HTTP history: có thể đang sort theo cột khác `#` (vd cột "Par..") → đừng giả định row đầu là mới nhất; luôn lọc bằng header unique rồi chọn `-RowIndex`.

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
- `shot_window.ps1` báo `no window matching title ...` → mở đúng cửa sổ rồi truyền `-ProcessName WindowsTerminal` (hoặc `-Hwnd`); tiêu đề Windows Terminal là tiêu đề tab đang active nên đừng dùng `-TitleLike "Windows Terminal"`; nhớ không vẽ thêm chữ lên ảnh sau khi chụp.
