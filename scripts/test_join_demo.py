"""Browser regression for the producer example. Run with Python Playwright, Chromium,
and AWDA_QR_JS pointing to AWDA's pinned qrcode-generator@1.4.4/qrcode.min.js.
All inputs are fixtures; nothing is posted, shared, or added to the public ledger.
"""
import base64
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class QuietFileServer(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def payload(link):
    data = link.split("#d=", 1)[1]
    return json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    qr = Path(os.environ["AWDA_QR_JS"]).resolve()
    assert qr.is_file(), "Provide the pinned qrcode-generator script in AWDA_QR_JS"
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietFileServer, directory=site))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            context = browser.new_context(service_workers="block")
            def local_only(route):
                url = route.request.url
                if url.startswith(origin + "/"):
                    route.continue_()
                elif url == "https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js":
                    route.fulfill(path=qr, content_type="text/javascript")
                else:
                    route.abort()
            context.route("**/*", local_only)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(origin + "/join.html?demo=1")
            page.locator("#poster svg").wait_for()
            assert page.evaluate("localStorage.getItem('awda.join')") is None
            assert len(payload(page.locator("#open").get_attribute("href"))["i"]) == 3
            page.goto(origin + "/")
            page.locator("main a[href='join.html']").click()
            assert page.locator("#n").input_value() == ""
            page.fill("#n", "Fixture stall")
            page.fill("#w", "0500000000")
            page.fill("#r", "R-FIXTURE")
            for k in range(4):
                page.fill(f"#i{k}", f"Fixture item {k}")
                page.fill(f"#p{k}", str(k + 1))
            draft = page.evaluate("localStorage.getItem('awda.join')")
            for query in ("?demo=1", "?demo", "?demo=1&r=R-QUERY"):
                page.goto(origin + "/join.html" + query)
                page.locator("#poster svg").wait_for()
                assert page.locator("#i3").input_value() == "", f"Private item leaked into {query}"
                assert page.locator("#r").input_value() == "", f"Referral leaked into {query}"
                page.click("#langBtn")
                link = page.locator("#open").get_attribute("href")
                example = payload(link)
                assert example["demo"] == 1 and "r" not in example and len(example["i"]) == 3
                assert "Fixture" not in json.dumps(example)
                assert page.locator("#poster svg").count() == 1
                with context.expect_page() as popup:
                    page.click("#open")
                preview = popup.value
                preview.locator("#app .pill.demo").wait_for()
                assert preview.locator("#app .item").count() == 3
                preview.click("#keep")
                preview.locator("#modal.on").wait_for()
                assert preview.url.startswith(origin + "/s.html")
                preview.close()
                page.fill("#n", "Edited example")
                assert page.evaluate("localStorage.getItem('awda.join')") == draft
            page.goto(origin + "/join.html")
            assert page.locator("#n").input_value() == "Fixture stall"
            assert page.locator("#i3").input_value() == "Fixture item 3"
            assert page.locator("#r").input_value() == "R-FIXTURE"
            page.locator("button[type=submit]").click()
            page.locator("#poster svg").wait_for()
            real = payload(page.locator("#open").get_attribute("href"))
            assert not real.get("demo") and real["r"] == "R-FIXTURE" and len(real["i"]) == 4
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: demo variants isolated; bilingual preview and normal producer draft preserved.")


if __name__ == "__main__":
    main()
