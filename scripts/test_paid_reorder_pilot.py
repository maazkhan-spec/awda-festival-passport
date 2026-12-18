"""Synthetic field-log guard regression. Requires Python Playwright and Chromium.
Use --baseline to show that the old form stages a reorder with a blank amount.
All requests are local fixtures; no live ledger, proof or contact is accessed.
"""
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import sys
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def stored(page, key):
    return page.evaluate("(key) => JSON.parse(localStorage.getItem(key) || 'null')", key)


def assert_never_staged(page, prior=None):
    assert stored(page, "awda.log.paid") == prior


def confirmed(page, privacy=True):
    # Chromium keyboard activation, not a JS update of the checked property.
    selectors = ["#sourceOk", "#paidOk"]
    if privacy:
        selectors.append("#privateOk")
    for selector in selectors:
        control = page.locator(selector)
        expect(control).not_to_be_checked()
        control.focus()
        page.keyboard.press("Space")
        expect(control).to_be_checked()


def switch(page, event):
    page.locator("#type").select_option(event)


def run_baseline(page):
    switch(page, "reorder")
    page.locator("#producer").fill("P01-honey")
    page.locator('button[type="submit"]').click()
    rows = stored(page, "awda.log")
    assert rows and list(csv.reader(rows))[0][5] == ""
    print("BASELINE: a blank-AED reorder reaches ordinary draft storage without proof checks.")


def run_guard(page):
    page.evaluate("""() => localStorage.setItem("awda.log", JSON.stringify([
      "2026-12-17,keep,P01-honey,liwa,,,local-ordinary.jpg,Ordinary fixture",
      "2026-12-17,reorder,P01-honey,liwa,,,old-unchecked.jpg,LEGACY_UNVERIFIED_FIXTURE"
    ]))""")
    page.reload()
    expect(page.locator("#legacyHint")).to_be_visible()
    expect(page.locator("#out")).not_to_contain_text("LEGACY_UNVERIFIED_FIXTURE")
    page.locator("#copy").click()
    expect(page.locator("#out")).to_contain_text("Ordinary fixture")
    assert "LEGACY_UNVERIFIED_FIXTURE" not in page.evaluate("navigator.clipboard.readText()")

    page.locator("#aed").fill("777")
    page.locator("#note").fill("UNRELATED_FREE_TEXT_FIXTURE")
    switch(page, "reorder")
    expect(page.locator("#paidGate")).to_be_visible()
    expect(page.locator("#edit")).to_be_hidden()
    expect(page.locator("#note")).to_be_disabled()
    expect(page.locator("#aed")).to_have_value("")
    expect(page.locator("#copy")).to_be_disabled()
    page.locator("#paidGate summary").click()
    expect(page.locator("#paidGate")).to_contain_text("all unique")
    expect(page.locator("#paidGate")).to_contain_text("not measured")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    page.locator("#producer").fill("P01-honey")
    ordinary = stored(page, "awda.log")
    page.locator("#make").click()
    assert_never_staged(page)

    # Simulate values passively restored by a browser with no checkbox activations.
    page.locator("#aed").fill("180.50")
    page.evaluate("""() => document.querySelectorAll('#paidGate input[type=checkbox]')
        .forEach(control => { control.checked = true; })""")
    expect(page.locator("#privateOk")).to_be_checked()
    page.locator("#make").click()
    assert_never_staged(page)
    expect(page.locator("#copy")).to_be_disabled()
    expect(page.locator("#sourceOk")).not_to_be_checked()
    expect(page.locator("#formError")).to_contain_text("Confirm each check")

    # A synthetic change notification is not an affirmative user action either.
    page.evaluate("""() => document.querySelectorAll('#paidGate input[type=checkbox]')
        .forEach(control => {
          control.checked = true;
          control.dispatchEvent(new Event("change", { bubbles: true }));
        })""")
    page.locator("#make").click()
    assert_never_staged(page)
    expect(page.locator("#copy")).to_be_disabled()

    for disallowed in ("", "0", "0.00", "-1.25", "1e3", "Infinity", "abc", "١٠٫٠٠١", "1,00"):
        page.locator("#aed").fill(disallowed)
        confirmed(page)
        page.locator("#make").click()
        expect(page.locator("#formError")).to_contain_text("positive paid AED")
        assert_never_staged(page)
        expect(page.locator("#copy")).to_be_disabled()

    page.locator("#aed").fill("١٨٠٫٥٠")
    confirmed(page, privacy=False)
    page.locator("#make").click()
    assert_never_staged(page)
    page.locator("#privateOk").check()
    page.locator("#privateOk").uncheck()
    page.locator("#make").click()
    assert_never_staged(page)
    expect(page.locator("#sourceOk")).not_to_be_checked()
    expect(page.locator("#paidOk")).not_to_be_checked()

    confirmed(page)
    # Even a browser-restored amount with no input event changes what was attested.
    page.evaluate("document.querySelector('#aed').value = '181.50'")
    page.locator("#make").click()
    assert_never_staged(page)
    expect(page.locator("#formError")).to_contain_text("Confirm each check")
    expect(page.locator("#privateOk")).not_to_be_checked()

    confirmed(page)
    page.locator("#aed").fill("180.51")
    expect(page.locator("#privateOk")).not_to_be_checked()
    page.locator("#make").click()
    assert_never_staged(page)
    page.locator("#producer").fill("Synthetic person name")
    confirmed(page)
    page.locator("#make").click()
    expect(page.locator("#formError")).to_contain_text("producer code")
    assert_never_staged(page)
    page.locator("#producer").fill("P01-honey")
    page.locator("#rafeeq").fill("Synthetic contact")
    confirmed(page)
    page.locator("#make").click()
    expect(page.locator("#formError")).to_contain_text("Rafeeq code")
    assert_never_staged(page)

    page.locator("#rafeeq").fill("R-AB23")
    today = page.locator("#date").input_value()
    page.locator("#date").fill("2099-12-31")
    confirmed(page)
    page.locator("#make").click()
    expect(page.locator("#formError")).to_contain_text("cannot be in the future")
    assert_never_staged(page)
    page.locator("#date").fill(today)
    confirmed(page)
    switch(page, "experience_booked")
    expect(page.locator("#aed")).to_have_value("")
    expect(page.locator("#paidGate")).to_be_hidden()
    expect(page.locator("#edit")).to_be_visible()
    switch(page, "reorder")
    expect(page.locator("#aed")).to_have_value("")
    expect(page.locator("#sourceOk")).not_to_be_checked()
    expect(page.locator("#paidOk")).not_to_be_checked()
    expect(page.locator("#privateOk")).not_to_be_checked()
    page.locator("#make").click()
    assert_never_staged(page)
    assert stored(page, "awda.log") == ordinary

    page.locator("#aed").fill("١٨٠٫٥٠")
    confirmed(page)
    page.locator("#make").click()
    paid = stored(page, "awda.log.paid")
    assert paid and len(paid) == 1
    row = list(csv.reader(paid))[0]
    assert len(row) == 8
    assert row[1:3] == ["reorder", "P01-honey"]
    assert row[4:6] == ["R-AB23", "180.50"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}_paid-reorder_[2-9A-Z]{6}\.txt", row[6])
    assert row[7] == "Producer-confirmed paid post-visit reorder"
    assert "FREE_TEXT" not in paid[0] and "LEGACY" not in paid[0]
    assert stored(page, "awda.log") == ordinary
    assert page.evaluate("navigator.clipboard.readText()") != paid[0], "Save must not export"
    page.locator("#copy").click()
    assert page.evaluate("navigator.clipboard.readText()") == paid[0]
    expect(page.locator("#privateOk")).not_to_be_checked()
    page.locator("#make").click()
    assert_never_staged(page, paid)
    expect(page.locator("#edit")).to_be_hidden()

    switch(page, "keep")
    expect(page.locator("#out")).not_to_contain_text("paid-reorder")
    page.locator("#note").fill("Safe ordinary fixture")
    page.locator("#make").click()
    assert len(stored(page, "awda.log")) == 3
    assert stored(page, "awda.log")[2].endswith("Safe ordinary fixture")
    switch(page, "reorder")
    assert_never_staged(page, paid)
    page.locator("#clear").click()
    assert_never_staged(page)
    assert len(stored(page, "awda.log")) == 3
    expect(page.locator("#copy")).to_be_disabled()
    print("PASS: prefill/untrusted/revoked checks blocked, native keyboard affirmed, private save/export isolated.")


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=site))
    origin = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("AWDA_CHROMIUM"))
            context = browser.new_context(service_workers="block", viewport={"width": 390, "height": 844})
            context.grant_permissions(["clipboard-read", "clipboard-write"])
            forbidden = []

            def route(route):
                url = route.request.url
                if url.startswith(origin + "/") and route.request.method == "GET" and "ledger.csv" not in url:
                    route.continue_()
                else:
                    if url.startswith(origin + "/") or "github.com" in url or "wa.me" in url:
                        forbidden.append((route.request.method, url))
                    route.abort()

            context.route("**/*", route)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(origin + "/log.html")
            run_baseline(page) if "--baseline" in sys.argv else run_guard(page)
            assert not forbidden, forbidden
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
