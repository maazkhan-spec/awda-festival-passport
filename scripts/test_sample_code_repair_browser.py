"""Explicit on-device repair for a legacy sample code, evaluated with local fixtures only."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread
from urllib.parse import quote

from playwright.sync_api import expect, sync_playwright
from test_demo_walkthrough import PREFIX, SAMPLES, ScopedFileServer, context

LEGACY = "AW-122222NaN"
REPAIRED = "AW-122222PM"

def regression(browser, origin):
    ctx, actions = context(browser, origin, 390)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""(() => {
      const set=Storage.prototype.setItem;
      window.fixtureWrites=0; window.fixtureDeny=false;
      Storage.prototype.setItem=function(key,value) {
        if (key==='awda.v1') {
          if (window.fixtureDeny) throw new DOMException('fixture only','QuotaExceededError');
          window.fixtureWrites++;
        }
        return set.call(this,key,value);
      };
      Object.defineProperty(crypto,'getRandomValues',{value: values=>values.fill(0)});
    })()""")
    page.goto(origin + "/s.html?p=" + SAMPLES[0])
    for stall in SAMPLES:
        expect(page).to_have_url(origin + "/s.html?p=" + stall)
        page.locator("#demo-walk-next").click()
    expect(page).to_have_url(origin + "/passport.html")
    code = page.locator("#tickets .ticket .code").first
    expect(code).to_have_text(REPAIRED)
    button = page.locator("#repair-sample-code")
    expect(button).to_be_hidden()

    page.evaluate("""legacy => {
      const s=AWDA.load();
      s.tickets[0].code=legacy;
      s.tickets[0].fixtureUnknown={opaque:"preserve"};
      s.orders.push({id:"fixture",ref:"prior sample reference",total:14,t:321});
      s.city="Unsent fixture city"; s.demoDraft={example:"keep me"};
      for (const id of ["prior-fixture-a","prior-fixture-b"]) {
        s.stamps.push({id,t:300,p:{id,n:"Earlier fixture",c:"honey",tw:"liwa",demo:0}});
      }
      AWDA.save(s);
    }""", LEGACY)
    key = "localStorage.getItem('awda.v1')"
    old = page.evaluate(key)
    assert len(json.loads(old)["stamps"]) == 5 and len(json.loads(old)["tickets"]) == 1
    page.reload()
    expect(code).to_have_text(LEGACY)
    second = page.locator("#tickets .ticket .code").nth(1)
    expect(second).to_have_text("—")
    expect(button).to_have_text("Repair sample code")
    expect(button).to_be_visible()
    assert page.evaluate(key) == old and page.evaluate("fixtureWrites") == 0

    page.locator("#langBtn").click()
    expect(page.locator("html")).to_have_attribute("dir","rtl")
    expect(button).to_have_text("أصلح الرمز التجريبي")
    assert page.evaluate(key) == old and page.evaluate("fixtureWrites") == 0
    page.locator("#langBtn").click()

    button.focus()
    page.keyboard.press("Enter")
    expect(code).to_have_text(REPAIRED)
    expect(button).to_be_hidden()
    expect(page.locator("#repair-status")).to_contain_text("Sample code repaired on this device.")
    expect(page.locator("#repair-status")).to_contain_text("does not confirm a booking or redemption")
    expect(page.locator("#repair-status")).to_be_focused()
    expected = json.loads(old)
    expected["tickets"][0]["code"] = REPAIRED
    assert json.loads(page.evaluate(key)) == expected
    expect(second).to_have_text("—")
    assert page.evaluate("fixtureWrites") == 1
    # Ordinary progression can run on a later load, not before or during repair.
    page.reload()
    expect(code).to_have_text(REPAIRED)
    expect(button).to_be_hidden()
    expect(second).to_have_text("AW-22222222")
    progressed = json.loads(page.evaluate(key))
    assert progressed["tickets"].pop()["tier"] == 1
    assert progressed == expected

    page.goto(origin + "/verify.html?c=" + quote(LEGACY))
    expect(page.locator("#res")).to_have_text("This code does not pass the sample code check.")
    page.goto(origin + "/verify.html?c=" + quote(REPAIRED))
    expect(page.locator("#res")).to_contain_text("Sample code format matches:")

    page.goto(origin + "/passport.html")
    page.evaluate("""legacy => {
      const s=AWDA.load();s.tickets[0].code=legacy;AWDA.save(s);
    }""",LEGACY)
    page.reload()
    expect(button).to_be_visible()
    denied_before=page.evaluate(key)
    page.evaluate("fixtureDeny=true")
    button.click()
    expect(page.locator("#repair-status")).to_have_text("Could not confirm the repair was saved on this device.")
    expect(code).to_have_text(LEGACY)
    assert page.evaluate(key)==denied_before and page.evaluate("fixtureWrites")==0

    # A stale button cannot overwrite a valid code or data changed elsewhere in the browser.
    page.evaluate("""good => {
      fixtureDeny=false;
      const s=AWDA.load();s.tickets[0].code=good; s.city='Concurrent fixture'; AWDA.save(s);
    }""",REPAIRED)
    concurrent=page.evaluate(key)
    button.click()
    expect(page.locator("#repair-status")).to_contain_text("The passport changed before repair")
    expect(button).to_be_hidden()
    expect(code).to_have_text(REPAIRED)
    assert page.evaluate(key)==concurrent
    assert not errors and not actions and len(ctx.pages)==1, (errors,actions)
    ctx.close()

if __name__ == "__main__":
    site=Path(__file__).resolve().parents[1]/"site"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(ScopedFileServer,directory=site)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
                regression(b,f"http://127.0.0.1:{server.server_port}"+PREFIX)
                b.close()
        finally:
            server.shutdown()
    print("AWDA Passport repair passed explicit keyboard/Arabic, read-only load, storage failure and stale-state Chromium checks.")
