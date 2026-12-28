"""Opens the built pages in a browser for check.py and thumbs.py.

    pip install playwright pillow && playwright install chromium

Two pages load D3 from cdnjs. To work offline, point D3_FILE at a local copy of d3.min.js 7.8.5
and, if you have one, FONTS_FILE at a style sheet that holds the two web fonts.
"""
import os
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[2]
PAGES = ["", "schemes", "wheel", "periodic-table", "family-trials", "prototypes", "genealogy", "makers-and-users"]


def address(page):
    return (SITE / page / "index.html").as_uri()


@contextmanager
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def tab(b, width, height, dark=False):
    """A new page that uses the local D3 and skips web fonts when D3_FILE is set."""
    t = b.new_page(viewport={"width": width, "height": height}, color_scheme="dark" if dark else "light")
    if os.environ.get("D3_FILE"):
        d3 = Path(os.environ["D3_FILE"]).read_text(encoding="utf-8")
        t.route("**/cdnjs.cloudflare.com/**", lambda r: r.fulfill(body=d3, content_type="application/javascript"))
        fonts = Path(os.environ["FONTS_FILE"]).read_text(encoding="utf-8") if os.environ.get("FONTS_FILE") else ""
        t.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body=fonts, content_type="text/css"))
    return t
