#!/usr/bin/env python3
"""Build the Sustainability Scheme Visualizer.

Reads the tables in source/, works out what the charts need, fills the page
templates in templates/ and writes the site one folder up.

    python3 build.py

Needs Python 3.9 or later with numpy and scipy (see requirements.txt).
"""
import csv
import html as markup
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.cluster.hierarchy import leaves_list, linkage

HERE = Path(__file__).resolve().parent
SRC, TPL, SITE = HERE / "source", HERE / "templates", HERE.parent

TRAITS = ["function", "materiality", "issuer", "legal", "assurance", "unit",
          "sector", "breadth", "pillars", "audience"]
BASIS = {"F": "Financial", "I": "Impact", "D": "Double", "T": "Threshold-based",
         "N": "Not stated", "X": "Not applicable"}
# a scheme that states no basis is X rather than N when its job is one of these
NO_BASIS_JOBS = {"Certification", "Accounting protocol", "Management system",
                 "Assurance standard", "Claims standard"}
DESCENT = ("Merged into", "Replaced by", "Handed over to", "Basis for")
RELIANCE = ("Required or used by", "Aligned with")
LINK_TYPES = DESCENT + RELIANCE + ("Rival of",)
BODIES = {"vrf": dict(name="Value Reporting Foundation", short="VRF", year=2021, ended=2022,
                      status="Merged into the IFRS Foundation 2022")}  # links pass through it, but it is not a scheme


# ---------------------------------------------------------------- reading

def table(name):
    with open(SRC / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def stop(message):
    raise SystemExit("Stopped: " + message)


def load():
    schemes = []
    for r in table("schemes.csv"):
        s = {k: r[k] for k in ("id", "name", "short")}
        s["year"] = int(r["year"])
        s.update({t: r[t] for t in TRAITS})
        s.update(status=r["status"], family=r["family"], superfamily=r["superfamily"],
                 decade=f"{int(r['year']) // 10 * 10}s",
                 alive="Active" if r["status"] == "Active" else "Absorbed or ended", sym=r["symbol"])
        if r["ended"]:
            s["ended"] = int(r["ended"])
        if r["wheel_name"]:
            s["_wheel"] = r["wheel_name"]
        schemes.append(s)
    by_id = {s["id"]: s for s in schemes}
    known = set(by_id) | set(BODIES)

    for what, values in (("id", [s["id"] for s in schemes]), ("symbol", [s["sym"] for s in schemes])):
        twice = [v for v, n in Counter(values).items() if n > 1]
        if twice:
            stop(f"schemes.csv uses the {what} {twice[0]} twice.")
    for s in schemes:
        if s["materiality"] not in BASIS:
            stop(f"{s['name']} has the materiality code {s['materiality']!r}. Use one of {', '.join(BASIS)}.")
        if s["materiality"] == "N" and s["function"] in NO_BASIS_JOBS:
            stop(f"{s['name']} is coded N, but the codebook makes a {s['function'].lower()} without a stated basis X.")
        if (s["alive"] == "Active") == ("ended" in s):
            stop(f"{s['name']} needs an end year exactly when its status is not Active.")

    versions = []
    for r in table("versions.csv"):
        if r["scheme"] not in by_id:
            stop(f"versions.csv names an unknown scheme: {r['scheme']}.")
        versions.append(dict(id=r["id"], name=r["name"], year=int(r["year"]), ended=r["ended"] == "yes",
                             scheme=r["scheme"], m=r["materiality"] or by_id[r["scheme"]]["materiality"],
                             _note=r["note"], _wheel=r["wheel_name"]))
    several = {v["scheme"] for v in versions}
    for i in several:  # a scheme whose basis changed between versions carries both
        mine = sorted((v for v in versions if v["scheme"] == i), key=lambda v: v["year"])
        before = [v for v in mine if v["m"] != by_id[i]["materiality"]]
        if before:
            now = next(v for v in mine if v["m"] == by_id[i]["materiality"])
            by_id[i]["recode"] = {"year": now["year"], "from": before[-1]["m"], "why": now["_note"]}
    for s in schemes:
        if s["id"] not in several:
            versions.append(dict(id=s["id"], name=s["name"], year=s["year"], ended=s["alive"] != "Active",
                                 scheme=s["id"], m=s["materiality"], _note="", _wheel=s.get("_wheel", "")))

    links = []
    for r in table("links.csv"):
        if r["link"] not in LINK_TYPES:
            stop(f"links.csv has an unknown link type: {r['link']}.")
        for end in (r["from"], r["to"]):
            if end not in known:
                stop(f"links.csv names an unknown scheme: {end}.")
        links.append(dict(a=r["from"], t=r["link"], b=r["to"], y=int(r["year"]) if r["year"] else None,
                          c=r["check"], w=r["what_happened"], s=r["source"], u=r["url"],
                          _version=r["version"], _partial=r["partial"] == "yes"))

    ties = [(r["organization"], r["scheme"]) for r in table("organizations.csv")]
    for o, i in ties:
        if i not in by_id:
            stop(f"organizations.csv names an unknown scheme: {i}.")
    return schemes, by_id, versions, several, links, ties


def unique(items):
    return list(dict.fromkeys(items))


def descent_and_reliance(links):
    """Pairs of schemes: (parent, child), (user, source) and (user, source) without descent."""
    parents = unique((l["a"], l["b"]) for l in links if l["t"] in DESCENT and not l["_partial"]
                     and l["a"] not in BODIES and l["b"] not in BODIES)
    cites = unique((l["b"], l["a"]) for l in links if l["t"] in RELIANCE + ("Basis for",))
    uses = unique([(l["b"], l["a"]) for l in links if l["t"] in RELIANCE]
                  + [(l["b"], l["a"]) for l in links if l["_partial"]])
    return parents, cites, uses


# ---------------------------------------------------------------- likeness

def likeness(schemes):
    """Cladogram (Ward clustering of the coded traits) and trait map (classical scaling)."""
    n = len(schemes)
    apart = np.array([[sum(a[t] != b[t] for t in TRAITS) / len(TRAITS) for b in schemes] for a in schemes])
    values = {t: sorted({s[t] for s in schemes}) for t in TRAITS}
    marks = np.array([[1.0 if s[t] == v else 0.0 for t in TRAITS for v in values[t]] for s in schemes])
    tree = linkage(marks, method="ward")
    centre = np.eye(n) - 1 / n
    w, v = np.linalg.eigh(-.5 * centre @ (apart ** 2) @ centre)
    top = np.argsort(w)[::-1][:2]
    xy = v[:, top] * np.sqrt(np.maximum(w[top], 0))
    anchor = [s["id"] for s in schemes].index("i26")
    xy *= np.sign(xy[anchor]) * [-1, 1]  # the math leaves the direction open, so ISO 14001 always goes left and up
    share = (w[top] / w[w > 0].sum()).round(3).tolist()
    return (tree, leaves_list(tree).tolist(),
            {s["id"]: [round(float(x), 4), round(float(y), 4)] for s, (x, y) in zip(schemes, xy)}, share)


# ---------------------------------------------------------------- dichotomous key

def small(x):
    return x if x.isupper() else x.lower()


def phrase(trait, value, yes):
    v = BASIS[value].lower() if trait == "materiality" else value
    if trait == "assurance":
        v = {"Self-declaration": "the organization itself", "None": "no one"}.get(value, value)
    if trait == "pillars":
        covers = {"E": "environmental issues only", "S": "social issues only",
                  "ESG": "environmental, social and governance issues"}[value]
        return ("Covers " if yes else "Does not cover ") + covers
    if trait == "breadth":
        return "Covers " + ("one issue" if (value == "Single-issue") == yes else "many issues")
    if trait == "materiality":
        if value == "X":
            return "Materiality basis does not apply to this kind of scheme" if yes else "Materiality basis could apply"
        if value == "N":
            return "Materiality basis is not stated" if yes else "Materiality basis is stated"
        return f"Materiality basis is {'' if yes else 'not '}{v}"
    if trait == "function" and not yes:
        return "Primary function is something else"
    pos, neg = {"function": ("Primary function is ", ""),
                "issuer": ("Issued by: ", "Not issued by: "),
                "legal": ("Legal force: ", "Legal force is not "),
                "assurance": ("Checked by: ", "Not checked by: "),
                "unit": ("Applies to: ", "Does not apply to: "),
                "sector": ("Sector: ", "Sector is not "),
                "audience": ("Written mainly for ", "Not written mainly for ")}[trait]
    return (pos if yes else neg) + small(v)


def dichotomous_key(schemes):
    """Split the schemes as evenly as possible, again and again, until each stands alone."""
    couplets = []

    def split(group):
        if len(group) == 1:
            return {"leaf": group[0]["id"]}
        best = None
        for t in TRAITS:
            for value in sorted({s[t] for s in group}):
                yes = [s for s in group if s[t] == value]
                if len(yes) < len(group):
                    uneven = abs(len(yes) - len(group) / 2)
                    if best is None or uneven < best[0]:
                        best = (uneven, t, value, yes)
        if best is None:
            return {"same": [s["id"] for s in group]}
        _, t, value, yes = best
        number = len(couplets) + 1
        couplets.append(None)
        a = split(yes)
        b = split([s for s in group if s[t] != value])
        couplets[number - 1] = {"n": number, "a": phrase(t, value, True), "b": phrase(t, value, False), "da": a, "db": b}
        return {"go": number}

    split(schemes)
    return couplets


# ---------------------------------------------------------------- pages

def wheel(schemes, versions, several, links, parents, uses):
    current = {i: max((v for v in versions if v["scheme"] == i), key=lambda v: v["year"])["id"] for i in several}
    members = {}
    for s in schemes:
        for v in versions:
            if v["scheme"] == s["id"]:
                leaf = s["id"] if v["id"] == current.get(s["id"]) else v["id"]
                members.setdefault((s["superfamily"], s["family"]), []).append(
                    dict(id=leaf, name=v["_wheel"] or v["name"], year=v["year"], m=v["m"], ended=v["ended"]))
    tree = {"name": "Sustainability schemes", "children": []}
    for r in table("families.csv"):
        if not tree["children"] or tree["children"][-1]["name"] != r["superfamily"]:
            tree["children"].append({"name": r["superfamily"], "children": []})
        leaves = sorted(members.pop((r["superfamily"], r["family"])), key=lambda x: x["year"])
        tree["children"][-1]["children"].append({"name": r["family"], "children": leaves})
    if members:
        stop(f"families.csv does not list the family {next(iter(members))[1]}.")

    between = {}
    for l in links:
        between.setdefault((l["a"], l["b"]), []).append(l)
    scheme_of = {v["id"]: v["scheme"] for v in versions}

    def ends(a, b):  # a tie goes to an older version when all its links name that version
        named = {l["_version"] for l in between[(a, b)]}
        if len(named) == 1 and "" not in named:
            old = named.pop()
            return (old, b) if scheme_of[old] == a else (a, old)
        return a, b

    ties = []
    for a, b in parents:
        x, y = ends(a, b)
        ties.append([x, y, "lin", " ".join(l["w"] for l in between[(a, b)] if l["t"] in DESCENT)])
    for user, source in uses:
        x, y = ends(source, user)
        ties.append([y, x, "cit", " ".join(l["w"] for l in between[(source, user)] if l["t"] in RELIANCE or l["_partial"])])
    ties += [[r["from"], r["to"], "org", r["why"]] for r in table("wheel_ties.csv")]
    return tree, ties


def timeline(by_id, versions, several, links):
    groups = {}
    for r in table("timeline_groups.csv"):
        groups.setdefault(r["group"], []).append(r["scheme"])
    lanes = [i for ids in groups.values() for i in ids]
    linked = {x for l in links for x in (l["a"], l["b"])}
    if len(lanes) != len(set(lanes)) or set(lanes) != linked:
        stop(f"timeline_groups.csv must list every linked scheme once. Check {sorted(set(lanes) ^ linked)}.")
    nodes = {}
    for i in lanes:
        if i in BODIES:
            b = BODIES[i]
            nodes[i] = dict(n=b["name"], s=b["short"], y=b["year"], m="", f="Organization, not a scheme", st=b["status"], e=b["ended"])
            continue
        s = by_id[i]
        nodes[i] = dict(n=s["name"], s=s["short"], y=s["year"], m=s["materiality"], f=s["family"], st=s["status"], e=s.get("ended"))
        if i in several:
            nodes[i]["v"] = sorted([v["year"], v["name"]] for v in versions if v["scheme"] == i)
        if "recode" in s:
            r = s["recode"]
            nodes[i]["b"] = (f"Materiality basis: {BASIS[r['from']].lower()} until {r['year'] - 1}, "
                             f"{BASIS[s['materiality']].lower()} since {r['year']}. {r['why']}")
    return dict(g=[[h, ids] for h, ids in groups.items()], n=nodes, l=links)


def on_maps(places, maps):
    """Pixel positions of the issuers' cities on the two base maps in map.json."""
    def world(lon, lat):  # Equal Earth
        a1, a2, a3, a4, m = 1.340264, -.081106, .000893, .003796, math.sqrt(3) / 2
        t = math.asin(m * math.sin(math.radians(lat)))
        s, c = t * t, (t * t) ** 3
        x = math.radians(lon) * math.cos(t) / (m * (a1 + 3 * a2 * s + c * (7 * a3 + 9 * a4 * s)))
        y = t * (a1 + a2 * s + c * (a3 + a4 * s))
        w = maps["world"]
        return [round(w["x"] + w["scale"] * x, 1), round(w["y"] - w["scale"] * y, 1)]

    e = maps["europe"]
    p0, p1 = (math.radians(p) for p in e["parallels"])
    half = lambda p: math.tan((math.pi / 2 + p) / 2)
    n = math.log(math.cos(p0) / math.cos(p1)) / math.log(half(p1) / half(p0))
    f = math.cos(p0) * half(p0) ** n / n

    def conic(lon, lat):  # Lambert conformal conic
        r = f / half(math.radians(lat)) ** n
        a = n * math.radians(lon - e["lon"])
        return r * math.sin(a), f - r * math.cos(a)

    middle = conic(e["lon"], e["lat"])[1]

    def europe(lon, lat):
        x, y = conic(lon, lat)
        return [round(e["x"] + e["scale"] * x, 1), round(e["y"] - e["scale"] * (y - middle), 1)]

    out = {}
    for r in places:
        at = float(r["lon"]), float(r["lat"])
        out[r["city"]] = dict(k=r["country"], w=world(*at), e=europe(*at) if at[0] > -30 else None)
    return out


def makers_and_users(by_id):
    """Who stands behind each scheme, where its issuer sits and how widely it is used."""
    maps = json.loads((SRC / "map.json").read_text(encoding="utf-8"))
    places = on_maps(table("places.csv"), maps)
    behind = {r["id"]: r for r in table("governance.csv")}
    issuers = {r["id"]: r for r in table("issuers.csv")}
    for name, rows in (("governance.csv", behind), ("issuers.csv", issuers)):
        if set(rows) != set(by_id):
            stop(f"{name} must have one row per scheme. Check {', '.join(sorted(set(rows) ^ set(by_id)))}.")
    for r in issuers.values():
        if r["city"] not in places or places[r["city"]]["k"] != r["country"]:
            stop(f"places.csv has no {r['city']}, {r['country']}.")
    use = []
    for r in table("adoption.csv"):
        if r["id"] not in by_id:
            stop(f"adoption.csv names an unknown scheme: {r['id']}.")
        use.append(dict(id=r["id"], n=int(r["number"]), q=r["qualifier"], unit=r["unit"], g=r["group"], k=r["kind"],
                        at=r["as_of"], s=r["source"], u=r["url"], note=r["note"]))
    corners = ("state", "business", "civil_society")
    return dict(
        gov={i: dict(z="".join(k for k, c in zip("SBC", corners) if r[c] == "yes"), ss=r["standard_setter"] == "yes", who=r["who"])
             for i, r in behind.items()},
        iss={i: dict(i=r["issuer"], c=r["city"], k=r["country"], check=r["check"] == "yes", note=r["note"]) for i, r in issuers.items()},
        places=places, map={k: maps[k] for k in ("world", "europe")}, use=use), behind, issuers


def public(x):
    """Drop working fields (names that start with an underscore) before writing data out."""
    if isinstance(x, dict):
        return {k: public(v) for k, v in x.items() if not str(k).startswith("_")}
    return [public(v) for v in x] if isinstance(x, (list, tuple)) else x


def js(x):
    return json.dumps(public(x), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def luminance(color):
    c = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def palette():
    """CSS variables for the six materiality colors, and for text placed on top of them."""
    colors = json.loads((SRC / "palette.json").read_text(encoding="utf-8"))
    dark, light, css = "#0d1416", "#ffffff", []

    def text_on(fill, a, b):
        contrast = lambda x: (max(luminance(x), luminance(fill)) + .05) / (min(luminance(x), luminance(fill)) + .05)
        return a if contrast(a) >= contrast(b) else b

    for k, c in colors.items():
        css.append(f"--{k}:light-dark({c['light']},{c['dark']})")
        css.append(f"--o{k}:light-dark({text_on(c['light'], light, '#14161a')},{text_on(c['dark'], '#e6ecee', dark)})")
    return ";".join(css) + ";", {k: c["light"] for k, c in colors.items()}


WORDS = ("Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen "
         "Seventeen Eighteen Nineteen Twenty").split()


def citation(about, counts):
    """Citation texts and tags for the landing page, and the CITATION.cff file."""
    a, year = about, about["released"][:4]
    esc = markup.escape
    apa = f"{a['family']}, {a['given'][0]}. ({year}). <i>{esc(a['title'])}</i> (Version {a['version']}) [Data set]. {a['url']}"
    bib = (f"@misc{{{a['family'].lower()}{year}scheme,\n  author  = {{{a['family']}, {a['given']}}},\n  title   = {{{a['title']}}},\n"
           f"  year    = {{{year}}},\n  version = {{{a['version']}}},\n  note    = {{Data set}},\n  url     = {{{a['url']}}}\n}}")
    about_it = (f"{counts['SCHEMES']} sustainability schemes, standards and frameworks coded on ten traits, with {counts['LINKS']} sourced links "
                f"between them, {counts['ADOPTION']} sourced adoption figures, the bodies behind each scheme and {counts['VIEWS']} interactive charts.")
    files = {"sustainability-scheme-codebook.xlsx": "Master workbook with the codebook, coding, links, makers and adoption figures",
             "codebook.csv": "Definition and allowed values of every field", "schemes.csv": "One row per scheme with every coded trait", "links.csv": "One row per link between schemes, with source",
             "makers.csv": "Issuer, location and kinds of body behind each scheme", "adoption.csv": "Published user counts, with date and source",
             "scheme-data.json": "The full dataset behind the charts"}
    kinds = {".csv": "text/csv", ".json": "application/json", ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
    card = {"@context": "https://schema.org", "@type": "Dataset", "name": a["title"], "description": about_it, "url": a["url"],
            "version": a["version"], "datePublished": a["released"], "isAccessibleForFree": True, "inLanguage": "en", "keywords": a["keywords"],
            "creator": {"@type": "Person", "givenName": a["given"], "familyName": a["family"], "name": f"{a['given']} {a['family']}",
                        "identifier": f"https://orcid.org/{a['orcid']}", "affiliation": {"@type": "Organization", "name": a["affiliation"]}},
            "distribution": [{"@type": "DataDownload", "name": f, "description": d, "encodingFormat": kinds[Path(f).suffix],
                              "contentUrl": f"{a['url']}data/{f}"} for f, d in files.items()]}
    tags = {"citation_title": a["title"], "citation_author": f"{a['family']}, {a['given']}", "citation_author_institution": a["affiliation"],
            "citation_author_orcid": f"https://orcid.org/{a['orcid']}", "citation_publication_date": a["released"].replace("-", "/"),
            "citation_public_url": a["url"]}
    meta = "\n".join(f'<meta name="{k}" content="{esc(v)}">' for k, v in tags.items())
    meta += f'\n<script type="application/ld+json">{js(card)}</script>'
    q = json.dumps
    cff = "\n".join(["cff-version: 1.2.0", "message: If you use this dataset or its charts, please cite it as below.", "type: dataset",
                     f"title: {a['title']}", f"abstract: {q(about_it)}", "authors:", f"  - family-names: {a['family']}",
                     f"    given-names: {a['given']}", f"    orcid: {q('https://orcid.org/' + a['orcid'])}", f"    affiliation: {a['affiliation']}",
                     f"version: {q(a['version'])}", f"date-released: {q(a['released'])}", f"url: {q(a['url'])}", "keywords:"]
                    + [f"  - {k}" for k in a["keywords"]]) + "\n"
    return {"__APA__": apa, "__BIBTEX__": esc(bib), "__CITE_META__": meta, "__ORCID__": a["orcid"], "__CODE_URL__": a["code"]}, cff


def back_link(gutter):
    return ('<body>\n<div class="sv-back" style="padding:12px max(' + gutter + ',16px);border-bottom:1px solid '
            'var(--rule,#d9dde0);font:15px Inter,system-ui,sans-serif"><a href="../" style="color:var(--acc,#0b5d63);'
            'text-decoration:none;display:inline-block;padding:6px 0">&larr; Sustainability Scheme Visualizer</a></div>')


def finished(page, html):
    left = re.findall(r"__[A-Z][A-Z_]*__", html)
    if left:
        stop(f"{page}.html still has unfilled tokens: {', '.join(sorted(set(left)))}.")
    return html


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_csv(path, head, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)


def main():
    schemes, by_id, versions, several, links, ties = load()
    parents, cites, uses = descent_and_reliance(links)
    tree, order, xy, share = likeness(schemes)
    data = dict(traits=TRAITS, schemes=schemes, versions=versions, org=ties, parents=parents, cit=cites, links=links,
                Z=[[int(a), int(b), round(float(h), 4), int(c)] for a, b, h, c in tree], order=order,
                mds=xy, mdsVar=share, key=dichotomous_key(schemes))
    rim, rim_ties = wheel(schemes, versions, several, links, parents, uses)
    makers, behind, issuers = makers_and_users(by_id)

    hover = (TPL / "hover.js").read_text(encoding="utf-8")
    plain = hover
    for k, v in BASIS.items():  # the periodic table shows the names without the letters
        plain = plain.replace(f"{k}:'{k} {v.lower()}'", f"{k}:'{v}'")
    css, light = palette()
    landing = (TPL / "landing.html").read_text(encoding="utf-8")
    views = 1 + len(re.findall(r"^\s+\['[^']+','[\w-]+',", landing, re.M))  # the wheel plus every card
    alone = len(schemes) - sum(len(c[k]["same"]) for c in data["key"] for k in ("da", "db") if "same" in c[k])
    counts = {"SCHEMES": len(schemes), "VERSIONS": len(versions), "FAMILIES": len({s["family"] for s in schemes}),
              "KEYED": alone, "NOBASIS": sum(s["materiality"] == "X" for s in schemes), "LINKS": len(links),
              "CONFIRMED": sum(l["c"] == "Confirmed" for l in links), "PARTLY": sum(l["c"] != "Confirmed" for l in links),
              "VIEWS": views, "ADOPTION": len(makers["use"])}
    cite, cff = citation(json.loads((SRC / "about.json").read_text(encoding="utf-8")), counts)
    fill = {"__DATA__": js(data), "__HOVER__": hover, "__TREE__": js(rim), "__LINKS__": js(rim_ties),
            "__P__": js(timeline(by_id, versions, several, links)), "__MAKERS__": js(makers), "__PALETTE__": css, "__BASIS_JS__": js(light),
            "__VIEWS__": WORDS[views] if views < len(WORDS) else str(views)}
    fill.update({f"__N_{k}__": str(v) for k, v in counts.items()})
    fill.update(cite)
    for page, gutter in (("wheel", "5vw"), ("periodic-table", "2vw"), ("family-trials", "5vw"),
                         ("prototypes", "5vw"), ("genealogy", "4vw"), ("makers-and-users", "5vw")):
        html = (TPL / f"{page}.html").read_text(encoding="utf-8")
        for token, value in fill.items():
            html = html.replace(token, plain if token == "__HOVER__" and page == "periodic-table" else value)
        write(SITE / page / "index.html", finished(page, html.replace("<body>", back_link(gutter), 1)))
    for token, value in fill.items():
        landing = landing.replace(token, value)
    write(SITE / "index.html", finished("landing", landing))

    backing = {}
    for o, i in ties:
        backing.setdefault(i, []).append(o)
    cols = ["id", "name", "short", "year", "superfamily", "family", "materiality", "function", "issuer", "legal",
            "assurance", "unit", "sector", "breadth", "pillars", "audience", "status"]
    rows = []
    for s in schemes:
        r = s.get("recode")
        note = (f"Materiality is {BASIS[r['from']].lower()} until {r['year'] - 1} and "
                f"{BASIS[s['materiality']].lower()} since {r['year']}") if r else ""
        rows.append([BASIS[s[c]] if c == "materiality" else s[c] for c in cols] + ["; ".join(backing.get(s["id"], [])), note])
    write_csv(SITE / "data" / "schemes.csv", cols + ["backing_bodies", "coding_note"], rows)
    name = lambda i: BODIES[i]["name"] if i in BODIES else by_id[i]["name"]
    write_csv(SITE / "data" / "links.csv",
              ["from_id", "from", "link", "to_id", "to", "year", "what_happened", "check", "source", "url"],
              [[l["a"], name(l["a"]), l["t"], l["b"], name(l["b"]), l["y"] or "", l["w"], l["c"], l["s"], l["u"]] for l in links])
    write_csv(SITE / "data" / "makers.csv",
              ["id", "name", "issuer", "city", "country", "location_to_be_checked", "state", "business", "civil_society", "who_stands_behind_it"],
              [[i, by_id[i]["name"], issuers[i]["issuer"], issuers[i]["city"], issuers[i]["country"], issuers[i]["check"]]
               + [behind[i][c] for c in ("state", "business", "civil_society", "who")] for i in by_id])
    write_csv(SITE / "data" / "adoption.csv", ["id", "name", "number", "qualifier", "unit", "kind", "as_of", "source", "url", "note"],
              [[r["id"], by_id[r["id"]]["name"]] + [r[c] for c in ("number", "qualifier", "unit", "kind", "as_of", "source", "url", "note")]
               for r in table("adoption.csv")])
    write(SITE / "CITATION.cff", cff)
    write(SITE / "data" / "scheme-data.json", json.dumps(public(data), ensure_ascii=False))
    print(f"{len(schemes)} schemes, {len(versions)} schemes and versions, {len(links)} links, {len(ties)} organization ties")


if __name__ == "__main__":
    main()
