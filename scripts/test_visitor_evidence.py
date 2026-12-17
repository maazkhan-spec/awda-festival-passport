"""Browser regression for AWDA visitor-test evidence. Requires Python Playwright
and its Chromium (or set AWDA_CHROMIUM). Runs locally with fixtures only.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import re
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class QuietFileServer(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def test_visitor(page, origin):
    page.goto(origin + "/index.html")
    page.evaluate("""() => {
        const A = window.AWDA, s = A.load();
        const ids = ["historic-other-1", "historic-other-2", "demo-honey"];
        const p = id => ({id, n: "Fixture " + id, w: "", demo: true, c: "honey", tw: "liwa"});
        s.stamps.push(...ids.map(id => ({id, t: Date.now(), p: p(id)})));
        s.kept.push({id: "demo-honey", t: Date.now(), p: p("demo-honey")});
        s.orders.push({id: "historic-other-1", t: Date.now(), ref: "old-order"});
        A.syncTickets(s);
        A.save(s);
        A.setLang("en");
    }""")
    page.goto(origin + "/test.html")
    page.locator("#consent").check()
    state = page.locator("#pstate")
    expect(state).to_have_text("Demo stalls visited in this test: 0 of 3. New passport stamps: 0.")
    frame = page.frame_locator("#frame")
    with page.context.expect_page() as other:
        page.evaluate("window.open('s.html?p=demo-honey')")
    other.value.locator("#app .pill.demo").wait_for()
    expect(state).to_contain_text("0 of 3")
    other.value.close()

    def open_stall(stall):
        page.locator(f'button[data-open="s.html?p={stall}"]').click()

    page.locator("#make").click()
    expect(page.locator("#wa")).to_have_attribute("href", re.compile(r"^https://wa\.me/"))
    open_stall("demo-honey")
    expect(state).to_contain_text("1 of 3. New passport stamps: 0.")
    expect(page.locator("#out")).to_be_hidden()
    assert page.locator("#wa").get_attribute("href") is None
    page.locator("#make").click()
    frame.locator("#keep").click()
    frame.locator("#modal.on").wait_for()
    expect(page.locator("#out")).to_be_hidden()
    assert page.locator("#mail").get_attribute("href") is None
    frame.locator("#mx").click()
    page.locator("#make").click()
    frame.locator('#app button[data-d="1"]').first.click()
    frame.locator("#order").click()
    frame.locator("#modal.on").wait_for()
    expect(page.locator("#out")).to_be_hidden()
    frame.locator("#mx").click()
    open_stall("demo-honey")

    open_stall("demo-dates")
    expect(state).to_contain_text("2 of 3. New passport stamps: 1.")
    open_stall("demo-sadu")
    expect(state).to_have_text("All three demo stalls visited in this test. New passport stamps: 2.")
    page.locator('button[data-open="passport.html"]').click()
    page.locator("#make").click()
    expect(page.locator("#txt")).to_contain_text(
        "3 of 3 demo stalls visited, 2 new passport stamp(s), 1 demo stall(s) tried with Keep, "
        "1 demo order attempt(s), 1 new passport ticket(s)"
    )
    assert page.evaluate("""() => {
        const s = window.AWDA.load();
        return s.stamps.length === 5 && s.tickets.length === 2 && s.orders.length === 2
            && s.stamps.some(x => x.id === "historic-other-2") && s.orders.some(x => x.ref === "old-order");
    }"""), "Test should not clear historical passport entries"

    page.locator('input[name="role"][value="producer"]').check()
    expect(page.locator("#frame")).to_be_hidden()
    page.locator("#mins").fill("4")
    page.locator("#make").click()
    expect(page.locator("#txt")).to_contain_text("Made a stall page in: 4 min")
    expect(page.locator("#txt")).not_to_contain_text("This test session")
    page.locator('input[name="role"][value="visitor"]').check()
    expect(state).to_contain_text("All three")

    page.locator("#where").fill("Fixture town")
    page.locator("#liked").fill("Private previous tester feedback")
    page.locator('input[name="easy"][value="5"]').check()
    page.locator('input[name="role"][value="producer"]').check()
    page.locator("#consent").uncheck()
    expect(page.locator("#out")).to_be_hidden()
    assert page.locator("#wa").get_attribute("href") is None
    page.locator("#consent").check()
    expect(page.locator('input[name="role"][value="visitor"]')).to_be_checked()
    expect(page.locator("#where")).to_have_value("")
    expect(page.locator("#mins")).to_have_value("")
    expect(page.locator("#liked")).to_have_value("")
    expect(page.locator('input[name="easy"]:checked')).to_have_count(0)
    page.locator("#langBtn").click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    expect(state).to_contain_text("0 من 3")
    open_stall("demo-honey")
    expect(state).to_contain_text("1 من 3")
    expect(frame.locator("#app h1")).to_contain_text("عسل السدر")
    open_stall("demo-dates")
    expect(state).to_contain_text("2 من 3")
    open_stall("demo-sadu")
    expect(state).to_contain_text("الأختام الجديدة في الجواز: 0.")
    expect(state).to_contain_text("زرت الأكشاك التجريبية الثلاثة")
    page.locator("#make").click()
    expect(page.locator("#txt")).to_contain_text(
        "3 of 3 demo stalls visited, 0 new passport stamp(s), 0 demo stall(s) tried with Keep, "
        "0 demo order attempt(s), 0 new passport ticket(s)"
    )
    page.locator("#liked").fill("Fixture feedback")
    expect(page.locator("#out")).to_be_hidden()
    page.reload()
    page.locator("#consent").check()
    expect(state).to_contain_text("0 من 3")


def test_storage_unavailable(browser, origin):
    context = browser.new_context(service_workers="block")
    context.route("**/*", lambda route: (route.continue_() if route.request.url.startswith(origin + "/") else route.abort()))
    context.add_init_script("""(() => {
        const real = window.localStorage;
        Object.defineProperty(window, "localStorage", { value: {
            getItem: key => real.getItem(key),
            setItem: (key, value) => {
                if (key === "awda.v1") throw new DOMException("Fixture storage failure", "QuotaExceededError");
                real.setItem(key, value);
            }
        } });
    })()""")
    page = context.new_page()
    page.goto(origin + "/test.html")
    assert page.evaluate("""() => {
        try { localStorage.setItem("awda.v1", "{}"); } catch (e) { return e.name === "QuotaExceededError"; }
        return false;
    }"""), "Fixture did not block passport writes"
    page.locator("#consent").check()
    for n, stall in enumerate(("demo-honey", "demo-dates", "demo-sadu"), 1):
        page.locator(f'button[data-open="s.html?p={stall}"]').click()
        expect(page.locator("#pstate")).to_contain_text(f"{n} of 3" if n < 3 else "All three")
    page.locator("#make").click()
    expect(page.locator("#txt")).to_contain_text(
        "3 of 3 demo stalls visited, 0 new passport stamp(s), 0 demo stall(s) tried with Keep, "
        "0 demo order attempt(s), 0 new passport ticket(s)"
    )
    context.close()


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietFileServer, directory=site))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            context = browser.new_context(service_workers="block", viewport={"width": 390, "height": 844})
            context.route("**/*", lambda route: (route.continue_() if route.request.url.startswith(origin + "/") else route.abort()))
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            test_visitor(page, origin)
            assert not errors, errors
            context.close()
            test_storage_unavailable(browser, origin)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: scoped demo evidence, stale results hidden, old passport preserved, EN/AR, storage failure.")


if __name__ == "__main__":
    main()
