"""Offline Chromium regression for the stall storage fallback (synthetic profiles).
Run: python -m pip install playwright; playwright install chromium
     python tests/visitor_storage_browser.py [site directory]
Set CHROMIUM_PATH to use an installed Chromium instead.
"""
import functools
import os
from pathlib import Path
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass

site = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "site"
assert (site / "s.html").is_file()
srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
Thread(target=srv.serve_forever, daemon=True).start()
origin = "http://127.0.0.1:" + str(srv.server_port)
start = origin + "/s.html?p=demo-honey"
with sync_playwright() as pw:
    opts = {"headless": True}
    if os.getenv("CHROMIUM_PATH"): opts["executable_path"] = os.environ["CHROMIUM_PATH"]
    browser = pw.chromium.launch(**opts)
    for width, height, locale in [(390,844,"ar-AE"), (1280,800,"en-GB")]:
        for mode in ("blocked_getter","quota","silent","late","normal"):
            context = browser.new_context(viewport={"width":width,"height":height},locale=locale, service_workers="block")
            context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
            init = """const orig = Storage.prototype.setItem;
            window.awdaMode = MODE;
            if (awdaMode === 'blocked_getter') Object.defineProperty(window,'localStorage',{get(){throw new DOMException('forbidden','SecurityError')}});
            else Storage.prototype.setItem = function(k,v){
              if (k === 'awda.v1' && (window.awdaMode === 'quota' || window.awdaMode === 'silent')) {
                if (window.awdaMode === 'quota') throw new DOMException('full','QuotaExceededError');
                return;
              }
              return orig.call(this,k,v);
            };"""
            context.add_init_script(init.replace("MODE",repr(mode)))
            page = context.new_page()
            errors = []
            page.on("pageerror",lambda ex:errors.append(str(ex)))
            page.goto(start+"&awdaTest=discard-this&at=private-visit")
            page.locator("#keep").wait_for()
            box = page.locator("#save-help")
            blocked = mode not in ("normal","late")
            assert box.is_visible() == blocked
            assert page.locator(".head .stamp svg").count() == (0 if blocked else 1)
            if mode=="late":
                before = page.evaluate("localStorage.getItem('awda.v1')")
                page.evaluate("window.awdaMode='quota'")
            page.locator("#keep").click()
            dlg = page.locator("dialog[open]")
            assert dlg.count() == 1
            assert box.is_visible() == (mode!="normal")
            page.locator("#mx").click()
            page.locator(".qty button[data-d='1']").first.click()
            page.locator("#city").fill("Private test city")
            page.locator("#order").click()
            assert dlg.count()==1 and "Private test city" in dlg.inner_text()
            page.locator("#mx").click()
            if mode != "normal":
                page.locator("#select-link").click()
                field = page.locator("#stall-link")
                assert field.input_value() == start
                assert field.evaluate("x=>x.selectionEnd-x.selectionStart===x.value.length")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                if mode=="late":
                    assert page.evaluate("localStorage.getItem('awda.v1')")==before
                elif mode!="blocked_getter":
                    assert page.evaluate("localStorage.getItem('awda.v1')") is None
                page.reload()
                page.locator("#keep").wait_for()
                assert box.is_visible()==blocked
            else:
                current=page.evaluate("JSON.parse(localStorage.getItem('awda.v1'))")
                assert len(current["kept"])==len(current["orders"])==len(current["stamps"])==1
                page.goto(start)
                for _ in range(3): page.locator("#demo-walk-next").click()
                assert urlsplit(page.url).path.endswith("/passport.html")
                current=page.evaluate("JSON.parse(localStorage.getItem('awda.v1'))")
                assert len(current["stamps"])==3 and len(current["tickets"])==1
            # Opening sample three directly never claims that a ticket was earned.
            if mode != "normal":
                page.goto(origin + "/s.html?p=demo-sadu")
                page.locator("#demo-walk-next").wait_for()
                assert page.locator("#demo-walk-next").inner_text() == page.evaluate("AWDA.t('stall.passport')")
                if blocked:
                    assert page.locator("#walk-hint").inner_text() == page.evaluate("AWDA.t('stall.walkReadOnly')")
                    assert page.locator("#keep").inner_text() == page.evaluate("AWDA.t('stall.demoPreview')")
            assert not errors, errors
            print(width,locale,mode,"PASS")
            context.close()
    browser.close()
srv.shutdown()
