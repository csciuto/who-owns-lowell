# Who owns Lowell

**Live:** [corey.sciu.to/who-owns-lowell](https://corey.sciu.to/who-owns-lowell/)

How it's built: [ARCHITECTURE.md](ARCHITECTURE.md).

Built with [Claude Code](https://claude.com/claude-code).

A data essay ranking the largest landowners in Lowell, Massachusetts, by mapped parcel acreage: the City of Lowell
against UMass Lowell and the state, what the city's land is used for, cemeteries across all owners, and parking.
Every figure links to a query against MassGIS's public parcel layer, and the Methods & data dialog explains the
Web Mercator area correction and owner grouping.

## Development

No build step: plain HTML, CSS and JavaScript. Each push to `main` runs the tests in GitHub Actions and, if they
pass, publishes to GitHub Pages with a version stamp.

```bash
npm run serve                                     # http://localhost:8090
npm install && npx playwright install chromium   # first time only
npm test                                          # unit tests (node --test)
npm run test:py                                   # Python tests for the analysis scripts (needs shapely)
npm run test:e2e                                  # browser tests, desktop and phone, with accessibility checks
npm run screenshot                                # refreshes preview.png, used for link previews
```

The numbers on the page come from `scripts/reproduce.py` (MassGIS, standard library only) and
`scripts/parking_osm.py` (OpenStreetMap; `pip install osmium shapely pyproj`). `LIVE=1` runs the tests that query
MassGIS and OpenStreetMap.

Data: MassGIS Property Tax Parcels (City of Lowell assessor records, FY2026); OpenStreetMap contributors (ODbL).
