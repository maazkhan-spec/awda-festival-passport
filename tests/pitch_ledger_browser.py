"""Browser regression for slide 6; uses the real empty ledger or synthetic responses only.
Run with Chromium + Playwright: python tests/pitch_ledger_browser.py [site directory].
Set AWDA_CHROMIUM to point to an installed browser if needed.
"""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
from threading import Thread
from playwright.sync_api import sync_playwright, expect


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "site"
header = (site / "data/ledger.csv").read_text(encoding="utf-8").strip()
assert header == "date,type,producer,town,rafeeq,aed,evidence,note"
fixtures = {
    "keep": header + "\n2026-11-02,keep,Synthetic,liwa,,,,",
    "bad-date": header + "\n2026-02-31,reorder,Synthetic,liwa,,1,fixture,",
    "zero": header + "\n2026-11-02,ticket_redeemed,Synthetic,liwa,,0,fixture,",
    "positive": header + "\n2026-11-02,reorder,Synthetic,liwa,,0.40,fixture,",
    "bad-encoding": header.encode() + b"\n\xff",
}
http = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
Thread(target=http.serve_forever, daemon=True).start()
origin = f"http://127.0.0.1:{http.server_port}"
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
        for width,height,locale in ((320,790,"ar-AE"),(900,465,"en-AE"),(1280,850,"en-GB")):
            context = browser.new_context(viewport={"width":width,"height":height}, locale=locale, service_workers="block")
            for scenario in ["production","http-error",*fixtures]:
                page = context.new_page()
                errors = []
                page.on("pageerror",lambda error:errors.append(str(error)))
                def reply(route):
                    address = route.request.url
                    if not address.startswith(origin + "/"):
                        route.abort()
                    elif address.endswith("/data/ledger.csv") and scenario == "http-error":
                        route.fulfill(status=503, body="unavailable")
                    elif address.endswith("/data/ledger.csv") and scenario in fixtures:
                        route.fulfill(status=200, body=fixtures[scenario], content_type="text/csv")
                    else:
                        route.continue_()
                page.route("**/*",reply)
                page.goto(origin + "/pitch.html#proof-slide")
                box = page.locator("#proof")
                headings = page.locator("#proof-title")
                expect(headings).to_be_in_viewport()
                assert page.locator("#proofAr").get_attribute("dir") == "rtl"
                state = {"production":"im.empty","http-error":"im.ledgerUnavailable","bad-date":"im.ledgerUnavailable",
                         "bad-encoding":"im.ledgerUnavailable","keep":"im.noValue","zero":"pitch.recorded",
                         "positive":"pitch.recorded"}[scenario]
                for code in ("en","ar"):
                    status = page.locator("#proofEn" if code == "en" else "#proofAr")
                    expect(status).to_have_text(page.evaluate("([lang,key])=>AWDA_I18N[lang][key]",[code,state]))
                    assert page.evaluate("""([sel]) => {
                        const s = document.querySelector('#proof-slide .s').getBoundingClientRect();
                        const note = document.querySelector(sel).getBoundingClientRect();
                        return s.top <= note.top+1 && s.bottom>=note.bottom-1 && s.left<=note.left+1 && s.right>=note.right-1
                    }""",["#proofEn" if code == "en" else "#proofAr"])
                expect(box).to_be_visible(visible=scenario in ("keep","zero","positive"))
                expect(box.locator(".box")).to_have_count({"keep":3,"zero":4,"positive":4}.get(scenario,0))
                if scenario in ("zero","positive"):
                    expect(box.locator(".k").last).to_have_text(page.evaluate("n=>AWDA.aed(n,true)",0 if scenario=="zero" else .4))
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert page.locator("#proof-slide .s").evaluate("el=>el.scrollHeight<=el.clientHeight+2"), (width, scenario)
                assert page.locator("#proof-slide .ft a").evaluate("a=>a.getBoundingClientRect().bottom<=a.closest('.s').getBoundingClientRect().bottom+1"), (width, scenario)
                if scenario == "production":
                    page.locator("#proof-slide .ft a").click()
                    assert page.url == origin + "/impact.html#evidence"
                    page.wait_for_function("window.AWDA && document.querySelector('#field-state')")
                    expect(page.locator("#field-state")).to_have_text(page.evaluate("AWDA.t('im.empty')"))
                    expect(page.locator("#ledger-metrics")).to_be_hidden()
                assert not errors, errors
                page.close()
            print(f"{width}×{height} {locale}: bilingual statuses, exact amounts, direct proof anchor, and evidence link PASS", flush=True)
            context.close()
        browser.close()
finally:
    http.shutdown()
    http.server_close()
