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
from scipy.stats import fisher_exact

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
GROUP_OF = {"Government": "State", "Intergovernmental": "State", "Regulator": "State",
            "Independent standard setter": "Standard setter", "Multi-stakeholder": "Multi-stakeholder",
            "NGO": "Civil society", "Academic": "Civil society", "Company": "Business", "Industry association": "Business"}
ENOUGH_PAPERS = 100  # articles that must name a scheme for it to get in on papers alone
EARLY = 3            # years before a scheme began in which an article may already discuss it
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
        if s["issuer"] not in GROUP_OF:
            stop(f"{s['name']} has an unknown kind of issuer: {s['issuer']}.")
        s["issuerGroup"] = GROUP_OF[s["issuer"]]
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


def papers(by_id):
    """Articles that name each scheme, by year, from tools/paper_counts.py."""
    now, by_year = int(json.loads((SRC / "about.json").read_text(encoding="utf-8"))["released"][:4]), {}
    for r in table("papers.csv"):
        i, y = r["id"], int(r["year"])
        # OpenAlex holds a few articles dated in the future, and an article long before a scheme began is a false match
        if y <= now and (i not in by_id or y >= by_id[i]["year"] - EARLY):
            by_year.setdefault(i, {})[y] = int(r["papers"])
    checks = table("paper_checks.csv")
    return by_year, {r["id"]: sum(by_year.get(r["id"], {}).values()) for r in checks}, max(r["counted"] for r in checks)


def inclusion(by_id, links, totals):
    """Why each scheme is in: studied, named in enough papers, or a direct relative of one that is."""
    studied = {r["id"]: r["study"] for r in table("studied.csv")}
    kept = {i for i, v in studied.items() if v.startswith("Kept")}
    why = {}
    for i in by_id:
        if i in studied and i not in kept:
            why[i] = ("Studied", studied[i])
        elif totals.get(i, 0) >= ENOUGH_PAPERS:
            why[i] = ("Papers", f"Named in {totals[i]:,} articles")
    kin = [(l["a"], l["b"]) for l in links if l["t"] in DESCENT and not l["_partial"]]
    inside, grew = dict.fromkeys(why), True
    while grew:
        grew = False
        for a, b in kin + [(b, a) for a, b in kin]:
            if a in inside and b not in inside:
                inside[b], grew = a, True
    for i in by_id:
        if i not in why and i in inside:
            a = inside[i]
            why[i] = ("Lineage", f"Direct relative of {BODIES[a]['name'] if a in BODIES else by_id[a]['name']}")
        elif i not in why and i in kept:
            why[i] = ("Kept", "On the site since version 1.0")
        elif i not in why:
            stop(f"{by_id[i]['name']} meets none of the three tests for inclusion.")
        elif i in kept:
            stop(f"{by_id[i]['name']} now meets a test, so take it out of the kept rows in studied.csv.")
    return why


def screening(by_id, why, totals):
    """Every scheme that was considered, with the decision and the reason."""
    outside = {r["id"]: r["reason"] for r in table("out_of_scope.csv")}
    rows = []
    for r in table("paper_queries.csv"):
        i, n = r["id"], totals.get(r["id"], 0)
        if i in by_id:
            rows.append([i, by_id[i]["name"], n, "In", *why[i]])
        elif i in outside:
            rows.append([i, r["name"], n, "Out", "Out of scope", outside[i]])
        elif n >= ENOUGH_PAPERS:
            stop(f"{r['name']} is named in {n} articles, so add it to schemes.csv or explain it in out_of_scope.csv.")
        else:
            rows.append([i, r["name"], n, "Out", "Too few papers", f"Fewer than {ENOUGH_PAPERS} articles, and not studied or directly related"])
    missing = set(by_id) - {r[0] for r in rows}
    if missing:
        stop(f"paper_queries.csv has no search for {', '.join(sorted(missing))}.")
    return sorted(rows, key=lambda r: (r[3], -r[2]))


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


def used_where(by_id, maps):
    """Use by country, for the schemes whose issuers publish it."""
    at, out = maps["world"]["at"], []
    counts = {}
    for r in table("use_by_country.csv"):
        if r["country"] not in at:
            stop(f"map.json has no position for {r['country']}.")
        counts.setdefault(r["id"], []).append([r["country"], int(r["number"])])
    for r in table("use_by_country_sources.csv"):
        if r["id"] not in by_id:
            stop(f"use_by_country_sources.csv names an unknown scheme: {r['id']}.")
        out.append(dict(id=r["id"], unit=r["unit"], total=int(r["total"]), q=r["qualifier"], at=r["as_of"], s=r["source"],
                        u=r["url"], note=r["note"], by=sorted(counts.pop(r["id"]), key=lambda x: -x[1])))
    if counts:
        stop(f"use_by_country_sources.csv has no source for {', '.join(counts)}.")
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
    shown = {r["country"] for r in table("use_by_country.csv")} | {r["country"] for r in issuers.values()}
    return dict(
        gov={i: dict(z="".join(k for k, c in zip("SBC", corners) if r[c] == "yes"), ss=r["standard_setter"] == "yes", who=r["who"])
             for i, r in behind.items()},
        iss={i: dict(i=r["issuer"], c=r["city"], k=r["country"], check=r["check"] == "yes", note=r["note"], s=r["source"], u=r["url"])
             for i, r in issuers.items()},
        places=places, map=dict(maps, world=dict(maps["world"], at={k: v for k, v in maps["world"]["at"].items() if k in shown})), use=use, used=used_where(by_id, maps)), behind, issuers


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
    """CSS variables for every color set in palette.json, and for text placed on top of each color."""
    sets = json.loads((SRC / "palette.json").read_text(encoding="utf-8"))
    dark, light, css = "#0d1416", "#ffffff", []

    def text_on(fill, a, b):
        contrast = lambda x: (max(luminance(x), luminance(fill)) + .05) / (min(luminance(x), luminance(fill)) + .05)
        return a if contrast(a) >= contrast(b) else b

    for group in sets.values():
        for _, _, k, on_light, on_dark in group["items"]:
            css.append(f"--{k}:light-dark({on_light},{on_dark})")
            css.append(f"--o{k}:light-dark({text_on(on_light, light, '#14161a')},{text_on(on_dark, '#e6ecee', dark)})")
    modes = {m: dict(label=g["label"], items=[i[:3] for i in g["items"]]) for m, g in sets.items()}
    plain = {m: {i[0]: [i[3], i[4]] for i in g["items"]} for m, g in sets.items()}  # light and dark
    return ";".join(css) + ";", plain, modes


PAGES = (("", "5vw"), ("schemes", "4vw"), ("wheel", "4vw"), ("periodic-table", "2vw"), ("family-trials", "5vw"),
         ("prototypes", "5vw"), ("genealogy", "4vw"), ("makers-and-users", "5vw"))
MONTHS = "January February March April May June July August September October November December".split()


def long_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


WORDS = ("Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen "
         "Seventeen Eighteen Nineteen Twenty").split()


def citation(about, counts):
    """Citation texts and tags for the landing page, and the CITATION.cff file."""
    a, year = about, about["released"][:4]
    esc, doi = markup.escape, a.get("doi", "")
    apa = (f"{a['family']}, {a['given'][0]}. ({year}). <i>{esc(a['title'])}</i> (Version {a['version']}) [Data set]. "
           + (f"Zenodo. https://doi.org/{doi}" if doi else a["url"]))
    bib = (f"@misc{{{a['family'].lower()}{year}scheme,\n  author  = {{{a['family']}, {a['given']}}},\n  title   = {{{a['title']}}},\n"
           f"  year    = {{{year}}},\n  version = {{{a['version']}}},\n  note    = {{Data set}},\n" + (f"  doi     = {{{doi}}},\n" if doi else "") + f"  url     = {{{a['url']}}}\n}}")
    about_it = (f"{counts['SCHEMES']} sustainability schemes, standards and frameworks coded on ten traits, with {counts['LINKS']} sourced links "
                f"between them, {counts['ADOPTION']} sourced adoption figures, the bodies behind each scheme and {counts['VIEWS']} interactive charts.")
    files = {"sustainability-scheme-codebook.xlsx": "Master workbook with the codebook, coding, links, makers and adoption figures",
             "codebook.csv": "Definition and allowed values of every field", "coding-guide.csv": "Definition and decision rule behind every code",
             "schemes.csv": "One row per scheme with every coded trait", "links.csv": "One row per link between schemes, with source",
             "makers.csv": "Issuer, location and kinds of body behind each scheme", "adoption.csv": "Published user counts, with date and source",
             "use-by-country.csv": "Use by country for the schemes that publish it", "articles-by-year.csv": "Articles in OpenAlex that name each scheme, by year",
             "screening.csv": "Every scheme considered, with the decision and the reason", "open-questions.csv": "Codes that still need a decision or a source",
             "scheme-data.json": "The full dataset behind the charts"}
    kinds = {".csv": "text/csv", ".json": "application/json", ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
    card = {"@context": "https://schema.org", "@type": "Dataset", "name": a["title"], "description": about_it, "url": a["url"],
            "version": a["version"], "datePublished": a["released"], "isAccessibleForFree": True, "inLanguage": "en", "license": "https://creativecommons.org/licenses/by/4.0/", "keywords": a["keywords"],
            "creator": {"@type": "Person", "givenName": a["given"], "familyName": a["family"], "name": f"{a['given']} {a['family']}",
                        "identifier": f"https://orcid.org/{a['orcid']}", "affiliation": {"@type": "Organization", "name": a["affiliation"]}},
            "distribution": [{"@type": "DataDownload", "name": f, "description": d, "encodingFormat": kinds[Path(f).suffix],
                              "contentUrl": f"{a['url']}data/{f}"} for f, d in files.items()]}
    if doi:
        card["identifier"] = f"https://doi.org/{doi}"
    tags = {"citation_title": a["title"], "citation_author": f"{a['family']}, {a['given']}", "citation_author_institution": a["affiliation"],
            "citation_author_orcid": f"https://orcid.org/{a['orcid']}", "citation_publication_date": a["released"].replace("-", "/"),
            "citation_public_url": a["url"], **({"citation_doi": doi} if doi else {})}
    meta = "\n".join(f'<meta name="{k}" content="{esc(v)}">' for k, v in tags.items())
    meta += f'\n<script type="application/ld+json">{js(card)}</script>'
    q = json.dumps
    cff = "\n".join(["cff-version: 1.2.0", "message: If you use this dataset or its charts, please cite it as below.", "type: dataset",
                     f"title: {a['title']}", f"abstract: {q(about_it)}", "authors:", f"  - family-names: {a['family']}",
                     f"    given-names: {a['given']}", f"    orcid: {q('https://orcid.org/' + a['orcid'])}", f"    affiliation: {a['affiliation']}",
                     f"version: {q(a['version'])}", f"date-released: {q(a['released'])}", f"url: {q(a['url'])}", *([f"doi: {doi}"] if doi else []), "license: CC-BY-4.0", "keywords:"]
                    + [f"  - {k}" for k in a["keywords"]]) + "\n"
    return {"__APA__": apa, "__BIBTEX__": esc(bib), "__CITE_META__": meta, "__ORCID__": a["orcid"], "__CODE_URL__": a["code"]}, cff


def menu(views, root, page):
    """The view menu in the top bar."""
    groups = [("Overview", [views["overview"]])] + [(g["name"], g["views"]) for g in views["groups"]]
    link = lambda v: f'<a href="{root}{v[0]}"{" aria-current=page" if v[0] == page + "/" else ""}>{markup.escape(v[2])}</a>'
    return "".join(f"<div><b>{markup.escape(name)}</b>{''.join(map(link, vs))}</div>" for name, vs in groups)


def cards(views):
    """The view cards on the landing page."""
    esc = markup.escape
    card = lambda v: (f'<a class="card" href="{v[0]}"><img src="img/{v[1]}.jpg" alt="{esc(v[2])} preview" width="640" height="400" loading="lazy">'
                      f'<div class="t"><span class="form">{esc(v[3])}</span><h3>{esc(v[2])}</h3><p>{esc(v[4])}</p><span class="go">Open view &rarr;</span></div></a>')
    return "\n".join(f'<section class="band group"><div class="wrap"><h2>{esc(g["title"])}</h2><p class="q">{esc(g["text"])}</p>'
                     f'<div class="cards">{"".join(map(card, g["views"]))}</div></div></section>' for g in views["groups"])


def search_index(schemes, versions, issuers, modes):
    """What the search and the color switch need to know about each scheme."""
    other = {r["id"]: r["other_names"] for r in table("aliases.csv")}
    place = {m: {i[0]: n for n, i in enumerate(g["items"])} for m, g in modes.items()}
    rows = [[s["id"], s["short"], s["name"], s["year"], s["family"], f"{other.get(s['id'], '')}; {issuers[s['id']]['issuer']}"]
            + [place[m][s[m]] for m in modes] for s in schemes]
    ids = {s["id"] for s in schemes}
    return rows, {v["id"]: [v["scheme"], v["m"]] for v in versions if v["id"] not in ids}


def in_head(about, page, html):
    """Icon and link preview tags."""
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    text = re.search(r'<meta name="description" content="(.*?)">', html).group(1)
    root, site = "../" if page else "", about["url"]
    full = title if not page else f"{title} | {about['title']}"
    return (f'<link rel="icon" href="{root}img/icon.svg" type="image/svg+xml">\n<link rel="apple-touch-icon" href="{root}img/icon.png">\n'
            f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="{about["title"]}">\n'
            f'<meta property="og:title" content="{full}">\n<meta property="og:description" content="{text}">\n'
            f'<meta property="og:url" content="{site}{page + "/" if page else ""}">\n<meta property="og:image" content="{site}img/preview.png">\n'
            f'<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="The wheel of sustainability schemes">\n<meta name="twitter:card" content="summary_large_image">\n</head>')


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
    about = json.loads((SRC / "about.json").read_text(encoding="utf-8"))
    schemes, by_id, versions, several, links, ties = load()
    parents, cites, uses = descent_and_reliance(links)
    tree, order, xy, share = likeness(schemes)
    data = dict(traits=TRAITS, schemes=schemes, versions=versions, org=ties, parents=parents, cit=cites, links=links,
                Z=[[int(a), int(b), round(float(h), 4), int(c)] for a, b, h, c in tree], order=order,
                mds=xy, mdsVar=share, key=dichotomous_key(schemes))
    rim, rim_ties = wheel(schemes, versions, several, links, parents, uses)
    makers, behind, issuers = makers_and_users(by_id)
    by_year, totals, counted = papers(by_id)
    why = inclusion(by_id, links, totals)
    screened = screening(by_id, why, totals)
    makers["papers"] = {i: by_year.get(i, {}) for i in by_id}
    official = {r["id"]: r for r in table("official.csv")}
    if set(official) != set(by_id):
        stop(f"official.csv must have one row per scheme. Check {', '.join(sorted(set(official) ^ set(by_id)))}.")
    questions = {}
    for r in table("open_questions.csv"):
        if r["id"] not in by_id:
            stop(f"open_questions.csv names an unknown scheme: {r['id']}.")
        questions.setdefault(r["id"], []).append([r["field"], r["question"]])
    profiles = {i: dict(why=why[i], site=[official[i]["site"], official[i]["url"]], q=questions.get(i, []),
                        org=[o for o, s in ties if s == i]) for i in by_id}

    hover = (TPL / "hover.js").read_text(encoding="utf-8")
    plain = hover
    for k, v in BASIS.items():  # the periodic table shows the names without the letters
        plain = plain.replace(f"{k}:'{k} {v.lower()}'", f"{k}:'{v}'")
    css, colors, modes = palette()
    index, version_of = search_index(schemes, versions, issuers, modes)
    views = json.loads((SRC / "views.json").read_text(encoding="utf-8"))
    n_views = 1 + sum(len(g["views"]) for g in views["groups"])
    alone = len(schemes) - sum(len(c[k]["same"]) for c in data["key"] for k in ("da", "db") if "same" in c[k])
    reasons = Counter(w[0] for w in why.values())
    counts = {"SCHEMES": len(schemes), "VERSIONS": len(versions), "FAMILIES": len({s["family"] for s in schemes}),
              "KEYED": alone, "NOBASIS": sum(s["materiality"] == "X" for s in schemes), "LINKS": len(links),
              "CONFIRMED": sum(l["c"] == "Confirmed" for l in links), "PARTLY": sum(l["c"] != "Confirmed" for l in links),
              "VIEWS": n_views, "ADOPTION": len(makers["use"]), "COUNTRIES": len({r["country"] for r in issuers.values()}),
              "LOCATED": sum(bool(r["source"]) for r in issuers.values()), "UNLOCATED": sum(not r["source"] for r in issuers.values()),
              "QUESTIONS": sum(map(len, questions.values())), "SCREENED": len(screened), "ENOUGH": ENOUGH_PAPERS,
              "STUDIED": reasons["Studied"], "PAPERED": reasons["Papers"], "RELATED": reasons["Lineage"], "KEPT": reasons["Kept"],
              "LEFTOUT": sum(r[3] == "Out" for r in screened), "LIMITS": sum(s["materiality"] == "T" for s in schemes),
              "LIMITSCIVIL": sum(s["materiality"] == "T" and behind[s["id"]]["civil_society"] == "yes" for s in schemes),
              "ISSUERSWEST": sum(r["country"] == "United States" or r["country"] in makers["map"]["europe"]["at"] for r in issuers.values())}
    cite, cff = citation(about, counts)
    guide = coding_guide(schemes)
    fill = {"__CARDS__": cards(views), "__DATA__": js(data), "__HOVER__": hover, "__TREE__": js(rim), "__LINKS__": js(rim_ties),
            "__P__": js(timeline(by_id, versions, several, links)), "__MAKERS__": js(makers), "__PALETTE__": css,
            "__BASIS_JS__": js(colors["materiality"]), "__COLORS_JS__": js(colors), "__PROFILES__": js(profiles),
            "__GUIDE__": js({t["trait"]: {v["value"]: v["definition"] for v in vs} for t, vs in guide}),
            "__VIEWS_JS__": js([[v[2], v[0]] for v in [views["overview"]] + [v for g in views["groups"] for v in g["views"]]]),
            "__SCREENED__": js([r for r in screened if r[3] == "Out"]), "__COUNTED__": long_date(counted),
            "__VIEWS__": WORDS[n_views] if n_views < len(WORDS) else str(n_views)}
    fill.update({f"__N_{k}__": f"{v:,}" for k, v in counts.items()})
    fill["__N_LASTYEAR__"] = about["released"][:4]
    # do threshold-based schemes have civil society behind them more often than schemes with another stated basis?
    civil = lambda codes: Counter(behind[s["id"]]["civil_society"] == "yes" for s in schemes if s["materiality"] in codes)
    fill["__LIMITS_P__"] = f"{fisher_exact([[civil(c)[True], civil(c)[False]] for c in ('T', 'FID')])[1]:.3f}".lstrip("0")
    fill.update(cite)
    bar = (TPL / "bar.html").read_text(encoding="utf-8").replace("__BARJS__", (TPL / "bar.js").read_text(encoding="utf-8"))
    bar = bar.replace("__MODES__", js(modes)).replace("__INDEX__", js(index)).replace("__VERSION_OF__", js(version_of))
    for page, gutter in PAGES:
        root = "../" if page else ""
        top = bar.replace("__MENU__", menu(views, root, page)).replace("__ROOT__", root).replace("__GUTTER__", gutter)
        html = (TPL / f"{page or 'landing'}.html").read_text(encoding="utf-8").replace("<body>", "<body>\n" + top, 1)
        html = html.replace("</body>", "<script>SV.start()</script>\n</body>", 1)
        for token, value in fill.items():
            html = html.replace(token, plain if token == "__HOVER__" and page == "periodic-table" else value)
        html = html.replace("</head>", in_head(about, page, html), 1)
        write(SITE / page / "index.html", finished(page or "landing", html))
    write_data(schemes, by_id, versions, links, ties, behind, issuers, data, why, totals, by_year, screened, official, questions, guide)
    write(SITE / "CITATION.cff", cff)
    print(f"{len(schemes)} schemes, {len(versions)} schemes and versions, {len(links)} links, {len(ties)} organization ties, "
          + ", ".join(f"{n} {k.lower()}" for k, n in reasons.items()))


def coding_guide(schemes):
    """The definition of every code. Stops when a scheme has a code that is not defined."""
    values = table("coding_values.csv")
    guide = [(t, [v for v in values if v["trait"] == t["trait"]]) for t in table("coding_traits.csv")]
    for t, vs in guide:
        if t["table"] == "schemes":
            allowed = {v["value"] for v in vs}
            for s in schemes:
                if s[t["trait"]] not in allowed:
                    stop(f"{s['name']} has the {t['trait']} code {s[t['trait']]!r}, which coding_values.csv does not define.")
    return guide


def write_data(schemes, by_id, versions, links, ties, behind, issuers, data, why, totals, by_year, screened, official, questions, guide):
    """The downloads in ../data."""
    backing = {}
    for o, i in ties:
        backing.setdefault(i, []).append(o)
    out = SITE / "data"
    cols = ["id", "name", "short", "year", "superfamily", "family", "materiality", "function", "issuer", "legal",
            "assurance", "unit", "sector", "breadth", "pillars", "audience", "status"]
    rows = []
    for s in schemes:
        r = s.get("recode")
        note = (f"Materiality is {BASIS[r['from']].lower()} until {r['year'] - 1} and "
                f"{BASIS[s['materiality']].lower()} since {r['year']}") if r else ""
        rows.append([BASIS[s[c]] if c == "materiality" else s[c] for c in cols]
                    + ["; ".join(backing.get(s["id"], [])), note, why[s["id"]][0], totals.get(s["id"], 0), official[s["id"]]["url"]])
    write_csv(out / "schemes.csv", cols + ["backing_bodies", "coding_note", "included_because", "articles", "official_site"], rows)
    name = lambda i: BODIES[i]["name"] if i in BODIES else by_id[i]["name"]
    write_csv(out / "links.csv",
              ["from_id", "from", "link", "to_id", "to", "year", "what_happened", "check", "source", "url"],
              [[l["a"], name(l["a"]), l["t"], l["b"], name(l["b"]), l["y"] or "", l["w"], l["c"], l["s"], l["u"]] for l in links])
    write_csv(out / "makers.csv",
              ["id", "name", "issuer", "city", "country", "location_source", "location_url", "location_to_be_checked",
               "state", "business", "civil_society", "who_stands_behind_it"],
              [[i, by_id[i]["name"], issuers[i]["issuer"], issuers[i]["city"], issuers[i]["country"], issuers[i]["source"], issuers[i]["url"], issuers[i]["check"]]
               + [behind[i][c] for c in ("state", "business", "civil_society", "who")] for i in by_id])
    write_csv(out / "adoption.csv", ["id", "name", "number", "qualifier", "unit", "kind", "as_of", "source", "url", "note"],
              [[r["id"], by_id[r["id"]]["name"]] + [r[c] for c in ("number", "qualifier", "unit", "kind", "as_of", "source", "url", "note")]
               for r in table("adoption.csv")])
    where = {r["id"]: r for r in table("use_by_country_sources.csv")}
    write_csv(out / "use-by-country.csv", ["id", "name", "country", "number", "unit", "world_total", "as_of", "source", "url"],
              [[r["id"], by_id[r["id"]]["name"], r["country"], r["number"]] + [where[r["id"]][c] for c in ("unit", "total", "as_of", "source", "url")]
               for r in table("use_by_country.csv")])
    write_csv(out / "articles-by-year.csv", ["id", "name", "year", "articles"],
              [[i, by_id[i]["name"], y, n] for i in by_id for y, n in sorted(by_year.get(i, {}).items())])
    write_csv(out / "screening.csv", ["id", "name", "articles", "decision", "test", "reason"], screened)
    write_csv(out / "open-questions.csv", ["id", "name", "field", "question"],
              [[i, by_id[i]["name"], *q] for i, qs in questions.items() for q in qs])
    write_csv(out / "coding-guide.csv", ["trait", "question", "rule", "code", "shown_as", "definition", "example"],
              [[t["label"], t["question"], t["rule"], v["value"], v["label"], v["definition"], v["example"]] for t, vs in guide for v in vs])
    write(out / "scheme-data.json", json.dumps(public(data), ensure_ascii=False))


if __name__ == "__main__":
    main()
