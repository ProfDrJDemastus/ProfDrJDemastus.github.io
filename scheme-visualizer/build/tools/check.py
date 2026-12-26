#!/usr/bin/env python3
"""Check the built site: script errors, sideways scrolling, broken links and hover cards.

    python3 tools/check.py

Opens every page at desktop and phone width, in light and dark mode. Ends with an
error if anything is wrong.
"""
import re
import sys

from browser import PAGES, SITE, address, browser, tab

wrong = []


def links(page):
    """Every local link and picture must exist, and every #part must be on its page."""
    folder = SITE / page
    html = (folder / "index.html").read_text(encoding="utf-8")
    found = set(re.findall(r'(?:href|src)="((?!https?:|mailto:|data:)[^"$]+)"', html))
    if not page:
        found |= set(re.findall(r"^\s+\['([^']+)','[\w-]+',", html, re.M))
        found |= {f"img/{n}.jpg" for n in re.findall(r"^\s+\['[^']+','([\w-]+)',", html, re.M)}
    for link in found:
        path, _, part = link.partition("#")
        target = (folder / path).resolve() if path else folder
        target = target / "index.html" if target.is_dir() else target
        if not target.exists():
            wrong.append(f"{page or 'landing'}: {link} leads nowhere")
        elif part and f'id="{part}"' not in target.read_text(encoding="utf-8"):
            wrong.append(f"{page or 'landing'}: {link} has no matching part")


with browser() as b:
    for page in PAGES:
        name = page or "landing"
        links(page)
        for width, dark in ((1440, False), (1440, True), (390, False), (390, True)):
            t = tab(b, width, 900, dark)
            errors = []
            t.on("pageerror", lambda e: errors.append(str(e)))
            t.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            t.goto(address(page))
            t.wait_for_timeout(1500)
            where = f"{name} at {width}{' dark' if dark else ''}"
            wrong += [f"{where}: {e}" for e in errors]
            if t.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
                wrong.append(f"{where}: scrolls sideways")
            if width == 1440 and not dark:  # every part of every hover area must name something the page knows
                empty = t.evaluate("""() => typeof HOV === 'undefined' ? [] :
                    [...document.querySelectorAll('[data-hov]')].filter(c => !c.querySelector('[data-k]')).map(c => c.dataset.hov)""")
                wrong += [f"{where}: nothing to hover in {e}" for e in empty]
            t.close()
        print("checked", name)

print("\n".join(wrong) if wrong else "All pages are fine.")
sys.exit(bool(wrong))
