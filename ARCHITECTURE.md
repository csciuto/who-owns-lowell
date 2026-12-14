# How Who owns Lowell is built

A static page: HTML, CSS and plain JavaScript, no framework and no bundler. The figures are written into the
HTML; the Python scripts that produce them ship alongside, and the page shows them.

## Runtime

| Piece | What it uses |
|---|---|
| Page | `index.html`, static markup; bars are `<div>`s sized with inline `width` |
| Fonts | Inter and Source Serif 4 from Google Fonts |
| Behavior | `app.js` and `layout.js`, no libraries |
| Analysis | Python 3: `reproduce.py` (standard library), `parking_osm.py` (osmium, shapely, pyproj) |

Dev only: Node's test runner, Python `unittest` with shapely, Playwright + axe-core.

## Files

```
index.html                 the essay, notes, and the Methods & data dialog
style.css                  styles and theme tokens (light and dark)
layout.js                  pure: tipLeft() tooltip placement, popPosition() footnote popup placement,
                           currentSection() for the sections nav
app.js                     sections nav, tooltip, dialog (also opened by #methods), footnote popups, script listings,
                           copy buttons
scripts/reproduce.py       MassGIS queries → acres per owner group, city use codes, DCR and UMass breakdowns
scripts/parking_osm.py     OpenStreetMap extract → parking and cemetery acres on MassGIS parcels
scripts/test_*.py          unittest; LIVE=1 adds checks against MassGIS and OpenStreetMap
tests/, e2e/               unit tests (node --test) and browser tests (Playwright, desktop + phone, axe)
```

## How it fits together

```mermaid
flowchart LR
  M[MassGIS parcel layer] --> R[reproduce.py]
  O[OSM US Slice extract] --> P[parking_osm.py]
  M --> P
  R -->|numbers, by hand| H[index.html]
  P -->|numbers, by hand| H
  S[scripts/*.py] -->|fetched at load| H
```

## Core techniques

- **Area correction.** MassGIS's `Shape__Area` is in Web Mercator square meters. Acres =
  `Shape__Area × cos²(42.643°) ÷ 4046.856`; the live tests check this against State Plane and geodesic areas.
- **One count per lot.** Owner totals group by `LOC_ID` and take the max area, so a lot with two tax records counts
  once. City use codes pick the non-vacant code for such lots.
- **Owner groups are SQL `where` clauses** sent to MassGIS, listed on the page and in `GROUPS`.
- **Listings stay in sync.** The dialog's code blocks fetch `scripts/*.py` at load (with the `?v=` stamp added by
  hand, since the deploy can't see built-up URLs), so the page shows exactly what's in the repo.
- **Sections.** A static list of links (`#toc`) is a sticky sidebar from 1100px up; below that it's a bar pinned to
  the top with a Sections button. The section on screen is the last whose top has passed a third of the way down;
  its link gets `aria-current` and its name shows in the phone bar. Same pattern as ma-question-7.
- **Phone tables.** Below 600px, `.stack` tables become one card per row; `app.js` copies each column header into
  its cells' `data-l` for the CSS labels.

## Testing and deploy

- `npm test`: Node's test runner on `layout.js`.
- Python: `cd scripts && python -m unittest` (CI runs it with shapely from `requirements-test.txt`).
- `npm run test:e2e`: Playwright at desktop and phone size, with axe.
- Pushing to `main` runs all three in GitHub Actions (the shared workflow in
  [csciuto/app-template](https://github.com/csciuto/app-template)); only if they pass is the site stamped and
  published to GitHub Pages.

## Known limits

- The figures are a snapshot (MassGIS queried December 13, 2026). Rerunning the scripts may give slightly
  different numbers; the page isn't regenerated from their output.
- OpenStreetMap parking and cemetery outlines are only as complete as volunteers have made them.
