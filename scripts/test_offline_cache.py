"""Local Chromium regression for AWDA CacheStorage ownership and offline fallbacks.
Use Python Playwright's Chromium, or set AWDA_CHROMIUM to a browser executable.
It never opens or inspects any real sibling app.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import socket
from threading import Thread

from playwright.sync_api import sync_playwright


SITE_PATH = "/awda/"
PRIOR = """
self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
   if (new URL(event.request.url).pathname.endsWith("/health"))
     event.respondWith(new Response("prior worker"));
});
"""


class TestServer(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, status, content, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content.encode())

    def do_GET(self):
        if self.server.mode == "offline":
            self.close_connection = True
            self.connection.shutdown(socket.SHUT_RDWR)
        elif self.path == SITE_PATH + "sw.js" and self.server.mode == "prior":
            self.respond(200, PRIOR, "text/javascript")
        elif self.path == SITE_PATH + "assets/icon.svg" and self.server.mode == "failed-install":
            self.respond(503, "fixture asset missing", "text/plain")
        elif self.path == SITE_PATH + "index.html?network-first=1":
            self.respond(200, "new network document", "text/plain")
        elif self.path.startswith(SITE_PATH):
            self.path = self.path[len(SITE_PATH) - 1:]
            try:
                super().do_GET()
            except (BrokenPipeError, ConnectionResetError):
                # Chromium may cancel parallel cache requests after an install fails.
                self.close_connection = True
        else:
            self.send_error(404)


def register(page):
    # Production registers only on HTTPS; loopback HTTP is secure for this local test.
    page.evaluate("""async () => {
        await navigator.serviceWorker.register("sw.js");
        await navigator.serviceWorker.ready;
        if (!navigator.serviceWorker.controller) {
            await new Promise(resolve =>
                navigator.serviceWorker.addEventListener("controllerchange", resolve, {once: true}));
        }
    }""")


def test_cache_isolation(browser, url, server):
    context = browser.new_context()
    page = context.new_page()
    page.goto(url)
    page.evaluate("""async () => {
        const names = ["sibling-offline-v7", "awda-v3-backup", "awda-festival-passport-v6",
                       "awda-v1", "awda-v2", "awda-v3", "awda-festival-passport-v4"];
        for (const name of names) {
            const cache = await caches.open(name);
            await cache.put("index.html", new Response("fixture: " + name));
            await cache.put("data/producers.json?not-cached-by-awda=1", new Response("fixture data"));
        }
    }""")
    register(page)
    names = page.evaluate("caches.keys()")
    retained = {"sibling-offline-v7", "awda-v3-backup", "awda-festival-passport-v6"}
    assert retained <= set(names), f"AWDA deleted a cache it does not own: {retained - set(names)}"
    assert not {"awda-v1", "awda-v2", "awda-v3", "awda-festival-passport-v4"} & set(names), names
    assert "awda-festival-passport-v5" in names, names
    assert page.evaluate("""async () => {
        const c = await caches.open("sibling-offline-v7");
        const r = await c.match("index.html");
        return r && await r.text();
    }""") == "fixture: sibling-offline-v7"
    assert page.evaluate('fetch("index.html?network-first=1").then(r => r.text())') == "new network document"

    server.mode = "offline"
    try:
        page.goto(url + "?offline-reload=1", wait_until="domcontentloaded")
        assert page.title() == "AWDA · Al Dhafra passport"
        assert page.locator("main h1").inner_text().strip(), "Core language and app scripts should work offline"
        assert "fixture:" not in page.content()
        assert page.evaluate('fetch("data/producers.json").then(r => r.json()).then(list => list[0].id)') == "demo-honey"
        outcome = page.evaluate('fetch("data/producers.json?not-cached-by-awda=1").then(() => "hit", () => "miss")')
        assert outcome == "miss", "Data queries must not fall back to unrelated or query-agnostic entries"
    finally:
        server.mode = "normal"
        context.close()


def test_rejected_update(browser, url, server):
    context = browser.new_context()
    page = context.new_page()
    server.mode = "prior"
    try:
        page.goto(url)
        register(page)
        assert page.evaluate('fetch("health").then(r => r.text())') == "prior worker"
        page.evaluate('caches.open("sibling-fixture")')
        server.mode = "failed-install"
        state = page.evaluate("""async () => {
            const registration = await navigator.serviceWorker.getRegistration();
            const state = new Promise(resolve => {
                registration.addEventListener("updatefound", () => {
                    const candidate = registration.installing;
                    candidate.addEventListener("statechange", () => {
                        if (["redundant", "activated"].includes(candidate.state)) resolve(candidate.state);
                    });
                }, {once: true});
                setTimeout(() => resolve("timeout"), 8000);
            });
            await registration.update();
            return state;
        }""")
        assert state == "redundant", f"Failed precache should never activate: {state}"
        assert page.evaluate('fetch("health").then(r => r.text())') == "prior worker"
        assert "sibling-fixture" in page.evaluate("caches.keys()")
    finally:
        server.mode = "normal"
        context.close()


def main():
    site = Path(__file__).resolve().parents[1] / "site"
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(TestServer, directory=site))
    server.mode = "normal"
    url = f"http://127.0.0.1:{server.server_port}{SITE_PATH}index.html"
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get("AWDA_CHROMIUM"),
                args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
            )
            test_cache_isolation(browser, url, server)
            test_rejected_update(browser, url, server)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS: scoped cache cleanup and lookup, network-first/offline, and failed update retains prior worker.")


if __name__ == "__main__":
    main()
