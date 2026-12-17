"""AWDA synthetic test for optional producer team registration.
Requires Python Playwright/Chromium, Pillow and zxing-cpp. Set AWDA_CHROMIUM
for a custom browser. Only the served local app.js is configured for the test;
the WhatsApp URL is inspected as text and never opened. External traffic is blocked.
"""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from test_join_demo import QuietFileServer, payload
from test_producer_qr_offline import verify_qr


TEAM_FIXTURE = "971500000000"


def expect_demo_only(page):
    qr_url = verify_qr(page)
    assert payload(qr_url)["demo"] == 1
    action = page.locator("#send")
    assert action.get_attribute("href") is None, "Demo must not offer a link to the configured team"
    expect(action).to_be_hidden()


def test_demo_forms(page, origin):
    for query in ("?demo=1", "?demo", "?demo=0"):
        page.goto(origin + "/join.html" + query, wait_until="domcontentloaded")
        assert page.evaluate("AWDA.TEAM_WA") == TEAM_FIXTURE
        expect_demo_only(page)
        page.locator("#langBtn").click()
        page.locator("#n").fill("Synthetic demo update")
        page.locator("#f button[type=submit]").click()
        expect_demo_only(page)


def assert_real_link(page, name):
    preview = verify_qr(page)
    data = payload(preview)
    assert data["n"] == name and "demo" not in data
    action = page.locator("#send")
    expect(action).to_be_visible()
    target = urlsplit(action.get_attribute("href"))
    assert target.scheme == "https" and target.hostname == "wa.me" and target.path == "/" + TEAM_FIXTURE
    text = parse_qs(target.query)["text"][0]
    assert text.startswith("AWDA new stall: " + name + " (")
    assert text.splitlines()[-1] == preview, "Team offer must contain the current validated stall link"
    return target.geturl()


def test_normal_form(page, origin):
    page.goto(origin + "/join.html", wait_until="domcontentloaded")
    assert page.evaluate("AWDA.TEAM_WA") == TEAM_FIXTURE
    submit = page.locator("#f button[type=submit]")
    page.locator("#n").fill("Synthetic registration")
    page.locator("#w").fill("0500000001")
    page.locator("#i0").fill("Fixture item")
    page.locator("#p0").fill("12.50")
    submit.click()
    first = assert_real_link(page, "Synthetic registration")

    page.locator("#w").fill("invalid fixture number")
    submit.click()
    expect(page.locator("#w")).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#out")).to_be_hidden()
    assert page.locator("#send").get_attribute("href") is None

    page.locator("#w").fill("0500000001")
    page.locator("#n").fill("Updated synthetic registration")
    submit.click()
    assert assert_real_link(page, "Updated synthetic registration") != first


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    app = (site / "assets/app.js").read_text(encoding="utf-8")
    assert app.count('const TEAM_WA = "";') == 1
    configured = app.replace('const TEAM_WA = "";', f'const TEAM_WA = "{TEAM_FIXTURE}";')
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietFileServer, directory=site))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            context = browser.new_context(service_workers="block", locale="en-US", device_scale_factor=2)
            external_contacts = []

            def route_request(route):
                url = route.request.url
                if url == origin + "/assets/app.js":
                    route.fulfill(body=configured, content_type="text/javascript")
                elif url.startswith(origin + "/"):
                    route.continue_()
                else:
                    if urlsplit(url).hostname in {"wa.me", "api.whatsapp.com", "web.whatsapp.com"}:
                        external_contacts.append(urlsplit(url).hostname)
                    route.abort()

            context.route("**/*", route_request)
            page = context.new_page()
            test_demo_forms(page, origin)
            test_normal_form(page, origin)
            assert not external_contacts, external_contacts
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: configured team link hidden in all demo variants; normal registration unchanged; no contact attempts.")


if __name__ == "__main__":
    main()
