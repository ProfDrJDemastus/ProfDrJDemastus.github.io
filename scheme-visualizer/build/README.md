# Sustainability Scheme Visualizer: source tables and build

Everything on the site is made from the tables in `source/` and the page templates in `templates/`. One command rebuilds it all:

```
pip install -r requirements.txt
python3 build.py
```

The script checks the tables first and stops with a plain message when something does not fit, such as an unknown scheme id or a materiality code that is not in the codebook. Do not edit the finished pages one folder up. The next build overwrites them.

## Tables in `source/`

| File | One row per | Used for |
|---|---|---|
| `schemes.csv` | scheme | names, years, status and the ten coded traits |
| `versions.csv` | version of a scheme | GRI, ISO 14001 and CDP, which changed enough to be drawn in versions |
| `links.csv` | link between two schemes | type, year, what happened, check and source |
| `organizations.csv` | organization and scheme | founders, hosts and backers in the interlocks |
| `governance.csv` | scheme | state, business and civil society behind each scheme (provisional) |
| `issuers.csv` | scheme | issuer, city and country (`check` marks the ones still to be confirmed) |
| `adoption.csv` | scheme with a published count | number, unit, date and source |
| `places.csv` | city | position of the issuers' cities |
| `families.csv` | family | order of families on the wheel and in the periodic table |
| `wheel_ties.csv` | tie | extra organization ties drawn on the wheel |
| `timeline_groups.csv` | scheme with a link | order and headings of the genealogy timeline |
| `palette.json` | materiality code | the six colors, light and dark |
| `map.json` | map | shapes drawn by `tools/map.mjs` |
| `about.json` | the site | title, version, date and author for the citation |

Materiality codes: F financial, I impact, D double, T threshold-based, N not stated, X not applicable. X is for certifications, accounting protocols, management systems, assurance standards and claims standards that state no basis.

## The codebook workbook

`../data/sustainability-scheme-codebook.xlsx` is a copy of the master codebook sheet, exported on 26 December 2026. It has six tabs: Codebook, References, Scheme coding, Links, Makers and Adoption. `codebook.csv` and `references.csv` in the same folder hold its first two tabs as plain text. The build does not touch these three files.

The site itself is built from the tables in `source/`. When a code changes in the master sheet, change it in `source/` too and export the workbook again. On the export date all codes, makers and adoption figures were the same in both. Some notes in the workbook are longer, because they keep working remarks.

## Common changes

- **Correct a code.** Change the cell in `schemes.csv` and run `build.py`.
- **Add a scheme.** Add a row to `schemes.csv`, `governance.csv` and `issuers.csv`, with a new id and an unused symbol. A new city also needs a row in `places.csv`.
- **Add a link.** Add a row to `links.csv`. A scheme that had no link before also needs a row in `timeline_groups.csv`.
- **Update an adoption figure.** Change the number, date and source in `adoption.csv`. `kind` is `current`, `running total` or `estimate`.
- **Release a new version.** Change `version` and `released` in `about.json`. The citation on the landing page and `CITATION.cff` follow.

Counts in the text come from the tables. Headlines that state a finding are written by hand in the templates, so read them again after a change to the coding.

## Tools

- `python3 tools/check.py` opens every page at desktop and phone width, in light and dark mode, and reports script errors, sideways scrolling and broken links.
- `python3 tools/thumbs.py` retakes the preview pictures on the landing page.
- `tools/map.mjs` redraws the base maps. It is needed only when the shape or extent of a map should change.

`check.py` and `thumbs.py` need Playwright (`playwright install chromium`).

## Credits

Map shapes are from Natural Earth (public domain), through the world-atlas package. Two pages load D3 7.8.5 from cdnjs. The governance triangle follows Abbott and Snidal (2009).
