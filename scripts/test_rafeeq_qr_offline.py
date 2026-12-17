"""AWDA Rafeeq enrollment QR: local-only mobile/Arabic browser regression.
Requires Python Playwright/Chromium, Pillow and zxing-cpp. Set AWDA_CHROMIUM for
a different browser. Uses a synthetic empty ledger and never contacts anybody.
"""
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
import os
import re
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from PIL import Image
from playwright.sync_api import expect, sync_playwright
import zxingcpp

from test_offline_cache import SITE_PATH, TestServer, register


VENDOR = "assets/vendor/qrcode-generator-1.4.4.js"


class RafeeqServer(TestServer):
    def do_GET(self):
        if self.server.mode != "offline" and urlsplit(self.path).path == SITE_PATH + "data/ledger.csv":
            self.respond(200, "type,producer,rafeeq,aed\n", "text/csv")
        else:
            super().do_GET()


def submit(page, name):
    page.locator("#nm").fill(name)
    page.locator("#f button[type=submit]").click()
    expect(page.locator("#code")).to_have_text(re.compile(r"^R-[A-Z2-9]{4}$"))
    return page.locator("#code").inner_text()


def scan(page):
    image = page.locator("#qr svg")
    expect(image).to_be_visible(timeout=4500)
    qr = zxingcpp.read_barcode(Image.open(BytesIO(image.screenshot())))
    assert qr is not None, "The actual Rafeeq SVG must be scannable"
    assert qr.text == page.locator("#lnk").inner_text()
    return qr.text


def mobile(browser, workers="allow"):
    context = browser.new_context(
        locale="en-US", service_workers=workers, viewport={"width": 390, "height": 844}, device_scale_factor=2
    )
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    return context


def test_offline(browser, base, server):
    context = mobile(browser)
    page = context.new_page()
    page.goto(base + "index.html", wait_until="domcontentloaded")
    register(page)
    server.mode = "offline"
    try:
        page.goto(base + "rafeeq.html", wait_until="domcontentloaded")
        page.locator("#langBtn").click()
        expect(page.locator("html")).to_have_attribute("dir", "rtl")
        code = submit(page, "اسم تجريبي")
        link = scan(page)
        expect(page.locator("#qrUnavailable")).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "RTL mobile must not overflow"
        assert parse_qs(urlsplit(link).query)["r"] == [code]
        assert link.startswith(base + "join.html?")
        expect(page.locator("#qr svg")).to_have_attribute("aria-label", "رمز QR لرابط تسجيل المنتجين")
        page.locator("#langBtn").click()
        expect(page.locator("#qr svg")).to_have_attribute("aria-label", "QR code for your producer sign-up link")
        assert scan(page) == link
        page.locator("#langBtn").click()
        page.locator("#cp").click()
        assert page.evaluate("navigator.clipboard.readText()") == link
        page.goto(link, wait_until="domcontentloaded")
        expect(page.locator("#r")).to_have_value(code)
        page.goto(base + "rafeeq.html", wait_until="domcontentloaded")
        expect(page.locator("#nm")).to_have_value("اسم تجريبي")
        expect(page.locator("#code")).to_have_text(code)
        assert scan(page) == link, "Offline return must preserve the same enrollment link"
    finally:
        server.mode = "normal"
        context.close()


def test_dependency_recovery(browser, base):
    context = mobile(browser, "block")
    pending = []
    context.route("**/" + VENDOR, lambda route: pending.append(route))
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "rafeeq.html", wait_until="domcontentloaded")
    expect(page.locator("#mine")).to_be_hidden()
    code = submit(page, "Sample Rafeeq")
    expect(page.locator("#qrUnavailable")).to_contain_text("Copy the sign-up link")
    expect(page.locator("#qr")).to_be_hidden()
    page.locator("#langBtn").click()
    expect(page.locator("#qrUnavailable")).to_contain_text("انسخ رابط التسجيل")
    link = page.locator("#lnk").inner_text()
    assert parse_qs(urlsplit(link).query)["r"] == [code]
    page.locator("#cp").click()
    assert page.evaluate("navigator.clipboard.readText()") == link

    page.locator("#nm").fill("Unsubmitted edit")
    assert len(pending) == 1
    pending[0].continue_()
    assert scan(page) == link
    expect(page.locator("#qrUnavailable")).to_be_hidden()
    expect(page.locator("#nm")).to_have_value("Unsubmitted edit")
    assert not errors, errors
    context.close()


def test_dependency_unreachable(browser, base):
    context = mobile(browser, "block")
    context.route("**/" + VENDOR, lambda route: route.abort())
    page = context.new_page()
    page.goto(base + "rafeeq.html", wait_until="domcontentloaded")
    code = submit(page, "Missing encoder fixture")
    expect(page.locator("#qrUnavailable")).to_be_visible()
    expect(page.locator("#qr svg")).to_have_count(0)
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("#code")).to_have_text(code)
    expect(page.locator("#qrUnavailable")).to_contain_text("share your Rafeeq code")
    assert parse_qs(urlsplit(page.locator("#lnk").inner_text()).query)["r"] == [code]
    context.close()


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(RafeeqServer, directory=site))
    server.mode = "normal"
    base = f"http://127.0.0.1:{server.server_port}{SITE_PATH}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get("AWDA_CHROMIUM"),
                args=["--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
            )
            test_offline(browser, base, server)
            test_dependency_recovery(browser, base)
            test_dependency_unreachable(browser, base)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: Rafeeq mobile Arabic offline QR scan/prefill; EN/AR fallback, copy and late recovery.")


if __name__ == "__main__":
    main()
