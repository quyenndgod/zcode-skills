"""Helper tao bang chung cho bao cao bug bounty.

Cac ham chinh:
  send_via_burp()        - gui request qua Burp proxy 127.0.0.1:8080, luu raw request/response
  read_http_request()    - doc raw request da luu (evidence/*_request.txt) de dan vao report
  format_http_request()  - tao block raw HTTP/1.1 request tu method/url/headers/body
  annotate()             - ve khung do (hoac nhieu khung) len anh PNG (chi khung, khong ve chu)
  crop_shot()            - crop anh Burp lay phan Request + Response (2 pane) lam anh evidence (preset CROP_BOXES)
  check_shot()           - kiem nhanh anh screenshot khong den/trong/tran truoc khi Read
  shot_element()         - chup viewport Playwright + khung do quanh element (selector hoac box)
  Manifest               - quan ly manifest.json: buoc -> file anh -> caption

Anh evidence phai la screenshot that nguyen ban (khong ve/them chu len anh); anh terminal
chup that cua so terminal bang scripts/shot_window.ps1, khong render bang Pillow.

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
from PIL import Image, ImageDraw, ImageStat

SCRIPTS_DIR = Path(__file__).resolve().parent
BURP_PROXY = "http://127.0.0.1:8080"
BURP_CA = SCRIPTS_DIR / "burp-ca.pem"

# Preset crop box cho anh Burp full-res 1936x1048: (x1, y1, x2, y2) — vung 2 pane Request + Response
# (tieu de Request/Response + tab Pretty/Raw/Hex + noi dung + thanh Search duoi cung).
# Do tren Burp Pro 2026.7.3, cua so maximize 1936x1048 (27/12/2026); khong dung cho kich thuoc khac.
CROP_BOXES = {
    "history": (4, 250, 1570, 990),    # HTTP history viewer -> 1566x740
    "repeater": (4, 180, 1570, 968),   # Repeater tab -> 1566x788
}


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
        decoded = (r.headers.get("Content-Encoding") or "").strip().lower() not in ("", "identity")
        for k, v in r.headers.items():
            kl = k.lower()
            if kl == "transfer-encoding":
                continue  # body da duoc requests giai chunk
            if kl == "content-encoding" and decoded:
                continue  # body da duoc requests giai nen -> header phai khop body luu
            if kl == "content-length" and decoded:
                v = str(len(r.text.encode("utf-8")))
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


def crop_shot(src_png: str | Path, box, out_png: str | Path | None = None, min_w: int = 300, min_h: int = 150):
    """Crop anh chup cua so Burp lay phan Request + Response (2 pane) lam anh evidence.

    box = (x1, y1, x2, y2) tinh bang pixel tren anh goc (vd anh full-res 1936x1048),
    HOAC ten preset trong CROP_BOXES: "history" (HTTP history viewer) | "repeater" (tab Repeater).
    Preset chi dung cho anh full-res 1936x1048 (sai kich thuoc -> ValueError, do lai box/truyen tuple).
    Box vuot bien anh hoac vung crop qua nho (< min_w x min_h) -> ValueError (KHONG clamp am tham).
    Vung giu: tieu de Request/Response + thanh tab Pretty/Raw/Hex + noi dung request/response;
    bo bang HTTP history/Repeater tab bar, cot Inspector, status bar.
    Tra ve duong dan file anh da crop (ghi de src neu out_png=None).
    """
    src_png = Path(src_png)
    out_png = Path(out_png) if out_png else src_png
    img = Image.open(src_png)
    w, h = img.size
    if isinstance(box, str):
        key = box.strip().lower()
        if key not in CROP_BOXES:
            raise KeyError(f"crop_shot: khong co preset '{box}' (co: {', '.join(CROP_BOXES)})")
        if (w, h) != (1936, 1048):
            raise ValueError(
                f"crop_shot: preset '{key}' chi dung cho anh 1936x1048 (anh nay {w}x{h}); "
                "chup full-res/maximize cua so Burp hoac truyen tuple (x1,y1,x2,y2)"
            )
        box = CROP_BOXES[key]
    x1, y1, x2, y2 = (int(v) for v in box)
    if x1 < 0 or y1 < 0 or x2 > w or y2 > h:
        raise ValueError(
            f"crop_shot: box {tuple(int(v) for v in box)} vuot bien anh {w}x{h} (khong clamp am tham) — "
            "do lai box hoac dung preset cho dung kich thuoc"
        )
    if x2 - x1 < min_w or y2 - y1 < min_h:
        raise ValueError(
            f"crop_shot: vung crop {x2 - x1}x{y2 - y1} qua nho (min {min_w}x{min_h}) — box sai?"
        )
    img.crop((x1, y1, x2, y2)).save(out_png)
    return out_png


def check_shot(path: str | Path, min_std: float = 8.0, min_bytes: int = 2000):
    """Kiem tra nhanh anh screenshot truoc khi Read: khong den/trong/gan nhu mot mau.

    Tra ve dict {ok, file, bytes, width, height, mean, std, reason}. ok=False khi file qua nho,
    anh gan nhu mot mau (std < min_std), hoac do sang trung binh ~0 (den) / ~255 (trang).
    """
    p = Path(path)
    info = {"ok": False, "file": str(p), "bytes": 0, "width": 0, "height": 0, "mean": None, "std": None, "reason": ""}
    if not p.exists():
        info["reason"] = "file not found"
        return info
    info["bytes"] = p.stat().st_size
    try:
        with Image.open(p) as im:
            info["width"], info["height"] = im.size
            st = ImageStat.Stat(im.convert("L"))
            info["mean"] = round(st.mean[0], 1)
            info["std"] = round(st.stddev[0], 1)
    except Exception as e:
        info["reason"] = f"cannot open image: {e}"
        return info
    if info["bytes"] < min_bytes:
        info["reason"] = f"file too small ({info['bytes']} bytes)"
    elif info["std"] < min_std:
        info["reason"] = f"image nearly uniform (std={info['std']}) - blank/black screenshot?"
    elif info["mean"] < 8:
        info["reason"] = f"image nearly black (mean={info['mean']})"
    elif info["mean"] > 253:
        info["reason"] = f"image nearly white (mean={info['mean']})"
    else:
        info["ok"] = True
    return info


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
        """kind: burp | browser | terminal | oast (legacy alias: script)"""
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
