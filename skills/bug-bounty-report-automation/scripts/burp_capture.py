#!/usr/bin/env python
"""Chay luot chup anh Burp theo spec (Bước 2): MCP precheck -> raw -> crop -> check_shot -> approve.

Spec JSON (dat canh report, vd evidence/capture_spec.json) = list task:
[
  {"step": 2, "out": "screenshots/buoc-2-burp-xss.png",
   "filter": "exemption?dependent_id=b4d11440", "row": 1,
   "find": "X-Amz-Expires=30", "pane": "response"}
]
- filter = URL/path hoac Host substring — o Search HTTP history khop URL/path + Host, KHONG khop
  header khac/body (da kiem 27/12/2026: Host `gw.webinar.ru` khop 59 row). Giong plan cua burp_ui.ps1.
- row: vi tri trong danh sach da loc, sort cot `#` TANG DAN (cu nhat truoc = thu tu MCP history) (1..N);
  bo trong neu MCP thay dung 1 row khop. burp_ui chon row bang keyboard (sort # asc -> wheel top ->
  click dong dau -> Down row-1) nen row>3 (bang chi hien ~3 dong) van chon dung.
- find/pane: tuy chon (vd find="Location", pane="response" de Burp cuon toi field chung minh).
- source: "history" (mac dinh) | "repeater" (request idempotent — burp_ui -Action repeater se Send).
- crop: preset "history"/"repeater" (mac dinh theo source), null (khong crop), hoac [x1,y1,x2,y2].

Trang thai tung anh (evidence/capture_state.json):
  pending -> captured (raw o evidence/raw/<stem>_raw.png) -> cropped (crop o evidence/crops/<stem>.png,
  check_shot OK) -> verified (da Read-verify; --approve copy sang screenshots/<out>).
Anh cuoi chi nam trong screenshots/ sau khi da duyet. Raw giu lai de crop lai khong can chup lai.

Lenh:
  python burp_capture.py <spec.json>              # chup + crop ANH DAU TIEN (gate Read-verify) roi dung
  python burp_capture.py <spec.json> --approve 1  # danh dau task #1 da Read-verify -> copy ra screenshots/
  python burp_capture.py <spec.json>              # chay lai: lam cac task con lai (task da captured/cropped khong chup lai)
  python burp_capture.py <spec.json> --recrop     # crop lai tu raw (khong chup lai; xoa anh cu neu co)
  python burp_capture.py <spec.json> --run-all    # lam het cac task chua verified (bo gate anh dau)
  python burp_capture.py <spec.json> --list       # chi hoi MCP cac row khop filter, khong chup
  python burp_capture.py <spec.json> --no-mcp     # bo qua precheck MCP
  python burp_capture.py <spec.json> --force      # xoa state + raw/crop/out cua cac task -> lam lai tu dau
  python burp_capture.py <spec.json> --after-first-verify   # alias cu (bo gate; state machine tu biet)
  python burp_capture.py <spec.json> --approve 1 --ocr-allow-missing  # duyet khi OCR bao thieu (Read-verify la quyet dinh cuoi)

MCP precheck (Burp MCP 127.0.0.1:9876): chi chay tren cac task can chup (pending) — dem row khop
URL/path+Host (giong UI Search), loi neu 0 row / row > so khop, in method/status tung row,
canh bao neu find khong thay trong ~5.000 ky tu dau cua item. MCP history cu->moi = sort cot # tang dan.
`--approve` bi chan khi OCR bao thieu token bat buoc (ocr_ok=False) tru khi co `--ocr-allow-missing`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import evidence  # noqa: E402
import ocr_check  # noqa: E402

OCR_CFG = {"enabled": True, "strict": False, "exe": None, "notified": False}

BURP_UI = SCRIPTS / "burp_ui.ps1"
MCP_URL = "http://127.0.0.1:9876/mcp"
POWERSHELL = "powershell"


# --------------------------------------------------------------------------- #
# MCP client (streamable HTTP, JSON-RPC) — du cho get_proxy_http_history_regex
# --------------------------------------------------------------------------- #
class McpHttp:
    def __init__(self, url: str = MCP_URL, timeout: int = 30):
        import requests
        self.url = url
        self.timeout = timeout
        self._session = requests.Session()
        self._id = 0
        self._headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        r = self._session.post(
            url, headers=self._headers,
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-03-26", "capabilities": {},
                "clientInfo": {"name": "burp-capture", "version": "0.2"}}},
            timeout=timeout,
        )
        r.raise_for_status()
        sid = r.headers.get("mcp-session-id")
        if sid:
            self._headers["mcp-session-id"] = sid
        self._session.post(
            url, headers=self._headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"}, timeout=timeout,
        )
        info = (r.json().get("result") or {}).get("serverInfo") or {}
        self.server = f"{info.get('name', 'burp')} {info.get('version', '')}".strip()

    def call_tool(self, name: str, arguments: dict) -> tuple[list[str], bool]:
        self._id += 1
        r = self._session.post(
            self.url, headers=self._headers,
            json={"jsonrpc": "2.0", "id": self._id, "method": "tools/call",
                  "params": {"name": name, "arguments": arguments}},
            timeout=self.timeout,
        )
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise RuntimeError(f"MCP {name}: {data['error']}")
        res = data.get("result") or {}
        texts = [c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"]
        return texts, bool(res.get("isError"))


def _history_items(mcp: McpHttp, filt: str, max_items: int = 200, page: int = 20) -> list[dict]:
    """get_proxy_http_history_regex voi filter literal (\\Q..\\E). Tra list {request, response, notes}."""
    rx = "\\Q" + filt.replace("\\E", "\\E\\\\E\\Q") + "\\E"
    items: list[dict] = []
    offset = 0
    while len(items) < max_items:
        texts, is_err = mcp.call_tool(
            "get_proxy_http_history_regex", {"regex": rx, "count": page, "offset": offset}
        )
        if is_err:
            raise RuntimeError("MCP error: " + " ".join(texts)[:300])
        got = 0
        end = False
        for t in texts:
            t = (t or "").strip()
            if not t:
                continue
            if "Reached end of items" in t:
                end = True
                continue
            # 1 block text co the chua nhieu item JSON lien nhau, ngan bang "\n\n" (JSON escape \n\n = ky tu backslash)
            for chunk in t.split("\n\n"):
                chunk = chunk.strip()
                if not chunk.startswith("{"):
                    continue
                try:
                    items.append(json.loads(chunk))
                    got += 1
                except Exception:
                    continue
        if end or got == 0:
            break
        offset += got
    return items


def _req_line(item: dict) -> tuple[str, str, str]:
    req = (item.get("request") or "").splitlines()
    resp = (item.get("response") or "").splitlines()
    first = req[0].strip() if req else "?"
    parts = first.split(" ")
    method = parts[0] if parts else "?"
    path = parts[1] if len(parts) > 1 else ""
    status = resp[0].strip() if resp else ""
    return method, path, status


def _ui_match(item: dict, filt: str) -> bool:
    """O Search HTTP history (Burp 2026.7.3) khop URL/path + Host; khong khop header khac/body.

    Da kiem 27/12/2026: filter host `gw.webinar.ru` khop 59 row (cac path khac nhau) -> UI Search co khop Host.
    """
    lines = (item.get("request") or "").splitlines()
    if not lines:
        return False
    f = filt.lower()
    if f in lines[0].lower():
        return True
    for ln in lines[1:40]:
        if ln.lower().startswith("host:"):
            return f in ln.split(":", 1)[1].strip().lower()
    return False


def _precheck_task(mcp: McpHttp, task: dict) -> list[str]:
    """In row khop filter; tra list loi (row vuot / 0 row / find khong thay)."""
    problems: list[str] = []
    filt = task.get("filter", "")
    if not filt:
        return ["thieu filter"]
    items = _history_items(mcp, filt)
    # Ui Search (o Search HTTP history) khop URL/path + Host -> loc lai giong UI de dem row
    ui_hits = [it for it in items if _ui_match(it, filt)]
    src = ui_hits
    label = f"filter={filt!r} -> {len(src)} row khop URL/path+host"
    if len(items) != len(src):
        label += f" (MCP regex khop ca body/header: {len(items)} item, UI chi {len(src)} row)"
    print(f"  [mcp] {label} (MCP cu->moi = sort cot # tang dan; burp_ui chon row bang keyboard)")
    if not src:
        problems.append(
            f"filter khong khop row nao trong HTTP history (UI Search chi khop URL/path + Host, "
            f"khong khop body/header khac): {filt!r}"
        )
        return problems
    for i, it in enumerate(src, 1):
        m, p, s = _req_line(it)
        print(f"      #{i}: {m} {p[:120]} -> {s}")
    if len(src) > 1:
        print("      -> filter khop nhieu row: burp_ui chon row bang keyboard (sort # asc -> wheel top -> Down row-1)")
    row = task.get("row")
    if row is None:
        if len(src) == 1:
            task["row"] = 1
            print("      -> 1 row khop: dung row=1")
        else:
            problems.append(
                f"filter khop {len(src)} row — dat 'row' trong spec "
                "(row = vi tri trong danh sach da loc, sort cot `#` tang dan / cu nhat truoc)"
            )
    else:
        try:
            row_i = int(row)
        except Exception:
            problems.append(f"row khong hop le: {row!r}")
            return problems
        if row_i < 1 or row_i > len(src):
            problems.append(
                f"row={row_i} nhung chi co {len(src)} row khop filter — sua filter hoac row"
            )
    find = task.get("find") or ""
    if find:
        blob = "\n".join((it.get("request") or "") + "\n" + (it.get("response") or "") for it in src)
        if find not in blob:
            print(f"      [warn] find {find!r} khong co trong ~5k dau cua {len(src)} row khop (co the nam duoi phan cuon / trong row khac)")
    # luu expect cho OCR pre-check: method/path/status cua row du kien
    try:
        pick = src[int(task.get("row") or 1) - 1]
    except Exception:
        pick = src[0]
    m, p, s = _req_line(pick)
    mc = re.search(r"\b(\d{3})\b", s or "")
    task["_expect"] = {"method": m, "path": p, "status_code": mc.group(1) if mc else ""}
    return problems


# --------------------------------------------------------------------------- #
# Spec + state (pending -> captured -> cropped -> verified)
# --------------------------------------------------------------------------- #
def _key(t: dict) -> str:
    return t["out"].replace("\\", "/")


def _load_tasks(spec_path: Path) -> tuple[list[dict], Path]:
    spec_dir = spec_path.resolve().parent
    raw = json.loads(spec_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise SystemExit("spec JSON phai la list cac task")
    tasks: list[dict] = []
    for i, t in enumerate(raw, 1):
        if not isinstance(t, dict) or not t.get("out") or not t.get("filter"):
            raise SystemExit(f"task #{i} thieu 'out' hoac 'filter'")
        tt = dict(t)
        tt["_idx"] = i
        tt["_out"] = (spec_dir / t["out"]).resolve()
        stem = tt["_out"].stem
        tt["_raw"] = (spec_dir / "evidence" / "raw" / f"{stem}_raw.png").resolve()
        tt["_crop"] = (spec_dir / "evidence" / "crops" / f"{stem}.png").resolve()
        tt.setdefault("source", "history")
        tt.setdefault("pane", "response")
        tasks.append(tt)
    stems = [t["_out"].stem for t in tasks]
    if len(set(stems)) != len(stems):
        raise SystemExit("ten file out bi trung stem — doi ten (raw/crop dat theo stem)")
    return tasks, spec_dir


def _state_path(spec_dir: Path) -> Path:
    return spec_dir / "evidence" / "capture_state.json"


def _load_state(spec_dir: Path) -> dict:
    p = _state_path(spec_dir)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("items"), dict):
            return d
    except Exception:
        pass
    return {"version": 1, "items": {}}


def _save_state(spec_dir: Path, state: dict):
    p = _state_path(spec_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _entry(state: dict, t: dict) -> dict:
    return state["items"].get(_key(t), {}) or {}


def _set_state(state: dict, spec_dir: Path, t: dict, **kw):
    e = state["items"].setdefault(_key(t), {})
    e["out"] = _key(t)
    e["raw"] = str(t["_raw"].relative_to(spec_dir)).replace("\\", "/")
    e["crop"] = str(t["_crop"].relative_to(spec_dir)).replace("\\", "/")
    e.update(kw)
    e["updated"] = _now()
    _save_state(spec_dir, state)
    return e


def _remove(path: Path):
    try:
        if path.exists():
            path.unlink()
    except Exception:
        pass


def _effective(t: dict, state: dict) -> str:
    """Trang thai thuc te tinh ca file ton tai: pending|captured|cropped|verified|unknown."""
    e = _entry(state, t)
    st = e.get("status", "")
    out_ok, crop_ok, raw_ok = t["_out"].exists(), t["_crop"].exists(), t["_raw"].exists()
    if st == "verified" and out_ok:
        return "verified"
    if st in ("verified", "cropped") and crop_ok:
        return "cropped"
    if raw_ok:
        return "captured"
    if st == "" and out_ok:
        return "unknown"   # file cu khong co state -> khong tu dong tin/ghi de
    return "pending"


def _ocr_tokens(t: dict, state: dict) -> tuple[list[str], list[str]]:
    """Token OCR: required = Request, Response, method, path base; optional = status code, find anchor."""
    e = _entry(state, t)
    exp = t.get("_expect") or {}
    method = exp.get("method") or e.get("expect_method", "")
    path = exp.get("path") or e.get("expect_path", "")
    code = exp.get("status_code") or e.get("expect_status", "")
    required = ["Request", "Response"]
    if method:
        required.append(method)
    base = (path or "").split("?")[0].strip()
    if base and base != "/":
        required.append(base)
    else:
        f = (t.get("filter") or "").split("?")[0].strip()
        if f.startswith("/") and len(f) > 1:
            required.append(f)
    optional = []
    if code:
        optional.append(code)
    if t.get("find"):
        optional.append(str(t["find"]))
    required = list(dict.fromkeys([x for x in required if x]))
    optional = list(dict.fromkeys([x for x in optional if x]))
    return required, optional


def _do_crop(t: dict, state: dict, spec_dir: Path) -> list[str]:
    """raw -> crop staging -> check_shot -> OCR pre-check (Tesseract neu co); set state cropped."""
    if not t["_raw"].exists():
        return [f"task #{t['_idx']} ({t['out']}): khong co raw {t['_raw']} — chup truoc"]
    crop = t.get("crop", "default")
    if crop == "default":
        crop = "history" if t.get("source", "history") == "history" else "repeater"
    t["_crop"].parent.mkdir(parents=True, exist_ok=True)
    _remove(t["_crop"])
    t0 = time.time()
    try:
        if crop in (None, False, "none", "off", ""):
            shutil.copyfile(t["_raw"], t["_crop"])
        else:
            evidence.crop_shot(t["_raw"], crop, t["_crop"])
    except Exception as e:
        msg = f"task #{t['_idx']} ({t['out']}): crop loi: {e}"
        _set_state(state, spec_dir, t, error=msg, error_step="crop")
        return [msg]
    ms = int((time.time() - t0) * 1000)
    info = evidence.check_shot(t["_crop"])
    if not info["ok"]:
        msg = f"task #{t['_idx']} ({t['out']}): check_shot FAIL: {info['reason']}"
        _set_state(state, spec_dir, t, error=msg, error_step="check", crop_ms=ms)
        return [msg]

    # OCR pre-check (bo sung, KHONG thay Read-verify / khong auto-approve)
    osc = {"ocr_ok": None, "ocr_missing": "", "ocr_optional_missing": "", "ocr_ms": None}
    if OCR_CFG["enabled"]:
        exe = OCR_CFG.get("exe")
        if exe is None:
            exe = ocr_check.find_tesseract() or ""
            OCR_CFG["exe"] = exe
        if exe:
            req, opt = _ocr_tokens(t, state)
            rec = ocr_check.check_crop(t["_crop"], req, opt, exe=exe)
            osc = {
                "ocr_ok": bool(rec.get("ok")),
                "ocr_missing": ",".join(rec.get("missing_required", [])),
                "ocr_optional_missing": ",".join(rec.get("missing_optional", [])),
                "ocr_ms": rec.get("ms"),
            }
            if rec.get("ok"):
                line = f"  [ocr] #{t['_idx']}: OK ({rec.get('ms')} ms)"
                if rec.get("missing_optional"):
                    line += f" — optional thieu: {rec['missing_optional']}"
                print(line)
            else:
                print(f"  [ocr] #{t['_idx']}: THIEU bat buoc {rec.get('missing_required')} "
                      f"(optional thieu: {rec.get('missing_optional')}) {rec.get('error', '')}".rstrip())
        elif not OCR_CFG.get("notified"):
            print("  [ocr] khong thay tesseract.exe — bo qua OCR pre-check (cai: winget install UB-Mannheim.TesseractOCR)")
            OCR_CFG["notified"] = True

    if OCR_CFG["enabled"] and OCR_CFG["strict"] and osc["ocr_ok"] is False:
        msg = f"task #{t['_idx']} ({t['out']}): OCR thieu bat buoc: {osc['ocr_missing']}"
        _set_state(state, spec_dir, t, status="cropped", error=msg, error_step="ocr", crop_ms=ms, **osc)
        return [msg]

    _set_state(state, spec_dir, t, status="cropped", error="", error_step="", crop_ms=ms, **osc)
    print(f"  [cropped] #{t['_idx']} {t['out']}: {info['width']}x{info['height']} {info['bytes']}B ({ms} ms)")
    return []


def _parse_selector(tasks: list[dict], sel: str) -> list[dict]:
    s = sel.strip()
    hits = []
    for t in tasks:
        if s.isdigit() and int(s) == t["_idx"]:
            hits.append(t);
        elif s.replace("\\", "/") == _key(t):
            hits.append(t)
        elif s == Path(_key(t)).name:
            hits.append(t)
        elif s == t["_out"].stem:
            hits.append(t)
    return hits


def _approve(tasks: list[dict], state: dict, spec_dir: Path, selector: str,
             allow_ocr_missing: bool = False) -> int:
    rc = 0
    for s in [x.strip() for x in selector.split(",") if x.strip()]:
        hits = _parse_selector(tasks, s)
        if not hits:
            print(f"[approve] khong tim thay task khop '{s}'")
            rc = 1
            continue
        for t in hits:
            eff = _effective(t, state)
            if eff != "cropped":
                print(f"[approve] task #{t['_idx']} dang o trang thai '{eff}' (can 'cropped' — Read-verify roi moi approve); bo qua")
                rc = 1
                continue
            e = _entry(state, t)
            if e.get("ocr_ok") is False and not allow_ocr_missing:
                print(f"[approve] task #{t['_idx']} bi chan: OCR thieu token bat buoc "
                      f"({e.get('ocr_missing')}) — anh co the sai dong/sai crop; Read-verify lai, "
                      f"neu chac chan dung thi chay lai voi --ocr-allow-missing")
                rc = 1
                continue
            if e.get("ocr_ok") is False:
                print(f"[approve] --ocr-allow-missing #{t['_idx']}: OCR thieu "
                      f"({e.get('ocr_missing')}) — Read-verify la quyet dinh cuoi")
            t["_out"].parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(t["_crop"], t["_out"])
            _set_state(state, spec_dir, t, status="verified", error="", error_step="")
            print(f"[verified] #{t['_idx']} -> {t['out']}")
    return rc


# --------------------------------------------------------------------------- #
# Capture (ghi raw) + crop ngay theo tung anh
# --------------------------------------------------------------------------- #
def _capture_history(tasks: list[dict], spec_dir: Path, state: dict) -> list[str]:
    errors: list[str] = []
    for t in tasks:
        t["_raw"].parent.mkdir(parents=True, exist_ok=True)
    plan = [{
        "filter": t["filter"], "row": int(t.get("row") or 1), "find": t.get("find", ""),
        "pane": t.get("pane", "response"), "out": str(t["_raw"]),
    } for t in tasks]
    plan_path = spec_dir / "evidence" / "_capture_plan.json"
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    cmd = [POWERSHELL, "-ExecutionPolicy", "Bypass", "-File", str(BURP_UI),
           "-Action", "batch", "-PlanFile", str(plan_path)]
    print(">> burp_ui batch:", len(plan), "task -> raw evidence/raw/")
    t_start = time.time()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace")
    remaining = list(tasks)
    stopped = ""
    for line in proc.stdout:
        line_s = (line or "").strip()
        if not line_s:
            continue
        print("   " + line_s)
        matched = None
        for t in remaining:
            if str(t["_raw"]) in line_s or t["_raw"].name in line_s:
                matched = t
                break
        if matched is None:
            continue
        remaining.remove(matched)
        _set_state(state, spec_dir, matched, status="captured", capture_ms=int((time.time() - t_start) * 1000),
                   error="", error_step="")
        errs = _do_crop(matched, state, spec_dir)
        if errs:
            errors += errs
            stopped = f"dung batch ngay sau loi o task #{matched['_idx']} (giu cac anh da dat)"
            try:
                proc.kill()
            except Exception:
                pass
            break
    try:
        rc = proc.wait(timeout=30)
    except Exception:
        proc.kill()
        rc = -1
    stderr = ""
    try:
        stderr = (proc.stderr.read() or "").strip()
    except Exception:
        pass
    if remaining and not stopped:
        msg = f"burp_ui batch dung som (exit {rc}) — chua chup: {[t['_out'].name for t in remaining]}"
        if stderr:
            msg += f" — {stderr[-400:]}"
        errors.append(msg)
    elif rc not in (0, -1, 1) and not errors and not stopped:
        errors.append(f"burp_ui batch exit {rc}: {stderr[-400:]}")
    return errors


def _capture_repeater(tasks: list[dict], spec_dir: Path, state: dict) -> list[str]:
    errors: list[str] = []
    for t in tasks:
        t["_raw"].parent.mkdir(parents=True, exist_ok=True)
        cmd = [POWERSHELL, "-ExecutionPolicy", "Bypass", "-File", str(BURP_UI),
               "-Action", "repeater", "-Search", t["filter"],
               "-RowIndex", str(int(t.get("row") or 1)), "-Out", str(t["_raw"])]
        if t.get("find"):
            cmd += ["-Find", t["find"], "-Pane", t.get("pane", "response")]
        print(">> burp_ui repeater:", t["filter"])
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        out = (p.stdout or "").strip()
        if out:
            print("   " + out.replace("\n", "\n   "))
        if p.returncode != 0:
            err = (p.stderr or "").strip()[-500:]
            msg = f"task #{t['_idx']}: burp_ui repeater loi (exit {p.returncode}): {err}"
            _set_state(state, spec_dir, t, error=msg, error_step="capture")
            errors.append(msg)
            continue
        _set_state(state, spec_dir, t, status="captured", capture_ms=int((time.time() - t0) * 1000),
                   error="", error_step="")
        errors += _do_crop(t, state, spec_dir)
    return errors


def _print_summary(tasks: list[dict], state: dict):
    print("\nSUMMARY (evidence/capture_state.json):")
    for t in tasks:
        eff = _effective(t, state)
        e = _entry(state, t)
        d = []
        if e.get("capture_ms"):
            d.append(f"capture {e['capture_ms']}ms")
        if e.get("crop_ms"):
            d.append(f"crop {e['crop_ms']}ms")
        if e.get("ocr_ok") is True:
            d.append(f"OCR ok {e.get('ocr_ms', '')}ms")
        elif e.get("ocr_ok") is False:
            d.append(f"OCR-THIEU:{e.get('ocr_missing') or '?'}")
        extra = f" | ERROR: {e.get('error')}" if e.get("error") else ""
        print(f"  #{t['_idx']} [{eff}] {t['out']}" + (f" ({', '.join(d)})" if d else "") + extra)


def main() -> int:
    ap = argparse.ArgumentParser(description="Chay luot chup anh Burp theo spec JSON (Bước 2)")
    ap.add_argument("spec", help="spec JSON (list task: out, filter, row?, find?, pane?, source?, crop?)")
    ap.add_argument("--list", action="store_true", help="chi hoi MCP cac row khop filter + method/status, khong chup")
    ap.add_argument("--no-mcp", action="store_true", help="bo qua precheck MCP")
    ap.add_argument("--run-all", action="store_true", help="lam het cac task chua verified (bo gate Read-verify anh dau)")
    ap.add_argument("--after-first-verify", action="store_true", help="(alias cu) bo gate — state machine tu biet")
    ap.add_argument("--force", action="store_true", help="xoa state + raw/crop/out cua cac task -> lam lai tu dau")
    ap.add_argument("--approve", default="", help="danh dau da Read-verify: so (1) / ten file / out path; nhieu: 1,2")
    ap.add_argument("--recrop", action="store_true", help="crop lai tu raw (khong chup lai; xoa anh cu neu co)")
    ap.add_argument("--no-ocr", action="store_true", help="tat OCR pre-check (Tesseract) sau crop")
    ap.add_argument("--ocr-strict", action="store_true", help="OCR thieu token bat buoc -> coi nhu loi (dung batch)")
    ap.add_argument("--ocr-allow-missing", action="store_true",
                    help="cho --approve khi OCR bao thieu (sau khi da Read-verify; mac dinh bi chan)")
    args = ap.parse_args()

    OCR_CFG["enabled"] = not args.no_ocr
    OCR_CFG["strict"] = args.ocr_strict

    spec_path = Path(args.spec)
    tasks, spec_dir = _load_tasks(spec_path)
    state = _load_state(spec_dir)
    print(f"spec: {len(tasks)} task ({spec_dir})")

    if args.approve:
        return _approve(tasks, state, spec_dir, args.approve, allow_ocr_missing=args.ocr_allow_missing)

    if args.force:
        for t in tasks:
            _remove(t["_raw"])
            _remove(t["_crop"])
            _remove(t["_out"])
            state["items"].pop(_key(t), None)
        _save_state(spec_dir, state)
        print("--force: da xoa state + raw/crop/out cac task — lam lai tu dau")

    eff = {_key(t): _effective(t, state) for t in tasks}

    # ---- --list: MCP precheck toan bo, khong chup ----
    if args.list:
        if args.no_mcp:
            print("--list can MCP (dung --no-mcp thi thoi)")
            return 1
        try:
            mcp = McpHttp()
            print(f"MCP: {mcp.server}")
        except Exception as e:
            print(f"[warn] MCP khong ket noi duoc: {e}")
            return 1
        probs: list[str] = []
        for t in tasks:
            print(f"task #{t['_idx']}: {t['out']} (status={eff[_key(t)]})")
            probs += [f"task #{t['_idx']}: {p}" for p in _precheck_task(mcp, t)]
        if probs:
            print("\n[LOI] precheck:")
            for p in probs:
                print("  -", p)
            return 2
        return 0

    # ---- --recrop: crop lai tu raw, khong chup ----
    if args.recrop:
        errors: list[str] = []
        done = 0
        for t in tasks:
            if not t["_raw"].exists():
                print(f"  [skip] #{t['_idx']} chua co raw — chup truoc")
                continue
            _remove(t["_out"])   # khong de anh cu (co the chua dung crop moi) trong screenshots/
            errs = _do_crop(t, state, spec_dir)
            errors += errs
            if not errs:
                done += 1
                print(f"  -> da crop lai #{t['_idx']}; Read-verify roi: --approve {t['_idx']}")
        _print_summary(tasks, state)
        if errors:
            print("\n[LOI]:")
            for e in errors:
                print("  -", e)
            return 1
        print(f"\nDONE recrop: {done} task (khong chup lai).")
        return 0

    # ---- chon scope ----
    verified_n = sum(1 for v in eff.values() if v == "verified")
    gate = (not args.run_all) and (not args.after_first_verify) and verified_n == 0 and len(tasks) > 1
    if gate:
        first = next((t for t in tasks if eff[_key(t)] != "verified"), tasks[0])
        scope = [first]
    else:
        scope = [t for t in tasks if eff[_key(t)] != "verified"]

    if not scope:
        print("tat ca task da verified — khong con gi de lam.")
        _print_summary(tasks, state)
        return 0

    # precheck MCP chi tren cac task can chup (pending) trong scope
    capture_tasks = [t for t in scope if eff[_key(t)] == "pending"]
    if capture_tasks and not args.no_mcp:
        mcp = None
        try:
            mcp = McpHttp()
            print(f"MCP: {mcp.server}")
        except Exception as e:
            print(f"[warn] MCP khong ket noi duoc: {e} (bo qua precheck — khong biet so row khop)")
        if mcp is not None:
            probs: list[str] = []
            for t in capture_tasks:
                print(f"precheck task #{t['_idx']}: {t['out']}")
                probs += [f"task #{t['_idx']}: {p}" for p in _precheck_task(mcp, t)]
                if t.get("_expect"):
                    _set_state(state, spec_dir, t,
                               expect_method=t["_expect"].get("method", ""),
                               expect_path=t["_expect"].get("path", ""),
                               expect_status=t["_expect"].get("status_code", ""))
            if probs:
                print("\n[LOI] precheck:")
                for p in probs:
                    print("  -", p)
                return 2

    for t in scope:
        if eff[_key(t)] == "unknown":
            print(f"  [warn] #{t['_idx']} {t['out']} da ton tai nhung khong co state — bo qua "
                  "(xoa file hoac --force de chup lai)")

    # ---- capture pending tasks ----
    pending = [t for t in scope if eff[_key(t)] == "pending"]
    resume_tasks = [t for t in scope if eff[_key(t)] == "captured"]   # co raw tu lan truoc (vd crop loi)
    hist = [t for t in pending if t["source"] == "history"]
    rep = [t for t in pending if t["source"] == "repeater"]
    errors = []
    if hist:
        errors += _capture_history(hist, spec_dir, state)
    if rep and not errors:
        errors += _capture_repeater(rep, spec_dir, state)

    # ---- resume: task da captured tu lan truoc (vd crop loi) -> crop lai, khong chup lai ----
    for t in resume_tasks:
        if t["_raw"].exists():
            print(f"  [resume] #{t['_idx']} {t['out']}: da co raw -> crop + check")
            errors += _do_crop(t, state, spec_dir)

    _print_summary(tasks, state)

    if errors:
        print("\n[LOI]:")
        for e in errors:
            print("  -", e)
        print("  -> sua loi roi chay lai cung lenh; task da captured/cropped se khong chup lai.")
        return 1

    if gate:
        first = scope[0]
        print(f"\nGATE: anh dau tien da crop: {first['_crop']} (task #{first['_idx']})")
        print("  -> Read-verify (method/path/status/anchor + field chung minh). Dung thi chay:")
        print(f'     python burp_capture.py "{spec_path}" --approve {first["_idx"]}')
        print(f'     python burp_capture.py "{spec_path}"      # tiep cac task con lai')
    else:
        print(f"\nDONE: da xu ly {len(scope)} task trong luot nay — Read-verify roi --approve <so/ten> "
              "de copy anh vao screenshots/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
