#!/usr/bin/env python3
"""Test every headline and reading note that is typed by hand against the data.

    python3 tools/claims.py

Run it after changing a code. A claim that is no longer true, or no longer on its
page, is listed. check.py runs it too.
"""
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SITE = HERE.parent
rows = lambda name: list(csv.DictReader((HERE / "source" / f"{name}.csv").open(encoding="utf-8", newline="")))


def claims():
    data = json.loads((SITE / "data" / "scheme-data.json").read_text(encoding="utf-8"))
    S, traits, links = data["schemes"], data["traits"], data["links"]
    by = {s["id"]: s for s in S}
    bodies = {r["id"]: "".join(k for k, c in (("S", "state"), ("B", "business"), ("C", "civil_society")) if r[c]) for r in rows("governance")}
    country = {r["id"]: r["country"] for r in rows("issuers")}
    active = lambda d: [s for s in S if s["year"] <= d + 9 and (s.get("ended") or 9999) >= d]
    most = lambda items: Counter(items).most_common()
    leads = lambda items, name: (lambda c: c[0][0] == name and (len(c) < 2 or c[1][1] < c[0][1]))(most(items))
    alike = lambda a, b: sum(by[a][t] == by[b][t] for t in traits)
    apart = lambda a, b: math.dist(data["mds"][a], data["mds"][b])
    kind = lambda t: [(l["a"], l["b"]) for l in links if l["t"] == t and l["a"] in by and l["b"] in by]
    recent = [s for s in S if s["year"] >= 2010]
    must = [s for s in S if s["legal"] == "Mandatory"]
    replaced = kind("Replaced by")
    step = {"Voluntary": 0, "Referenced in law": 1, "Mandatory": 2}
    climb = [l for l in links if l["a"] in by and l["b"] in by and step[by[l["b"]]["legal"]] > step[by[l["a"]]["legal"]] and l["t"] != "Aligned with"]
    backers = Counter(o for o, _ in data["org"])
    fed = Counter(b for _, b in data["cit"]).most_common(3)
    children = defaultdict(set)
    for a, b in data["parents"]:
        children[b].add(a)
    kept = [sum(any(by[p][t] == by[c][t] for p in ps if p in by) for t in traits) for c, ps in children.items() if c in by]
    same = defaultdict(set)
    for s in S:
        same[tuple(s[t] for t in traits)].add(s["family"])
    tied = [f for k, f in same.items() if sum(tuple(s[t] for t in traits) == k for s in S) > 2]
    use = defaultdict(list)
    for r in rows("use_by_country"):
        use[r["id"]].append((float(r["number"]), r["country"]))
    top = {i: max(v)[1] for i, v in use.items()}
    count = {r["id"]: int(r["number"]) for r in rows("adoption")}
    papers = defaultdict(Counter)
    for r in csv.DictReader((SITE / "data" / "articles-by-year.csv").open(encoding="utf-8", newline="")):
        if r["id"] in by and r["id"] not in ("sdgs", "mdgs"):
            y = int(r["year"])
            papers["early" if 2000 <= y <= 2009 else "late" if y >= 2023 else "between"][by[r["id"]]["superfamily"]] += int(r["articles"])
    part = lambda when, k: papers[when][k] / sum(papers[when].values())
    ended = {i: by[i].get("ended") or 0 for i in by}
    old = sorted(S, key=lambda s: s["year"])
    systems = [s for s in S if s["function"] == "Management system"]
    tree = {len(S) + i: (int(z[0]), int(z[1])) for i, z in enumerate(data["Z"])}
    under = lambda k: [S[k]["function"]] if k < len(S) else [f for x in tree[k] for f in under(x)]
    small, large = sorted(tree[len(S) + len(tree) - 1], key=lambda x: len(under(x)))
    small, halves = under(small), [{f for f, _ in most(under(x))[:2]} for x in tree[large]]
    return [
        ("family-trials", "Certifications split off first", small.count("Certification") > .9 * len(small)),
        ("family-trials", "principles and ratings on one side, reporting rules, accounting and management systems on the other", {"Principles", "Rating"} in halves and {"Regulation", "Accounting protocol"} in halves),
        ("family-trials", "ISO and the European Commission stand behind the most schemes", {o for o, _ in backers.most_common(2)} == {"ISO", "European Commission"} and backers.most_common(3)[2][1] < backers.most_common(2)[1][1]),
        ("family-trials", "From the 1980s on, the largest block is schemes where materiality does not apply", all(leads([s["materiality"] for s in active(d)], "X") for d in range(1980, 2030, 10))),
        ("family-trials", "Conformity is the largest block, but since 2010 most new schemes are of other kinds", all(leads([s["superfamily"] for s in active(d)], "Conformity") for d in (1990, 2000, 2010, 2020)) and sum(s["superfamily"] != "Conformity" for s in recent) > len(recent) / 2),
        ("family-trials", "Most schemes are voluntary, and all but one of the mandatory ones date from 2010 or later", sum(s["legal"] == "Voluntary" for s in S) > len(S) / 2 and sum(s["year"] < 2010 for s in must) == 1),
        ("family-trials", "Since 2010, state bodies have issued more new schemes than any other group", leads([s["issuerGroup"] for s in recent], "State")),
        ("makers-and-users", "most of the climb runs through ISSB, ESRS and CSDDD", sum(l["b"] in ("issb", "esrs", "csddd") for l in climb) > len(climb) / 2),
        ("makers-and-users", "only PRME joins the state and civil society without business", [i for i, z in bodies.items() if z == "SC"] == ["prme"]),
        ("makers-and-users", "ISO 14001 has 739,390 certificates, ISO 20121 has 174", count["i26"] == 739390 and count["i20121"] == 174),
        ("makers-and-users", "only LEED is used most in the country that issues it", [i for i in top if top[i] == country[i]] == ["leed"]),
        ("makers-and-users", "it has moved from certification to disclosure", part("late", "Conformity") < part("early", "Conformity") / 2 and part("late", "Disclosure") > 3 * part("early", "Disclosure")),
        ("makers-and-users", "have civil society behind them", sum("C" in bodies[s["id"]] for s in S if s["materiality"] == "T") > sum(s["materiality"] == "T" for s in S) / 2),
        ("prototypes", "most replacements sit right on their predecessor", sum(apart(a, b) < .15 for a, b in replaced) > len(replaced) * .7),
        ("prototypes", "NFRD, BS 7750, PAS 2060 and ISAE 3000 sit on or beside the schemes that replaced them. TCFD, CDSB and TPT reached ISSB from further away", all(apart(a, b) < .15 for a, b in replaced if a in ("nfrd", "bs", "pas2060", "isae3000")) and min(apart(i, "issb") for i in ("tcfd", "cdsb", "tpt")) > .2),
        ("prototypes", "successors keep most of their parents' traits", min(kept) >= 5 and sum(kept) / len(kept) > 7),
        ("prototypes", "ISSB takes 9 of 10 traits from SASB but only 5 from TPT", (alike("sasb", "issb"), alike("tpt", "issb")) == (9, 5)),
        ("prototypes", "such as the tourism labels and the investor ratings", any("Tourism labels" in f for f in tied) and any("Ratings" in f for f in tied)),
        ("prototypes", "GHG Protocol and the GSTC Criteria feed the most schemes", {i for i, _ in fed[:2]} == {"ghgp", "gstc"} and fed[2][1] < fed[1][1]),
        ("prototypes", "a consolidation layer forms in 2021 to 2024", all(2021 <= ended[i] <= 2024 for i in ("sasb", "iirc", "cdsb", "tcfd", "tpt", "nfrd")) and all(2021 <= by[i]["year"] <= 2024 for i in ("issb", "csrd", "esrs", "tnfd", "sbtn"))),
        ("prototypes", "The OECD Guidelines (1976) and Blue Angel (1978) predate every management system. Blue Flag and Responsible Care follow in 1985", [(s["short"], s["year"]) for s in old[:2]] == [("OECD Guidelines", 1976), ("Blue Angel", 1978)] and {s["short"] for s in old[2:4]} == {"Blue Flag", "Responsible Care"} and min(s["year"] for s in systems) > 1978),
        ("genealogy", "Five disclosure bodies flowed into the ISSB between 2021 and 2024", all(2021 <= ended[i] <= 2024 for i in ("sasb", "iirc", "cdsb", "tcfd", "tpt"))),
    ]


def run():
    wrong = []
    for page, text, true in claims():
        html = (SITE / page / "index.html").read_text(encoding="utf-8")
        if text not in re.sub(r"\s+", " ", html):
            wrong.append(f"{page}: this claim is no longer on the page, so update tools/claims.py: {text}")
        elif not true:
            wrong.append(f"{page}: no longer true: {text}")
    return wrong


if __name__ == "__main__":
    wrong = run()
    print("\n".join(wrong) if wrong else f"All {len(claims())} typed claims hold.")
    sys.exit(bool(wrong))
