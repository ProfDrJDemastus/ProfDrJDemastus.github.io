# Sustainability Scheme Visualizer: source tables and build

Everything on the site is made from the tables in `source/` and the page templates in `templates/`. One command rebuilds it all:

```
pip install -r requirements.txt
python3 build.py
```

The script checks the tables first and stops with a plain message when something does not fit, such as an unknown scheme id or a code that the coding guide does not define. Do not edit the finished pages one folder up. The next build overwrites them.

## What has been checked

- The codes were drafted with AI assistance (Claude) and are provisional. Nobody has coded the schemes a second time yet. `second-coder/` holds the blind sample for that.
- Every link between schemes, every adoption figure and every count by country has a published source. Most sources were read through search excerpts, so open the original before you cite it.
- Issuer locations with an entry in the `source` column of `issuers.csv` are sourced. The others, and most of the bodies behind each scheme, are from desk knowledge.
- `open_questions.csv` lists the codes that still need a decision or a source.

## Which schemes are in

A scheme is a named, published set of principles, rules, criteria or methods that organizations, products or places are managed, measured, certified, rated or reported against for sustainability. The build lets one in when it meets a test, and counts it under the first one that it meets:

1. **Studied.** It is in `studied.csv`, the list of schemes in the author's studies.
2. **Papers.** At least 100 works in OpenAlex name it in the title or abstract.
3. **Lineage.** It replaced, fed into or grew out of a scheme that is in.

Schemes in `studied.csv` marked "Kept from version 1.0" meet none of the three. `../data/screening.csv` lists every scheme that was checked, with the decision and the reason.

## Tables in `source/`

| File | One row per | Used for |
|---|---|---|
| `schemes.csv` | scheme | names, years, status and the ten coded traits |
| `coding_traits.csv`, `coding_values.csv` | trait, value | the coding guide: question, decision rule, definition and example |
| `versions.csv` | version of a scheme | GRI, ISO 14001 and CDP, which changed enough to be drawn in versions |
| `links.csv` | link between two schemes | type, year, what happened, check and source |
| `organizations.csv` | organization and scheme | founders, hosts and backers in the interlocks |
| `governance.csv` | scheme | state, business and civil society behind each scheme |
| `issuers.csv` | scheme | issuer, city, country and the source of the location (`check` marks doubtful ones) |
| `official.csv` | scheme | official site |
| `aliases.csv` | scheme | other names that the search box should find |
| `adoption.csv` | scheme with a published count | number, unit, date and source |
| `use_by_country.csv`, `use_by_country_sources.csv` | scheme and country, scheme | users per country, and where the numbers come from |
| `studied.csv`, `out_of_scope.csv` | scheme | input for the inclusion rule |
| `open_questions.csv` | code in doubt | what still has to be settled |
| `paper_queries.csv` | scheme or candidate | search terms for the article counts |
| `papers.csv`, `paper_checks.csv` | scheme and year, sample title | results, written by `tools/paper_counts.py` |
| `places.csv` | city | position of the issuers' cities |
| `families.csv` | family | order of families on the wheel and in the periodic table |
| `wheel_ties.csv` | tie | extra organization ties drawn on the wheel |
| `timeline_groups.csv` | scheme with a link | order and headings of the genealogy timeline |
| `views.json` | view | names, addresses and descriptions for the landing page and the menu |
| `palette.json` | code | the four color sets, light and dark |
| `map.json` | map | shapes drawn by `tools/map.mjs` |
| `about.json` | the site | title, version, date and author for the citation |

## The codebook workbook

`../data/sustainability-scheme-codebook.xlsx` is a copy of the master codebook sheet, exported on 28 December 2026. It has ten tabs: Codebook, Coding guide, References, Scheme coding, Links, Makers, Adoption, Use by country, Open questions and Screening. `codebook.csv` and `references.csv` in the same folder hold two of them as plain text. The build does not touch these three files. On the export date the codes, makers, links and figures were the same in the workbook and in `source/`. Some notes in the workbook are longer, because they keep working remarks.

The site itself is built from the tables in `source/`. When a code changes in the master sheet, change it in `source/` too and export the workbook again.

## Common changes

- **Correct a code.** Change the cell in `schemes.csv`, run `build.py`, then `tools/claims.py`.
- **Add a scheme.** Add its search terms to `paper_queries.csv` and count again. If it passes the rule, add a row to `schemes.csv`, `governance.csv`, `issuers.csv` and `official.csv`, with a new id and an unused symbol. A new city also needs a row in `places.csv`.
- **Add a link.** Add a row to `links.csv`. A scheme that had no link before also needs a row in `timeline_groups.csv`.
- **Update an adoption figure.** Change the number, date and source in `adoption.csv`. `kind` is `current`, `running total` or `estimate`.
- **Release a new version.** Change `version` and `released` in `about.json`. If the version has a DOI, put it in `doi`, without `https://doi.org/`. The citation on the landing page and `CITATION.cff` follow.

Counts in the text come from the tables. Headlines that state a finding are typed by hand in the templates. `tools/claims.py` tests each one against the data.

## Second coder

1. `python3 tools/agreement.py sample` draws 30 active schemes and saves them in `second-coder/second-coder-sheet.xlsx`, with instructions and the coding guide. The workbook holds none of their codes. Rare materiality codes are drawn more often, so that each one is tested. The draw is fixed, so it gives the same 30 schemes until the list of schemes changes.
2. A person who has not seen the site's codes fills in the Coding tab.
3. `python3 tools/agreement.py score FILE` prints percent agreement, Cohen's kappa and Krippendorff's alpha for each trait, and lists the differences. Give it two files to compare two people. It needs `openpyxl` for workbooks.

## Tools

- `python3 tools/check.py` opens every page at desktop and phone width, in light and dark mode. It reports script errors, sideways scrolling, broken links, a search box that finds nothing and claims that no longer hold.
- `python3 tools/thumbs.py` retakes the preview pictures on the landing page, the link preview and the phone icon.
- `python3 tools/paper_counts.py` counts the articles and needs an OpenAlex key. The GitHub Action "Scheme paper counts" runs it when started by hand. Run `build.py` afterward.
- `tools/map.mjs` redraws the base maps. It is needed only when the shape or extent of a map should change.

`check.py` and `thumbs.py` need Playwright (`playwright install chromium`).

## License and credits

Data, charts and text are under CC BY 4.0 and code is under the MIT License. See [`../LICENSE.md`](../LICENSE.md).

Map shapes are from Natural Earth (public domain), through the world-atlas package. Article counts are from OpenAlex (CC0) and some issuer locations from the Research Organization Registry (CC0). Two pages load D3 7.8.5 from cdnjs. The governance triangle follows Abbott and Snidal (2009).
