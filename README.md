# Who owns Lowell

**Live:** [corey.sciu.to/who-owns-lowell](https://corey.sciu.to/who-owns-lowell/)

How it's built: [ARCHITECTURE.md](ARCHITECTURE.md).

The largest landowners in Lowell, Massachusetts, by mapped parcel acreage.

Built with [Claude Code](https://claude.com/claude-code).

## Development

No build step: plain HTML, CSS and JavaScript. Each push to `main` runs the tests in GitHub Actions and, if they
pass, publishes to GitHub Pages with a version stamp.

```bash
npm run serve                                     # http://localhost:8090
npm install && npx playwright install chromium   # first time only
npm test                                          # unit tests (node --test)
npm run test:e2e                                  # browser tests, desktop and phone, with accessibility checks
npm run screenshot                                # refreshes preview.png, used for link previews
```
