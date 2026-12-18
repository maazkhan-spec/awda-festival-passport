"""AWDA verifier is a read-only format/checksum tool, not ticket authentication."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import re
from threading import Thread
from urllib.parse import quote

from playwright.sync_api import expect, sync_playwright
from test_demo_walkthrough import PREFIX, SAMPLES, ScopedFileServer, context

def test_verifier(browser, origin):
    ctx, actions = context(browser, origin, 390)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Deterministic local fixture yields well-formed codes; no real browser data is involved.
    page.add_init_script("Object.defineProperty(crypto, 'getRandomValues', {value: values => values.fill(31)})")

    # Mint the actual sample tier-1 ticket through public browser actions.
    page.goto(origin + "/s.html?p=" + SAMPLES[0])
    for stall in SAMPLES:
        expect(page).to_have_url(origin + "/s.html?p=" + stall)
        page.locator("#demo-walk-next").click()
    expect(page).to_have_url(origin + "/passport.html")
    value = page.locator("#tickets .ticket .code").first
    expect(value).to_have_text(re.compile(r"^AW-1[2-9A-HJ-NP-Z]{7}$"))
    sample = value.text_content()
    candidates = [sample] + page.evaluate("[AWDA.newTicket(1).code, AWDA.newTicket(2).code]")
    prior = page.evaluate("localStorage.getItem('awda.v1')")
    page.get_by_role("link", name="Check a sample code").click()
    expect(page).to_have_url(origin + "/verify.html")
    expect(page.get_by_role("heading", level=1)).to_have_text("Check a sample ticket code")
    result, code = page.get_by_role("status").filter(has=page.locator(".res")), page.locator("#code")
    # The live region must be present even before content is added.
    expect(page.locator("#res")).to_have_attribute("role", "status")
    expect(page.locator("#res")).to_be_empty()

    # Dates are not encoded. Make any attempt to infer a ticket window fail.
    page.evaluate("() => { AWDA.window = () => { throw new Error('ticket window must not be inferred'); }; }")
    for i, token in enumerate(candidates):
        label = page.evaluate("(i) => AWDA.t('t' + i)", i + 1)
        code.fill(token)
        expect(page.locator("#res")).to_be_empty()
        code.press("Enter")
        expect(result.locator("b")).to_have_text("Sample code format matches: " + label)
        expect(result).to_contain_text("does not confirm ticket issuance")
        expect(result).to_contain_text("a booking, redemption, or payment")
        expect(result).to_contain_text("Intended sample return season: 1 February to 31 October.")
        assert not re.search(r"Real ticket:|Opens |Valid from|20\d{2}", result.text_content())
        assert page.locator("#res .res.ok").count() == 0

    page.locator("#langBtn").click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    expect(code).to_have_attribute("dir", "ltr")
    expect(result.locator("b")).to_contain_text("صيغة الرمز التجريبي مطابقة")
    expect(result).to_contain_text("مطابقة الصيغة لا تؤكد إصدار تذكرة")

    bad = sample[:-1] + ("2" if sample[-1] != "2" else "3")
    code.fill(bad)
    expect(page.locator("#res")).to_be_empty()
    page.locator("#langBtn").click()
    expect(page.locator("#res")).to_be_empty()
    code.press("Enter")
    expect(result).to_have_text("This code does not pass the sample code check.")
    page.locator("#langBtn").click()
    expect(result).to_have_text("هذا الرمز لا يجتاز فحص الرمز التجريبي.")
    for bad_code in ("AW-4" + sample[4:], "unrecognized test fixture"):
        code.fill(bad_code)
        code.press("Enter")
        expect(result).to_have_text("هذا الرمز لا يجتاز فحص الرمز التجريبي.")
    code.fill("")
    code.press("Enter")
    expect(page.locator("#res")).to_be_empty()

    # The prefill wire format still accepts a lowercase/space-normalized code.
    prefill = sample.lower().replace("-", " - ")
    page.goto(origin + "/verify.html?c=" + quote(prefill))
    expect(code).to_have_value(prefill)
    expect(result.locator("b")).to_contain_text("صيغة الرمز التجريبي مطابقة")
    expect(result).to_contain_text("من ١ فبراير إلى ٣١ أكتوبر")
    page.goto(origin + "/verify.html?c=" + quote(bad))
    expect(result).to_have_text("هذا الرمز لا يجتاز فحص الرمز التجريبي.")
    page.locator("#langBtn").click()
    expect(result).to_have_text("This code does not pass the sample code check.")
    assert page.evaluate("localStorage.getItem('awda.v1')") == prior
    assert set(page.evaluate("Object.keys(localStorage)")) <= {"awda.v1", "awda.lang"}
    assert len(ctx.pages) == 1 and not actions and not errors, (actions, errors)
    ctx.close()

if __name__ == "__main__":
    site = Path(__file__).resolve().parents[1] / "site"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(ScopedFileServer, directory=site)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
                test_verifier(browser, f"http://127.0.0.1:{server.server_port}" + PREFIX)
                browser.close()
        finally:
            server.shutdown()
    print("AWDA verifier passed manual/query/Arabic/three-tier, rejection, no-date and storage checks.")
