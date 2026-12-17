"""Synthetic regression: custom demo stalls must remain demos after saving them.
Requires Python Playwright with Chromium, Pillow and zxing-cpp. Set AWDA_CHROMIUM
for a custom browser. All external requests are blocked; no contact is made.
"""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from test_join_demo import QuietFileServer, payload
from test_producer_qr_offline import verify_qr


NAME = "Fixture custom demo stall"
SAVED_AR = "كشك تجريبي للاختبار"
CONTACT_HOSTS = {"wa.me", "api.whatsapp.com", "web.whatsapp.com"}


def assert_demo(page):
    expect(page.locator("#app .pill.demo")).to_be_visible()
    assert payload(page.url)["demo"] == 1


def assert_simulation(page, action, arabic):
    before = page.url
    if action == "order":
        page.locator('#app button[data-d="1"]').first.click()
    page.locator("#" + action).click()
    expect(page.locator("#modal.on")).to_be_visible()
    expect(page.locator("#mp")).to_contain_text("واتساب المنتج" if arabic else "opens the producer's WhatsApp")
    expect(page.locator("#mm")).not_to_be_empty()
    assert page.url == before, "Demo action must not leave the stall page"
    page.locator("#mx").click()


def passport(page):
    page.locator('#app a[href="passport.html"]').click()
    expect(page.locator("#stamps .stamp").first).to_be_visible()


def record_ids(page):
    return page.evaluate("""() => {
        const s = AWDA.load();
        return { stamps: s.stamps.map(x => [x.id, x.t]), kept: s.kept.map(x => [x.id, x.t]) };
    }""")


def test_custom_demo(context, origin):
    page = context.new_page()
    page.goto(origin + "/join.html?demo=1", wait_until="domcontentloaded")
    expect(page.locator("#poster svg")).to_be_visible()
    page.locator("#n").fill(NAME)
    page.locator("#nA").fill(SAVED_AR)
    page.locator("#f button[type=submit]").click()
    scanned = verify_qr(page)
    initial = payload(scanned)
    assert initial["n"] == NAME and initial["demo"] == 1 and initial["w"] == "971500000000"
    with context.expect_page() as popup:
        page.locator("#open").click()
    stall = popup.value
    assert_demo(stall)
    assert_simulation(stall, "keep", arabic=False)
    assert_simulation(stall, "order", arabic=False)
    saved = record_ids(stall)
    assert len(saved["stamps"]) == len(saved["kept"]) == 1
    assert saved["stamps"][0][0] == saved["kept"][0][0]
    passport(stall)

    for arabic in (False, True):
        if arabic:
            stall.locator("#langBtn").click()
            expect(stall.locator("html")).to_have_attribute("lang", "ar")
            expect(stall.locator("#kept .k b")).to_have_text(SAVED_AR)
        for selector in ("#stamps a.stamp", "#kept .k a"):
            anchor = stall.locator(selector).first
            href = anchor.get_attribute("href")
            assert href.startswith("s.html#d="), href
            stored = payload(href)
            assert stored.get("demo") == 1, f"{selector} lost the demo marker: {stored}"
            assert "id" not in stored and stored["w"] == "971500000000"
            anchor.click()
            assert_demo(stall)
            expect(stall.locator("#app h1")).to_have_text(SAVED_AR if arabic else NAME)
            assert_simulation(stall, "keep", arabic)
            assert_simulation(stall, "order", arabic)
            assert record_ids(stall) == saved, "Following saved links can't duplicate a stamp or rewrite its date"
            passport(stall)
    page.close()
    stall.close()


def test_real_and_named_links(context, origin):
    page = context.new_page()
    # A distinct custom producer fixture, encoded as a live-style stall. We never click its contact actions.
    page.goto(origin + "/join.html")
    page.locator("#n").fill("Fixture real-style stall")
    page.locator("#w").fill("0500000001")
    page.locator("#i0").fill("Fixture item")
    page.locator("#p0").fill("12.50")
    page.locator("#f button[type=submit]").click()
    real = verify_qr(page)
    assert "demo" not in payload(real)
    page.goto(real)
    expect(page.locator("#app h1")).to_have_text("Fixture real-style stall")
    expect(page.locator("#app .pill.demo")).to_have_count(0)
    page.evaluate("""() => {
        const s = AWDA.load();
        const stamp = s.stamps.find(x => x.p.n === "Fixture real-style stall");
        s.kept.push({id: stamp.id, t: stamp.t, p: stamp.p});
        AWDA.save(s);
    }""")
    passport(page)
    for q in ('#stamps a[title="Fixture real-style stall"]', '#kept .k:has-text("Fixture real-style stall") a'):
        data = payload(page.locator(q).get_attribute("href"))
        assert data["w"] == "971500000001" and "demo" not in data
    page.locator('#kept .k:has-text("Fixture real-style stall") a').click()
    expect(page.locator("#app .pill.demo")).to_have_count(0)
    assert page.evaluate('AWDA.wa("971500000001", "Fixture only")').startswith("https://wa.me/971500000001?")

    page.goto(origin + "/s.html?p=demo-honey")
    expect(page.locator("#app .pill.demo")).to_be_visible()
    assert_simulation(page, "keep", arabic=False)
    passport(page)
    expect(page.locator('#stamps a[href="s.html?p=demo-honey"]')).to_have_count(1)
    expect(page.locator('#kept a[href="s.html?p=demo-honey"]')).to_have_count(1)
    page.close()


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietFileServer, directory=site))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            contacts = []

            def route_request(route):
                url = route.request.url
                if url.startswith(origin + "/"):
                    route.continue_()
                else:
                    if urlsplit(url).hostname in CONTACT_HOSTS:
                        contacts.append(urlsplit(url).hostname)
                    route.abort()

            for scenario in (test_custom_demo, test_real_and_named_links):
                context = browser.new_context(service_workers="block", locale="en-US", device_scale_factor=2)
                context.route("**/*", route_request)
                scenario(context, origin)
                context.close()
            assert not contacts, f"Demo action attempted external contact: {contacts}"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: custom QR/stamp/reorder demo round-trips EN/AR; real and named links unchanged; no contact attempts.")


if __name__ == "__main__":
    main()
