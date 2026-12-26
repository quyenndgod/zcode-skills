"""Chromium (Playwright) di qua Burp proxy 127.0.0.1:8080.

Dung trong script Python chay bang Bash cua ZCode:
    import sys; sys.path.insert(0, r"C:\\Users\\Admin\\.zcode\\skills\\bug-bounty-report-automation\\scripts")
    from burp_browser import burp_browser

    with burp_browser(profile_dir=r"C:\\Users\\Admin\\Documents\\Bug bounty\\_burp_tools\\profile") as (page, ctx):
        page.goto("https://target.example/", wait_until="domcontentloaded")
        page.wait_for_timeout(15000)   # dung lau de nguoi dung xem/chup Burp

Moi request cua browser se di qua Burp -> Proxy -> HTTP history.
profile_dir (tuy chon): giu cookie/localStorage giua cac lan chay (login 1 lan dung nhieu buoc).
headless=True (mac dinh): khong bat cua so tren desktop nguoi dung; chi dat headless=False khi
nguoi dung muon xem truc tiep.
"""
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

BURP_PROXY = "http://127.0.0.1:8080"


DEFAULT_VIEWPORT = {"width": 1366, "height": 768}


@contextmanager
def burp_browser(profile_dir=None, headless=True, proxy=BURP_PROXY, slow_mo=0, viewport=DEFAULT_VIEWPORT):
    with sync_playwright() as p:
        launch_kwargs = dict(
            headless=headless,
            proxy={"server": proxy},
            args=["--ignore-certificate-errors"],
            slow_mo=slow_mo,
        )
        if profile_dir:
            ctx = p.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                ignore_https_errors=True,
                viewport=viewport,
                **launch_kwargs,
            )
            browser = None
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
        else:
            browser = p.chromium.launch(**launch_kwargs)
            ctx = browser.new_context(ignore_https_errors=True, viewport=viewport)
            page = ctx.new_page()
        try:
            yield page, ctx
        finally:
            if browser is not None:
                ctx.close()
                browser.close()
            else:
                ctx.close()
