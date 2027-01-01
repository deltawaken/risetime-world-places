# FORMAT.md: file contract of world-places (schema 1.x)

This document is the contract between the generator (`scripts/build.py`) and any reader. Both must follow it to the byte.

## 1. Versions

| notion | form | where | role |
|---|---|---|---|
| **schema** | `MAJOR.MINOR`, currently `1.2` | `MANIFEST.json`; the MAJOR is also the digit of the `RWP1` magic and the `formatVersion` field (u16) of `places.bin` | describes the byte **layout** |
| **dataVersion** | `YYYYMMDDNN` (u32), e.g. `2026121201` | `places.bin`, every names header, `MANIFEST.json` (`dataVersionText` = `2026.12.12+r01`) | identifies one **generation** of data (fetch date of the sources + revision NN) |

- **MAJOR**: any change that breaks reading (field order, type, meaning of a value, sort). A reader that sees an unknown MAJOR (`formatVersion` different from the one it knows, or a different magic) **refuses** the file and falls back to "no list"; it never crashes.
- **MINOR**: **additive** changes only. Within a MAJOR the layout of `places.bin` and of the names files is **frozen**; an addition (new column, new language) arrives as a **new file** that an older reader ignores. The MINOR is therefore not in the bytes of `places.bin`: it lives in `MANIFEST.json` and in this document.
- **dataVersion** changes at every regeneration (new sources), never the schema. All files of one generation carry the same `dataVersion` and the same `N`.

## 2. Order of places (identity)

- `lat100 = round(lat * 100)` (integer, -9000..9000), `lon100 = round(lon * 100)` (-18000..17999; +180 is brought back to -180 before sorting). Rounding: half to even (`numpy.rint`) after reading the GeoNames latitude/longitude as a 32-bit float formatted with 5 decimals.
- `row = floorDiv(lat100, 100) + 90` (0..180), `col = floorDiv(lon100, 100) + 180` (0..359), `cell = row*360 + col`. `floorDiv` is mandatory.
- Sort: `cell`, `lat100`, `lon100` ascending, then rank byte descending, then GeoNames id ascending (tie-break, **never stored**).
- **The line number `i` (0..N-1) is the identity of the place**, in `places.bin`, `names-int.txt` and every `names-<lang>.txt`. It **changes** from one dataVersion to the next.

## 3. `places.bin` (little-endian)

Varint = unsigned LEB128. Zigzag = `(v << 1) ^ (v >> 63)` (decoded with `(z >> 1) ^ -(z & 1)`).

| offset | field | type | content |
|---|---|---|---|
| 0 | magic | 4 bytes | `52 57 50 31` (`RWP1`) |
| 4 | formatVersion | u16 | = MAJOR of the schema (1) |
| 6 | dataVersion | u32 | `YYYYMMDDNN` |
| 10 | count | u32 | N |
| 14 | tzCount | u16 | number of time-zone ids **actually used** |
| | tzTable | tzCount x (u8 length + ASCII) | IANA ids, sorted by bytes, no duplicates |
| | ccCount | u16 | |
| | ccTable | ccCount x 2 ASCII bytes | ISO 3166-1 alpha-2 codes, sorted |
| | coords section | u32 length L + L bytes | per place: `zigzag(lat100 - prevLat)`, `zigzag(lon100 - prevLon)` as varints; previous = (0,0) for the first place, then the preceding place, **including when the cell changes** |
| | tz section | u32 length (= 2N) + N x u16 | index into `tzTable` |
| | cc section | u32 length (= N) + N x u8 | index into `ccTable` |
| | rank section | u32 length (= N) + N x u8 | bits 3..2 class (3 PPLC, 2 PPLA, 1 PPLA2, 0 other); bits 1..0 population (0: < 15 000 or unknown, 1: < 100 000, 2: < 1 000 000, 3: above); bits 7..4 = 0 |
| end-4 | crc32 | u32 | CRC-32 (zlib) of **all** preceding bytes |

Invariants to check when reading: magic, formatVersion, crc32, sections of the expected length, end of file exactly after the crc, coordinates within bounds, `lon100 < 18000`, coords section fully consumed, `cell` ascending.

### `ids.bin` (stable identifiers)

Same order as `places.bin`: place `i` has GeoNames id `ids[i]`. Layout (little-endian): magic `RWI1` (4 bytes), formatVersion u16 (= 1), dataVersion u32, count u32 (= N), then N x u32 GeoNames ids, then a crc32 u32 (zlib) of all preceding bytes. Ids are unique within a file.

## 4. `names-int.txt` and `names-<lang>.txt`

UTF-8, `\n` line endings, **no BOM**. Line 1: `#RWP1 <lang> <dataVersion> <N>` (`<lang>` = `int` or the language code, separators = one space). Then **exactly N lines**; line `i` (from 0, after the header) = place `i`. The file ends with `\n` after the last line.

- `names-int.txt`: name in Latin letters, never empty. An `int` row of the name tables (`names/places.tsv.gz` by default, see the last item of this section) wins; without one, the GeoNames name if all its alphabetic characters are Latin, else the `en` alias, else `asciiname`. No `\t`, `\r` or `\n` inside a name.
- `names-<lang>.txt`, `<lang>` = a lowercase BCP-47-like language tag: a 2- or 3-letter ISO 639 code, optionally followed by `-subtag`s (e.g. `fr`, `pt-br`, `zh-hans`, `sr-latn`); the file name is used as is. **The set of languages is open**: it is discovered in `MANIFEST.json` (`languages`, with the number of non-empty lines and the gzip size of each). `en` is always present, a language is published only with at least 1000 non-empty lines, and a reader ignores languages it does not know. **Empty line** = show the international name. A line is filled only if it differs from the international name.
- **Regional files.** `names-<lang>-<region>.txt` (a base language plus a 2-letter region or 3-digit area, e.g. `pt-br`, `zh-tw`, `es-mx`, `es-419`) is a **delta** over `names-<lang>.txt`: a non-empty line is the name in that regional variety, an empty line means "inherit from `names-<lang>.txt`", which itself falls back to `names-int.txt` on an empty line. Resolution chain: **lang-region, then lang, then int**. A region file ships only when its base language file ships, and only with at least 100 non-empty lines; its line is empty when it equals the base-language name of that place. `MANIFEST.json` gives `"base": "<lang>"` for region files.
- **Script subtags are not regions.** `zh-hans`, `zh-hant`, `sr-latn`, `ms-arab` are treated as base languages: full files, an empty line means `int`. GeoNames aliases, without colloquial or historic ones; the preferred one wins, otherwise the first.
- The name tables (`names/`, OSM, Wikidata, GeoNames merged) replace lines of the GeoNames names; the format does not change.

## 5. Integrity (reader side)

A names file is valid **if and only if** its header carries the `dataVersion` and the `N` of `places.bin`, **and** it has exactly N lines after the header. Otherwise it is ignored (the international name is shown). The header carries the language code: an `en` file served when the app is in another language is recognised (fallback of store language splits), and only the international and English names are then shown. `MANIFEST.json` (not shipped inside an app) gives, for each file, size, gzip -9 size and sha256.

## 6. What a consumer MAY assume

- Within a known MAJOR: the layout above, the bounds above, the sort above, `tzTable` and `ccTable` sorted and used, N >= 1.
- An international name is never empty; an empty language line means "international".
- A valid crc32 detects corruption, not deliberate tampering.

## 7. What it must NOT assume

- That `i` is stable from one dataVersion to the next: **never** persist a line number (database, backup, widget). Persist the GeoNames id from `ids.bin`, or lat/lon and the time-zone id.
- A given number of places, time zones or countries (this release has 290 058 places, 418 time zones and 250 countries; later releases differ). A time-zone id of the table may be unknown to the device's tzdata: call `ZoneId.of` inside a `runCatching` (or the equivalent).
- That the known language files are the only ones: a missing or invalid language file is not an error.
- That a MINOR higher than its own breaks anything: it adds files and never touches existing bytes.
- That coordinates are more precise than 0.01 degree (about 1 km).

## 8. Stable identifiers

- The line index `i` is an **internal, per-version** index. It is the same in `places.bin`, `ids.bin` and every names file of one dataVersion, and it may be different in the next one.
- `ids.bin` gives each place its **GeoNames id**, a stable external key: use it to join with GeoNames or Wikidata and to diff two data versions.
- A place may leave the selection in a later version (its id then disappears from `ids.bin`), and new ids may appear.
- Consumers must **never persist a line index across versions**; persist the GeoNames id, or lat/lon and the time-zone id.

## 9. Nearest-place query

Walk rings of 1-degree cells around the query point, compute the exact point-to-rectangle distance, stop when the whole ring is farther than the best candidate found, earth radius 6 371.0088 km. `scripts/verify.py` contains a reference implementation, checked against an exhaustive search on 1 000 points.

## 10. Schema 1.1 additions: regions and country names

Additive: five new kinds of file, nothing in sections 3 to 9 changes (`places.bin`, `ids.bin`, `names-int.txt` and every `names-<lang>.txt` are byte-identical to what schema 1.0 wrote for the same dataVersion). A 1.0 reader ignores the new files. A new file name never matches `names-<lang>` (`regions-xx` and `countries-xx` are not language tags), so a reader that scans `names-*.txt` skips them.

**Regions** are the first-level administrative divisions of GeoNames (feature code `ADM1`: states, provinces, regions, England/Scotland/Wales...). The second level (ADM2), for some countries only, and the ISO 3166-2 codes come with schema 1.2 (section 11). **Countries** are the entries of the `ccTable` of `places.bin`.

### `regions.bin` (little-endian)

| offset | field | type | content |
|---|---|---|---|
| 0 | magic | 4 bytes | `52 57 52 31` (`RWR1`) |
| 4 | formatVersion | u16 | = 1 |
| 6 | dataVersion | u32 | same as `places.bin` |
| 10 | regionCount | u32 | R |
| 14 | placeCount | u32 | N, same as `places.bin` |
| 18 | region table | R x 9 bytes | per region: `cc` u8 (index into the `ccTable` of `places.bin`), GeoNames id `gid` u32, `lat100` i16, `lon100` i16 (the coordinates of the ADM1 entity itself, same rounding and range as section 2, `lon100` in -18000..17999) |
| 18+9R | region index | N x u16 | line `i` = place `i` of `places.bin`: index into the region table, or `0xFFFF` = no region |
| end-4 | crc32 | u32 | CRC-32 (zlib) of all preceding bytes |

- Table order: `cc` index ascending (so country code ascending), then the GeoNames admin1 code of the entity, compared as a byte string. The admin1 code itself is not stored; the table index is the identity of the region **within this dataVersion** (never persist it: persist the GeoNames `gid`).
- A region is listed only if at least one place of `places.bin` belongs to it, and only if its country is in the `ccTable`. No varint or delta coding: measured, it gains nothing over gzip.
- A place belongs to region `(cc, admin1)` when its GeoNames country code is `cc` and its GeoNames admin1 code is `admin1` and an `ADM1` entity with that exact pair exists. The country of a place is therefore always the country of its region (checked for 100 % of the places that have one by `scripts/verify.py`). A place with an admin1 code that matches no entity (or none) has index `0xFFFF`: "no region". A reader shows the country only.
- Invariants to check: magic, formatVersion, crc32, length exactly `18 + 9R + 2N + 4`, N equal to `places.bin`, every index `< R` or `0xFFFF`, `cc` `< ccCount`.

### `names-regions-int.txt`, `names-regions-<lang>.txt`, `names-countries-int.txt`, `names-countries-<lang>.txt`

Same conventions as section 4 (UTF-8, `\n`, no BOM, final `\n`, no `\t` or `\r` inside a name), with these differences:

- Header `#RWP1 <lang> <dataVersion> <count>`, where `<count>` is R for the regions files and the country count (the `ccCount` of `places.bin`) for the countries files. A file is valid if and only if its header carries the `dataVersion` and that count and it has exactly that many lines after the header; otherwise it is ignored.
- Line `i` (after the header) = region `i` of `regions.bin`, or country `i` of the `ccTable`.
- **International name** (`-int`, never empty): an `int` row of the name tables wins (last item of this list); otherwise, for a region, the GeoNames `name` of the ADM1 entity if all its alphabetic characters are Latin, else its `en` alias, else its `asciiname` (the rule of section 4); for a country, the English country name of GeoNames `countryInfo.txt` (a code absent from that file would show the code itself; none is absent today).
- `<lang>` follows the `valid_lang` rule of section 4, including regional delta files (`pt-br` over `pt`, shipped only when the base language file of the same kind ships) and script subtags as base languages. Names come from the GeoNames alternate names of the ADM1 entities and of the country entities (no colloquial or historic ones, no pseudo-languages such as `link`, `wkdt`, `iata`; the preferred name wins, otherwise the first), with the same rule as places, and from the name tables (by default `names/admin.tsv.gz`: Wikidata labels where GeoNames has no alias in that language).
- A line is empty when the name equals what a reader shows without the file. **Resolution chain, same as places: lang-region, then lang, then int.**
- **Which languages ship**: a language ships for a kind when it has at least 1 non-empty line in that kind (a regional file also needs its base), and `en` always ships for both kinds. Unlike places there is no 1 000-line threshold: the files are tiny, and a language that has region names must not vanish. The set is open and discovered in `MANIFEST.json`, blocks `regions.languages` and `countries.languages` (not in `languages`, which stays places only). A language without a file for a kind is not an error: the reader falls back to the international name.
- The name tables (`names/*.tsv.gz`, or `--names-override`, repeatable) apply to places, and also to regions and countries: a row whose gid is the GeoNames id of a region or of a country replaces the GeoNames alias of that language (a `int` row replaces the international name). The same rules hold: a line equal to what the reader shows without the file is empty, and a language ships from 1 non-empty line.

### `MANIFEST.json`

`schema` = `"1.1"` for this section's additions (`"1.2"` since section 11). New top-level blocks: `regions` = `{"count": R, "placesWithRegion": n, "languages": {<lang>: {"nonEmpty", "base"?, "bytes", "gzip9"}}}` and `countries` = `{"count": C, "languages": {...}}`; the new files are in `files` like the others.

`inputs` of the manifest lists the sha256 of each pinned source file, and since this release two more entries: `names` = `{"<table file>": {"sha256", "size", "rows"}}` for each name table the build read (`places.tsv.gz`, `admin.tsv.gz`), and `corrections` = `{"sha256", "rows"}` of `corrections.tsv` when that file exists (absent otherwise). Additive: a reader that ignores unknown keys is unaffected.

### `corrections.tsv` (build input, not shipped)

A tracked file at the repository root that fixes a name the sources get wrong. Tab-separated, UTF-8, one header line `gid<TAB>lang<TAB>name<TAB>source<TAB>reason<TAB>date`, `#` comment lines and blank lines allowed (before the header too). `lang` is a language code (the `valid_lang` rule of section 4) or `int`. All six columns are required.

- **Applied last**: after the name tables (`names/*.tsv.gz` or `--names-override`), so a correction wins over GeoNames, OpenStreetMap and Wikidata. It applies to places, regions and countries alike (the gid decides which). A later line wins over an earlier one for the same `(gid, lang)`. The usual rules after that are unchanged: a line equal to what the reader shows without the file is empty, a language still ships only above its threshold.
- **Self-cleaning**: when the build, without the correction, would already produce the corrected name, it prints `correction no longer needed: <gid> <lang>` and the line should be removed. A correction for a gid that is not in the build is reported as a warning.
- `scripts/verify.py` checks that every correction shows in the generated files and that `inputs.corrections` of the manifest matches the file; the byte-identical rebuild uses the file too.
- Process: a wrong name is fixed by a pull request adding one line, reviewed by a maintainer; the line is removed when upstream is fixed and the build reports it unnecessary.

## 11. Schema 1.2 additions: ISO 3166-2 codes and second-level divisions

Additive again: new files only, nothing in sections 3 to 10 changes. A 1.0 or 1.1 reader ignores them. None of the new names matches `names-<lang>` (`regions2` is not a language tag), `names-regions-*`, or `names-countries-*`.

### `codes-regions.txt` and `codes-regions2.txt`

UTF-8, `\n`, final `\n`. Header `#RWP1 codes <dataVersion> <count>`, then exactly `<count>` lines: line `i` = entry `i` of the region table of `regions.bin` (`codes-regions.txt`) or of `regions2.bin` (`codes-regions2.txt`). A line is the full ISO 3166-2 code (`US-TX`, `FR-32`, `IT-MI`) or empty when no source gives one. A code is one that Unicode CLDR lists as regular (not deprecated), its prefix is the country of the entry, and it appears at most once in a file. The part after the hyphen is not always what people write: Paris is `FR-75C`, not `75`. A reader chooses the form.

### `regions2.bin` (little-endian)

The second level: GeoNames `ADM2` entities (French departments, Italian and Spanish provinces) for the countries listed in `MANIFEST.json` `regions2.countries` (`ES`, `FR`, `IT`). Other countries have no entry, and that is not an error.

| offset | field | type | content |
|---|---|---|---|
| 0 | magic | 4 bytes | `52 57 52 32` (`RWR2`) |
| 4 | formatVersion | u16 | = 1 |
| 6 | dataVersion | u32 | same as `places.bin` |
| 10 | regionCount | u32 | R2 |
| 14 | placeCount | u32 | N, same as `places.bin` |
| 18 | indexedCount | u32 | M, number of places that have a second-level entry |
| 22 | region table | R2 x 9 bytes | as in `regions.bin`: `cc` u8, GeoNames id u32, `lat100` i16, `lon100` i16 |
| 22+9R2 | place index | u32 length L + L bytes | M pairs of varints (section 3): `place - previousPlace` (previous = 0 before the first pair), then the index into the table. Places are strictly ascending. A place that does not appear has no second level |
| end-4 | crc32 | u32 | CRC-32 (zlib) of all preceding bytes |

Table order: `cc` index, then GeoNames admin1 code, then admin2 code, compared as byte strings. An entry is listed only if it owns at least one place. A place belongs to the `ADM2` entity with its own `(country, admin1, admin2)` codes. The index says nothing about the first level: read it from `regions.bin`.

### `names-regions2-int.txt` and `names-regions2-<lang>.txt`

Same conventions as the regions names files of section 10, with `<count>` = R2: line `i` = entry `i` of `regions2.bin`; `int` is never empty; a language line is empty when it equals the international name; `en` always ships. No regional (`pt-br`) file today. Names come from Unicode CLDR (by ISO 3166-2 code), the international name from CLDR English, else GeoNames; `corrections.tsv` is applied last. `MANIFEST.json` lists the languages in `regions2.languages`.

### `MANIFEST.json`

`schema` = `"1.2"`. `regions.codes` = number of non-empty code lines; new block `regions2` = `{"count": R2, "codes": n, "countries": [...], "placesWithRegion": M, "languages": {...}}`; `inputs.subdivisions` = `{"<table file>": {"sha256", "size", "rows"}}` for the two subdivision tables of `names/`.
