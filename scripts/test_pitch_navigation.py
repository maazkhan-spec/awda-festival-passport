"""AWDA pitch's native controls and actual slide positions. Uses local fixtures only."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from test_demo_walkthrough import PREFIX, ScopedFileServer, context

# Use actual slide tops, including oversized slides on narrow screens.
INDEX = """() => {
  const deck=document.querySelector('#deck'), edge=deck.getBoundingClientRect().top;
  return [...deck.querySelectorAll('.slide')].reduce((i,s,k)=>s.getBoundingClientRect().top<=edge+2?k:i,0);
}"""

def at(page, index):
    page.wait_for_function("(index) => (" + INDEX + ")() === index", arg=index, timeout=3000)

def jump(page, index):
    page.evaluate("""i => {
      const d=document.querySelector('#deck'), slide=d.querySelectorAll('.slide')[i];
      d.scrollTo(0, slide.getBoundingClientRect().top - d.getBoundingClientRect().top + d.scrollTop);
    }""", index)
    at(page, index)

def check(browser, origin, width):
    ctx, actions = context(browser, origin, width)
    page = ctx.new_page()
    page.on("pageerror", lambda err: actions.append(("pageerror", str(err))))
    page.goto(origin + "/pitch.html")
    expect(page.locator(".slide")).to_have_count(8)
    evidence = page.get_by_role("link", name="Evidence")
    expect(evidence).to_have_attribute("href", "impact.html#evidence")
    pdf = page.get_by_role("link", name="Draft PDF")
    expect(pdf).to_have_attribute("href", "deck.pdf")
    assert pdf.get_attribute("download") is not None

    prev = page.get_by_role("button", name="Previous slide")
    next_button = page.get_by_role("button", name="Next slide")
    jump(page, 2)
    prev.focus()
    page.keyboard.press("Space")
    at(page, 1)
    next_button.focus()
    page.keyboard.press("Space")
    at(page, 2)
    page.keyboard.press("Enter")
    at(page, 3)
    prev.focus()
    page.keyboard.press("Enter")
    at(page, 2)

    # Modified shortcuts and key events already handled by local controls must not be intercepted.
    assert page.evaluate("""() => document.body.dispatchEvent(new KeyboardEvent('keydown',
      {key:'ArrowRight',ctrlKey:true,bubbles:true,cancelable:true}))""")
    assert not page.evaluate("""() => {
      document.body.addEventListener('keydown',event=>event.preventDefault(),{once:true});
      return document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true,cancelable:true}));
    }""")
    at(page, 2)

    # Links receive native events rather than pitch navigation taking ownership of Space.
    for link in (evidence, pdf):
        link.focus()
        assert link.evaluate("""el => el.dispatchEvent(new KeyboardEvent('keydown',
          {key:' ',bubbles:true,cancelable:true}))""")
    at(page, 2)

    pdf.blur()
    page.keyboard.press("PageDown")
    at(page, 3)
    page.keyboard.press("ArrowUp")
    at(page, 2)

    if width == 390:
        # Force a long earlier slide so a height-ratio estimate would choose a different index.
        # This does not change product content; it models an oversized mobile slide.
        page.locator(".slide").nth(1).evaluate("x => x.style.minHeight='1800px'")
        jump(page, 3)
        assert page.evaluate("""() => {
          const d=document.querySelector('#deck');
          return Math.round(d.scrollTop/d.clientHeight)!==3;
        }""")
        next_button.click()
        at(page, 4)
        prev.click()
        at(page, 3)
        prev.focus()
        page.keyboard.press("Space")
        at(page, 2)
    assert not actions and len(ctx.pages)==1, actions
    ctx.close()

if __name__ == "__main__":
    site=Path(__file__).resolve().parents[1]/"site"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(ScopedFileServer,directory=site)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
                origin=f"http://127.0.0.1:{server.server_port}"+PREFIX
                for width in (390,1280):
                    check(browser,origin,width)
                browser.close()
        finally:
            server.shutdown()
    print("AWDA pitch navigation passed phone and desktop: native Space/Enter, foreground controls, background shortcuts and oversized slides.")
