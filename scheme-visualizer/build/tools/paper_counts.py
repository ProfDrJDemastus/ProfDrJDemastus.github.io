#!/usr/bin/env python3
"""Count research papers that name each scheme, per year, in OpenAlex.

Reads source/paper_queries.csv and writes

    source/papers.csv         scheme, year, papers
    source/paper_checks.csv   scheme, search terms, total, date, and six random titles to judge the terms by

Schemes whose search terms have not changed keep their last count. Add --all to count
every scheme again, for example once a year.

It counts articles and reviews from 1990 whose title or abstract matches the search
terms. Runs from .github/workflows/scheme-paper-counts.yml. Standard library only.
Needs OPENALEX_API_KEY in the environment (a free key from openalex.org).
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "source"
API = "https://api.openalex.org/works"
KEY = os.environ.get("OPENALEX_API_KEY", "")


class LimitReached(RuntimeError):
    pass


def get(params):
    url = API + "?" + urllib.parse.urlencode({**params, "api_key": KEY}, safe=":|")
    for attempt in range(5):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "scheme-paper-counts (GitHub Actions)"})
            with urllib.request.urlopen(request, timeout=90) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as e:  # never print the address, because it holds the key
            if e.code == 429 and attempt == 4:
                raise LimitReached("OpenAlex says the daily limit is reached.") from None
            if e.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise RuntimeError(f"HTTP {e.code}") from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt == 4:
                raise RuntimeError("network error") from None
        time.sleep(3 * 2 ** attempt)


def write(name, header, rows):
    with open(SRC / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    if not KEY:
        sys.exit("OPENALEX_API_KEY is not set.")
    with open(SRC / "paper_queries.csv", newline="", encoding="utf-8") as f:
        queries = list(csv.DictReader(f))
    def old(name):
        return list(csv.DictReader(open(SRC / name, newline="", encoding="utf-8"))) if (SRC / name).exists() else []

    keep = {} if "--all" in sys.argv else {r["id"]: r for r in old("paper_checks.csv") if r.get("query")}
    years_kept = old("papers.csv")
    counts, checks, failed, today = [], [], [], time.strftime("%Y-%m-%d", time.gmtime())
    for n, r in enumerate(queries, 1):
        last = keep.get(r["id"])
        if last and last["query"] == r["query"]:
            counts += [(y["id"], y["year"], y["papers"]) for y in years_kept if y["id"] == r["id"]]
            checks.append((r["id"], r["query"], last["total"], last["counted"], last["six_random_titles"]))
            continue
        found = {"filter": f"title_and_abstract.search:{r['query']},type:article|review,from_publication_date:1990-01-01"}
        try:
            years = get({**found, "group_by": "publication_year", "per_page": 200})
            titles = get({**found, "sample": 6, "seed": 7, "per_page": 6, "select": "display_name,publication_year"})
        except LimitReached as e:
            print(f"{e} Stopped after {n - 1} of {len(queries)} schemes.")
            break
        except RuntimeError as e:
            failed.append(f"{r['id']} ({e})")
            continue
        per_year = sorted((int(g["key"]), g["count"]) for g in years["group_by"] if str(g["key"]).isdigit())
        counts += [(r["id"], y, c) for y, c in per_year if c]
        checks.append((r["id"], r["query"], sum(c for _, c in per_year), today, " | ".join(f"{t['display_name']} ({t['publication_year']})" for t in titles["results"])))
        time.sleep(0.12)
    write("papers.csv", ["id", "year", "papers"], counts)
    write("paper_checks.csv", ["id", "query", "total", "counted", "six_random_titles"], checks)
    print(f"Counted {len(checks)} of {len(queries)} schemes. Failed: {', '.join(failed) or 'none'}.")
    if len(checks) < 0.9 * len(queries):
        sys.exit("Too many are missing.")


if __name__ == "__main__":
    main()
