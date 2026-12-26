#!/usr/bin/env python3
"""Take the preview pictures for the landing page and save them in ../../img.

    python3 tools/thumbs.py              all of them
    python3 tools/thumbs.py wheel key    only these
"""
import io
import sys

from PIL import Image

from browser import SITE, address, browser, tab

WIDE, HIGH = 640, 400
# picture: page, part of the page, and the crop inside it (left, top, width) when not the whole width
PARTS = {
    "wheel": ("wheel", "#fig", "middle"),
    "genealogy": ("genealogy", "#c", (-700, 60, 700)),
    "strata": ("prototypes", "#f6", (0, 12, 640)),
    "gedcom": ("prototypes", "#f7", None),
    "inheritance": ("prototypes", "#f3", (0, 0, 560)),
    "cladogram": ("family-trials", "#f1", None),
    "niche-space": ("prototypes", "#f2", None),
    "key": ("prototypes", "#f4", None),
    "periodic-table": ("periodic-table", "#wall", (560, 0, 832)),
    "hemicycle": ("prototypes", "#f8", None),
    "alluvial": ("family-trials", "#f4", None),
    "interlocks": ("family-trials", "#f2", None),
    "food-web": ("prototypes", "#f5", None),
    "voluntary-to-law": ("makers-and-users", "#lawfig", (262, 0, 818)),
    "governance-triangle": ("makers-and-users", "#trifig", "middle"),
    "adoption": ("makers-and-users", "#usefig", (0, 0, 1080)),
    "issuer-map": ("makers-and-users", "#eurofig", (0, 106, 466)),
    "cards": ("prototypes", "#f10", (0, 0, 640)),
}

wanted = sys.argv[1:] or list(PARTS)
with browser() as b:
    for name in wanted:
        page, part, crop = PARTS[name]
        t = tab(b, 1440 if name == "periodic-table" else 1200, 900)
        errors = []
        t.on("pageerror", lambda e: errors.append(str(e)))
        t.goto(address(page))
        t.wait_for_timeout(1200)
        if errors:
            sys.exit(f"{name} did not draw: {errors[0]}. Without internet access, set D3_FILE (see browser.py).")
        t.locator(part).scroll_into_view_if_needed()
        t.wait_for_timeout(300)
        box = t.locator(part).bounding_box()
        x, y, w = box["x"], box["y"] + t.evaluate("scrollY"), box["width"]
        if crop == "middle":
            y += max(0, (box["height"] - w * HIGH / WIDE) / 2)
        elif crop:
            x, y, w = x + crop[0] + (w if crop[0] < 0 else 0), y + crop[1], crop[2]
        shot = t.screenshot(full_page=True, clip={"x": x, "y": y, "width": w, "height": w * HIGH / WIDE})
        t.close()
        shot = Image.open(io.BytesIO(shot)).convert("RGB")  # shorter than asked for when the part ends the page
        shot = shot.resize((WIDE, round(shot.height * WIDE / shot.width)), Image.LANCZOS)
        picture = Image.new("RGB", (WIDE, HIGH), "white")
        picture.paste(shot, (0, 0))
        picture.save(SITE / "img" / f"{name}.jpg", quality=84)
        print("saved", name)
