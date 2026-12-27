#!/usr/bin/env python
"""OCR pre-check (Tesseract) cho anh evidence Burp — kiem tra nhanh noi dung sau crop.

Kiem tra: anh crop co tieu de 2 pane ("Request"/"Response") + cac token bang chung
(method, path base, status code, anchor) khong. CHI la pre-check bo sung:
  - KHONG thay Read-verify (van Read 1 lan + --approve).
  - KHONG auto-approve; OCR doc thieu/khong chac -> anh van o "cho duyet" (cropped).
  - burp_capture.py --approve bi chan khi ocr_ok=False (tru khi them --ocr-allow-missing), Read-verify la quyet dinh cuoi.
  - Goi y: required = titles + method + path base; optional = status code + anchor.

Cai Tesseract tren Windows: `winget install UB-Mannheim.TesseractOCR`
  -> C:\\Program Files\\Tesseract-OCR\\tesseract.exe (tu tim), hoac dat env TESSERACT_EXE.

CLI:
  python ocr_check.py <png> --tokens request,response,GET,oauth2auth [--optional 302] [--json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

DEFAULT_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
ALT_TESSERACT = r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"


def find_tesseract() -> str | None:
    """Tim tesseract.exe: env TESSERACT_EXE -> PATH -> duong dan cai mac dinh."""
    env = os.environ.get("TESSERACT_EXE", "").strip('" ')
    if env and Path(env).exists():
        return env
    w = shutil.which("tesseract")
    if w:
        return w
    for cand in (DEFAULT_TESSERACT, ALT_TESSERACT):
        if Path(cand).exists():
            return cand
    return None


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def ocr_text(png: str | Path, exe: str | None = None, psm: int = 6, timeout: int = 60) -> str:
    """Chay tesseract (stdout, -l eng --psm 6) va tra text tho."""
    exe = exe or find_tesseract()
    if not exe:
        raise RuntimeError("khong tim thay tesseract.exe (cai UB-Mannheim.TesseractOCR hoac dat env TESSERACT_EXE)")
    r = subprocess.run(
        [exe, str(png), "stdout", "-l", "eng", "--psm", str(psm)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
    )
    if r.returncode != 0:
        raise RuntimeError(f"tesseract exit {r.returncode}: {(r.stderr or '').strip()[:300]}")
    return r.stdout or ""


def check_crop(png: str | Path, required=(), optional=(), exe: str | None = None, psm: int = 6) -> dict:
    """Chuoi required phai co (khop sau khi chuan hoa alnum lowercase); optional chi canh bao.

    Tra ve {ok, missing_required, missing_optional, ms, text_len, error}.
    """
    required = [t for t in (required or []) if _norm(t)]
    optional = [t for t in (optional or []) if _norm(t)]
    t0 = time.time()
    rec = {"ok": False, "missing_required": list(required), "missing_optional": list(optional),
           "ms": 0, "text_len": 0, "error": ""}
    try:
        text = ocr_text(png, exe=exe, psm=psm)
    except Exception as e:
        rec["error"] = str(e)
        rec["ms"] = int((time.time() - t0) * 1000)
        return rec
    nt = _norm(text)
    rec["text_len"] = len(text)
    rec["missing_required"] = [t for t in required if _norm(t) not in nt]
    rec["missing_optional"] = [t for t in optional if _norm(t) not in nt]
    rec["ok"] = not rec["missing_required"]
    rec["ms"] = int((time.time() - t0) * 1000)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser(description="OCR pre-check anh Burp bang Tesseract")
    ap.add_argument("png")
    ap.add_argument("--tokens", default="Request,Response", help="token bat buoc, phan tach bang dau phay")
    ap.add_argument("--optional", default="", help="token optional (canh bao neu thieu), phan tach bang dau phay")
    ap.add_argument("--psm", type=int, default=6)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    exe = find_tesseract()
    if not exe:
        print("khong tim thay tesseract.exe — cai `winget install UB-Mannheim.TesseractOCR` hoac dat TESSERACT_EXE")
        return 1
    req = [t.strip() for t in args.tokens.split(",") if t.strip()]
    opt = [t.strip() for t in args.optional.split(",") if t.strip()]
    rec = check_crop(args.png, req, opt, exe=exe, psm=args.psm)
    if args.json:
        print(json.dumps(rec, ensure_ascii=False))
    else:
        print(f"ok={rec['ok']} required_missing={rec['missing_required']} optional_missing={rec['missing_optional']} "
              f"({rec['ms']} ms, text_len={rec['text_len']})" + (f" error={rec['error']}" if rec["error"] else ""))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
