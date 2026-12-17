"""AWDA demo delivery city stays private to the current unsent stall session.
Run with Python Playwright/Chromium, Pillow and zxing-cpp; AWDA_CHROMIUM can
override the browser executable. All traffic and records remain local fixtures.
"""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from test_join_demo import QuietFileServer
from test_producer_numbers import formatted
from test_quantity_accessibility import open_demo


def change_language(page, arabic):
    page.locator("#langBtn").click()
    expect(page.locator("html")).to_have_attribute("lang", "ar" if arabic else "en")
    expect(page.locator("html")).to_have_attribute("dir", "rtl" if arabic else "ltr")


def test_unsubmitted(context, origin):
    page, link = open_demo(context, origin)
    city = page.locator("#city")
    page.locator('#app button[data-d="1"]').first.click()
    assert formatted(page.locator("#tot")) == "AED 180.50"
    page.locator("#city").fill("Abu Dhabi")
    saved = page.evaluate("localStorage.getItem('awda.v1')")
    assert page.evaluate("AWDA.load().city === undefined"), "Fixture starts without a saved city"

    change_language(page, arabic=True)
    expect(city).to_have_value("Abu Dhabi")
    expect(page.locator("#q0")).to_have_text("1")
    assert "180.50" in formatted(page.locator("#tot"))
    expect(page.locator("#app .pill.demo")).to_be_visible()
    assert page.url == link
    assert page.evaluate("localStorage.getItem('awda.v1')") == saved

    # Real characters a visitor may type or paste must survive HTML rendering unchanged.
    raw = 'العين & "Abu Dhabi"'
    city.fill(raw)
    change_language(page, arabic=False)
    expect(city).to_have_value(raw)
    assert formatted(page.locator("#tot")) == "AED 180.50"
    assert page.evaluate("localStorage.getItem('awda.v1')") == saved

    page.goto(origin + "/s.html?p=demo-dates")
    expect(page.locator("#app .pill.demo")).to_be_visible()
    expect(city).to_have_value("")
    page.goto(link)
    expect(city).to_have_value("")
    expect(page.locator("#q0")).to_have_text("0")
    page.close()


def test_submitted_and_cleared(context, origin):
    page, link = open_demo(context, origin)
    city = page.locator("#city")
    page.locator('#app button[data-d="1"]').first.click()
    city.fill("Abu Dhabi")
    page.locator("#order").click()
    expect(page.locator("#modal.on")).to_be_visible()
    expect(page.locator("#mm")).to_contain_text("Deliver to: Abu Dhabi")
    assert page.url == link
    assert page.evaluate("AWDA.load().city") == "Abu Dhabi", "Intentional order persistence must remain unchanged"
    page.locator("#mx").click()

    saved = page.evaluate("localStorage.getItem('awda.v1')")
    city.fill("")
    change_language(page, arabic=True)
    expect(city).to_have_value("")
    expect(page.locator("#q0")).to_have_text("1")
    assert "180.50" in formatted(page.locator("#tot"))
    assert page.evaluate("localStorage.getItem('awda.v1')") == saved

    city.fill("العين")
    change_language(page, arabic=False)
    expect(city).to_have_value("العين")
    change_language(page, arabic=True)
    expect(city).to_have_value("العين")
    page.locator("#keep").click()
    expect(page.locator("#modal.on")).to_be_visible()
    assert page.url == link
    assert page.evaluate("AWDA.load().city") == "Abu Dhabi", "Demo Keep must not save another draft city"
    page.locator("#mx").click()

    page.goto(origin + "/s.html?p=demo-dates")
    expect(page.locator("#app .pill.demo")).to_be_visible()
    expect(city).to_have_value("Abu Dhabi")
    page.close()


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietFileServer, directory=site))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            contact_requests = []

            def route_request(route):
                url = route.request.url
                if url.startswith(origin + "/"):
                    route.continue_()
                else:
                    if urlsplit(url).hostname in {"wa.me", "api.whatsapp.com", "web.whatsapp.com"}:
                        contact_requests.append(url)
                    route.abort()

            for scenario in (test_unsubmitted, test_submitted_and_cleared):
                context = browser.new_context(service_workers="block", locale="en-US", device_scale_factor=2)
                context.route("**/*", route_request)
                scenario(context, origin)
                context.close()
            assert not contact_requests, contact_requests
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: city edits and explicit empty survive EN/AR; exact quantities/totals, session-only draft, and safe demo.")


if __name__ == "__main__":
    main()
