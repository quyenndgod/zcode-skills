#!/usr/bin/env python
"""Preflight truoc luot chup anh Burp (Bước 2) — kiem tra nhanh moi truong + backup screenshots.

Kiem tra: Burp process, proxy 127.0.0.1:8080, Burp MCP 127.0.0.1:9876, CA burp-ca.pem (con han),
cua so Burp 1936x1048 (cho crop preset), RAM con trong (tranh OOM), va backup screenshots/ neu co.

Dung:
    python preflight.py <REPORT_DIR>              # kiem tra + backup screenshots/ (neu co)
    python preflight.py <REPORT_DIR> --no-backup
    python preflight.py                           # chi kiem tra moi truong

Exit code: 0 = khong co FAIL (co the co WARN), 1 = co FAIL.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import shutil
import socket
import ssl
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
CA_FILE = SCRIPTS / "burp-ca.pem"
BURP_PROXY = ("127.0.0.1", 8080)
BURP_MCP = ("127.0.0.1", 9876)
EXPECTED_WINDOW = (1936, 1048)

RESULTS: list[tuple[str, str]] = []   # (level, message)


def add(level: str, msg: str):
    RESULTS.append((level, msg))
    print(f"[{level}] {msg}")


def tcp_open(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def burp_process() -> dict | None:
    """Get-Process BurpSuite -> {Id, Path, MainWindowTitle, MainWindowHandle} hoac None."""
    ps = (
        "$p = Get-Process BurpSuite -ErrorAction SilentlyContinue | "
        "Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1; "
        "if ($p) { $p | Select-Object Id,Path,MainWindowTitle,MainWindowHandle | ConvertTo-Json -Compress }"
    )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=25,
        ).stdout.strip()
        if not out:
            return None
        import json
        return json.loads(out)
    except Exception:
        return None


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def window_size(hwnd: int) -> tuple[int, int] | None:
    try:
        r = _RECT()
        if not ctypes.windll.user32.GetWindowRect(ctypes.c_void_p(int(hwnd)), ctypes.byref(r)):
            return None
        return r.right - r.left, r.bottom - r.top
    except Exception:
        return None


class _MEMSTAT(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def ram_gb() -> tuple[float, float] | None:
    try:
        m = _MEMSTAT()
        m.dwLength = ctypes.sizeof(_MEMSTAT)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return m.ullTotalPhys / 2**30, m.ullAvailPhys / 2**30
    except Exception:
        return None


def ca_expiry() -> tuple[bool, str]:
    """Tra ve (ok, message). Khong decode duoc cert -> ok=True voi WARN message."""
    if not CA_FILE.exists() or CA_FILE.stat().st_size < 200:
        return False, f"thieu CA: {CA_FILE} (mo http://burp qua browser -> tai cert -> ghi de burp-ca.pem)"
    try:
        info = ssl._ssl._test_decode_cert(str(CA_FILE))
        not_after = info.get("notAfter", "")
        # vd 'Sep 17 12:00:00 2027 GMT'
        try:
            exp = dt.datetime.strptime(not_after.replace(" GMT", ""), "%b %d %H:%M:%S %Y")
            now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
            days = (exp - now).days
            if days < 0:
                return False, f"CA het han {exp:%Y-%m-%d} ({-days} ngay) -> tai lai cert tu http://burp"
            return True, f"CA ok, het han {exp:%Y-%m-%d} (con {days} ngay)"
        except Exception:
            return True, f"CA ok (notAfter={not_after})"
    except Exception as e:
        return True, f"CA file ton tai nhung khong doc duoc cert ({e}); kiem tra thu cong neu SSL loi"


def mcp_check() -> tuple[bool, str]:
    try:
        sys.path.insert(0, str(SCRIPTS))
        from burp_capture import McpHttp  # cung thu muc scripts/
        try:
            c = McpHttp(timeout=10)
            return True, f"MCP ok ({c.server}) @ 127.0.0.1:9876"
        except Exception as e:
            return False, f"MCP {BURP_MCP[0]}:{BURP_MCP[1]} loi initialize: {e}"
    except Exception as e:
        return False, f"khong import duoc burp_capture.McpHttp: {e}"


def backup_screenshots(report_dir: Path) -> str | None:
    src = report_dir / "screenshots"
    if not src.is_dir():
        return None
    files = [p for p in src.iterdir() if p.is_file()]
    if not files:
        return None
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = report_dir / f"screenshots_backup_{ts}"
    shutil.copytree(src, dest)
    return f"backup {len(files)} file -> {dest}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Preflight truoc luot chup anh Burp (Bước 2)")
    ap.add_argument("report_dir", nargs="?", default="", help="thu muc report (tuy chon; de backup screenshots/)")
    ap.add_argument("--no-backup", action="store_true", help="khong backup screenshots/")
    args = ap.parse_args()

    report_dir = Path(args.report_dir).resolve() if args.report_dir else None

    # 1. Burp process
    proc = burp_process()
    if proc:
        add("OK", f"Burp process: PID {proc.get('Id')} {proc.get('Path','')}")
    else:
        add("FAIL", "khong thay cua so BurpSuite dang chay — mo Burp (Temporary project + Start Burp)")

    # 2. Proxy 8080
    if tcp_open(*BURP_PROXY):
        add("OK", "Burp proxy 127.0.0.1:8080 listening")
    else:
        add("FAIL", "port 8080 khong listen (Burp chua Start proxy / chua chon project)")
    # 3. MCP 9876
    if tcp_open(*BURP_MCP):
        ok, msg = mcp_check()
        add("OK" if ok else "WARN", msg + ("" if ok else " (tuy chon: chi can khi dung MCP precheck)"))
    else:
        add("WARN", "port 9876 khong listen (Burp MCP Server chua bat — tuy chon, chi can cho MCP precheck)")

    # 4. CA
    ok, msg = ca_expiry()
    add("OK" if ok else "WARN", msg)

    # 5. Window size
    if proc and proc.get("MainWindowHandle"):
        sz = window_size(proc["MainWindowHandle"])
        if sz:
            if sz == EXPECTED_WINDOW:
                add("OK", f"cua so Burp {sz[0]}x{sz[1]} (khop crop preset history/repeater)")
            else:
                add("WARN", f"cua so Burp {sz[0]}x{sz[1]} != 1936x1048 — crop preset se raise; maximize cua so hoac do box khac")

    # 6. RAM
    rg = ram_gb()
    if rg:
        total, avail = rg
        if avail < 2.0:
            add("WARN", f"RAM con {avail:.1f} GB / {total:.1f} GB — thap (de OOM); dong bot cua so/Chrome truoc khi chup")
        else:
            add("OK", f"RAM con {avail:.1f} GB / {total:.1f} GB")

    # 7. Backup screenshots
    if report_dir is not None:
        if not report_dir.is_dir():
            add("FAIL", f"report_dir khong ton tai: {report_dir}")
        else:
            add("OK", f"report_dir: {report_dir}")
            if not args.no_backup:
                msg = backup_screenshots(report_dir)
                if msg:
                    add("OK", msg)
                else:
                    add("OK", "khong co screenshots/ de backup (bo qua)")
            else:
                add("OK", "bo qua backup screenshots (--no-backup)")

    fails = sum(1 for lv, _ in RESULTS if lv == "FAIL")
    warns = sum(1 for lv, _ in RESULTS if lv == "WARN")
    print(f"\npreflight: {'FAIL ' + str(fails) if fails else 'OK'} ({warns} warning)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
