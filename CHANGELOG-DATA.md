# CHANGELOG-DATA

One entry per data version (most recent first). `npm run package` adds the entry; edit it to add notes.

## 2026.12.12+r01 (schema 1.1)
- Sources: see `SOURCES.lock` (GeoNames dump of 2026-12-12, timezone-boundary-builder 2026f).
- Places: 290 058.
- Remote sites (rule of 2026-12-12): GeoNames class S sites with code STNB, STNM, STNE, STNC, STNR, STNW or CMP (research, weather, experiment, coast-guard, radio, whaling stations; camps) lying more than 100 km from every place kept by the other rules are kept: +154 places (289 904 -> 290 058; by country in this release AQ 44, CA 34, RU 28, US 20, AU 6, GL 6, BV 2, CL 2, NZ 2, SJ 2, TF 2, HM 1, HN 1, ML 1, NO 1, SH 1, TD 1; Danmarkshavn included). A user at such a site otherwise got the time zone of a place hundreds of km away.
- Forced inclusions: a second-level seat (`PPLA2`) is kept on top of the cell representatives only when its population is unknown or >= 5 000; `PPLC`, `PPLA` and population >= 15 000 stay forced (293 412 -> 289 904 places, 3 508 `PPLA2` removed, none added; see METHOD.md section 5).
- Selection: inside a cell, population, then feature rank, then distance to the cell centre, then GeoNames id (the alternate-name count no longer decides).
- Schema 1.1 (additive, nothing published yet so it stays in this entry): new files `regions.bin` (first-level administrative divisions, GeoNames ADM1, and the region of each place), `names-regions-*.txt` and `names-countries-*.txt` (names in every language the sources carry). Existing files are byte-identical, the data version is unchanged. See FORMAT.md section 10.
- Name tables (`names/`, versioned inputs pinned in `SOURCES.lock`): OpenStreetMap planet file of 2026-12-07T01:00:02Z, GeoNames dump of 2026-12-12, Wikidata labels fetched 2026-12-12 and 2026-12-13; `npm run build` reproduces this data version from the repository alone.
- Name rules R9 (when two sources agree on a name the third cannot win) and R10 (a Wikidata item none of whose labels resembles a GeoNames name of the place is ignored), METHOD.md section 8: Kolkata no longer carries the names of Sealdah; name rows 1 715 405 -> 1 683 125 (Wikidata 1 138 540 -> 1 101 463); 7 357 rows changed by R9, 1 795 Wikidata items ignored by R10; `names-gd.txt` and `names-vec.txt` no longer ship (below 1 000 non-empty lines); `places.bin` and `ids.bin` are byte-identical. 220 `names-*.txt` files changed.
- `corrections.tsv` (new build input, empty today) and `MANIFEST.json` `inputs.names` / `inputs.corrections`; the build writes every output atomically (FORMAT.md section 10).
- Exact sizes (gzip -9): see `data/MANIFEST.json`.
