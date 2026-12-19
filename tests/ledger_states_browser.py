"""Run the real ledger UI in Chromium with the production empty ledger and synthetic alternatives.
Setup: python -m pip install playwright && playwright install chromium
Run: python tests/ledger_states_browser.py [site] (AWDA_CHROMIUM can override the browser).
"""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
from threading import Thread
from playwright.sync_api import sync_playwright, expect


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass


site = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "site"
header = (site / "data/ledger.csv").read_text(encoding="utf-8").strip()
assert header == "date,type,producer,town,rafeeq,aed,evidence,note"
rows = {
    "missing": ("", 404),
    "bad_header": ("\n", 200),
    "bad_row": (header + "\n2026-11-02,reorder,not-enough-fields", 200),
    "bad_encoding": (header.encode() + b"\n\xff", 200),
    "nonvalue": (header + "\n2026-11-02,keep,Synthetic,liwa,,,,", 200),
    "blank_amount": (header + "\n2026-11-02,ticket_redeemed,Synthetic,liwa,,,test-fixture,", 200),
    "explicit_zero": (header + "\n2026-11-02,ticket_redeemed,Synthetic,liwa,,0,test-fixture,", 200),
    "positive": (header + "\n2026-11-02,reorder,Synthetic,liwa,,0.40,test-fixture,", 200),
}
server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
Thread(target=server.serve_forever, daemon=True).start()
origin = f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
        for width, colors, locale in [(320,"dark","ar-AE"), (1280,"light","en-GB")]:
            context=browser.new_context(viewport={"width":width,"height":900}, color_scheme=colors, locale=locale, service_workers="block")
            for scenario in ["production","offline", *rows]:
                page=context.new_page()
                errors = []
                page.on("pageerror",lambda error:errors.append(str(error)))
                def reply(route):
                    address = route.request.url
                    if not address.startswith(origin + "/"):
                        route.abort()
                    elif address.endswith("/data/ledger.csv") and scenario=="offline":
                        route.abort()
                    elif address.endswith("/data/ledger.csv") and scenario in rows:
                        body, status = rows[scenario]
                        route.fulfill(status=status, body=body, content_type="text/csv")
                    else:
                        route.continue_()
                page.route("**/*",reply)
                for filename, home in (("impact.html#evidence",False),("index.html",True)):
                    page.goto(origin + "/" + filename)
                    field=page.locator("#value" if home else "#field-state")
                    miss=scenario in ["offline","missing","bad_header","bad_row","bad_encoding"]
                    populated=scenario not in ["production","offline","missing","bad_header","bad_row","bad_encoding"]
                    def read(key):
                        return page.evaluate("(key) => AWDA.t(key)",key)
                    check = {"production":"im.empty"}
                    if miss: check[scenario] = "im.ledgerUnavailable"
                    if scenario in ("nonvalue","blank_amount") and home: check[scenario] = "im.noValue"
                    def verify():
                        if scenario in check:
                            expect(field).to_have_text(read(check[scenario]))
                        if not home:
                            expect(page.locator("#ledger-metrics")).to_be_visible(visible=populated)
                            expect(page.locator("#tbl tbody tr")).to_have_count(1 if populated else 0)
                            if not populated:
                                expect(page.locator("#tbl")).to_have_text(read(check[scenario]))
                            elif scenario in ("nonvalue","blank_amount"):
                                expect(page.locator("#v")).to_have_text(read("im.noValue"))
                        if scenario in ("explicit_zero","positive"):
                            amount=0 if scenario=="explicit_zero" else 0.4
                            expect(page.locator("#value" if home else "#v")).to_have_text(
                                page.evaluate("amount => AWDA.aed(amount,true)", amount))
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                    verify()
                    page.locator("#langBtn").click()
                    verify()
                assert not errors, errors
                page.close()
            print(f"{width}px {colors}: home and Impact, EN/AR, all 9 fixtures PASS", flush=True)
            context.close()
        browser.close()
finally:
    server.shutdown()
    server.server_close()
