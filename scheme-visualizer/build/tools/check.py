#!/usr/bin/env python3
"""Check the built site: script errors, sideways scrolling, broken links, hover cards, search and claims.

    python3 tools/check.py

Opens every page at desktop and phone width, in light and dark mode. Ends with an
error if anything is wrong.
"""
import re
import sys

import claims
from browser import PAGES, SITE, address, browser, tab

wrong = claims.run()


def links(page):
    """Every local link and picture must exist, and every #part must be on its page."""
    folder = SITE / page
    html = (folder / "index.html").read_text(encoding="utf-8")
    found = set(re.findall(r'(?:href|src)="((?!https?:|mailto:|data:)[^"$]+)"', html))
    for link in found:
        path, _, part = link.partition("#")
        path = path.partition("?")[0]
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
                # the search box must light a scheme on this page, or open its profile on the list of schemes
                if page:
                    t.fill("#svq", "iso 14001")
                    t.keyboard.press("Enter")
                    t.wait_for_timeout(600)
                    seen = t.evaluate("s => (document.querySelector(s) || {}).innerText || ''", "#prof" if page == "schemes" else "#svn")
                    if "ISO 14001" not in seen:
                        wrong.append(f"{where}: the search box does not find ISO 14001")
            if width == 390 and t.locator(".sv-pick").count():  # phones show one view at a time
                for part in t.eval_on_selector_all(".sv-pick option", "o => o.map(x => x.value)"):
                    t.select_option(".sv-pick select", part)
                    t.wait_for_timeout(300)
                    if t.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
                        wrong.append(f"{where}: {part} scrolls sideways")
                    if not t.locator(f"#{part}").is_visible():
                        wrong.append(f"{where}: {part} does not show")
            t.close()
        print("checked", name)

print("\n".join(wrong) if wrong else "All pages are fine.")
sys.exit(bool(wrong))
