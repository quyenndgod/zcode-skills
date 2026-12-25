"""Helper tao bang chung cho bao cao bug bounty.

Cac ham chinh:
  send_via_burp()        - gui request qua Burp proxy 127.0.0.1:8080, luu raw request/response
  read_http_request()    - doc raw request da luu (evidence/*_request.txt) de dan vao report
  format_http_request()  - tao block raw HTTP/1.1 request tu method/url/headers/body
  annotate()             - ve khung do (hoac nhieu khung) len anh PNG
  shot_element()         - chup viewport Playwright + khung do quanh element (selector hoac box)
  terminal_shot()        - render anh terminal kieu Windows Terminal (cmd + output that) bang Pillow
  Manifest               - quan ly manifest.json: buoc -> file anh -> caption

Dung nhanh:
    import sys; sys.path.insert(0, r"C:\\Users\\Admin\\.zcode\\skills\\bug-bounty-report-automation\\scripts")
    import evidence
    r = evidence.send_via_burp("GET", "https://example.com/?x=1", evidence_dir=out/"evidence", name="01_req")
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import requests
from PIL import Image, ImageDraw, ImageFont

SCRIPTS_DIR = Path(__file__).resolve().parent
BURP_PROXY = "http://127.0.0.1:8080"
BURP_CA = SCRIPTS_DIR / "burp-ca.pem"


# --------------------------------------------------------------------------- #
# Gui request qua Burp
# --------------------------------------------------------------------------- #
def _write_raw(path: Path, text: str):
    """Ghi raw HTTP text giu nguyen CRLF (newline='' tranh Windows doi \\n -> \\r\\n)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def send_via_burp(
    method: str,
    url: str,
    headers: dict | None = None,
    body: str | bytes | None = None,
    evidence_dir: str | Path | None = None,
    name: str = "request",
    timeout: int = 30,
    allow_redirects: bool = False,
):
    """Gui request qua Burp proxy de request xuat hien trong Proxy -> HTTP history.

    Tra ve requests.Response. Neu co evidence_dir: luu <name>_request.txt, <name>_response.txt.
    body dang dict/list duoc serialize JSON va tu them content-type: application/json neu thieu.
    """
    headers = dict(headers or {})
    if isinstance(body, (dict, list)):
        body = json.dumps(body, ensure_ascii=False)
        if not any(k.lower() == "content-type" for k in headers):
            headers["content-type"] = "application/json"
    proxies = {"http": BURP_PROXY, "https": BURP_PROXY}
    r = requests.request(
        method.upper(),
        url,
        headers=headers,
        data=body,
        proxies=proxies,
        verify=str(BURP_CA),
        timeout=timeout,
        allow_redirects=allow_redirects,
    )

    if evidence_dir:
        out = Path(evidence_dir)
        out.mkdir(parents=True, exist_ok=True)
        # Dung raw request tu PreparedRequest (r.request) de gom ca cac header requests tu them
        # (User-Agent, Accept-Encoding, Accept, Connection, Content-Length) -> khop voi HTTP history/Repeater.
        prep = r.request
        u = urlsplit(prep.url)
        path = u.path or "/"
        if u.query:
            path += "?" + u.query
        host = u.netloc
        hdr_lines = []
        for k, v in prep.headers.items():
            if k.lower() == "host":
                host = v
                continue
            hdr_lines.append(f"{k}: {v}")
        lines = [f"{prep.method} {path} HTTP/1.1", f"Host: {host}"] + hdr_lines
        raw_req = "\r\n".join(lines) + "\r\n\r\n"
        sent_body = prep.body
        if sent_body is not None:
            raw_req += sent_body.decode("utf-8", "replace") if isinstance(sent_body, bytes) else str(sent_body)
        _write_raw(out / f"{name}_request.txt", raw_req)

        resp_head = [f"HTTP/1.1 {r.status_code} {r.reason}"]
        for k, v in r.headers.items():
            resp_head.append(f"{k}: {v}")
        raw_resp = "\r\n".join(resp_head) + "\r\n\r\n" + r.text
        _write_raw(out / f"{name}_response.txt", raw_resp)

    return r


def read_http_request(path: str | Path) -> str:
    """Doc raw request da luu (evidence/*_request.txt), chuan hoa CRLF -> LF de dan vao report.

    Dung ham nay (khong dung format_http_request) khi can block HTTP khop tung ky tu voi
    anh Burp: file evidence da gom cac header requests tu them luc gui.
    """
    return Path(path).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def format_http_request(
    method: str,
    url: str,
    headers: dict | None = None,
    body: str | bytes | None = None,
) -> str:
    """Tao block raw HTTP/1.1 request de dan vao report.

    Dung lai method/headers/body cua request that da gui qua Burp (evidence/*_request.txt);
    khong tu them/bot header ngoai Host mac dinh. Luu y: khong co cac header requests tu them
    (User-Agent, Accept-Encoding, Accept, Connection, Content-Length) — de block khop anh Burp,
    dung read_http_request(evidence/*_request.txt) hoac truyen day du header da gui.
    Redact cac gia tri song (JWT/cookie/mat khau) truoc khi dan vao report theo quy tac che du lieu;
    giu du prefix de chung minh.
    """
    headers = dict(headers or {})
    u = urlsplit(url)
    path = u.path or "/"
    if u.query:
        path += "?" + u.query
    lines = [f"{method.upper()} {path} HTTP/1.1"]
    if not any(k.lower() == "host" for k in headers):
        lines.append(f"Host: {u.netloc}")
    for k, v in headers.items():
        lines.append(f"{k}: {v}")
    text = "\r\n".join(lines) + "\r\n\r\n"
    if body is not None:
        text += body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body)
    return text


# --------------------------------------------------------------------------- #
# Anh chup + khung do
# --------------------------------------------------------------------------- #
def annotate(src_png: str | Path, rects, out_png: str | Path | None = None, color=(255, 0, 0), width: int = 5):
    """Ve khung chu nhat len anh. rects: (x, y, w, h) hoac list [(x, y, w, h), ...]."""
    src_png = Path(src_png)
    out_png = Path(out_png) if out_png else src_png
    if isinstance(rects, (tuple, list)) and rects and isinstance(rects[0], (int, float)):
        rects = [rects]
    img = Image.open(src_png).convert("RGB")
    draw = ImageDraw.Draw(img)
    for (x, y, w, h) in rects:
        draw.rectangle([int(x), int(y), int(x + w), int(y + h)], outline=color, width=width)
    img.save(out_png)
    return out_png


def shot_element(
    page,
    out_png: str | Path,
    selector: str | None = None,
    box: dict | None = None,
    padding: int = 10,
    full_page: bool = False,
    color=(255, 0, 0),
    width: int = 5,
    scroll: bool = True,
):
    """Chup viewport cua Playwright page va ve khung do quanh element.

    - selector: CSS/Playwright selector (uu tien).
    - box: dict {"x","y","width","height"} neu da co bounding box.
    Tra ve bounding box da ve (hoac None).
    """
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    bb = box
    if selector is not None:
        loc = page.locator(selector).first
        loc.wait_for(state="visible", timeout=8000)
        if scroll:
            try:
                loc.scroll_into_view_if_needed(timeout=3000)
            except Exception:
                pass
        bb = loc.bounding_box()
    page.screenshot(path=str(out_png), full_page=full_page)
    if bb:
        x = max(0, bb["x"] - padding)
        y = max(0, bb["y"] - padding)
        w = bb["width"] + 2 * padding
        h = bb["height"] + 2 * padding
        annotate(out_png, (x, y, w, h), out_png, color=color, width=width)
    return bb


# --------------------------------------------------------------------------- #
# Anh terminal tu output that cua script
# --------------------------------------------------------------------------- #
# Theme Windows Terminal - Campbell (dark, mac dinh tren Windows 11)
TERM_BG = (12, 12, 12)        # #0C0C0C
TERM_FG = (204, 204, 204)     # #CCCCCC
TERM_CMD = (249, 241, 165)    # #F9F1A5


def _font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\consolab.ttf" if bold else r"C:\Windows\Fonts\consola.ttf",
        r"C:\Windows\Fonts\cour.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap(line: str, max_chars: int):
    if len(line) <= max_chars:
        return [line]
    return [line[i : i + max_chars] for i in range(0, len(line), max_chars)]


def _wrap_segments(segments, max_chars: int):
    """Cat list (text, color) thanh cac dong toi da max_chars ky tu, giu mau tung ky tu."""
    rows: list[list[tuple[str, tuple]]] = []
    cur: list[tuple[str, tuple]] = []
    for text, color in segments:
        for ch in text:
            if len(cur) >= max_chars:
                rows.append(cur)
                cur = []
            cur.append((ch, color))
    if cur:
        rows.append(cur)
    return rows


def _draw_chars(draw, chars, x, y, font):
    """Ve mot dong (list (char, color)) theo tung nhom mau lien nhau."""
    i = 0
    while i < len(chars):
        color = chars[i][1]
        j = i
        while j < len(chars) and chars[j][1] == color:
            j += 1
        text = "".join(ch for ch, _ in chars[i:j])
        draw.text((x, y), text, font=font, fill=color)
        x += font.getlength(text)
        i = j


def terminal_shot(
    cmd: str,
    output_text: str,
    out_png: str | Path,
    cwd: str | None = None,
    width: int = 1200,
    font_size: int = 15,
    max_lines: int = 80,
    title: str | None = None,
):
    """Render anh terminal kieu Windows Terminal (Campbell dark) tu lenh + output that.

    output_text phai lay tu stdout da capture va luu file (khong go tay);
    day la anh render, khong phai screenshot terminal -> caption ghi ro.

    - Khong ve thanh tieu de/header; anh bat dau bang dong prompt that
      ``PS <cwd>> <cmd>`` (ten lenh mau vang nhat, phan con lai mau chu) roi den output.
    - ``title`` bi bo qua (giu lai chi de caller cu khong bi loi).
    """
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    font = _font(font_size)
    line_h = int(font_size * 1.45)
    pad = 18
    cwd = cwd or str(Path.home())
    char_w = font.getlength("M") or font_size * 0.6
    max_chars = max(40, int((width - 2 * pad) / char_w))

    prompt = f"PS {cwd}> "
    cmd_name, sep, cmd_rest = cmd.partition(" ")
    segments = [(prompt, TERM_FG), (cmd_name, TERM_CMD)]
    if sep:
        segments.append((sep + cmd_rest, TERM_FG))
    prompt_rows = _wrap_segments(segments, max_chars)

    out_lines = output_text.replace("\r\n", "\n").split("\n")
    if len(out_lines) > max_lines:
        out_lines = out_lines[:max_lines] + ["..."]
    out_rows = []
    for l in out_lines:
        out_rows.extend(_wrap(l, max_chars))

    height = pad * 2 + (len(prompt_rows) + len(out_rows)) * line_h + 6
    img = Image.new("RGB", (width, height), TERM_BG)
    d = ImageDraw.Draw(img)
    y = pad
    for row in prompt_rows:
        _draw_chars(d, row, pad, y, font)
        y += line_h
    for text in out_rows:
        d.text((pad, y), text, font=font, fill=TERM_FG)
        y += line_h
    img.save(out_png)
    return out_png


# --------------------------------------------------------------------------- #
# Manifest: buoc -> file anh -> caption
# --------------------------------------------------------------------------- #
class Manifest:
    def __init__(self, evidence_dir: str | Path):
        self.dir = Path(evidence_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "manifest.json"
        self.items = []
        if self.path.exists():
            try:
                self.items = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                self.items = []

    def add(self, step: int, file: str, caption: str, kind: str = "browser"):
        """kind: burp | browser | script | oast"""
        item = {"step": step, "file": file.replace("\\", "/"), "caption": caption, "kind": kind}
        self.items = [i for i in self.items if not (i.get("step") == step and i.get("file") == item["file"])]
        self.items.append(item)
        self.items.sort(key=lambda i: (i.get("step", 0), i.get("file", "")))
        self.save()
        return item

    def save(self):
        self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=2), encoding="utf-8")

    def summary(self):
        return "\n".join(f"- Buoc {i['step']} [{i['kind']}]: {i['file']} - {i['caption']}" for i in self.items)


def slugify(text: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower())
    return re.sub(r"-+", "-", text).strip("-") or "evidence"
