# Who owns Lowell

The largest landowners in Lowell, Massachusetts, by mapped parcel acreage.

Follow the app standards in [csciuto/app-template STANDARDS.md](https://github.com/csciuto/app-template/blob/main/STANDARDS.md).
In short: tests gate the deploy; logic in plain, unit-tested files; browser tests at desktop and phone size with
accessibility checks; footer with contact and version; labels, not sentences; `ARCHITECTURE.md` kept current. Commit and push freely once
tests pass.

## This app

- Lives at https://corey.sciu.to/who-owns-lowell/. `.github/workflows/deploy.yml` tests, stamps the version and
  publishes on every push to `main`.
- Keep `index.html` at the repo root. If the app moves (e.g. into `docs/`), update the repo's homepage URL, the
  `og:` tags, the workflow's version-stamp file list, and `APP`/`PREVIEW` in `e2e/smoke.spec.js`.
- `READY` in `e2e/smoke.spec.js` should be an element that only appears once the app has rendered.
- The repo's description, homepage URL and `corey-app` topic list it on https://corey.sciu.to/projects/. Keep
  the description to one plain sentence.
- Started as a claude.ai artifact ("Who owns Lowell"). The numbers in `index.html` were typed in from the scripts'
  output on 2026-12-13; nothing regenerates them. If you rerun `scripts/`, update the page by hand and reread the
  prose.
- The Methods & data listings are fetched from `scripts/*.py`, so edit the scripts, not the page, to change them.
