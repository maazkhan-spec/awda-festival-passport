"""Phone-width same-tab cover link and unchanged printable QR. Local fixtures only."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import re
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from test_demo_walkthrough import PREFIX, SAMPLES, ScopedFileServer, context

def smoke(browser, origin, no_encoder):
    ctx, actions=context(browser, origin, 320)
    if no_encoder:
        ctx.route("**/qrcode-generator-1.4.4.js", lambda route: route.abort())
    page=ctx.new_page()
    page.on("pageerror", lambda error: actions.append(("pageerror", str(error))))
    page.add_init_script("Object.defineProperty(crypto, 'getRandomValues', {value: values=>values.fill(0)})")
    page.set_viewport_size({"width":320, "height":740})
    page.goto(origin+"/pitch.html")
    expect(page.locator(".slide")).to_have_count(8)
    link=page.get_by_role("link",name="Open the Sidr honey sample stall")
    expect(link).to_be_visible()
    expect(link).to_have_attribute("href","s.html?p=demo-honey")
    assert link.get_attribute("target") is None
    # Real tab navigation should reach the cover link first and show a focus indicator.
    page.keyboard.press("Tab")
    expect(link).to_be_focused()
    expect(link).to_be_in_viewport()
    box=link.bounding_box()
    assert box["height"]>=44 and box["width"]>=44 and box["x"]>=0 and box["x"]+box["width"]<=320
    assert link.evaluate("el => getComputedStyle(el).outlineStyle !== 'none'")
    assert page.evaluate("document.body.scrollWidth<=innerWidth")
    if no_encoder:
        expect(page.locator("#qr svg")).to_have_count(0)
    else:
        expect(page.locator("#qr svg")).to_be_visible()
        qr=page.locator("#qr svg").evaluate("el=>el.outerHTML")
        page.emulate_media(media="print")
        expect(page.locator(".cover-demo-link")).to_be_hidden()
        expect(page.get_by_text("Scan to try a demo stall",exact=True)).to_be_visible()
        assert page.locator("#qr svg").evaluate("el=>el.outerHTML")==qr
        page.emulate_media(media="screen")
        link.focus()
        expect(link).to_be_focused()

    page.keyboard.press("Enter")
    for stall in SAMPLES:
        expect(page).to_have_url(origin+"/s.html?p="+stall)
        page.locator("#demo-walk-next").click()
    expect(page).to_have_url(origin+"/passport.html")
    expect(page.locator("#stamps a.stamp")).to_have_count(3)
    expect(page.locator("#tickets .ticket .code").first).to_have_text(re.compile(r"^AW-1[2-9A-HJ-NP-Z]{7}$"))
    assert page.evaluate("AWDA.load().tickets.filter(t=>t.tier===0).length") == 1
    assert not actions and len(ctx.pages)==1, actions
    ctx.close()

if __name__=="__main__":
    site=Path(__file__).resolve().parents[1]/"site"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(ScopedFileServer,directory=site)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
                origin=f"http://127.0.0.1:{server.server_port}"+PREFIX
                smoke(b,origin,no_encoder=False)
                smoke(b,origin,no_encoder=True)
                b.close()
        finally:
            server.shutdown()
    print("AWDA 320px cover link passed native keyboard, print hiding, QR fallback, one-tab sample journey, and no externally sent action.")
