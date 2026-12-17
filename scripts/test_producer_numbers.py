"""AWDA bilingual producer prices: real QR decode and visitor preview, with local fixtures.

Requires Python Playwright with Chromium, Pillow and zxing-cpp. AWDA_QR_JS points
to the app's pinned qrcode-generator@1.4.4/qrcode.min.js. Set AWDA_CHROMIUM to use
a different browser binary. Test traffic stays on localhost; no live contact.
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

from test_join_demo import QuietFileServer, payload


DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")


def formatted(locator):
    return locator.inner_text().translate(DIGITS)


def check_qr(qr, expected):
    scanned = zxingcpp.read_barcode(Image.open(BytesIO(qr.screenshot())))
    assert scanned is not None and scanned.text == expected, "The SVG QR must encode the checked stall URL"


def test_round_trip(page, origin):
    page.goto(origin + "/join.html?demo=1")
    qr = page.locator("#poster svg")
    preview_url = page.locator("#open")
    submit = page.locator("#f button[type=submit]")
    qr.wait_for()

    page.fill("#w", "050 000 0000")
    page.fill("#p0", "180.50")
    page.fill("#p1", "2,345.67")
    page.fill("#p2", "")
    submit.click()
    english_url = preview_url.get_attribute("href")
    check_qr(qr, english_url)
    english = payload(english_url)
    assert english["demo"] == 1 and english["w"] == "971500000000"
    assert [price for _, price in english["i"]] == [180.5, 2345.67, 0]

    page.locator("#langBtn").click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    page.fill("#w", "٠٥٠ ٠٠٠ ٠٠٠٠")
    page.fill("#p0", "١٨٠٫٥٠")
    page.fill("#p1", "180٫50")
    page.fill("#p2", "۱٬۲۳۴٫۷۵")
    submit.click()
    qr.wait_for(timeout=2500)
    link = preview_url.get_attribute("href")
    assert link and payload(link)["w"] == "971500000000"
    assert [price for _, price in payload(link)["i"]] == [180.5, 180.5, 1234.75]
    check_qr(qr, link)

    with page.context.expect_page() as popup:
        preview_url.click()
    stall = popup.value
    expect(stall.locator("#app .pill.demo")).to_be_visible()
    assert "180.50" in formatted(stall.locator("#app .item .p").first)
    assert "1,234.75" in formatted(stall.locator("#app .item .p").nth(2))
    stall.locator('#app button[data-d="1"]').nth(0).click()
    stall.locator('#app button[data-d="1"]').nth(2).click()
    assert "1,415.25" in formatted(stall.locator("#tot"))
    stall.locator("#order").click()
    expect(stall.locator("#modal.on")).to_be_visible()
    assert "180.50" in formatted(stall.locator("#mm"))
    assert "1,415.25" in formatted(stall.locator("#mm"))
    assert stall.url.startswith(origin + "/s.html")
    stall.locator("#mx").click()
    stall.locator("#langBtn").click()
    expect(stall.locator("html")).to_have_attribute("lang", "en")
    assert formatted(stall.locator("#tot")) == "AED 1,415.25"
    stall.locator("#langBtn").click()
    stall.close()

    for phone, expected in [
        ("۵۰-۰۰۰-۰۰۰۰", "971500000000"),
        ("+۹۷۱ (۵۰) ۰۰۰ ۰۰۰۰", "971500000000"),
        ("۰۰۹۷۱ ۵۰ ۰۰۰ ۰۰۰۰", "971500000000"),
        ("971500000000", "971500000000"),
        ("٠٢ ٠٠٠ ٠٠٠٠", "97120000000"),
        ("+971 ٢ ٠٠٠ ٠٠٠٠", "97120000000"),
    ]:
        page.fill("#w", phone)
        submit.click()
        assert payload(preview_url.get_attribute("href"))["w"] == expected, phone

    for k in range(4):
        page.fill(f"#i{k}", f"High-boundary fixture {k}")
        page.fill(f"#p{k}", "999999999.99")
    submit.click()
    assert all(price == 999999999.99 for _, price in payload(preview_url.get_attribute("href"))["i"])
    with page.context.expect_page() as popup:
        preview_url.click()
    high = popup.value
    expect(high.locator("#app .pill.demo")).to_be_visible()
    high.locator('#app button[data-d="1"]').evaluate_all(
        "buttons => buttons.forEach(button => { for (let i = 0; i < 99; i++) button.click(); })"
    )
    assert "395,999,999,996.04" in formatted(high.locator("#tot"))
    high.close()


def test_draft_and_errors(page, origin):
    page.goto(origin + "/join.html")
    assert page.locator("#n").input_value() == "", "Demo edits must not become a real draft"
    page.fill("#n", "Fixture producer")
    page.fill("#w", "۰۵۰ ۰۰۰ ۰۰۰۰")
    page.fill("#i0", "Synthetic dates")
    page.fill("#p0", "١٢،٣٤")
    page.reload()
    expect(page.locator("#w")).to_have_value("۰۵۰ ۰۰۰ ۰۰۰۰")
    expect(page.locator("#p0")).to_have_value("١٢،٣٤")
    page.locator("#langBtn").click()
    expect(page.locator("#p0")).to_have_value("١٢،٣٤")
    submit = page.locator("#f button[type=submit]")
    for price in ("١٢،٣٤", "180,50", "-180.50", "1e3", "123.456", "1.2.3", "١٢٬٣٤", "AED 180", "1 2", "1000000000", "227454526634.83"):
        page.fill("#p0", price)
        submit.click()
        expect(page.locator("#p0")).to_have_attribute("aria-invalid", "true")
        expect(page.locator("#p0")).to_be_focused()
        expect(page.locator("#out")).to_be_hidden()
        assert page.locator("#open").get_attribute("href") is None
    page.fill("#p0", "1 234.50")
    submit.click()
    assert payload(page.locator("#open").get_attribute("href"))["i"] == [["Synthetic dates", 1234.5]]

    for phone in ("+١ ٥٠ ٠٠٠ ٠٠٠٠", "call 0500000000", "0500000000999", "050(0000000", "+971 0500000000"):
        page.fill("#w", phone)
        expect(page.locator("#out")).to_be_hidden()
        submit.click()
        expect(page.locator("#w")).to_have_attribute("aria-invalid", "true")
        expect(page.locator("#w")).to_be_focused()
        assert page.locator("#open").get_attribute("href") is None

    page.fill("#w", "0500000000")
    page.fill("#p1", "12.50")
    submit.click()
    expect(page.locator("#i1")).to_have_attribute("aria-invalid", "true")
    page.locator("#langBtn").click()
    expect(page.locator("#p1")).to_have_value("12.50")
    expect(page.locator("#i1")).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#err")).to_contain_text("اسم المنتج")
    page.fill("#p1", "")
    page.fill("#p0", ".5")
    submit.click()
    assert payload(page.locator("#open").get_attribute("href"))["i"] == [["Synthetic dates", 0.5]]


def main():
    root = Path(__file__).resolve().parents[1] / "site"
    qr_js = Path(os.environ["AWDA_QR_JS"]).resolve()
    assert qr_js.is_file()
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietFileServer, directory=root))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            context = browser.new_context(service_workers="block", viewport={"width": 1200, "height": 960}, device_scale_factor=2)
            def local(route):
                if route.request.url.startswith(origin + "/"):
                    route.continue_()
                elif route.request.url == "https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js":
                    route.fulfill(path=qr_js, content_type="text/javascript")
                else:
                    route.abort()
            context.route("**/*", local)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            test_round_trip(page, origin)
            test_draft_and_errors(page, origin)
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: English/Arabic QR scan, normalized phone and prices, precise orders, raw drafts and validation.")


if __name__ == "__main__":
    main()
