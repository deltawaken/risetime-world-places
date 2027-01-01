# Method: how places are ranked and how the territory is meshed

Every number below comes from a measurement made on the 2026-12-12 data (GeoNames dump of 2026-12-12, timezone-boundary-builder 2026f), unless another date is given. The byte-exact file layout is in [FORMAT.md](FORMAT.md); the generator is in `scripts/`.

## 1. Goal

Equal-density coverage of the inhabited territory. The list is not a ranking of cities: it is meant so that wherever people live, a listed place is close by (for a sunrise time, a time zone, a world clock). A village in a sparse region is kept; two big neighbouring towns are not both kept.

## 2. Input places

- Source: GeoNames `allCountries.txt` (2026-12-12): 13 485 001 lines; feature class `P` (populated places): 5 235 284.
- Dropped feature codes: `PPLCH` (historical capital), `PPLH` (historical place), `PPLQ` (abandoned), `PPLW` (destroyed), `PPLX` (section of a populated place, a district inside a city). They are not places where someone lives today, or they duplicate their parent place.
- After the drop: **5 001 784** inhabited points (PPL 4 717 796, PPLL 177 628, PPLA3 30 524, PPLA4 27 380, PPLA2 23 382, PPLF 20 560, PPLA 3 476, PPLS 357, PPLC 241, STLMT 226, PPLR 164, PPLA5 40, PPLG 9, no code 1).
- These 5 001 784 points are the reference population of every measure below (the "inhabited points"). Only a subset is kept in the release.
- Feature class `S` (spots, buildings), only these codes, as candidates of the remote-site rule of section 5: `STNB` (scientific research base), `STNM` (meteorological station), `STNE` (experiment station), `STNC` (coast-guard station), `STNR` (radio station), `STNW` (whaling station), `CMP` (camp). 38 588 sites (CMP 36 127, STNM 1 644, STNB 487, STNR 231, STNC 50, STNE 42, STNW 7). They are not inhabited points: they are never a measurement point of any measure below.

## 3. Grid

The surface is cut into H3 cells (Uber H3, hexagons) at **resolution 5**: mean cell area 252.9 km^2 (the area of a 15.9 km square), mean edge length 9.854 km, so a regular hexagon of that edge is 17.1 km across its flat sides (values of the pinned `h3` library, 4.5.1). One place is kept per non-empty cell: 278 461 non-empty cells at resolution 5 contain at least one inhabited point.

Why resolution 5. Trials measured on 2026-12-12 on the 5 001 784 inhabited points, "distance" = distance from an inhabited point to the nearest kept place, "sun error" = see section 9:

| trial | kept places | distance p95 / max (km) | sun error p95 / max (min) | measuring file, gzip (bytes) |
|---|---|---|---|---|
| resolution 4 | 89 058 | 26.9 / 49.6 | 1.36 / 27.45 | 363 932 |
| resolution 4 refined to 5 where a cell holds a seat or a town of 1 000+ | 219 153 | 16.0 / 47.9 | 0.76 / 27.45 | 851 760 |
| **resolution 5 (used)** | **289 904** | **10.5 / 18.8** | **0.56 / 15.81** | 1 130 459 |
| resolution 6 | 1 089 424 | 4.3 / 7.7 | 0.21 / 13.32 | 3 793 211 |

"Measuring file" is a layout used only to compare the trials: 5 bytes per kept place (latitude and longitude in hundredths of a degree as signed 16-bit integers, then a country index byte), compressed with gzip -9. It is not the published `places.bin` (571 547 bytes gzip in this release). (Rows other than resolution 5 were measured with the previous tie-break of section 4; at resolution 5 the tie-break moved the distance p95 by 0.84 km, from 11.29 to 10.45.) Resolution 5 is the coarsest grid whose p95 distance stays near 10 km and whose sun-time error stays under one minute for 99.6 % of inhabited points; resolution 6 divides the distance by 2.4 but multiplies the file by 3.4. A variant using resolution 6 only above 55 degrees of latitude (346 275 places, sun error max 13.32 min) was measured and is not used. The largest sun errors (up to 15.81 minutes) are at the polar circle, between 62 and 67 degrees north, where a small distance moves the sunset by several minutes; resolution does not fix that.

## 4. Representative of a cell

Inside a cell, the kept place is the first by this order:

1. population, descending;
2. feature rank, ascending: `PPLC` > `PPLA` > `PPLA2` > `PPLA3` > `PPLA4` > `PPLA5` > `PPLG` > `PPL` > `PPLS` > `PPLF` > `PPLR` > `PPLL` > other codes;
3. **distance to the cell centre, ascending** (chord distance on the unit sphere between the place and the H3 cell centre, both in degrees as read, computed in 64-bit float and compared after rounding to a 32-bit float);
4. GeoNames id, ascending (last resort, so that the build is deterministic).

Why the centre. 90.5 % of inhabited points have no population (`population` = 0 in GeoNames), so most cells are decided after step 2. Measured on Pakistan: 2 523 cells had a representative with population 0, with 51 candidates per cell on average; with the previous order (alternate-name count instead of distance) 1 153 of them, about 46 %, were decided by the GeoNames id alone, which is arbitrary. A place near the centre of its cell minimises the worst distance from the cell to its representative, which is what the goal asks. Measured effect (inhabited points, nearest kept place, previous order then this order):

| | previous order | this order |
|---|---|---|
| world, distance p95 / max (km) | 11.29 / 19.41 | 10.45 / 18.82 |
| world, sun error p95 (min) | 0.580 | 0.560 |
| world, points within 1 min / 2 min | 99.48 % / 99.96 % | 99.61 % / 99.97 % |
| Pakistan, distance p95 (km, one decimal) | 12.0 | 10.4 |

Per country, one country per large region of the globe so that the table meshes the inhabited world. "Unknown population" is the share of kept places with `population = 0` in GeoNames, i.e. the places where the order is decided after step 2. Distance = p95 of the distance from an inhabited point to its nearest kept place; sun error = p95 (section 9). Previous order, then this order.

| zone | country | kept places | unknown population | distance p95 (km) | sun error p95 (min) | what the row shows |
|---|---|---|---|---|---|---|
| Western Europe | France | 2 789 | 2 % | 11.2 / 11.2 | 0.68 / 0.68 | populations known: the rule never decides |
| Northern Europe | Finland | 1 604 | 74 % | 10.0 / 9.1 | 1.83 / 1.69 | polar circle: the sun error dominates |
| North Africa | Egypt | 489 | 49 % | 10.6 / 10.5 | 0.45 / 0.45 | settlement in a ribbon: almost nothing moves |
| Sahel | Mali | 2 007 | 96 % | 10.7 / 9.1 | 0.39 / 0.33 | the largest measured gain |
| Central Africa | DR Congo | 6 371 | 98 % | 12.0 / 10.4 | 0.43 / 0.37 | everything is decided by the rule |
| South Asia | Pakistan | 3 042 | 84 % | 12.0 / 10.4 | 0.52 / 0.46 | the case that motivated the rule |
| East Asia | China | 28 728 | 91 % | 10.8 / 9.6 | 0.48 / 0.43 | the largest number of places |
| Central Asia | Mongolia | 1 240 | 96 % | 9.1 / 8.9 | 0.52 / 0.51 | the least dense country |
| South-East Asia | Indonesia | 6 373 | 92 % | 11.0 / 10.1 | 0.39 / 0.36 | archipelago |
| North America | United States | 24 976 | 35 % | 11.0 / 10.9 | 0.55 / 0.54 | populations mostly known: small gain |
| Central America | Mexico | 7 206 | 14 % | 12.1 / 12.3 | 0.47 / 0.48 | one of the 16 countries where the rule loses a little |
| South America | Brazil | 14 873 | 67 % | 11.7 / 11.2 | 0.44 / 0.42 | large country, average gain |
| Oceania | Australia | 5 474 | 33 % | 11.7 / 11.7 | 0.53 / 0.53 | inland desert: nothing moves |
| Melanesia | Papua New Guinea | 1 638 | 97 % | 11.5 / 10.2 | 0.41 / 0.36 | relief, villages without a population figure |

Of 248 countries, the p95 distance improved in 147, did not change in 85 and worsened in 16 (all of them small, at most 0.9 km, mostly small territories with a few dozen points). The sun-error maximum rose from 14.98 to 15.81 minutes: it is a polar case whose worst point changed, not a distance effect. Changing the order changed 106 014 of the 293 412 kept places against the previous order, see section 10.

## 5. Forced inclusions

On top of the one place per cell, the release always keeps:

- every `PPLC` (capital) and `PPLA` (first-level seat);
- every `PPLA2` (second-level seat) whose population is unknown (0) or >= 5 000;
- every place with population >= 15 000.

They add 11 443 places to the 278 461 cell representatives (289 904 in total before the remote sites below; 290 058 with them). Reason: a user expects to find a capital or a regional seat, and a town of 15 000 does not disappear because a bigger neighbour shares its cell. With the grid alone, 27 602 seats (`PPLC`, `PPLA`, `PPLA2`, `PPLA3`) had no room: `PPLA3` 20 333, `PPLA2` 6 707, `PPLA` 542, `PPLC` 20.

**Second-level seats (rule of 2026-12-12).** A `PPLA2` below 5 000 inhabitants is no longer forced. Reason, measured: GeoNames codes every Romanian commune as `PPLA2`, so the previous rule kept 2 988 Romanian `PPLA2`, as many as the United States, of which 1 615 sat in a cell that already had a representative and had a known population below 5 000 (Croatia 338, Mexico 378, Colombia 166 in the same case). A `PPLA2` with an unknown population (0) stays forced, because nothing says it is small. The cell winner rule is unchanged, so no cell loses its representative. Effect against the previous rule (293 412 places): 3 508 places fewer, 0 added; `PPLA2` kept RO 2 988 -> 1 100, HR 556 -> 160, MX 1 774 -> 1 247, CO 1 013 -> 816, US 2 988 -> 2 841, RU 1 810 -> 1 799, TR 834 -> 817, JP 758 -> 758; cells holding more than one kept place 7 607 -> 6 073 (more than 5: 570 -> 399); distance p95 10.45 -> 10.50 km (max 18.82 unchanged), sun-error p95 0.560 -> 0.563 minutes (max 15.81 unchanged), within 1 minute 99.605 % -> 99.601 %; measuring file (section 3) 1 141 591 -> 1 130 459 bytes gzip.

**Remote sites (rule of 2026-12-12).** A class `S` site with code `STNB`, `STNM`, `STNE`, `STNC`, `STNR`, `STNW` or `CMP` is also kept when it lies more than 100 km from every place kept by the rules above (exact nearest-neighbour search, great-circle distance on a sphere of radius 6 371.0088 km). Other remote sites do not count in that distance: two such sites close to each other are both kept. Measured: of the 38 588 such sites, **154** are beyond 100 km (by country in this release, after the two code-less sites below took AQ and TF: AQ 44, CA 34, RU 28, US 20, AU 6, GL 6, BV 2, CL 2, NZ 2, SJ 2, TF 2, HM 1, HN 1, ML 1, NO 1, SH 1, TD 1; by code STNM 69, STNB 62, CMP 21, STNE 1, STNR 1), among them Danmarkshavn (GeoNames id 6295693). Reason: a user at such a site (an Antarctic station, Danmarkshavn) would otherwise get the time zone of a place hundreds of kilometres away. They add 154 places (289 904 -> 290 058) and 2 countries (248 -> 250: BV, HM; measuring file of section 3 +709 bytes gzip). Two of the 154 sites have no country code in GeoNames; they take the country code of the nearest place kept by the other rules (AQ and TF); the coverage measures on the 5 001 784 inhabited points do not change. Rank byte: class "other", population class 0; time zone computed from the boundaries like every place.

`PPLA3` (third-level seats) is not forced: forcing it adds 19 581 places (312 993 in total, +66 719 bytes gzip in the measuring file of section 3) and moves the distance p95 from 11.3 to 11.2 km and the sun-error p95 from 0.58 to 0.57 minutes (previous order), with the same maxima. The coverage gain does not pay for the size.

## 6. Coordinates

Coordinates are stored as integers, `round(degrees x 100)`: 0.01 degree of resolution, at most 0.005 degree of error per axis, that is at most about 0.56 km north-south and about 0.56 km x cos(latitude) east-west (arithmetic on the definition, 1 degree about 111.2 km). Storing 0.001 degree instead makes `places.bin` 873 207 bytes gzip instead of 578 520 (+294 687 bytes, +51 %, measured 2026-12-12 on the 293 412-place selection that preceded the rules of section 5; this release's `places.bin` is 571 547 bytes gzip) for an error that is already small against the 10 km spacing of kept places.

## 7. Time zone of a place

Each kept place stores its IANA time-zone id, computed from the polygons of timezone-boundary-builder (land set), not copied from the GeoNames field:

- the polygons containing the point are looked up; if several overlap, the smallest polygon wins, area measured in square degrees of longitude and latitude (Shanghai overlaps Urumqi, for instance);
- if no polygon contains the point (coast), the nearest polygon is used, distance measured in degrees on the longitude/latitude plane: 67 places in this release (32 before the remote sites of section 5); no place is left without a zone;
- 418 distinct zone ids are used (of 419 in the polygon set).

A kept place therefore carries the exact zone of its own coordinates. A point that is not in the list takes the zone of the nearest kept place, and that can be wrong near a border. Measured on the 5 001 784 inhabited points (2026-12-12, UTC offset compared on 15 January and 15 July 2026, previous order of section 4): 17 824 points, **0.356 %**, get the wrong UTC offset from their nearest kept place (0.0092 % weighted by population); 95 of them have 1 000 inhabitants or more, 19 have 5 000 or more and **0** have 15 000 or more (the forced inclusions make larger towns kept places themselves). Median / p90 / max distance to the kept place for these points: 7.8 / 12.0 / 18.8 km. Typical cases are border villages whose nearest kept place is on the other side of the line. A reader that needs the right zone for any free point should offer the zones of the kept places within 25 to 50 km: at 25 km the right zone is among them for 98.8 % of the wrong-zone points, at 50 km for 99.9 %.

## 8. Names

- **International name** (`names-int.txt`, never empty), first hit wins: the GeoNames `name` if all its letters are Latin; else the name confirmed by OpenStreetMap (`int_name` or `name:en`) if Latin; else the Wikidata English label if Latin; else the GeoNames `asciiname`.
- **Per-language files** (`names-<lang>.txt`): one line per place, empty when the language has no distinct name (the reader falls back to the international name). A language ships only with at least **1 000** non-empty lines (`en` always ships): 145 language files in this release, 132 base languages and 13 regional deltas (en-ca, en-gb, kk-cn, kk-tr, pt-br, sr-ec, sr-el, zh-cn, zh-hk, zh-mo, zh-my, zh-sg, zh-tw); the list is in `data/MANIFEST.json`. A regional file (`pt-br`, `zh-tw`, `es-mx`) is a delta over its base language and ships only with at least **100** non-empty lines; script subtags (`zh-hant`, `sr-latn`) are base languages, not regions.
- **Sources and precedence**, applied by the name stage that produces the tables in `names/` (read by default by the generator; with `--names-override` replacing them, and with no table at all names would come from GeoNames alone). The name stage itself is not in this repository: it needs a full OpenStreetMap planet file and Wikidata queries; its output is committed in `names/` so that the build needs neither. Rows of `names/places.tsv.gz` by winning source: Wikidata 1 101 463, GeoNames 421 616 (of which 15 `asciiname`), OpenStreetMap 160 046; total 1 683 125.
  - a place is linked to its Wikidata item through the GeoNames `wkdt` alternate name, else through the Wikidata property "GeoNames ID" (P1566), else through a Wikipedia link (`link` alternate name of GeoNames) resolved to its Wikidata item; a place with none of the three has no Wikidata name;
  - the local languages of a country are the languages listed for it in GeoNames `countryInfo.txt`; a name tagged `und` (undetermined) is given the country's first local language when its script fits, and is dropped otherwise;
  - endonym (the language is a local language of the place's country): OpenStreetMap `name` of a confirmed match if its script fits the language, then Wikidata, then GeoNames alternate name, then OpenStreetMap `name:<lang>`;
  - exonym (any other language): Wikidata, then OpenStreetMap `name:<lang>` of a confirmed match, then GeoNames;
  - GeoNames alternate names exclude colloquial and historic ones; the preferred one wins, otherwise the first;
  - **R9, majority**: when two of the three sources (GeoNames, OpenStreetMap, Wikidata) give the same name for a place and a language, the third source cannot win. "Same" means equal after folding: Unicode NFKD, combining marks removed, case folded, and every character that is not a letter, a digit or a mark removed (apostrophes, hyphens, spaces and other punctuation do not count). Only the agreeing candidates stay in the race, and the order above picks among them. It applies to the international name too. 7 357 (place, language) rows were changed by it in this release (international name 1 746, zh 757, en 704, ru 352, ar 325); without it the Wikidata label would have won 4 191 of them, GeoNames 2 001, OpenStreetMap 1 165. When the three sources all differ there is no majority and the order above decides: 2 953 rows;
  - **R10, sanity of the Wikidata link**: a Wikidata item is ignored for a GeoNames id when none of its labels, in any language, matches a GeoNames name of that id; a match is equality or substring in either direction after the same folding as R9, and the GeoNames names are the `name`, the `asciiname` and every alternate name whose language code has 2 or 3 letters. An ignored item loses all its labels for that place, in every language. 1 795 (place, item) pairs are ignored in this release (1 164 found through the Wikidata property "GeoNames ID", 376 through a Wikipedia link, 255 through the GeoNames `wkdt` alternate name), plus 2 for regions and countries. Typical case: GeoNames' own link of Kolkata points to the item of Sealdah station, none of whose labels resembles "Kolkata", so its labels are not used;
  - **rejected**: an OpenStreetMap `name`, an OpenStreetMap `name:<lang>` or a Wikidata label whose letters mix two scripts (Latin and Arabic, Cyrillic and Latin...; Han, Kana and Hangul count as one script), or that holds a separator (` - `, ` / `, ` – `, `;`, `|`) between two names. Reason: such a value is usually two names of a bilingual place written side by side, not one name. Rejected values in this table: Wikidata 14 492, OpenStreetMap 5 540. When the plain OpenStreetMap `name` is rejected, `name:<lang>` is tried first.
- **Confirmed match** with OpenStreetMap: the OpenStreetMap object is within 3 km of the place (10 km when the population is 100 000 or more) AND shares a name with it after case and accent folding, or carries the same Wikidata item. Proximity alone is never accepted.
- Sanity: a name is never empty, never longer than 100 characters, contains at least one letter and no control character or tab; spaces are collapsed and the text is NFC; a name equal to the international name is not repeated in a language file. When two sources disagree after folding, R9 and the precedence above decide; the disagreement is written to a review log of the name stage (155 663 rows for these tables), which is not published and has not been reviewed by hand. **Known errors**: R10 only catches a wrong Wikidata link when no label of the wrong item resembles any GeoNames name; a wrong item whose label shares a substring with the place is kept. A residual review list of 3 858 rows is kept by the maintainers: 905 of the 1 709 doubtful Wikidata items found by comparing labels with GeoNames names that R10 does not ignore, and 2 953 (place, language) rows where the three sources all differ. Those rows have not been reviewed one by one; a wrong name is fixed by a line in `corrections.tsv` (FORMAT.md section 10). See [names/README.md](names/README.md).

### Regions and country names (schema 1.1, 2026-12-13)

- **Source**: the first-level administrative divisions of GeoNames (feature code `ADM1`, `allCountries.txt`) and the alternate names of the GeoNames dump (`alternateNamesV2.txt`) for those entities and for the country entities of `countryInfo.txt`. Wikidata labels fill the gaps through `names/admin.tsv.gz`: 136 086 rows for 3 864 regions and countries, each only for a (place, language) pair where GeoNames has no usable alternate name, with the same language-code, sanity and mixed-script rules as places. Nothing comes from OpenStreetMap, and no name is written by hand or generated.
- **Membership**: a place belongs to the ADM1 entity whose (country code, admin1 code) equals its own GeoNames pair (if two ADM1 entities share a pair, the lowest GeoNames id is used); otherwise it has no region (3 321 of 290 058 places, 1.1 %). A region is listed only if it owns at least one kept place. The names rules (Latin international name, preferred alias, language thresholds) are in FORMAT.md section 10.
- **Not provided**: second-level divisions outside France, Italy and Spain (below), any geometry of a region (only the point of the ADM1 entity), regions of places that GeoNames leaves without an admin1 entity, and any claim that the region name is the one used locally.

### ISO 3166-2 codes and second level (schema 1.2, 2027-01-01)

- **Code list**: a code is used only if Unicode CLDR release-49 lists it as regular (`common/validity/subdivision.xml`) and its prefix is the country of the entity. A code claimed by two entities stays with the one found by the strongest rule, else with none.
- **First level**, first rule that answers: a fixed table for Australia, Brazil and Canada, whose GeoNames admin1 codes are numbers (`scripts/subdivisions.py`); the GeoNames admin1 code itself for Switzerland and the United States; the Wikidata item with this GeoNames id (P1566) and an ISO code (P300), when there is exactly one; the CLDR English name of the country equal to the GeoNames name, when exactly one matches. Nothing is guessed from the GeoNames admin1 code elsewhere: those codes are often another numbering.
- **Check code against name**: `scripts/verify.py` compares the CLDR English name of each code with the international and English names of the entity (accents, administrative words and word order ignored; close spellings accepted, never across a compass word, never when the CLDR name is the name of a neighbour). A disagreement fails the check unless `names/code-name-exceptions.tsv` lists it with its reason (79 rows on 2027-01-01, no second-level one). 28 are Iran: CLDR release-49 numbers the provinces differently from the current ISO 3166-2:IR that Wikidata gives (also checked against the iso-codes list), so 27 Iranian codes carry another province's CLDR name. A reader must not take a name from CLDR by code for those rows.
- **Second level**: GeoNames `ADM2` of France, Italy and Spain only. Code: Wikidata, else the GeoNames admin2 code as ISO suffix (the department number, the province letters), and one fixed row (Melilla, `ES-ML`). Names: CLDR by code, in the 15 languages of `scripts/fetch-subdivisions.py`; an entity without a regular code keeps its GeoNames name in `int` only. Great Britain is not covered: its GeoNames `ADM2` entities are not the counties people name.
- **Shortened names**: CLDR writes many Italian and Spanish provinces as "provincia di Chieti" or "Navarra²". `scripts/corrections-from-subdivisions.py` removes the leading administrative words (and the trailing Turkish, English, Malay and Portuguese forms) and the footnote marks, and writes the result as rows of `corrections.tsv` (source `CLDR + règle`). The rules are mechanical and have not been reviewed language by language.
- **Reviewed region names (2027-01-01)**: 5 973 rows of `corrections.tsv` (cs 519, tr 949, ar 1 233, de 762, id 1 168, es 882, pt-br 460), written by `scripts/corrections-from-review.py` from a reviewed table that gives for each row the text it replaces. The review was made by a model, without a native speaker.
- **Second reviewed table (2027-01-01)**: 5 096 rows (fr 498, en 973, it 1 109, nl 456, pl 607, ru 225, ms 1 091, ja 69, ko 68), same method. An English row also reaches the `en-ca`, `en-gb` and `en-us` layers whose source still gives the replaced English text (411 rows). The German rows of the first table reach `de-at` and `de-ch` the same way. Layer values that differ both from the replaced and from the new name are kept as regional names (most are another spelling with its administrative word, `Stavropol Krai`); they have not been reviewed, and the English ones are listed in `CHANGELOG-DATA.md`.
- **Tables**: `names/cldr-subdivisions.tsv.gz` and `names/wikidata-p300.tsv.gz`, written by `scripts/fetch-subdivisions.py` and pinned in `SOURCES.lock`. Wikidata is a live service: the committed table is the snapshot of 2027-01-01.

## 9. How the sun-time error is measured

For each of the 5 001 784 inhabited points (not only the kept ones), the nearest kept place is found with an exact nearest-neighbour search on the sphere (haversine distance). Sunrise and sunset are computed with the NOAA algorithm (zenith 90.833 degrees) for the point itself and for its nearest kept place, on three dates: 2026-03-20, 2026-06-21 and 2026-12-21. The error of a point is the largest absolute difference, in minutes, over the three dates and over sunrise and sunset. If the sun neither rises nor sets for exactly one of the two places on a date, the point is "polar" and excluded from the maximum (69 points of 5 001 784). Shares of population use the GeoNames population (4 422 736 229 inhabitants in total); the 90.5 % of points with unknown population (0) count in the shares of points, not in the shares of population. Result for this release: p95 0.563 min, p99 0.828 min, median 0.231 min, max 15.81 min; 99.60 % of points within 1 minute and 99.97 % within 2 minutes; 0.0124 % of the population is above 1 minute and 0.0005 % above 2 minutes.

## 10. What the method does not do

- **No hysteresis between releases.** The selection is recomputed from scratch from the sources of the day. A change in the sources, or in the rule, can replace a kept place by another in the same cell: changing the tie-break of section 4 replaced 106 014 of the 293 412 places (same count, different ids). Do not store a line index; store the GeoNames id (`ids.bin`) and expect it to disappear one day.
- **No population inference.** A population of 0 means "unknown" in GeoNames, and it is used as such: nothing is estimated from area, density or neighbours.
- **No human curation.** No place is added or removed by hand, and no name of this release is written by hand: the tables in `names/` are produced by the fixed rules of section 8. A user may pass a hand-made table with `--names-override` (`gid`, language, name); it wins over every source for names and does not add or remove a place.
- It does not rank importance, does not deduplicate a conurbation (two towns in two cells are two places) and does not decide which zone is "official" where GeoNames and the boundary polygons differ by convention.

## 11. Reproducibility

- Inputs are pinned by sha256 in `SOURCES.lock`; `npm run fetch` refuses a file that does not match.
- The build is deterministic: no random choice, ties resolved by GeoNames id, libraries pinned in `requirements.txt` (numpy 2.5.5, scipy 1.18.1, h3 4.5.1, shapely 2.2.0). `BUILD.lock` records the sha256 of every output and a hash of the generator and its parameters, so a change of the code or of a parameter is visible.
- `npm run verify` rebuilds the data in a scratch directory and requires every output file to be identical byte for byte (71 of 71 on 2026-12-12, schema 1.0; this schema 1.1 release has 1 151 output files, listed with their sha256 in `BUILD.lock`), and compares every kept place with the reference lookup.
- Cost measured on 2026-12-12: build 3 min 34 s wall, peak 2.4 GB of memory.
