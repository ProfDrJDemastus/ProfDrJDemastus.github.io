#!/usr/bin/env python3
"""Take the preview pictures for the landing page and save them in ../../img.

    python3 tools/thumbs.py              all of them, plus the link preview and the phone icon
    python3 tools/thumbs.py wheel key    only these
"""
import base64
import io
import json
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
    "key": ("prototypes", "#walk", (0, 0, 640)),
    "periodic-table": ("periodic-table", "#wall", (0, 330, 760)),
    "hemicycle": ("prototypes", "#f8", None),
    "alluvial": ("family-trials", "#f4", None),
    "interlocks": ("family-trials", "#f2", (330, 90, 700)),
    "food-web": ("prototypes", "#f5", (150, 130, 800)),
    "voluntary-to-law": ("makers-and-users", "#lawfig", (262, 0, 818)),
    "governance-triangle": ("makers-and-users", "#trifig", "middle"),
    "adoption": ("makers-and-users", "#usefig", (0, 0, 1080)),
    "where-limits-come-from": ("makers-and-users", "#limfig", (0, 0, 860)),
    "issuer-map": ("makers-and-users", "#eurofig", (60, 90, 420)),
    "used-where": ("makers-and-users", "#usedfig", (240, 20, 720)),
    "research-attention": ("makers-and-users", "#attfig", (0, 0, 760)),
    "cards": ("prototypes", "#f10", (0, 0, 640)),
}
# script to run first, so the picture shows the view in use
FIRST = {"key": "() => ['db', 'da', 'da'].forEach(k => document.querySelector(`#walk [data-go=${k}]`).click())"}



def preview(b):
    """The picture that shows when a link is shared (1200 by 630), and the phone icon."""
    about = json.loads((SITE / "build" / "source" / "about.json").read_text(encoding="utf-8"))
    n = len(json.loads((SITE / "data" / "scheme-data.json").read_text(encoding="utf-8"))["schemes"])
    t = tab(b, 1240, 900)
    t.goto(address("wheel"))
    t.wait_for_timeout(1500)
    wheel = base64.b64encode(t.locator("#fig").screenshot()).decode()
    t.close()
    t = tab(b, 1200, 630)
    t.goto(address(""))  # for the page's fonts
    t.wait_for_timeout(800)
    t.evaluate("""([title, n, author, wheel]) => { document.body.innerHTML = `<div style="position:fixed;inset:0;background:#fff;color:#14161a;overflow:hidden">
        <img src="data:image/png;base64,${wheel}" style="position:absolute;width:940px;left:470px;top:-155px">
        <div style="position:absolute;inset:0;background:linear-gradient(90deg,#fff 40%,#fff0 62%)"></div>
        <div style="position:absolute;left:64px;top:150px;width:480px"><div style="font:400 60px/1.06 'Libre Caslon Text',Georgia,serif;letter-spacing:-.02em">${title}</div>
        <div style="font:26px/1.4 Inter,sans-serif;margin-top:26px">${n} schemes, standards and frameworks, and how they relate</div>
        <div style="font:20px Inter,sans-serif;color:#5a6068;margin-top:30px">${author}</div></div></div>` }""",
               [about["title"], n, f"{about['given']} {about['family']}, {about['affiliation']}", wheel])
    t.wait_for_timeout(600)
    shot = Image.open(io.BytesIO(t.screenshot())).convert("RGB")
    shot.quantize(200, dither=Image.Dither.NONE).save(SITE / "img" / "preview.png")
    t.close()
    t = tab(b, 180, 180)
    t.goto((SITE / "img" / "icon.svg").as_uri())
    Image.open(io.BytesIO(t.screenshot())).convert("RGB").save(SITE / "img" / "icon.png")
    t.close()
    print("saved preview and icon")


wanted = sys.argv[1:] or [*PARTS, "preview"]
with browser() as b:
    if "preview" in wanted:
        preview(b)
        wanted.remove("preview")
    for name in wanted:
        page, part, crop = PARTS[name]
        t = tab(b, 1440 if name == "periodic-table" else 1200, 900)
        errors = []
        t.on("pageerror", lambda e: errors.append(str(e)))
        t.goto(address(page))
        t.wait_for_timeout(1200)
        if errors:
            sys.exit(f"{name} did not draw: {errors[0]}. Without internet access, set D3_FILE (see browser.py).")
        if name in FIRST:
            t.evaluate(FIRST[name])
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
