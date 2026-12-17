"""Browser regression for producer QR availability and offline generation.
Requires Python Playwright with Chromium, Pillow and zxing-cpp; AWDA_CHROMIUM
can override the browser executable. All records are fixtures and stay local.
"""
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
import os
from pathlib import Path
from threading import Thread

from PIL import Image
from playwright.sync_api import expect, sync_playwright
import zxingcpp

from test_join_demo import payload
from test_offline_cache import SITE_PATH, TestServer, register


VENDOR = "assets/vendor/qrcode-generator-1.4.4.js"


def verify_qr(page):
    qr = page.locator("#poster svg")
    expect(qr).to_be_visible()
    detected = zxingcpp.read_barcode(Image.open(BytesIO(qr.screenshot())))
    assert detected is not None, "An actual QR decoder must recognize the poster"
    assert detected.text == page.locator("#open").get_attribute("href"), "QR must contain the current validated link"
    expect(page.locator("#qrUnavailable")).to_be_hidden()
    expect(page.locator("#print")).to_be_visible()
    return detected.text


def expect_link_only(page, name):
    expect(page.locator("#out")).to_be_visible()
    expect(page.locator("#qrUnavailable")).to_be_visible()
    expect(page.locator("#poster")).to_be_hidden()
    expect(page.locator("#poster svg")).to_have_count(0)
    expect(page.locator("#print")).to_be_hidden()
    href = page.locator("#open").get_attribute("href")
    assert href and payload(href)["n"] == name, "Fallback link must use the current validated form"
    return href


def test_dependency_missing(browser, join):
    context = browser.new_context(service_workers="block")
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    context.route("**/" + VENDOR, lambda route: route.abort())
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(join, wait_until="domcontentloaded")
    expect(page.locator("#qrUnavailable")).to_contain_text("No printable QR")
    first = expect_link_only(page, "Example: Liwa Sidr Honey")
    page.locator("#copy").click()
    assert page.evaluate("navigator.clipboard.readText()") == first

    page.locator("#n").fill("Revised fixture stall")
    expect(page.locator("#out")).to_be_hidden()
    assert page.locator("#open").get_attribute("href") is None
    page.locator("#f button[type=submit]").click()
    assert expect_link_only(page, "Revised fixture stall") != first
    page.locator("#langBtn").click()
    expect(page.locator("#qrUnavailable")).to_contain_text("غير متاح للطباعة")
    expect(page.locator("#n")).to_have_value("Revised fixture stall")
    with context.expect_page() as popup:
        page.locator("#open").click()
    expect(popup.value.locator("#app .pill.demo")).to_be_visible()
    assert not errors, errors
    context.close()


def test_slow_script_and_encoder_error(browser, join):
    context = browser.new_context(service_workers="block", device_scale_factor=2)
    pending = []
    context.route("**/" + VENDOR, lambda route: pending.append(route))
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(join, wait_until="domcontentloaded")
    expect(page.locator("#qrUnavailable")).to_be_visible()
    old = expect_link_only(page, "Example: Liwa Sidr Honey")
    assert len(pending) == 1
    pending.pop().continue_()
    assert verify_qr(page) == old, "The actual QR should replace the fallback when the script arrives"

    page.evaluate("""() => {
        window.fixtureOriginalQR = window.qrcode;
        window.qrcode = () => { throw new Error("fixture encoder failure"); };
    }""")
    page.locator("#n").fill("Fresh link after encoder failure")
    assert page.locator("#open").get_attribute("href") is None
    page.locator("#f button[type=submit]").click()
    fresh = expect_link_only(page, "Fresh link after encoder failure")
    assert fresh != old
    page.locator("#w").fill("not a number")
    page.locator("#f button[type=submit]").click()
    expect(page.locator("#w")).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#out")).to_be_hidden()
    assert page.locator("#open").get_attribute("href") is None
    page.evaluate("window.qrcode = window.fixtureOriginalQR")
    page.locator("#w").fill("٠٥٠ ٠٠٠ ٠٠٠٠")
    page.locator("#f button[type=submit]").click()
    assert verify_qr(page) == fresh
    assert not errors, errors
    context.close()


def test_offline(browser, base, join, server):
    context = browser.new_context(device_scale_factor=2)
    page = context.new_page()
    page.goto(base + "index.html", wait_until="domcontentloaded")
    register(page)
    assert page.evaluate(
        '(async () => (await (await caches.open("awda-festival-passport-v5")).match("'
        + VENDOR + '")).ok)()'
    ), "Successful installation must precache the local QR code"
    server.mode = "offline"
    try:
        page.goto(join, wait_until="domcontentloaded")
        link = verify_qr(page)
        assert payload(link)["demo"] == 1
        with context.expect_page() as popup:
            page.locator("#open").click()
        expect(popup.value.locator("#app .pill.demo")).to_be_visible()
        assert popup.value.url.startswith(base + "s.html")
    finally:
        server.mode = "normal"
        context.close()


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(TestServer, directory=site))
    server.mode = "normal"
    base = f"http://127.0.0.1:{server.server_port}{SITE_PATH}"
    join = base + "join.html?demo=1"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get("AWDA_CHROMIUM"),
                args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
            )
            test_dependency_missing(browser, join)
            test_slow_script_and_encoder_error(browser, join)
            test_offline(browser, base, join, server)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: missing/slow/throwing encoder, fresh EN/AR link fallback, actual offline QR scan and preview.")


if __name__ == "__main__":
    main()
