"""Public checksum zero-byte regression. Synthetic data only."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from test_demo_walkthrough import PREFIX, SAMPLES, ScopedFileServer, context
from test_ticket_format_only import test_verifier

def test_zero_bytes(browser, origin):
    ctx, actions = context(browser, origin, 390)
    page = ctx.new_page()
    page.add_init_script("Object.defineProperty(crypto, 'getRandomValues', {value: values => values.fill(0)})")
    page.goto(origin + "/s.html?p=" + SAMPLES[0])
    for sample in SAMPLES:
        expect(page).to_have_url(origin + "/s.html?p=" + sample)
        page.locator("#demo-walk-next").click()
    expect(page).to_have_url(origin + "/passport.html")
    code = page.locator("#tickets .ticket .code").first
    expect(code).to_have_text("AW-122222PM")
    before = page.evaluate("localStorage.getItem('awda.v1')")
    page.reload()
    expect(code).to_have_text("AW-122222PM")
    assert page.evaluate("localStorage.getItem('awda.v1')") == before
    page.get_by_role("link", name="Check a sample code").click()
    page.locator("#code").fill("AW-122222PM")
    page.locator("#code").press("Enter")
    expect(page.locator("#res")).to_contain_text("Sample code format matches:")
    expect(page.locator("#res")).to_contain_text("does not confirm ticket issuance")
    page.locator("#code").fill("AW-122222NaN")
    page.locator("#code").press("Enter")
    expect(page.locator("#res")).to_have_text("This code does not pass the sample code check.")
    assert page.evaluate("localStorage.getItem('awda.v1')") == before
    page.evaluate("""() => {
      const state=AWDA.load();
      state.tickets[0].code='AW-122222NaN'; AWDA.save(state);
    }""")
    legacy = page.evaluate("localStorage.getItem('awda.v1')")
    page.goto(origin + "/passport.html")
    expect(code).to_have_text("AW-122222NaN")
    assert page.evaluate("localStorage.getItem('awda.v1')") == legacy
    assert not actions and len(ctx.pages)==1, actions
    ctx.close()

if __name__ == "__main__":
    site = Path(__file__).resolve().parents[1] / "site"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(ScopedFileServer, directory=site)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
                origin=f"http://127.0.0.1:{server.server_port}" + PREFIX
                test_verifier(b, origin)
                test_zero_bytes(b, origin)
                b.close()
        finally:
            server.shutdown()
    print("AWDA public 3-stall demo and strict verifier pass with both normal and zero-byte synthetic tickets; stored rows preserved.")
