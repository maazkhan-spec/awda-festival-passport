"""AWDA quantity-control names and keyboard behavior in English and Arabic.
Run with Python Playwright/Chromium, Pillow and zxing-cpp. Set AWDA_CHROMIUM for
a custom browser. All fixtures remain on localhost; no WhatsApp link is opened.
"""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from test_join_demo import QuietFileServer, payload
from test_producer_numbers import formatted
from test_producer_qr_offline import verify_qr


ITEMS = ['Honey "Liwa" & Comb', "تمر الخلاص", "Sadu < 1 m"]
PRICES = ["180.50", "45.25", "15.25"]


def named_controls(page, arabic=False):
    verbs = ("تقليل كمية ", "زيادة كمية ") if arabic else ("Decrease quantity for ", "Increase quantity for ")
    names = [verb + item for item in ITEMS for verb in verbs]
    controls = [page.get_by_role("button", name=name, exact=True) for name in names]
    assert len(set(names)) == 6
    expect(page.locator("#app .qty button")).to_have_count(6)
    assert page.locator("#app .qty button").all_text_contents() == ["−", "+"] * 3
    for control in controls:
        expect(control).to_have_count(1, timeout=2500)
    return controls


def tab_to(page, controls):
    page.locator("#keep").focus()
    for control in controls:
        page.keyboard.press("Tab")
        expect(control).to_be_focused()


def quantities(page):
    return [page.locator(f"#q{k}").inner_text() for k in range(3)]


def open_demo(context, origin):
    page = context.new_page()
    page.goto(origin + "/join.html?demo=1", wait_until="domcontentloaded")
    expect(page.locator("#poster svg")).to_be_visible()
    for k, (name, price) in enumerate(zip(ITEMS, PRICES)):
        page.locator(f"#i{k}").fill(name)
        page.locator(f"#p{k}").fill(price)
    page.locator("#f button[type=submit]").click()
    link = verify_qr(page)
    assert payload(link)["demo"] == 1
    assert [item[0] for item in payload(link)["i"]] == ITEMS
    with context.expect_page() as popup:
        page.locator("#open").click()
    page.close()
    stall = popup.value
    expect(stall.locator("#app .pill.demo")).to_be_visible()
    return stall, link


def test_keyboard_and_modal(context, origin):
    page, link = open_demo(context, origin)
    english = named_controls(page)
    expect(page.locator("#order")).to_be_disabled()
    assert quantities(page) == ["0", "0", "0"]
    tab_to(page, english[:4])
    page.keyboard.press("Enter")
    assert quantities(page) == ["0", "1", "0"]
    assert formatted(page.locator("#tot")) == "AED 45.25"
    for control in english[4:]:
        page.keyboard.press("Tab")
        expect(control).to_be_focused()
    page.keyboard.press("Enter")
    assert quantities(page) == ["0", "1", "1"]
    assert formatted(page.locator("#tot")) == "AED 60.50"

    page.locator("#langBtn").click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    arabic = named_controls(page, arabic=True)
    assert quantities(page) == ["0", "1", "1"]
    tab_to(page, arabic[:3])
    page.keyboard.press("Enter")
    assert quantities(page) == ["0", "0", "1"]
    assert "15.25" in formatted(page.locator("#tot"))

    page.locator("#keep").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#modal.on")).to_be_visible()
    expect(page.locator("#mm")).to_contain_text("رمز جوازي")
    page.locator("#mx").click()
    page.locator("#order").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#modal.on")).to_be_visible()
    expect(page.locator("#mm")).to_contain_text(ITEMS[2])
    expect(page.locator("#mm")).not_to_contain_text(ITEMS[1])
    expect(page.locator("#mm")).not_to_contain_text(ITEMS[0])
    assert "15.25" in formatted(page.locator("#mm"))
    assert page.url == link, "Demo actions must never navigate to WhatsApp"
    page.close()


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietFileServer, directory=site))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            context = browser.new_context(service_workers="block", locale="en-US", device_scale_factor=2)
            contact_requests = []

            def route_request(route):
                url = route.request.url
                if url.startswith(origin + "/"):
                    route.continue_()
                else:
                    if urlsplit(url).hostname in {"wa.me", "api.whatsapp.com", "web.whatsapp.com"}:
                        contact_requests.append(url)
                    route.abort()

            context.route("**/*", route_request)
            test_keyboard_and_modal(context, origin)
            assert not contact_requests, contact_requests
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: six localized accessible names in EN/AR; targeted keyboard changes, totals and demo messaging unchanged.")


if __name__ == "__main__":
    main()
