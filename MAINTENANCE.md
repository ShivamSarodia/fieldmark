# Maintaining Fieldmark

Run the checks in [README.md](README.md) with Node 22 or later. The catalog generator writes `build/generated/birds.js`. Review differences and copy the intended output to `dist/birds.js` before running the checks again. Keep the scripts in `dist/index.html` in dependency order. For browser tests use Python, Playwright and Chromium with a server rooted at `dist/`.

## Fieldmark

The original guide was imported from Fieldmark v6 (source commit `4c331ea41e595e5f5649a888ea9207077e30af9a`). Edit the interface in `dist/`. Fieldmark uses the fonts in `dist/fonts/` and the WebP files in `dist/photos/`. Keep URLs relative to the appropriate app directory. A profile URL ends in `fieldmark/#bird/<taxon ID>`. Search, browse and deep-link tests are in `tests/ui/fieldmark.cjs`.

Browsing starts at `#orders` under Aves. The compact heading shows the current scientific name, common name, rank, and filtered count of the next level. Use the back arrow for the parent taxon and the magnifier or `/` to search within the current view. Escape clears and closes search. Each `#order/Passeriformes` page leads to family pages such as `#family/Vireonidae`. Old `#grid` links open the order list. Horizontal previews and species lists default to genus, then common name. Settings saves the sort preference separately in `fieldmark.sort.v1`. Popularity ranks species within each group by descending BirdNET score (green, yellow, red), with genus and name breaking ties. All California uses genus order until local scores are available. Order and family headings remain alphabetical and Shortlist keeps its most-recent-first order. Search checks species names, scientific names and aliases first, falling back to broader taxonomic labels when needed. When an order or family has no matches, search temporarily shows Aves results under the same location and date filters. Searching also shows species names on order previews. Each order and family starts with up to three examples on phones and four on wider screens. Single examples use the left slot of a two-bird row. Scroll horizontally through the remaining matching species, drag with a mouse or use the arrow keys while the row has focus. Select a preview to open its species profile or the group title and arrow to browse the next level. Open `fieldmark/#sibley` to browse illustrated species. The [illustration manifest](dist/variants.js) maps each taxon ID to an ordered array of views. The first is the list cover. The remaining species start on their photo galleries. Tap an image to open the full-screen gallery. Swipe between individual pictures there or between categories in the overview. See [the import notes](scripts/fieldmark-art/README.md) for source matching and seasonal metadata. `guide.js` stores approximate adult bill-to-tail lengths by checklist position and preferred preview photos. Browse thumbnails show the length in inches. Species pages show it once in the header beside the optional frequency pill.

The full 696-species catalog lives in `data/fieldmark.json`. Its photo choices are independent of Baybird. Preserve every local photo that the guide references.

A short left swipe or keyboard focus reveals the trash button on a favorite. Swiping past the resistance point and releasing removes the item. Track touch gestures through touchend because mobile browsers can cancel pointer tracking mid-drag. The sparkle button opens a ChatGPT link only on demand. Its query contains the full saved set, including any hidden favorites, plus the active ZIP location or rounded coordinates when available. The browser tests intercept this link before it leaves the page.

### Species details

`dist/profile.js` renders the profile. The stable checklist indices in `dist/field-notes.js` connect species to shared field settings, behavior notes, specific diagnostic marks and two lookalikes. Edit the one-sentence introductions in `fieldSummaries` by taxon ID. They appear in species profiles and desktop lists. The shorter `notes[0]` headings were retained from the shared guide catalog. The longer `fullProfiles` records override the other shared notes. Preserve order in `data/fieldmark.json`. The profile uses the inverse BirdNET 4.1 score curve for estimated local checklist frequency. All California offers location setup instead of a number.

The [identification source index](data/fieldmark-identification-sources.json) records printed guide pages by taxon ID. The `as` field gives an older name, combined account or regional form when the guide uses different species limits. `petersonListed` records a checklist mention, and `supplement` links to an additional identification reference. Update the index when the basis for a field mark changes.

Use `pairTips` for distinctions that should appear on both species' comparison cards and in the expanded view. The key is the two checklist indices in ascending order. Include the relevant age, season or viewing angle in the text when the distinction depends on it.

Order and family links use the existing browse routes. `#genus/Vireo` filters the family exactly by genus. Species links search the family for the common name. Comparison navigation may display the selected species even when its score is below the browse cutoff. It leaves the stored filters unchanged. The comparison sparkle shares the Favorites prompt formatter, passing only the two bird keys, and opens ChatGPT only on a click.

Check with `python tests/fieldmark-profiles.py http://localhost:8088/`, the location and gallery tests, and `node tests/ui/fieldmark.cjs` for data coverage.

### Species gallery and photo metadata

`dist/gallery.js` groups the illustrations and photos. The profile checks the month in Settings, falling back to the device month. The calendar distinguishes a known plumage range from a single observation. Known ranges take precedence over observation labels. Unknown dates stay unlabeled.

- `data/fieldmark-observations.json` keys public iNaturalist observations by exact photo ID. To verify a record, request its `obs` ID from the iNaturalist observations API. Confirm the photo ID and species (including subspecies with that species as an ancestor). Use only `observed_on_details.month` and unambiguous, undisputed life stage and sex annotations. Omit ambiguous traits in group shots. File dates and upload dates are unsuitable.
- `data/fieldmark-plumages.json` contains appearance tags reviewed from individual photos. Breeding refers to visible plumage. Never deduce breeding from a sighting date. Only transfer guide months to a photo with a matching reviewed plumage or juvenile stage, one unambiguous range and no contradictory observation month.
- Run `node scripts/photos/fieldmark.cjs` to regenerate `dist/photo-details.js` after changing those inputs or the illustration manifest. Verify with `node scripts/photos/fieldmark.cjs --check` and `python tests/fieldmark-gallery.py http://localhost:8088/` against a local server.

### Responsive Fieldmark previews

The species viewer requests the full-size image immediately. For illustrations and photo-only covers, it displays a matching 320px preview if the original is slow or unavailable. For smaller views, [previews.js](dist/previews.js) measures the actual CSS box and the screen pixel ratio. It promotes an image to a larger file when needed and reuses a loaded larger version if the layout shrinks. The current WebP sizes are 160 and 320 pixels on the long edge for all illustrations, plus 480 for list covers including seasonal variants. The guide also generates all three sizes for the preferred photo of every species without an illustration. Oversized previews or missing derivatives fall back to the original.

After changing illustrations, cover photos, or the checklist, regenerate these files from local originals using Node and ImageMagick 7. Start with an empty staging directory to check for obsolete files. Review the staged previews, then copy the contents of `build/fieldmark-thumbs/` into `dist/thumbs/`. Keep the size choices in the generator and `previews.js` aligned. No regeneration is needed for ordinary CSS changes.

```sh
node scripts/fieldmark-art/thumbnails.cjs
python tests/fieldmark-previews.py http://localhost:8088/
python tests/fieldmark-favorites.py http://localhost:8088/
python tests/fieldmark-location.py http://localhost:8088/
```

Run the Python checks with Playwright and Chromium against a server rooted at `dist/` after copying the files. The size and request budgets describe the California catalog. Check them again when expanding. Search and counts always use the complete filtered data. A strip keeps only nearby links and the keyboard selection mounted. Long lists mount and release groups of cards as the viewport moves. Read `data-count` on a strip for its total. DOM link counts describe just the rendered window. The jsdom checks also cover the full-list fallback for environments without the observer APIs.

## Fieldmark encounter estimates

Fieldmark defaults to All California. Settings offers Here & now (GPS fixes rounded to 0.01 degree) and Custom place & time. Select Edit to set a California ZIP or coordinate pair with a local date and time. The browser checks the local calendar every minute and device position every five minutes while visible, and checks upon return. BirdNET uses days 1–7, 8–14, 15–21 and 22–end of each month. Fieldmark reuses up to six local results within nine miles of their prediction coordinates in the same period. All California clears those records and restores the full list, including any hidden favorites. The separately cached model contains no location information.

[BirdNET Geomodel v4.1](https://github.com/birdnet-team/geomodel/releases/tag/v4.1) runs in a worker. The [published curve](https://birdnet-team.github.io/geomodel/model/scores/) converts the 0.01% checklist frequency cutoff to a score of about 0.00276. Hide birds below that cutoff. Thumbnail sizes and detail frequency pills share the same local frequency colors. Red indicates below 1%, yellow covers 1% to under 5%, and green starts at 5%. All California keeps neutral thumbnails. These broad seasonal estimates do not incorporate local conditions or time of day. For Fieldmark’s combined Arctic/Kamchatka entry, use the higher of the two scores. American Egret uses the Great Egret model output. Other name changes are listed in the builder.

In either local mode, Fieldmark promotes a full illustration whose month list includes the chosen month. Adults take priority over younger birds. Matching thumbnails and captions carry the month label, including any matching flight views and details. Undated artwork stays unmarked. The source order in `variants.js` remains the All California default.

The deployed files are already in Git. To regenerate from the published weights, use Python with numpy, onnx and onnxruntime. The builder checks the two release hashes, keeps only the required output rows, and stores dense matrices at half precision. It also generates a reference set covering 8 California locations and all 48 periods.

```sh
mkdir -p build/geo
gh release download v4.1 -R birdnet-team/geomodel -D build/geo --clobber \
  -p '*FP32.onnx' -p '*Labels.txt' -p LICENSE-MODELS.md -p ACCEPTABLE_USE.md
gh api repos/birdnet-team/geomodel/contents/LICENSE?ref=v4.1 --jq .content | base64 --decode > build/geo/LICENSE
curl -fsSL https://download.geonames.org/export/zip/US.zip -o build/geo/US.zip
python scripts/build-geomodel.py
node tests/geomodel.cjs
```

If the packed model changes, update its digest in `dist/geo/worker.js`, the worker URL and score cache version in `nearby.js`, and the script version in `index.html`. Verify browser behavior with Python Playwright and Chromium. Serve the site from `dist/` and run `python tests/fieldmark-location.py http://localhost:8088/` with the appropriate port, or supply the deployed HTTPS URL.

## Distribution

Opening a bird with local scores starts one background job for the other 47 BirdNET periods. The worker returns all species in stable checklist order. The browser stores one year's scores for one location under the model's score key plus `.annual`. It reuses the same nine-mile radius as the single-period cache. All California cancels the job and clears both caches. Bump the score cache version if the checklist order changes.

The Distribution tab loads `dist/ranges.json` on demand. The index uses the 2023 release of [eBird Status and Trends](https://ebird.github.io/ebirdst/reference/ebirdst_runs.html), with separate pre- and post-breeding dates. Unmatched species have no map or dates. Only the selected bird’s Distribution tab loads its SVG maps. Each map supports pinch zoom up to 30×, double-tap zoom and reset, and dragging while zoomed. Changing the SVG viewBox keeps the on-screen map the same size and reuses the loaded paths at every zoom level. The expand button moves the same map into a full-screen dialog. Tap a season to highlight its range. The legend bands cover January through December and share the selected period with the local frequency chart when a location is active. The data attribution remains on the licenses page. Of 634 covered entries, 623 match by scientific name or a reviewed spelling or genus change. Ten map to a broader eBird taxon, marked with `broader` in the index. Arctic/Kamchatka Leaf Warbler has two separate records in `parts`, each with its own dates. Do not infer range or breeding status from a local frequency or plumage.

### Stage range files

Use the [Status and Trends API](https://ebird.github.io/ebirdst/articles/api.html) under the project's written authorization. Keep the personal [access key](https://ebird.org/st/request) in the private environment variable `EBIRDST_KEY`. Keep source GeoPackages in the ignored build directory. Only publish rendered maps covered by that authorization.

```sh
python -m pip install rdata==1.1.0 "shapely>=2" pyogrio
mkdir -p build/ranges
curl -fsSL https://cran.r-project.org/src/contrib/ebirdst_4.2023.0.tar.gz -o build/ranges/ebirdst.tar.gz
curl -fsSL https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_0_countries.zip -o build/ranges/countries.zip
curl -fsSL https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_1_states_provinces_lines.zip -o build/ranges/states.zip
curl -fsSL https://naturalearth.s3.amazonaws.com/50m_physical/ne_50m_lakes.zip -o build/ranges/lakes.zip
python scripts/build-ranges.py --download
```

The importer checks the first manifest, then requests each unique smoothed 9 km range GeoPackage directly with up to four concurrent transfers. Reruns skip existing files. Omit `--download` to use only local files and rebuild the seasonal index. Season dates are published at the species level. Each SVG stores simplified paths for the basemap and seasonal polygons. The map places breeding and non-breeding above migration, and colors their overlap as year-round. The Michigan-only eBird sample is unsuitable for a full species map.

Review the staged coverage and geography, including ranges crossing the antimeridian. Copy the reviewed SVG files from `build/generated/ranges/` to `dist/ranges/` and `build/generated/ranges.json` to `dist/ranges.json` together. Update the index URL version in `dist/distribution.js` and its script version in `dist/index.html`. Keep the citation in `dist/licenses.html` aligned with the data release.
