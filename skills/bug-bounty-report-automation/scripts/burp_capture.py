#!/usr/bin/env python
"""Chay luot chup anh Burp theo spec (Bước 2): MCP precheck -> burp_ui.ps1 batch -> crop preset -> check_shot.

Spec JSON (dat canh report, vd evidence/capture_spec.json) = list task:
[
  {"step": 2, "out": "screenshots/buoc-2-burp-xss.png",
   "filter": "exemption?dependent_id=b4d11440", "row": 1,
   "find": "X-Amz-Expires=30", "pane": "response"}
]
- filter = URL/path substring unique (o Search HTTP history chi khop URL/path), giong plan cua burp_ui.ps1.
- row: thu tu dong sau khi loc (1..N); bo trong neu MCP thay dung 1 row khop.
- find/pane: tuy chon (vd find="Location", pane="response" de Burp cuon toi field chung minh).
- source: "history" (mac dinh) | "repeater" (request idempotent — burp_ui -Action repeater se Send).
- crop: preset "history"/"repeater" (mac dinh theo source), null (khong crop), hoac [x1,y1,x2,y2].

Lenh:
  python burp_capture.py <spec.json>              # >1 task: lam ANH DAU TIEN roi dung (gate Read-verify)
  python burp_capture.py <spec.json> --after-first-verify   # sau khi da Read-verify anh dau -> lam phan con lai
  python burp_capture.py <spec.json> --run-all    # lam tat ca (1 task / chup lai sau khi sua)
  python burp_capture.py <spec.json> --list       # chi hoi MCP: cac row khop filter + method/status, khong chup
  python burp_capture.py <spec.json> --no-mcp     # bo qua precheck MCP
  python burp_capture.py <spec.json> --force      # cho phep ghi de file out da ton tai

MCP precheck (Burp MCP 127.0.0.1:9876): dem row khop filter (row > so khop -> loi vi -RowIndex vuot
so dong hien thi se click truot im lang), in method/path/status tung row, canh bao neu find khong thay
trong ~5.000 ky tu dau cua item. MCP history cu->moi; UI sau khi loc sort theo cot # (click de doi chieu).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import evidence  # noqa: E402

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
                "clientInfo": {"name": "burp-capture", "version": "0.1"}}},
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


def _precheck_task(mcp: McpHttp, task: dict) -> list[str]:
    """In row khop filter; tra list loi (row vuot / 0 row / find khong thay)."""
    problems: list[str] = []
    filt = task.get("filter", "")
    if not filt:
        return ["thieu filter"]
    items = _history_items(mcp, filt)
    # Ui Search (o Search HTTP history) chi khop URL/path -> loc lai theo request line de dem giong UI
    ui_hits = [it for it in items if filt in _req_line(it)[1]]
    if ui_hits:
        src = ui_hits
    else:
        src = items
    label = f"filter={filt!r} -> {len(src)} row khop URL/path"
    if len(items) != len(src):
        label += f" (raw MCP {len(items)} — regex khop ca body)"
    print(f"  [mcp] {label} (MCP cu->moi; UI sort theo cot #)")
    for i, it in enumerate(src, 1):
        m, p, s = _req_line(it)
        print(f"      #{i}: {m} {p[:120]} -> {s}")
    if not src:
        problems.append(f"filter khong khop row nao trong HTTP history: {filt!r}")
        return problems
    row = task.get("row")
    if row is None:
        if len(src) == 1:
            task["row"] = 1
            print("      -> 1 row khop: dung row=1")
        else:
            problems.append(f"filter khop {len(src)} row — dat 'row' trong spec (thu tu trong bang sau khi loc)")
    else:
        try:
            row_i = int(row)
        except Exception:
            problems.append(f"row khong hop le: {row!r}")
            return problems
        if row_i < 1 or row_i > len(src):
            problems.append(
                f"row={row_i} nhung chi co {len(src)} row khop — -RowIndex vuot qua so dong hien thi "
                "(<=3 dong) se click truot im lang; loc filter unique hon hoac sua row"
            )
    find = task.get("find") or ""
    if find:
        blob = "\n".join((it.get("request") or "") + "\n" + (it.get("response") or "") for it in src)
        if find not in blob:
            print(f"      [warn] find {find!r} khong co trong ~5k dau cua {len(src)} row khop (co the nam duoi phan cuon / trong row khac)")
    return problems


# --------------------------------------------------------------------------- #
# Chay capture
# --------------------------------------------------------------------------- #
def _load_tasks(spec_path: Path) -> tuple[list[dict], Path]:
    spec_dir = spec_path.resolve().parent
    raw = json.loads(spec_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise SystemExit("spec JSON phai la list cac task")
    tasks = []
    for i, t in enumerate(raw, 1):
        if not isinstance(t, dict) or not t.get("out") or not t.get("filter"):
            raise SystemExit(f"task #{i} thieu 'out' hoac 'filter'")
        tt = dict(t)
        tt["_out"] = (spec_dir / t["out"]).resolve()
        tt.setdefault("source", "history")
        tt.setdefault("pane", "response")
        tasks.append(tt)
    return tasks, spec_dir


def _run_history_batch(tasks: list[dict], spec_dir: Path) -> list[str]:
    errors: list[str] = []
    plan = [{
        "filter": t["filter"],
        "row": int(t.get("row") or 1),
        "find": t.get("find", ""),
        "pane": t.get("pane", "response"),
        "out": str(t["_out"]),
    } for t in tasks]
    plan_path = spec_dir / "evidence" / "_capture_plan.json"
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    cmd = [POWERSHELL, "-ExecutionPolicy", "Bypass", "-File", str(BURP_UI),
           "-Action", "batch", "-PlanFile", str(plan_path)]
    print(">> burp_ui batch:", plan_path.name, f"({len(plan)} task)")
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1200)
    out = (p.stdout or "").strip()
    if out:
        print(out)
    if p.returncode != 0:
        err = (p.stderr or "").strip()[-2000:]
        errors.append(f"burp_ui.ps1 batch loi (exit {p.returncode}): {err}")
    return errors


def _run_repeater(task: dict) -> list[str]:
    errors: list[str] = []
    cmd = [POWERSHELL, "-ExecutionPolicy", "Bypass", "-File", str(BURP_UI),
           "-Action", "repeater", "-Search", task["filter"],
           "-RowIndex", str(int(task.get("row") or 1)), "-Out", str(task["_out"])]
    if task.get("find"):
        cmd += ["-Find", task["find"], "-Pane", task.get("pane", "response")]
    print(">> burp_ui repeater:", task["filter"])
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    out = (p.stdout or "").strip()
    if out:
        print(out)
    if p.returncode != 0:
        err = (p.stderr or "").strip()[-2000:]
        errors.append(f"burp_ui.ps1 repeater loi (exit {p.returncode}): {err}")
    return errors


def _crop_and_check(task: dict) -> list[str]:
    errors: list[str] = []
    out = task["_out"]
    if not out.exists():
        return [f"khong co file anh out: {out}"]
    crop = task.get("crop", "default")
    if crop == "default":
        crop = "history" if task.get("source", "history") == "history" else "repeater"
    if crop not in (None, False, "none", "off", ""):
        try:
            evidence.crop_shot(out, crop, out)
        except Exception as e:
            errors.append(f"crop loi ({out.name}): {e}")
    info = evidence.check_shot(out)
    level = "OK" if info["ok"] else "FAIL"
    extra = "" if info["ok"] else f" — {info['reason']}"
    print(f"  [{level}] {out.name}: {info['width']}x{info['height']} {info['bytes']} bytes{extra}")
    if not info["ok"]:
        errors.append(f"check_shot FAIL: {out.name}: {info['reason']}")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Chay luot chup anh Burp theo spec JSON (Bước 2)")
    ap.add_argument("spec", help="spec JSON (list task: out, filter, row?, find?, pane?, source?, crop?)")
    ap.add_argument("--list", action="store_true", help="chi hoi MCP cac row khop filter + method/status, khong chup")
    ap.add_argument("--no-mcp", action="store_true", help="bo qua precheck MCP")
    ap.add_argument("--run-all", action="store_true", help="lam tat ca task (bo gate Read-verify anh dau)")
    ap.add_argument("--after-first-verify", action="store_true", help="da Read-verify anh dau -> lam cac task con lai")
    ap.add_argument("--force", action="store_true", help="cho phep ghi de file out da ton tai")
    args = ap.parse_args()

    spec_path = Path(args.spec)
    tasks, spec_dir = _load_tasks(spec_path)
    print(f"spec: {len(tasks)} task ({spec_dir})")

    # ---- MCP precheck ----
    mcp = None
    if not args.no_mcp:
        try:
            mcp = McpHttp()
            print(f"MCP: {mcp.server}")
        except Exception as e:
            print(f"[warn] MCP khong ket noi duoc: {e} (bo qua precheck — canh bao: khong biet so row khop)")
            if args.list:
                print("--list can MCP; kiem tra Burp MCP Server (tab MCP, port 9876)")
                return 1
    problems_all: list[str] = []
    for i, t in enumerate(tasks, 1):
        print(f"task #{i}: {t['out']} (source={t['source']}, row={t.get('row')})")
        if mcp is not None:
            problems_all += [f"task #{i}: {p}" for p in _precheck_task(mcp, t)]
    if problems_all:
        print("\n[LOI] precheck:")
        for p in problems_all:
            print("  -", p)
        return 2
    if args.list:
        return 0

    # ---- chon task chay ----
    gate = False
    if args.after_first_verify:
        run_tasks = tasks[1:]
    elif args.run_all or len(tasks) == 1:
        run_tasks = tasks
    else:
        run_tasks = tasks[:1]
        gate = True

    skipped: list[dict] = []
    to_run: list[dict] = []
    for t in run_tasks:
        if t["_out"].exists() and not args.force:
            print(f"  [skip] da co anh: {t['_out'].name} (dung --force de ghi de — tranh ghi de anh da dat)")
            skipped.append(t)
            continue
        to_run.append(t)
    if not to_run:
        print("khong co task nao can chay.")
        return 0

    errors: list[str] = []
    hist = [t for t in to_run if t["source"] == "history"]
    rep = [t for t in to_run if t["source"] == "repeater"]
    if hist:
        errors += _run_history_batch(hist, spec_dir)
    for t in rep:
        errors += _run_repeater(t)
    for t in to_run:
        errors += _crop_and_check(t)

    if errors:
        print("\n[LOI]:")
        for e in errors:
            print("  -", e)
        return 1

    if gate:
        first = tasks[0]
        print(f"\nGATE: anh dau tien san sang: {first['_out']}")
        print("  -> Read-verify anh nay (method/path/status/anchor + field chung minh).")
        print(f'     Dung thi chay tiep: python burp_capture.py "{spec_path}" --after-first-verify')
    else:
        print(f"\nDONE: {len(to_run)} anh da chup + crop + check_shot (nho Read-verify tung anh).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
