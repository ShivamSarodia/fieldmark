# Fieldmark

[Open Fieldmark](https://shivamsarodia.github.io/fieldmark/) · [Red-shouldered Hawk](https://shivamsarodia.github.io/fieldmark/#bird/5206)

A field guide to 696 California birds with searchable taxonomy, illustrated plumages, photographs, field marks, lookalikes and local BirdNET estimates. Location settings and your shortlist stay in the browser.

## Run locally

Serve the checked-in site with `python3 -m http.server 8088 --directory dist` and open [localhost:8088](http://localhost:8088/). The model, fonts, illustrations, previews and local photos are included. Some full-size photographs load from iNaturalist.

## Test and publish

Use Node 22 or later from the repository root.

```sh
node scripts/build.cjs --check
node scripts/photos/fieldmark.cjs --check
npm ci --prefix tests/ui --ignore-scripts
node tests/ui/fieldmark.cjs
```

The [Publish Fieldmark workflow](.github/workflows/pages.yml) checks the catalog and interface before publishing the contents of `dist/` to GitHub Pages. It runs on relevant pushes to `main` and supports manual deployment. See [maintenance](MAINTENANCE.md) for asset generation and browser tests, and [licenses](dist/licenses.html) for source information.

## Origins

Fieldmark moved from [birds at c784c9a](https://github.com/ShivamSarodia/birds/tree/c784c9a8f4c076bcdcda89b35795d7380ebf5227/dist/fieldmark) with its guide-specific history. [Baybird](https://github.com/ShivamSarodia/birds) is maintained and deployed separately. Keep the stable taxon IDs for links from the game.
