# CHANGELOG-DATA

One entry per data version (most recent first). `npm run package` adds the entry; edit it to add notes.

## 2026.12.12+r03 (schema 1.2)
- Sources: same GeoNames dump and time-zone boundaries as r02; two new tables in `names/` (Unicode CLDR release-49, Wikidata of 2027-01-01).
- Places: 290058, same places, same order.
- New files `codes-regions.txt` and `codes-regions2.txt`: ISO 3166-2 codes.
- New files `regions2.bin` and `names-regions2-*.txt`: second-level divisions of France, Italy and Spain.
- `corrections.tsv`: shortened names of Italian and Spanish provinces (source `CLDR + règle`).
- Seven Spanish autonomous communities in `es` now carry their usual name (« Comunidad de Madrid », « Cataluña »…), not « Comunidad Autónoma de … ».
- The 1.1 files keep their layout; their headers carry data version 2026121203. See FORMAT.md section 11.
- Zip: `world-places-2026121203.zip`, sha256 `403da8ba0230b569fe7877be5473d2c24193e579968e49157716a1c05bc3cdc1`.
- Reviewed region names (`corrections.tsv`): 5 973 rows in cs, tr, ar, de, id, es and Brazilian Portuguese (`pt-br` layer), mostly administrative words removed. Reviewed by a model, not by a native speaker.
- Second reviewed table: 5 096 rows in fr, en, it, nl, pl, ru, ms, ja and ko, plus 411 rows that carry the English ones to the en-ca, en-gb and en-us layers. Same review by a model.
- German and English layers: the reviewed name also reaches `de-at`, `de-ch`, `en-ca`, `en-gb` and `en-us` where the layer gave the replaced text; `en-gb` and `en-us` no longer call Équateur (DR Congo) "equator".
- German `de-ch` layer: 21 values that differ from both the replaced and the new name are also kept, not reviewed.
- English layer values that differ from both the replaced and the new name are kept, **not reviewed** (83 lines; GeoNames id, layers: kept value / new `en` name):
  - 99592, en-ca, en-gb: Al Anbar Governorate / Anbar
  - 104514, en-ca, en-gb: Makkah Region / Mecca
  - 311044, en-ca, en-gb: Izmir Province / Izmir
  - 444181, en-ca, en-gb: Benishangul-Gumuz Region / Benishangul-Gumuz
  - 487839, en-ca, en-gb: Stavropol Krai / Stavropol
  - 514801, en-ca, en-gb: Oryol Oblast / Oryol
  - 581043, en-ca, en-gb: Arkhangelsk Oblast / Arkhangelsk
  - 589576, en-ca, en-gb: Pärnu County / Pärnu
  - 592133, en-ca, en-gb: Hiiu County / Hiiu
  - 625073, en-ca, en-gb: Mahilioŭ Region / Mogilev
  - 628035, en-ca, en-gb: Horadnia Region / Grodno
  - 628281, en-ca, en-gb: Homieĺ Region / Gomel
  - 831040, en-us: Päijänne Tavastia / Päijät-Häme
  - 858788, en-ca, en-gb: Podkarpackie Voivodeship / Subcarpathia
  - 858789, en-ca, en-gb: Podlaskie Voivodeship / Podlaskie
  - 858790, en-ca, en-gb: Świętokrzyskie Voivodeship / Świętokrzyskie
  - 863914, en-ca, en-gb: Vrapčište Municipality / Vrapčište
  - 1141103, en-us: Ghor Province / Ghor
  - 1503773, en-ca, en-gb: Khanty-Mansi Autonomous Okrug / Khanty-Mansi
  - 1524787, en-ca, en-gb: Turkistan Region / Turkistan
  - 1527297, en-ca, en-gb: Talas Province / Talas
  - 1621176, en-ca: Daérah Istiméwa Yogyakarta / Yogyakarta
  - 1621176, en-gb: Special Region of Daérah Istiméwa Yogyakarta / Yogyakarta
  - 1876101, en-ca, en-gb: Kangwon Province / Kangwon
  - 2317277, en-ca, en-gb: Bas-Congo / Kongo Central
  - 2379025, en-ca, en-gb: Hodh Ech Chargui Region / Hodh Ech Chargui
  - 2565340, en-us: Abia state / Abia
  - 2742026, en-ca, en-gb: Bragança District / Bragança
  - 3337494, en-ca, en-gb: Lubusz Voivodeship / Lubusz
  - 3337500, en-ca, en-gb: Kuyavian-Pomeranian Voivodeship / Kuyavia-Pomerania
  - 3437027, en-ca, en-gb: San Pedro Department, Paraguay / San Pedro
  - 3586831, en-ca, en-us: Cuscatlán Department / Cuscatlán
  - 3659849, en-ca, en-gb: Cañar Province / Cañar
  - 3692385, en-ca, en-gb: Department of San Martín / San Martín
  - 3830307, en-us: North Caribbean Coast Autonomous Region Department / North Caribbean Coast
  - 3860255, en-ca: Córdoba Province, Argentina / Córdoba
  - 3860255, en-gb: Córdoba Province / Córdoba
  - 3867442, en-ca, en-gb: Boquerón department / Boquerón
  - 3883281, en-ca, en-gb: Libertador General Bernardo O'Higgins Region / O'Higgins
  - 3883281, en-us: Región de O'Higgins / O'Higgins
  - 3898380, en-ca, en-gb: Bío Bío Region / Biobío
  - 3899463, en-ca, en-gb: Araucanía Region / Araucanía
  - 3941583, en-ca: Cusco Region / Cusco
  - 3941583, en-gb: Cusco Departament / Cusco
  - 6418539, en-ca, en-gb: Central Denmark Region / Central Denmark
  - 11153055, en-ca, en-gb: Gôh-Djiboua District / Gôh-Djiboua
  - 11153059, en-ca, en-gb: Sassandra-Marahoué District / Sassandra-Marahoué
- Known gap, not verified: the reviewer reports that regions of Burkina Faso were renamed and split in 2025. The old names are kept; this has to be redone from updated source data, not by renaming.

## 2026.12.12+r02 (schema 1.1)
- Sources: see `SOURCES.lock` and `data/SOURCES.md`.
- Places: 290058.
- Reviewed name corrections (`corrections.tsv`, empty until now): 15 521 rows, written by `scripts/corrections-from-tables.py`.
- Cities: names without a redundant qualifier or repeated country, with the right capital letter and the right script (ar cs de en es fr id it ja ko ms nl pl ru tr); English names also lose administrative words.
- Regions: names of the first-level divisions of nine countries (ar cs de en es fr id it ja ko ms nl pl ru tr).
- Portuguese: `pt` is corrected towards European Portuguese and the `pt-br` files carry the Brazilian differences (cities and regions).
- `en-ca`, `en-gb`, `en-us`: a name that only repeated a corrected English name follows it where the name tables carry it.
- `names-int*.txt` and `ids.bin` keep the same names and places; every binary file and names header carries data version 2026121202.
- Zip: `world-places-2026121202.zip`, sha256 `aa3b06af76eaeca57874577db1cbf3425a45263dd9f9ee3932bf930d2f2104ae`.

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
