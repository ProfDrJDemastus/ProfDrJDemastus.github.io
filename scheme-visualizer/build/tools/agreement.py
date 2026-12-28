#!/usr/bin/env python3
"""Draw a blind sample for a second coder, and measure how far two sets of codes agree.

    python3 tools/agreement.py sample              draw the sample and save it in ../second-coder/
    python3 tools/agreement.py score FILE          compare FILE with the codes in ../source/
    python3 tools/agreement.py score FILE FILE     compare two coders with each other

FILE is the filled-in sample as .csv or .xlsx (.xlsx needs openpyxl). It may use the
words or the letters of the codes. Empty cells are skipped.

Reports percent agreement, Cohen's kappa and Krippendorff's alpha for nominal codes,
with a 95% interval for alpha from 2,000 resamples of the schemes. Krippendorff (2004)
asks for an alpha of at least .80, and .667 where tentative conclusions are acceptable.
"""
import csv
import random
import sys
from collections import Counter
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1]
SAMPLE = BUILD / "second-coder" / "sample.csv"
SEED = 2026
# schemes to draw per materiality basis: rare codes are drawn more often, so each one gets tested
SHARE = {"X": 9, "N": 6, "T": 5, "F": 4, "D": 3, "I": 3}

read = lambda name: list(csv.DictReader((BUILD / "source" / name).open(encoding="utf-8", newline="")))
TRAITS = read("coding_traits.csv")
VALUES = read("coding_values.csv")


def sample():
    official = {r["id"]: r["url"] for r in read("official.csv")}
    rnd, rows = random.Random(SEED), []
    schemes = [s for s in read("schemes.csv") if s["status"] == "Active"]
    for basis, n in SHARE.items():
        rows += rnd.sample([s for s in schemes if s["materiality"] == basis], n)
    rnd.shuffle(rows)  # so the order gives nothing away
    SAMPLE.parent.mkdir(exist_ok=True)
    with SAMPLE.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "Scheme", "First year", "Official site"] + [t["label"] for t in TRAITS] + ["Page used", "Comment"])
        for s in rows:
            w.writerow([s["id"], s["name"], s["year"], official[s["id"]]] + [""] * (len(TRAITS) + 2))
    print(f"{len(rows)} of {len(schemes)} active schemes saved in {SAMPLE.relative_to(BUILD)}")


def grid(path):
    """Rows of a .csv, or of the first sheet of an .xlsx that has an id column."""
    if path.suffix.lower() == ".csv":
        return list(csv.reader(path.open(encoding="utf-8-sig", newline="")))
    from openpyxl import load_workbook
    for sheet in load_workbook(path, read_only=True, data_only=True):
        rows = [["" if c is None else str(c) for c in r] for r in sheet.iter_rows(values_only=True)]
        if any("id" in [c.strip().lower() for c in r] for r in rows[:5]):
            return rows
    raise SystemExit(f"Stopped: {path.name} has no sheet with an id column.")


def codes(path):
    """{trait: {scheme id: code}} from a filled-in sample."""
    rows = grid(path)
    top = next(i for i, r in enumerate(rows) if "id" in [c.strip().lower() for c in r])
    head = [c.strip().lower() for c in rows[top]]
    out, wrong = {}, []
    for t in TRAITS:
        col = next((i for i, h in enumerate(head) if h in (t["trait"], t["label"].lower())), None)
        if col is None:
            raise SystemExit(f"Stopped: {path.name} has no column {t['label']!r}.")
        known = {k.lower(): v["value"] for v in VALUES if v["trait"] == t["trait"] for k in (v["label"], v["value"])}
        out[t["trait"]] = {}
        for r in rows[top + 1:]:
            sid, value = r[head.index("id")].strip(), r[col].strip().lower() if col < len(r) else ""
            if sid and value:
                if value in known:
                    out[t["trait"]][sid] = known[value]
                else:
                    wrong.append(f"{sid}, {t['label']}: {r[col]!r}")
    if wrong:
        raise SystemExit("Stopped: these cells hold a code that the guide does not define.\n  " + "\n  ".join(wrong))
    return out


def ours():
    both = {"schemes": read("schemes.csv"), "governance": read("governance.csv")}
    return {t["trait"]: {r["id"]: r[t["trait"]] or "no" for r in both[t["table"]]} for t in TRAITS}


def kappa(pairs):
    n, a, b = len(pairs), Counter(p[0] for p in pairs), Counter(p[1] for p in pairs)
    chance = sum(a[k] * b[k] for k in a) / n ** 2
    seen = sum(x == y for x, y in pairs) / n
    return None if chance == 1 else (seen - chance) / (1 - chance)


def alpha(pairs):
    """Krippendorff's alpha for two coders, nominal codes and no missing cells."""
    n, count = 2 * len(pairs), Counter(c for p in pairs for c in p)
    expected = n * n - sum(v * v for v in count.values())
    return None if not expected else 1 - (n - 1) * 2 * sum(x != y for x, y in pairs) / expected


def interval(pairs, times=2000):
    rnd = random.Random(SEED)
    found = sorted(v for v in (alpha(rnd.choices(pairs, k=len(pairs))) for _ in range(times)) if v is not None)
    return (found[int(.025 * len(found))], found[int(.975 * len(found)) - 1]) if found else None


def score(files):
    first = codes(Path(files[0]))
    second = codes(Path(files[1])) if len(files) > 1 else ours()
    show = lambda v: "   n/a" if v is None else f"{v:6.2f}"
    print(f"{'':24}  n  agree   kappa   alpha   95% interval")
    wrong, everything = [], []
    for t in TRAITS:
        k = t["trait"]
        pairs = [(first[k][i], second[k][i], i) for i in first[k] if i in second[k]]
        if not pairs:
            print(f"{t['label']:24}  0")
            continue
        two = [p[:2] for p in pairs]
        a, ci = alpha(two), interval(two)
        everything += [x == y for x, y in two]
        print(f"{t['label']:24} {len(two):2}  {sum(x == y for x, y in two) / len(two):4.0%}  {show(kappa(two))}  {show(a)}   "
              + (f"{ci[0]:5.2f} to {ci[1]:4.2f}" if ci else "")
              + ("" if a is None else "" if a >= .8 else "   tentative" if a >= .667 else "   below .667"))
        wrong += [f"  {i}, {t['label']}: {x} against {y}" for x, y, i in pairs if x != y]
    if everything:
        print(f"\nAll codes together: {sum(everything)} of {len(everything)} agree ({sum(everything) / len(everything):.0%}).")
    print("\nDifferences to settle:\n" + "\n".join(wrong) if wrong else "\nNo differences.")


if __name__ == "__main__":
    if sys.argv[1:] == ["sample"]:
        sample()
    elif sys.argv[1:2] == ["score"] and len(sys.argv) in (3, 4):
        score(sys.argv[2:])
    else:
        raise SystemExit(__doc__)
