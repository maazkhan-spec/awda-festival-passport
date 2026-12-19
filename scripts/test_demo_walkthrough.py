"""Behavioral check for three public sample stalls. Uses only local fixtures."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

PREFIX = "/awda-festival-passport"
SAMPLES = ["demo-honey", "demo-dates", "demo-sadu"]

class ScopedFileServer(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def translate_path(self, path):
        local = path[len(PREFIX):] if urlsplit(path).path.startswith(PREFIX + "/") else "/__not_available__"
        return super().translate_path(local)

def context(browser, origin, width):
    ctx = browser.new_context(viewport={"width": width, "height": 844}, service_workers="block", reduced_motion="reduce")
    actions = []

    def restrict(route):
        url, method = route.request.url, route.request.method
        if not url.startswith(origin + "/") or method != "GET":
            if not url.startswith("https://fonts.") and not url.startswith("https://fonts.gstatic.com/"):
                actions.append((url, method))
            route.abort()
        else:
            route.continue_()

    ctx.route("**/*", restrict)
    return ctx, actions

def stamps(page):
    return page.evaluate("AWDA.load().stamps.map(x => x.id)")

def go(page, origin, i):
    expect(page).to_have_url(origin + "/s.html?p=" + SAMPLES[i])
    expect(page.locator("#demo-walk [aria-current='step']")).to_have_count(1)
    page.wait_for_function("document.body.scrollWidth <= innerWidth")

def test_public(browser, origin, width):
    ctx, actions = context(browser, origin, width)
    page = ctx.new_page()
    page.goto(origin + "/index.html")
    page.locator("#demoBtn").focus()
    page.keyboard.press("Enter")
    go(page, origin, 0)
    expect(page.locator("#demo-walk-title")).to_have_text("Sample stall 1 of 3")
    expect(page.locator("#demo-walk-next")).to_have_attribute("href", "s.html?p=demo-dates")
    keep = page.get_by_role("button", name="Keep sample and preview message")
    order = page.get_by_role("button", name="Preview sample order")
    dialog = page.get_by_role("dialog", name="Sample message preview")
    expect(page.get_by_label("Example delivery city (optional)")).to_have_attribute("autocomplete", "off")
    keep.focus()
    page.keyboard.press("Enter")
    expect(dialog).to_be_visible()
    expect(dialog).to_have_accessible_description("This is a preview in your browser. Nothing is sent.")
    expect(page.locator("#mx")).to_be_focused()
    for key in ("Tab", "Tab", "Shift+Tab", "Shift+Tab"):
        page.keyboard.press(key)
        # Chromium may tab to its own toolbar, but no underlying page control may receive focus.
        assert page.evaluate("document.activeElement === document.body || document.querySelector('#modal').contains(document.activeElement)")
    page.locator("#mx").focus()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(keep).to_be_focused()
    expect(order).to_be_disabled()
    page.locator('#app button[data-d="1"]').first.click()
    order.focus()
    page.keyboard.press("Space")
    expect(dialog).to_be_visible()
    page.keyboard.press("Enter")
    expect(dialog).to_have_count(0)
    expect(order).to_be_focused()
    keep.click()
    expect(dialog).to_be_visible()
    page.mouse.click(2, 2)
    expect(dialog).to_have_count(0)
    expect(keep).to_be_focused()
    assert stamps(page) == SAMPLES[:1]
    page.reload()
    go(page, origin, 0)
    assert stamps(page) == SAMPLES[:1]
    page.locator("#demo-walk-next").focus()
    page.keyboard.press("Enter")
    go(page, origin, 1)
    expect(page.locator("#demo-walk-title")).to_have_text("Sample stall 2 of 3")
    page.locator("#langBtn").click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    expect(page.locator("#demo-walk-title")).to_have_text("كشك تجريبي ٢ من ٣")
    expect(page.locator("#demo-walk-next")).to_have_text("التجربة التالية: نسيج السدو")
    ar_keep = page.get_by_role("button", name="احتفظ بالكشك التجريبي وعاين الرسالة")
    ar_keep.focus()
    page.keyboard.press("Space")
    ar_dialog = page.get_by_role("dialog", name="معاينة رسالة تجريبية")
    expect(ar_dialog).to_have_accessible_description("هذه معاينة في متصفحك. لن يُرسل أي شيء.")
    ar_dialog.get_by_role("button", name="أغلق المعاينة").click()
    expect(ar_keep).to_be_focused()
    page.locator("#demo-walk-next").click()
    go(page, origin, 2)
    expect(page.locator("html")).to_have_attribute("lang", "ar")
    expect(page.locator("#demo-walk-title")).to_have_text("كشك تجريبي ٣ من ٣")
    assert stamps(page) == SAMPLES
    page.locator("#demo-walk-next").click()
    expect(page).to_have_url(origin + "/passport.html")
    expect(page.locator("#stamps a.stamp")).to_have_count(3)
    expect(page.locator("#tickets .ticket .code").first).to_have_text(re.compile(r"^AW-1[2-9A-HJ-NP-Z]{7}$"))
    assert page.evaluate("AWDA.load().tickets.filter(t=>t.tier===0).length") == 1
    assert page.evaluate("Object.keys(localStorage).sort()") == ["awda.lang", "awda.v1"]
    page.go_back()
    go(page, origin, 2)
    page.reload()
    go(page, origin, 2)
    assert stamps(page) == SAMPLES
    assert page.evaluate("AWDA.load().tickets.filter(t=>t.tier===0).length") == 1
    assert len(ctx.pages) == 1 and not actions, actions
    ctx.close()

def test_other_flows(browser, origin):
    ctx, actions = context(browser, origin, 1280)
    page = ctx.new_page()
    page.goto(origin + "/index.html")
    page.evaluate("""() => {
      const state=AWDA.load(), id='preexisting-test-only', p={id,n:'Fixture',c:'honey',tw:'liwa',i:[]};
      state.stamps.push({id,t:123,p}); state.kept.push({id,t:456,p});
      state.orders.push({id,ref:'Earlier fixture',total:12}); state.city='Fixture city'; AWDA.save(state);
    }""")
    page.goto(origin + "/s.html?p=demo-honey")
    go(page, origin, 0)
    assert stamps(page) == ["preexisting-test-only","demo-honey"]
    assert page.evaluate("""() => {
      const s=AWDA.load();
      return s.kept[0].t===456 && s.orders[0].ref==='Earlier fixture' && s.city==='Fixture city';
    }""")
    # An encoded sample is not one of the canonical top-level guide entry points.
    code = page.evaluate("""AWDA.encodeStall({n:'Encoded fixture',c:'honey',tw:'liwa',w:'fixture',demo:1,i:[]})""")
    page.goto(origin + "/index.html")
    page.goto(origin + "/s.html?p=demo-honey#d=" + code)
    expect(page.locator("#app h1")).to_contain_text("Encoded fixture")
    expect(page.locator("#demo-walk")).to_have_count(0)
    # Live-style controls still have the existing WhatsApp copy; never activate them.
    raw = page.evaluate("""AWDA.encodeStall({n:'Non-demo fixture',c:'honey',tw:'liwa',w:'971501234567',i:[['Fixture',3]]})""")
    page.goto(origin + "/s.html#d=" + raw)
    expect(page.get_by_role("button", name="Keep this producer on WhatsApp")).to_be_visible()
    expect(page.get_by_role("button", name="Order on WhatsApp")).to_be_visible()
    expect(page.get_by_label("Deliver to")).to_have_attribute("autocomplete", "address-level2")
    expect(page.locator("#demo-walk")).to_have_count(0)
    assert len(ctx.pages) == 1 and not actions, actions
    ctx.close()

    ctx, actions = context(browser, origin, 390)
    page = ctx.new_page()
    page.goto(origin + "/test.html")
    page.locator("#consent").check()
    page.locator('button[data-open="s.html?p=demo-honey"]').click()
    frame = page.frame_locator("#frame")
    expect(frame.locator(".pill.demo")).to_be_visible()
    expect(frame.locator("#demo-walk")).to_have_count(0)
    expect(page.locator("#pstate")).to_contain_text("1 of 3")
    assert not actions, actions
    ctx.close()

def run(browser, origin):
    for width in (320, 390):
        test_public(browser, origin, width)
    test_other_flows(browser, origin)

if __name__ == "__main__":
    site = Path(__file__).resolve().parents[1] / "site"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(ScopedFileServer, directory=site)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
                run(browser, f"http://127.0.0.1:{server.server_port}" + PREFIX)
                browser.close()
        finally:
            server.shutdown()
    print("AWDA public sample walkthrough, scope, Arabic, reload and research checks passed.")
