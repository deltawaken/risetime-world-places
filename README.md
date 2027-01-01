# Risetime World Places

An offline list of the world's inhabited places, built to cover the territory rather than to rank cities.

For apps that need a city picker, a world clock or sun times without a network. Download the zip of the latest release (table under [Downloads](#downloads)), read [FORMAT.md](FORMAT.md) to parse it. Data: ODbL 1.0, with attribution to OpenStreetMap, GeoNames, Wikidata and timezone-boundary-builder. Code: MIT.

## What it brings

Most city lists pick the biggest cities. This one picks places so that wherever people live, a listed place is close by: one place per inhabited hexagonal cell of 252.9 km^2 on average (H3 resolution 5, cells 17.1 km across on average), plus every capital, every first-level administrative seat, every second-level seat not known to be below 5 000 inhabitants, every place of 15 000 inhabitants or more, and remote research stations, weather stations and camps more than 100 km from every place kept by the other rules. <!--n:places-->290 058<!--/n--> places, <!--n:countries-->250<!--/n--> country codes (ISO 3166-1 alpha-2, territories and Antarctica included). The selection method is documented in [METHOD.md](METHOD.md).

Each place carries its coordinates, its country and its IANA time zone, computed from the time-zone boundaries, not copied from a field. Names come in every language for which the sources give at least 1 000 names, one file per language (<!--n:languages-->145<!--/n--> language files in this release), with regional variants (pt-br, zh-tw...) as deltas over the base language, shipped from 100 names.

Measured on the 5 001 784 inhabited points of GeoNames: for 99.6 % of them, the sunrise and sunset times of their nearest listed place are within one minute of their own (99.97 % within two minutes). Worst cases are near the polar circle.

Names are not unique: after case and accent folding, the same international name occurs several times in the world for 25.6 % of the places, and several times in the same country for 18.5 % (measured on 2026-12-13). To identify a place, use its identifier (`ids.bin`, the GeoNames id). To tell two places apart on screen, show the country, then the region (`regions.bin`, schema 1.1).

## Who it is for

Apps that need a city picker, a world clock or sun times without a network, and anyone who needs a compact, documented, reproducible place list.

## How to use it

Files linked by line number: `places.bin` (coordinates, country, time zone, rank), `names-int.txt` (international Latin name), `names-xx.txt` (name in language xx, empty line when it is the international one), and `ids.bin`, which gives each place its GeoNames id, a stable key across releases. The format is a written contract, [FORMAT.md](FORMAT.md), with a schema version your code checks and a data version that changes every month. The minimum set (`places.bin`, `names-int.txt`, `names-en.txt`) is <!--n:mb-->2.2<!--/n--> MB compressed with gzip -9; each further language file adds between 2.3 kB and 505 kB (exact sizes in `data/MANIFEST.json`). Pick the languages you ship. The selection method is documented in [METHOD.md](METHOD.md).

## Updated monthly, automatically

A scheduled job checks GeoNames once a month, rebuilds when it changed (GeoNames publishes a new dump every day, so in practice every month), verifies a byte-identical rebuild, and publishes a tagged release. The timezone-boundary-builder release is pinned in `scripts/fetch.py` and changes only when a maintainer updates the pin. The name tables in [`names/`](names/README.md) (OpenStreetMap, Wikidata and GeoNames names merged by fixed rules) are refreshed by the maintainers from a full OpenStreetMap planet file on their own schedule. Each release's `data/MANIFEST.json` and `data/SOURCES.md` give the sha256 of the four downloaded inputs; the name tables are pinned by sha256 in `SOURCES.lock` of the tagged commit. Each data version has an entry in [CHANGELOG-DATA.md](CHANGELOG-DATA.md).

## Downloads

<!-- releases:start -->

| Version | Date | Zip | Size | SHA-256 |
|---|---|---|---|---|
| 2026.12.12+r03 | 2026-12-12 | [world-places-2026121203.zip](https://github.com/deltawaken/risetime-world-places/releases/download/v2026121203/world-places-2026121203.zip) | 13.89 MB | `403da8ba0230b569fe7877be5473d2c24193e579968e49157716a1c05bc3cdc1` |
| 2026.12.12+r02 | 2026-12-12 | [world-places-2026121202.zip](https://github.com/deltawaken/risetime-world-places/releases/download/v2026121202/world-places-2026121202.zip) | 13.87 MB | `aa3b06af76eaeca57874577db1cbf3425a45263dd9f9ee3932bf930d2f2104ae` |
| 2026.12.12+r01 | 2026-12-12 | [world-places-2026121201.zip](https://github.com/deltawaken/risetime-world-places/releases/download/v2026121201/world-places-2026121201.zip) | 13.96 MB | `8a73b6a217a89483b7a9ed638d89bc549afd557af63f3be7c36f37dd6ee90ea6` |

<!-- releases:end -->

## Licences and attribution

- **Data** (`data/`): [ODbL 1.0](LICENSE-DATA.md). It is a Derivative Database; the whole repository (data, scripts, input pins) is the alternative file that ODbL 4.6 asks for.
- **Code** (`scripts/`, `world-map/lab/`): [MIT](LICENSE).
- **World map file** (`world-map/map.bin` and its reference input): [ODbL 1.0](LICENSE-DATA.md), derived from timezone-boundary-builder; the method and the file are published in [world-map/](world-map/README.md) (ODbL 4.6). Natural Earth parts are public domain.
- Places, coordinates, populations, feature and administrative codes, country names, alternate names: GeoNames (https://www.geonames.org), CC BY 4.0, modified.
- Names: (c) OpenStreetMap contributors, ODbL; Wikidata labels, CC0; GeoNames alternate names, CC BY 4.0.
- Time zones: computed from the boundaries of timezone-boundary-builder, ODbL (derived from OpenStreetMap).

Data: [ODbL 1.0](LICENSE-DATA.md). Code: [MIT](LICENSE). Full notices: [ATTRIBUTION.md](ATTRIBUTION.md).

Built for the Risetime alarm clock ([risetime.app](https://risetime.app)).

---

# For developers

## Files

Download `world-places-<dataVersion>.zip` from the [Releases](https://github.com/deltawaken/risetime-world-places/releases) and check its sha256 against the Downloads table above. The zip holds `data/`, `FORMAT.md`, `LICENSE-DATA.md` and `ATTRIBUTION.md`.

| file | content |
|---|---|
| `data/places.bin` | coordinates (hundredths of a degree), country, time zone id per place |
| `data/ids.bin` | the GeoNames id of each place: a stable key across releases (line indexes are per version only) |
| `data/names-int.txt`, `data/names-<lang>.txt` | names, one line per place |
| `data/regions.bin` | schema 1.1: the first-level administrative division (GeoNames ADM1) of each place, as an index into a table of regions (GeoNames id, country, coordinates) |
| `data/names-regions-int.txt`, `data/names-regions-<lang>.txt`, `data/names-countries-int.txt`, `data/names-countries-<lang>.txt` | schema 1.1: names of the regions and of the countries, one line per table entry, any language the sources carry (empty line = inherit: lang-region, lang, international) |
| `data/codes-regions.txt`, `data/codes-regions2.txt` | schema 1.2: ISO 3166-2 code of each region and second-level entry |
| `data/regions2.bin`, `data/names-regions2-<lang>.txt` | schema 1.2: second-level divisions of France, Italy and Spain, the places that belong to them, and their names |
| `data/MANIFEST.json` | counts, sizes, gzip sizes, sha256 of each file, input pins |
| `data/SOURCES.md` | sources and parameters of this generation |

**Linkage: line index `i` of every names file is place `i` of `places.bin`.** The byte-exact contract is [FORMAT.md](FORMAT.md) (schema 1.x: additions never change an existing layout). `CHANGELOG-DATA.md` has one entry per data version.

## Regenerate

```bash
npm run all        # fetch (679 862 572 bytes) + build (3 min 34 s, 2.4 GB peak memory, measured 2026-12-12 on schema 1.0) + verify + package + pages
```

| command | effect |
|---|---|
| `npm run bootstrap` | creates `.venv` from `requirements.txt` (pinned numpy, scipy, h3, shapely) |
| `npm run fetch` | downloads sources into `inputs/` (or `$WORLD_PLACES_INPUTS`), checks sha256 against `SOURCES.lock`; `-- --update-lock` takes the newest sources |
| `npm run build` | writes `data/` (work files in `work/`); "up to date" when nothing changed |
| `npm run verify` | checks the format, the nearest-place query, and a byte-identical rebuild |
| `npm run check` | HEAD requests only: is a source newer than the lock (`-- --strict` exits 2 if so) |
| `npm run package` | `dist/world-places-<dataVersion>.zip`, prints size and sha256, updates `releases.json` |
| `npm run pages` | rewrites the numbers and the Downloads table of this README from `data/MANIFEST.json` and `releases.json` |
| `npm run update` | `fetch --update-lock` then build, verify, package, pages (what the monthly job runs) |

### Name tables and override

`names/places.tsv.gz` and `names/admin.tsv.gz` are versioned inputs, pinned in `SOURCES.lock` (`names` key): `npm run build` and `npm run verify` read them by default, so the published `data/` is reproduced from this repository alone. See [names/README.md](names/README.md).

```bash
.venv/bin/python -I scripts/build.py --names-override a.tsv --names-override b.tsv.gz
.venv/bin/python -I scripts/verify.py --names-override a.tsv --names-override b.tsv.gz   # same files: the rebuild must be byte-identical
.venv/bin/python -I scripts/build.py --update-names-lock                                  # maintainers: re-pin names/ after replacing the tables
```

`--names-override FILE` (repeatable, plain or `.gz`, a later file wins a clash, replaces the defaults) reads `gid<TAB>lang<TAB>name[<TAB>source]` lines and wins over the GeoNames names, for places and also for regions and countries (a row whose gid is a region's or a country's GeoNames id).

### Corrections

`corrections.tsv` (repository root) holds manual fixes of generated names: `gid`, `lang` (a code or `int`), `name`, `source`, `reason`, `date`, tab-separated, one header line, `#` comments allowed. The build applies it last, over the name tables, to places, regions and countries, and prints `correction no longer needed: <gid> <lang>` for a line the generated data already satisfies. A wrong name is fixed by a pull request adding a line, which a maintainer reviews; the line is removed when upstream is fixed and the build reports it unnecessary. See FORMAT.md section 10. Since 2026.12.12+r02 it holds the reviewed corrections of city and region names in 15 languages and pt-BR; `scripts/corrections-from-tables.py` wrote these rows from the review tables.

### Subset build

```bash
.venv/bin/python -I scripts/build.py --subset ids.txt --langs ar,de,en,fr,int --out /tmp/subset
.venv/bin/python -I scripts/verify.py --out /tmp/subset --work /tmp/subset.work --no-rebuild
```

`--subset FILE` keeps exactly the listed GeoNames ids (one per line, `#` comments); ids absent from the input are reported, not fatal. `--langs a,b,c` forces the language set and bypasses the `MIN_NAMES` threshold (without it, a few hundred places only reach `en`); `en` always ships, `int` is accepted and ignored. A subset build never writes `BUILD.lock`, never takes the "up to date" shortcut, ignores `--update-lock`, works in `<out>.work` unless `--work` is given, and marks `MANIFEST.json` with `"subset": true` and `"subsetSource"`. The format is otherwise identical.

`inputs/`, `work/`, `dist/` and `.venv/` are git-ignored. `WORLD_PLACES_INPUTS` moves the inputs directory elsewhere.

### Reading the files by eye

`scripts/dump.py` prints the dataset as TSV with the standard library only: `npm run dump -- --langs ar,ja --grep paris`, `--cc PK`, `--regions` (the region table with names and place counts), `--near 48.85,2.35,50` (km), `--data <dir>` for a subset. The `rank` column reads `class.population` (3 capital, 2 first-level seat, 1 second-level seat, 0 other; population class 0 unknown or below 15 000, 1 below 100 000, 2 below 1 million, 3 above). An empty language cell inherits: region, then base language, then international.

## Monthly update

`.github/workflows/update.yml` runs on the 3rd of each month (04:17 UTC) and on demand (`force` input). It runs `npm run check -- --strict`; if a source changed, a check failed, the data is older than 180 days (or `force`), it runs `npm run update` (new GeoNames dump; the timezone-boundary-builder release stays the one pinned in `scripts/fetch.py`), commits `data/`, the locks, the changelog, `README.md` and `releases.json` as `data: <dataVersion>`, tags `v<dataVersion>` and creates a GitHub release with the zip and its sha256. Otherwise it exits without a commit. If any step fails, the job stops: nothing is committed when the build or the verification fails. Public repository, so the job costs no billed minutes; its timeout is 45 minutes (its run time on GitHub has not been measured yet).

GitHub Pages renders this README from the root of `main` (Settings, Pages, Deploy from a branch, `main`, `/ (root)`), with the theme and file lists of `_config.yml`:

```bash
gh api -X POST repos/deltawaken/risetime-world-places/pages -f build_type=legacy -f 'source[branch]=main' -f 'source[path]=/'
```
