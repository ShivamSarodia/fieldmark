# Working on Fieldmark

Read [MAINTENANCE.md](MAINTENANCE.md). The app is served from `dist/` under `/fieldmark/` on GitHub Pages. Keep asset links relative. Baybird lives in a separate repository.

Preserve the taxon IDs, checklist order, photo IDs and storage keys. Edit `data/fieldmark.json` for species data, stage with `node scripts/build.cjs` and review before copying `build/generated/birds.js` to `dist/`. Keep the identification reference index current. Use the existing version query strings in `dist/index.html` for cache updates.

Run the checks in [README.md](README.md) and the relevant browser tests. The publishing workflow uploads only `dist/`. Keep source books, model downloads and local work products out of Git.
