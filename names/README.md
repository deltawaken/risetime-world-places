# names/

The merged name tables the build reads by default. They are versioned inputs of this repository, so `npm run build` reproduces `data/` byte for byte without any other tool.

| file | content |
|---|---|
| `places.tsv.gz` | names of places: `gid`, `lang`, `name` (3 columns) |
| `admin.tsv.gz` | names of regions and countries: `gid`, `lang`, `name`, `source` (4 columns) |

One row is one GeoNames id (`gid`), one language (`int` is the international Latin name, otherwise a language code such as `fr` or `pt-br`), one name. In `admin.tsv.gz` the `source` tag says where the name comes from; every row of the current table is `wd` (Wikidata label). `places.tsv.gz` has no source column: the winning source of each row is not recorded in this repository. Tab separated, UTF-8, first line a header, gzip without a timestamp (`gzip -n`) so the bytes are reproducible. `SOURCES.lock` pins both files (`names` key: sha256, size, rows) and the build refuses a file that does not match.

Two more tables give the ISO 3166-2 codes and the second-level names (schema 1.2), pinned in `SOURCES.lock` (`subdivisions` key) and refreshed with `scripts/fetch-subdivisions.py`:

| file | content |
|---|---|
| `cldr-subdivisions.tsv.gz` | `code`, `lang`, `name` from Unicode CLDR release-49 (Unicode License v3); `lang` `*` marks a regular code |
| `wikidata-p300.tsv.gz` | `gid`, `code`: Wikidata items with both a GeoNames id and an ISO 3166-2 code (CC0), fetched 2027-01-01 |

## Where the names come from

Names merged from OpenStreetMap `name` and `name:*` tags, Wikidata labels and GeoNames alternate names, by the fixed precedence rules written in [METHOD.md](../METHOD.md) section 8, including two safeguards: R9 (when two sources agree on a name, the third cannot win) and R10 (a Wikidata item none of whose labels resembles a GeoNames name of the place is ignored). No name is written by hand. A row here wins over the plain GeoNames name; a place with no row keeps its GeoNames name.

- `places.tsv.gz`: 1 683 125 rows. Winning source: Wikidata 1 101 463, GeoNames 421 616, OpenStreetMap 160 046.
- `admin.tsv.gz`: 136 086 rows for 3 864 regions and countries, all Wikidata labels, each only where GeoNames has no usable alternate name in that language.

## Licences

- OpenStreetMap names: (c) OpenStreetMap contributors, ODbL 1.0.
- Wikidata labels: CC0 1.0.
- GeoNames alternate names: CC BY 4.0, modified.

The tables are part of the ODbL derivative database that this repository is; see [ATTRIBUTION.md](../ATTRIBUTION.md).

## How they are refreshed

Not by the monthly job (which refreshes GeoNames and the time-zone boundaries and rebuilds with the tables as they are). The maintainers regenerate the tables in a separate name stage run from a full OpenStreetMap planet extract, on their own schedule, then commit them with `npm run build -- --update-names-lock`. The `SOURCES.lock` of each data commit pins the tables it used (sha256, size, rows), and `CHANGELOG-DATA.md` gives the dates of their sources; `data/MANIFEST.json` does not list them.

Current tables: OpenStreetMap planet file timestamp 2026-12-07T01:00:02Z, GeoNames dump of 2026-12-12, Wikidata labels fetched on 2026-12-12 and 2026-12-13.

## Known errors

- Kolkata (GeoNames id 1275004) used to carry the names of Sealdah, a railway station, in `hi`, `bn` and `ta`, because GeoNames' own Wikidata link of this id points to the Sealdah item. R9 and R10 fix it in this release: कोलकाता, কলকাতা, கொல்கத்தா.
- R10 does not catch every wrong Wikidata link: 905 of the 1 709 doubtful items found by comparing labels with GeoNames names remain, because one of their labels shares a substring with a GeoNames name. And in 2 953 (place, language) rows GeoNames, OpenStreetMap and Wikidata all differ, so there is no majority and the fixed order decides. These rows have not been reviewed one by one.

## Reporting a wrong name

Open a pull request that adds one line to [`corrections.tsv`](../corrections.tsv) at the repository root: `gid`, `lang` (a language code, or `int`), the correct `name`, the `source` of the correct name, the `reason`, the `date`. A maintainer reviews it. The build applies the file last, over these tables, for places, regions and countries. When the tables are fixed upstream, the build prints `correction no longer needed: <gid> <lang>` and the line is removed. An issue with the same information also works; it is turned into a line.
