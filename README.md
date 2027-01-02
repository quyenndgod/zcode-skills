# zcode-skills

Bộ skill cá nhân cho ZCode, cài một lệnh trên mọi máy và cập nhật bằng `git pull`.

## Skills

| Skill | Mô tả |
|---|---|
| [`browser-extension-pentest`](skills/browser-extension-pentest/SKILL.md) | Pentest browser extension Chrome/Chromium (MV3/MV2, CRX3) theo hướng impact-first: unpack CRX → static scan manifest/messaging → dynamic lab Chrome+CDP → kiểm tra DOM XSS, message, CSP, identity → verify + tổng hợp finding. |
| [`bug-bounty-report-automation`](skills/bug-bounty-report-automation/SKILL.md) | Verify lỗi bug bounty |
| [`description-program`](skills/description-program/SKILL.md) | Tóm tắt nội dung bug bounty program thành description gọn cho tool testing (Artex): scope, out-of-scope, ghi chú truy cập. |
| [`desktop-app-api-pentest`](skills/desktop-app-api-pentest/SKILL.md) | Pentest Windows desktop app (installer black-box) và backend API theo hướng impact-first: static scan → dynamic capture → API test → coverage matrix → verify + tổng hợp evidence. |

## Cách hoạt động

```
~/.zcode/skills-repo/            <- git clone repo này (nguồn duy nhất)
~/.zcode/skills/<skill>          <- junction/symlink trỏ vào skills/<skill> trong repo
```

- Sửa skill = sửa file trong `~/.zcode/skills-repo/skills/...` rồi commit + push.
- Cập nhật trên mọi máy = chạy lại lệnh cài (nó `git pull` rồi giữ nguyên liên kết).

## Cài đặt / Cập nhật

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Hoặc một dòng (không cần clone trước):

```powershell
irm https://raw.githubusercontent.com/quyenndgod/zcode-skills/main/install.ps1 | iex
```

### macOS / Linux

```bash
curl -fsSL https://raw.githubusercontent.com/quyenndgod/zcode-skills/main/install.sh | bash
```

### Cập nhật về sau

Chạy lại đúng lệnh cài ở trên (script tự `git pull --ff-only`), hoặc:

```powershell
git -C "$env:USERPROFILE\.zcode\skills-repo" pull --ff-only
```

```bash
git -C ~/.zcode/skills-repo pull --ff-only
```

Script cài đặt tự sao lưu thư mục skill cũ (nếu có) thành `<tên>.bak-<timestamp>` trước khi tạo liên kết.

## Ghi chú môi trường

- Windows dùng **junction** (`mklink /J`), không cần quyền admin. Linux/macOS dùng symlink.
- Nếu máy có user Windows khác `Admin`, các ví dụ đường dẫn trong `SKILL.md` ghi `C:\Users\Admin\...` — thay bằng `%USERPROFILE%` (PowerShell: `$env:USERPROFILE`).
- `bug-bounty-report-automation` cần: Python 3 (`requests`, `Pillow`, `playwright` + `python -m playwright install chromium`), Burp Suite, và skill `security-report-writer` (không nằm trong repo này).
- `desktop-app-api-pentest` cần: Python 3.10+ (`requests`, `mitmproxy`, `pefile`), 7-Zip (`7z` trong PATH), Node ≥ 22 (cho `cdp.mjs`/`cdp_iframe_eval.mjs`), và `@electron/asar` khi unpack Electron.
- `browser-extension-pentest` cần: Python 3.10+ (stdlib), Node ≥ 22 (cho `cdp.mjs`/`recover_sources.mjs`), Chromium hoặc Chrome for Testing cho lab động (có thể cài bằng `npx playwright install chromium`); `mitmproxy` là tuỳ chọn khi cần bắt traffic.
- `shots/`, `__pycache__/`, `evidence/`, `screenshots/`, `reports/` là artifact khi chạy, không commit (xem `.gitignore`).
