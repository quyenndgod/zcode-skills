#!/usr/bin/env python3
"""Render REPORT.md / REPORT.vi.md + previews + manifest from templates + report_state.json.

Usage:
    python report_render.py <report_dir>

report_dir layout:
    REPORT.tpl.md, REPORT.vi.tpl.md   (templates; same renderer for both)
    report_state.json                 (facts / http blocks / images)
    evidence/...                      (request/response files referenced by http.path)
    screenshots/...                   (images referenced by images[].file)

report_state.json schema:
    {
      "vars":   { "order_no": "151597281078", ... },
      "http":   { "step2": { "path": "evidence/step2_req.txt",
                             "redact": [["old", "new"]], "indent": 4 } },
      "images": [ { "step": 1, "file": "screenshots/buoc-1.png",
                    "caption": "...", "kind": "burp" } ]
    }

Template placeholders:
    {{var:name}}               -> vars[name]  (error if missing)
    {{http:step2}}             -> content of http block, indented 4 spaces
    {{img:buoc-1.png|Step 1}}  -> ![Step 1](screenshots/buoc-1.png), indented 4 spaces
Any other {{...}} (e.g. an SSTI payload {{7*7}} or {{config}}) is left literal.

Outputs written next to the templates:
    REPORT.md, REPORT.vi.md
    REPORT_PREVIEW.md, REPORT_PREVIEW.vi.md   (4-backtick fence lines stripped)
    REPORT_PREVIEW.html, REPORT_PREVIEW.vi.html (pandoc --embed-resources, if available)
    evidence/manifest.json                    (from images[])

Exit code 1 when any check fails:
    unresolved {{var:...}}/{{http:...}}/{{img:...}} placeholders
    missing http evidence file / referenced image / images[] file
    leftover [Chèn hình ảnh minh họa bước X] / [Insert screenshot for step X]
    Phụ lục/Appendix section
    missing **Affected APIs:** / **API bị ảnh hưởng:** block, missing **Category:** line,
        or Affected APIs block not placed between Category and ### Description
    missing/out-of-order sections (### Description / Impact / Reproduce / Solution)
    EN/VI step-count or Reproduce subheading mismatch
    EN/VI image mismatch or report <-> manifest coverage mismatch
    cleanup step/bullet/heading (Dọn dẹp/Cleanup) in report
    cleanup/restore note ("đã khôi phục trạng thái" / "state was restored") in report
    pentester-check block (Cần pentester kiểm tra / Notes for the pentester) in REPORT.md (EN)
    Burp-first gate: more than one kind="terminal" (legacy "script") image, or a caption
        missing the terminal exception reason ("ngoại lệ"/"exception"); kind="burp" image
        present but no raw HTTP request block in the report

Warnings (printed, exit code stays 0):
    no 'Result:'/'Kết quả:' line in a report
    API listed in Affected APIs not found in the report body
    possible JWT in report (chi can che neu la token that / khong phai tai khoan test)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

PLACEHOLDER_RE = re.compile(r"\{\{(?:var|http|img):[^}]*\}\}")
IMAGE_REF_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
IMG_PLACEHOLDER_RE = re.compile(r"\[(?:Chèn hình ảnh minh họa bước|Insert screenshot for step)[^\]]*\]")
APPENDIX_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s*(Phụ lục|Appendix)\b", re.M | re.I)
CLEANUP_STEP_RE = re.compile(r"^\s*(?:(?:\d+[.)]|[-*+]|#{1,6})\s*)?(?:\*\*)?(Dọn dẹp|Cleanup)\b", re.M | re.I)
RESTORE_NOTE_RE = re.compile(r"đã khôi phục trạng thái|(?:account |profile )?state (?:was|has been) restored", re.I)
PENTESTER_BLOCK_RE = re.compile(r"Cần pentester kiểm tra trước khi nộp|Notes for the pentester", re.I)
SECTION_ORDER = ("Description", "Impact", "Reproduce", "Solution")
SECTION_HEADING_RE = {
    s: re.compile(rf"^#{{1,6}}\s+\*{{0,2}}{s}\*{{0,2}}\s*$", re.M) for s in SECTION_ORDER
}
CATEGORY_LINE_RE = re.compile(r"^\*\*Category:\*\*", re.M)
API_BULLET_RE = re.compile(r"^\s*-\s*`([A-Z]+)\s+([^`\s]+)`\s*$")
PLACEHOLDER_SEG_RE = re.compile(r"\{[^}]+\}|<[^>]+>")
RESULT_LINE_RE = re.compile(r"^\s*(?:Result:|Kết quả:)", re.M)
RAW_HTTP_RE = re.compile(r"^\s+(?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+\S+\s+HTTP/1\.1\s*$", re.M)
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}")


def apply_redact(text: str, redact) -> str:
    for pair in (redact or []):
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            text = text.replace(str(pair[0]), str(pair[1]))
    return text


def indent_text(text: str, n: int) -> str:
    pad = " " * n
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    return "\n".join(pad + ln if ln else pad.rstrip() for ln in lines)


def render(tpl: str, state: dict, base: Path, errors: list[str], label: str) -> str:
    # 1) {{var:name}} -> vars (truoc http/img de {{...}} trong evidence/payload khong bi thay)
    vars_ = state.get("vars") or {}

    def repl_var(m):
        k = m.group(1)
        if k not in vars_:
            errors.append(f"{label}: var '{k}' not in report_state.json")
            return m.group(0)
        return str(vars_[k])

    out = re.sub(r"\{\{var:([A-Za-z0-9_]+)\}\}", repl_var, tpl)

    # 2) {{http:name}} -> block from evidence file (indented)
    def repl_http(m):
        name = m.group(1)
        spec = (state.get("http") or {}).get(name)
        if not spec:
            errors.append(f"{label}: http block '{name}' not in report_state.json")
            return m.group(0)
        rel = spec.get("path")
        if not rel:
            errors.append(f"{label}: http block '{name}' missing 'path'")
            return m.group(0)
        p = (base / rel) if not Path(rel).is_absolute() else Path(rel)
        if not p.exists():
            errors.append(f"{label}: missing http file {p}")
            return m.group(0)
        text = p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        text = apply_redact(text, spec.get("redact"))
        return indent_text(text, int(spec.get("indent", 4)))

    out = re.sub(r"^[ \t]*\{\{http:([A-Za-z0-9_.-]+)\}\}", repl_http, out, flags=re.M)

    # 3) {{img:file|alt}} -> ![alt](file) indented
    img_indent = int(state.get("img_indent", 4))

    def repl_img(m):
        fname = m.group(1).strip()
        alt = m.group(2).strip()
        rel = fname if fname.startswith("screenshots/") else f"screenshots/{fname}"
        return " " * img_indent + f"![{alt}]({rel})"

    out = re.sub(r"^[ \t]*\{\{img:([^}|]+)\|([^}]*)\}\}", repl_img, out, flags=re.M)
    return out


def main():
    if len(sys.argv) < 2:
        print("usage: python report_render.py <report_dir>")
        sys.exit(2)
    base = Path(sys.argv[1]).resolve()
    state_path = base / "report_state.json"
    if not state_path.exists():
        print(f"[report_render] missing {state_path}")
        sys.exit(2)
    try:
        # utf-8-sig: chap nhan ca file luu tu Notepad co BOM UTF-8
        state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    except Exception as e:
        print(f"[report_render] invalid {state_path}: {e}")
        sys.exit(2)
    errors: list[str] = []

    for tpl_name, out_name in [("REPORT.tpl.md", "REPORT.md"), ("REPORT.vi.tpl.md", "REPORT.vi.md")]:
        tpl_path = base / tpl_name
        if not tpl_path.exists():
            errors.append(f"missing template {tpl_path}")
            continue
        tpl = tpl_path.read_text(encoding="utf-8-sig")
        out = render(tpl, state, base, errors, tpl_name)
        (base / out_name).write_text(out, encoding="utf-8")
        # Chi bao placeholder cua template chua duoc thay; {{...}} literal trong payload/evidence duoc giu nguyen.
        tpl_ph = set(PLACEHOLDER_RE.findall(tpl))
        left = sorted(p for p in tpl_ph if p in out)
        if left:
            errors.append(f"{out_name}: unresolved placeholders {left[:10]}")
        print(f"[report_render] wrote {out_name} ({len(out)} bytes)")

    # ---- image / report checks ----
    images = state.get("images") or []
    for im in images:
        f_rel = im.get("file")
        if not f_rel:
            errors.append(f"images[] entry missing 'file': {im!r}")
            continue
        if not (base / f_rel).exists():
            errors.append(f"image missing: {f_rel}")

    refs_by_report: dict[str, set[str]] = {}
    steps_by_report: dict[str, int] = {}
    subheads_by_report: dict[str, int] = {}
    raw_http_by_report: dict[str, bool] = {}
    warnings: list[str] = []
    for name, api_label in [("REPORT.md", "**Affected APIs:**"), ("REPORT.vi.md", "**API bị ảnh hưởng:**")]:
        p = base / name
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        for m in IMG_PLACEHOLDER_RE.finditer(text):
            errors.append(f"{name}: leftover image placeholder {m.group(0)}")
        if APPENDIX_HEADING_RE.search(text):
            errors.append(f"{name}: contains Phụ lục/Appendix section (not allowed)")
        for m in CLEANUP_STEP_RE.finditer(text):
            errors.append(f"{name}: contains cleanup step/bullet/heading (not allowed in report): {m.group(0).strip()[:80]}")
        if RESTORE_NOTE_RE.search(text):
            errors.append(f"{name}: contains cleanup/restore note (not allowed in report): {RESTORE_NOTE_RE.search(text).group(0)[:80]}")
        if name == "REPORT.md" and PENTESTER_BLOCK_RE.search(text):
            errors.append("REPORT.md: contains pentester-check block (EN submission copy must not include it; keep it in REPORT.vi.md only)")

        # Affected APIs block: present, placed between Category and Description, entries appear in the report body
        api_m = re.search(rf"^{re.escape(api_label)}\s*$", text, re.M)
        if not api_m:
            errors.append(f"{name}: missing {api_label} block")
        else:
            cat_m = CATEGORY_LINE_RE.search(text)
            if not cat_m:
                errors.append(f"{name}: missing **Category:** line")
            elif api_m.start() < cat_m.start():
                errors.append(f"{name}: {api_label} block must come after **Category:**")
            desc_m = SECTION_HEADING_RE["Description"].search(text)
            if desc_m and api_m.start() > desc_m.start():
                errors.append(f"{name}: {api_label} block must come before ### Description")
            body = text[api_m.end():]
            started = False
            block_end = 0
            api_bullets: list[tuple[str, str]] = []
            for ln in body.splitlines(keepends=True):
                am = API_BULLET_RE.match(ln.rstrip("\n"))
                if am:
                    started = True
                    api_bullets.append((am.group(1), am.group(2)))
                elif ln.strip().startswith("- "):
                    started = True
                elif not ln.strip() and not started:
                    pass
                else:
                    break
                block_end += len(ln)
            rest = body[block_end:]
            for method, target in api_bullets:
                if not (target.startswith("/") or "://" in target):
                    continue
                path = urlsplit(target).path or target
                parts = re.split(r"(\{[^}]+\}|<[^>]+>)", path)
                pat = "".join(
                    r"[^\s\"'`)]+" if PLACEHOLDER_SEG_RE.fullmatch(seg) else re.escape(seg)
                    for seg in parts if seg
                )
                if pat and not re.search(pat, rest):
                    warnings.append(f"{name}: API in Affected APIs not found in report body: {method} {path}")

        # 4 required sections in order
        sec_pos: dict[str, int] = {}
        for sec in SECTION_ORDER:
            sm = SECTION_HEADING_RE[sec].search(text)
            if not sm:
                errors.append(f"{name}: missing section '### {sec}'")
            else:
                sec_pos[sec] = sm.start()
        if len(sec_pos) == len(SECTION_ORDER):
            order = [sec_pos[s] for s in SECTION_ORDER]
            if order != sorted(order):
                errors.append(f"{name}: sections out of order (expected Description -> Impact -> Reproduce -> Solution)")

        if not RESULT_LINE_RE.search(text):
            warnings.append(f"{name}: no 'Result:'/'Kết quả:' line found (expected on steps that confirm success)")
        raw_http_by_report[name] = bool(RAW_HTTP_RE.search(text))
        jm = JWT_RE.search(text)
        if jm:
            warnings.append(f"{name}: possible JWT in report ({jm.group(0)[:20]}...) - chi can che neu la token that/khong phai tai khoan test")
        rep_m = SECTION_HEADING_RE["Reproduce"].search(text)
        sol_m = SECTION_HEADING_RE["Solution"].search(text)
        if rep_m and sol_m and sol_m.start() > rep_m.start():
            rep_body = text[rep_m.end():sol_m.start()]
            steps_by_report[name] = len(re.findall(r"^\s*\d+\.\s", rep_body, re.M))
            subheads_by_report[name] = len(re.findall(r"^#{1,6}\s+\*\*[^*]+:\*\*\s*$", rep_body, re.M))

        refs = {r.strip().replace("\\", "/") for r in IMAGE_REF_RE.findall(text)}
        refs_by_report[name] = refs
        for ref in sorted(refs):
            if not (base / ref).exists():
                errors.append(f"{name}: referenced image missing {ref}")

    if "REPORT.md" in steps_by_report and "REPORT.vi.md" in steps_by_report:
        if steps_by_report["REPORT.md"] != steps_by_report["REPORT.vi.md"]:
            errors.append(
                f"EN/VI step count mismatch: REPORT.md has {steps_by_report['REPORT.md']} numbered steps, "
                f"REPORT.vi.md has {steps_by_report['REPORT.vi.md']}"
            )
        if subheads_by_report.get("REPORT.md", 0) != subheads_by_report.get("REPORT.vi.md", 0):
            errors.append(
                f"EN/VI Reproduce subheading mismatch: REPORT.md={subheads_by_report.get('REPORT.md', 0)}, "
                f"REPORT.vi.md={subheads_by_report.get('REPORT.vi.md', 0)}"
            )

    if "REPORT.md" in refs_by_report and "REPORT.vi.md" in refs_by_report:
        only_en = refs_by_report["REPORT.md"] - refs_by_report["REPORT.vi.md"]
        only_vi = refs_by_report["REPORT.vi.md"] - refs_by_report["REPORT.md"]
        if only_en:
            errors.append(f"EN/VI image mismatch: only in REPORT.md: {sorted(only_en)}")
        if only_vi:
            errors.append(f"EN/VI image mismatch: only in REPORT.vi.md: {sorted(only_vi)}")

    manifest_files = {str(i.get("file", "")).replace("\\", "/") for i in images if i.get("file")}
    refs_all = set().union(*refs_by_report.values()) if refs_by_report else set()
    for f in sorted(manifest_files - refs_all):
        errors.append(f"manifest entry not referenced in report: {f}")
    for f in sorted(refs_all - manifest_files):
        errors.append(f"image referenced in report but missing from images[]: {f}")

    # Burp-first gate: toi da 1 anh terminal (legacy 'script') va caption phai ghi ro ly do ngoai le
    terminal_imgs = [i for i in images if i.get("kind") in ("terminal", "script")]
    if len(terminal_imgs) > 1:
        errors.append(f"Burp-first gate: {len(terminal_imgs)} images with kind='terminal'/'script' (max 1 terminal exception per report)")
    for i in terminal_imgs:
        cap = (i.get("caption") or "").lower()
        if "ngoại lệ" not in cap and "exception" not in cap:
            errors.append(f"kind='terminal' caption must state the terminal exception reason ('ngoại lệ'/'exception'): {i.get('file')}")
    if any((i.get("kind") or "").lower() == "burp" for i in images):
        for name in ("REPORT.md", "REPORT.vi.md"):
            if name in raw_http_by_report and not raw_http_by_report[name]:
                errors.append(f"{name}: kind='burp' image present but no raw HTTP request block found (Burp-first gate)")

    # manifest
    manifest_path = base / "evidence" / "manifest.json"
    if images:
        manifest = [
            {"step": int(i.get("step", 0)), "file": i["file"], "caption": i.get("caption", ""), "kind": i.get("kind", "browser")}
            for i in images if i.get("file")
        ]
        manifest.sort(key=lambda x: (x["step"], x["file"]))
        (base / "evidence").mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[report_render] manifest: {len(manifest)} entries")
    elif manifest_path.exists():
        manifest_path.write_text("[]", encoding="utf-8")
        print("[report_render] manifest: 0 entries (cleared stale manifest)")

    # previews (strip 4-backtick fence lines like ``````markdown and ``````)
    for src_name, dst_name in [("REPORT.md", "REPORT_PREVIEW.md"), ("REPORT.vi.md", "REPORT_PREVIEW.vi.md")]:
        src = base / src_name
        if not src.exists():
            continue
        lines = src.read_text(encoding="utf-8").splitlines()
        stripped = [ln for ln in lines if not ln.strip().startswith("````")]
        (base / dst_name).write_text("\n".join(stripped) + "\n", encoding="utf-8")
        print(f"[report_render] wrote {dst_name}")

    pandoc = shutil.which("pandoc")
    if pandoc:
        for md_name, html_name in [("REPORT_PREVIEW.md", "REPORT_PREVIEW.html"), ("REPORT_PREVIEW.vi.md", "REPORT_PREVIEW.vi.html")]:
            md = base / md_name
            if not md.exists():
                continue
            r = subprocess.run(
                [pandoc, md_name, "-f", "gfm", "-t", "html5", "-s", "--embed-resources", "--resource-path=.", "-o", html_name],
                cwd=str(base), capture_output=True, text=True,
            )
            if r.returncode != 0:
                errors.append(f"pandoc {md_name}: {r.stderr.strip()[:200]}")
            else:
                print(f"[report_render] wrote {html_name} ({(base / html_name).stat().st_size} bytes)")
    else:
        print("[report_render] pandoc not found -> skipped HTML previews")

    if warnings:
        print("\n[report_render] WARNINGS:")
        for w in warnings:
            print("  -", w)
    if errors:
        print("\n[report_render] ERRORS:")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("[report_render] OK - no unresolved placeholders, all images exist, checks passed")


if __name__ == "__main__":
    main()
