"""Chromium integration for AWDA print/QR exports, synthetic stalls only.

Use Playwright Chromium, PyMuPDF and system libzbar. Run:
    python -m pip install playwright pymupdf
    playwright install chromium
    python tests/poster_browser.py [site directory]
Set AWDA_CHROMIUM to use an existing browser binary.
"""
import ctypes as ct
from ctypes.util import find_library
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import unquote_to_bytes
from xml.etree import ElementTree

import fitz
from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def c_api(library, name, argtypes, restype=None):
    function = getattr(library, name)
    function.argtypes, function.restype = argtypes, restype
    return function


def qr_codes(pix):
    name = find_library("zbar")
    if not name:
        raise RuntimeError("Install the zbar shared library for QR decoding.")
    lib = ct.CDLL(name)
    ptr, uint, size = ct.c_void_p, ct.c_uint, ct.c_ulong
    scanner = c_api(lib, "zbar_image_scanner_create", [], ptr)()
    image = c_api(lib, "zbar_image_create", [], ptr)()
    try:
        c_api(lib, "zbar_image_set_format", [ptr, size])(image, int.from_bytes(b"Y800", "little"))
        c_api(lib, "zbar_image_set_size", [ptr, uint, uint])(image, pix.width, pix.height)
        data = ct.create_string_buffer(pix.samples)
        c_api(lib, "zbar_image_set_data", [ptr, ptr, size, ptr])(image, data, len(pix.samples), None)
        assert c_api(lib, "zbar_scan_image", [ptr, ptr], ct.c_int)(scanner, image) > 0
        first = c_api(lib, "zbar_image_first_symbol", [ptr], ptr)
        next_symbol = c_api(lib, "zbar_symbol_next", [ptr], ptr)
        datum = c_api(lib, "zbar_symbol_get_data", [ptr], ct.c_char_p)
        symbol, results = first(image), []
        while symbol:
            results.append(datum(symbol).decode("utf-8"))
            symbol = next_symbol(symbol)
        return results
    finally:
        c_api(lib, "zbar_image_destroy", [ptr])(image)
        c_api(lib, "zbar_image_scanner_destroy", [ptr])(scanner)


site = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "site"
http = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
Thread(target=http.serve_forever, daemon=True).start()
origin = f"http://127.0.0.1:{http.server_port}"
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("AWDA_CHROMIUM"))
        for width, locale in ((320, "ar-AE"), (1280, "en-GB")):
            context = browser.new_context(viewport={"width":width, "height":900},
                locale=locale, service_workers="block", has_touch=width == 320)
            context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
            context.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: () => Promise.reject(new DOMException('denied', 'NotAllowedError'))}
            });""")
            page = context.new_page()
            page.goto(origin + "/join.html?demo=1")
            page.locator("#poster svg").wait_for()
            assert page.locator(".sample-banner").is_visible()
            if width == 320:
                page.locator("#n").fill("Synthetic" + "X" * 31)
                page.locator("#nA").fill("ع" * 40)
                page.locator("#s").fill("س" * 180)
                for k in range(4):
                    page.locator(f"#i{k}").fill("ق" * 34)
                    page.locator(f"#p{k}").fill(str(300 + k))
                assert page.locator("#downloadQr").get_attribute("href") is None
                page.locator("button[type=submit]").click()
            name = page.locator("#n").input_value()
            url = page.locator("#open").get_attribute("href")
            download = page.locator("#downloadQr")
            with page.expect_download() as dl:
                download.click()
            exported = dl.value.path().read_bytes()
            inline = unquote_to_bytes(download.get_attribute("href").split(",",1)[1])
            assert exported == inline
            root = ElementTree.fromstring(exported)
            bounds = root.attrib["viewBox"].split()
            rect = next(iter(root))
            assert bounds[:2] == ["-4","-4"] and rect.attrib["x"] == rect.attrib["y"] == "-4"
            with fitz.open(stream=exported, filetype="svg") as img:
                assert qr_codes(img[0].get_pixmap(colorspace=fitz.csGRAY)) == [url]
            page.locator("#copy").click()
            fallback = page.locator("#manualLink")
            assert fallback.input_value() == url and fallback.is_visible()
            assert fallback.evaluate("el => el === document.activeElement && el.selectionEnd - el.selectionStart === el.value.length")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            for paper in ("A5", "A4", "Letter"):
                with fitz.open(stream=page.pdf(format=paper, print_background=False, prefer_css_page_size=False), filetype="pdf") as pdf:
                    assert len(pdf) == 1, (width, paper, len(pdf))
                    poster = pdf[0]
                    visible = poster.get_text()
                    assert name in visible.replace("\n", "") and "Sample only" in visible and "AWDA" in visible
                    assert "Download QR" not in visible and "Your poster" not in visible
                    assert qr_codes(poster.get_pixmap(dpi=300, colorspace=fitz.csGRAY)) == [url]
            target = context.new_page()
            target.goto(url)
            target.locator("#app .pill.demo").wait_for()
            assert target.locator("#app .item").count() == (4 if width == 320 else 3)
            assert page.evaluate("localStorage.getItem('awda.join')") is None
            print(f"{width}px {locale}: exact downloadable SVG and A5/A4/Letter printed QR; clipboard fallback PASS", flush=True)
            context.close()

        missing = browser.new_context(service_workers="block")
        missing.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") and "qrcode-generator" not in route.request.url else route.abort())
        page = missing.new_page()
        page.goto(origin + "/join.html?demo=1")
        assert page.locator("#qrUnavailable").is_visible()
        assert page.locator("#downloadQr").is_hidden() and page.locator("#print").is_hidden()
        assert page.locator("#open").get_attribute("href").startswith(origin + "/s.html#d=")
        print("QR library unavailable: print/download disabled, stall link available PASS")
        missing.close()
        browser.close()
finally:
    http.shutdown()
    http.server_close()
