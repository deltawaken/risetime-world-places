# Attribution

This database contains information from the sources below. The versions used
for each published release are listed in `data/SOURCES.md` next to the data.

## OpenStreetMap

Contains information from OpenStreetMap, which is made available here under the
Open Database License (ODbL). © OpenStreetMap contributors.
https://www.openstreetmap.org/copyright

## GeoNames

Contains data from GeoNames (https://www.geonames.org), licensed under the
Creative Commons Attribution 4.0 International License
(https://creativecommons.org/licenses/by/4.0/). The data has been modified:
filtered, re-encoded, and merged with the other sources listed here.

## Wikidata

Place, region and country names (labels), and the link between GeoNames ids and
ISO 3166-2 codes (`names/wikidata-p300.tsv.gz`), from Wikidata
(https://www.wikidata.org), released under the Creative Commons CC0 1.0
Universal Public Domain Dedication.

## Unicode CLDR

Region names of some countries, the names of the French, Italian and Spanish
second-level divisions and the list of ISO 3166-2 codes in use, in the published
data, in `names/cldr-subdivisions.tsv.gz` and in `corrections.tsv`, derive from the Unicode Common Locale Data Repository (CLDR,
https://cldr.unicode.org), made available under the Unicode License v3
(https://www.unicode.org/license.txt). Copyright © Unicode, Inc. The names have
been modified: some were shortened or replaced.

The ISO 3166-2 standard is © ISO. This database does not copy it: the codes here
are those that CLDR, Wikidata and GeoNames publish.

## timezone-boundary-builder

Time zone boundaries from timezone-boundary-builder by Evan Siroky
(https://github.com/evansiroky/timezone-boundary-builder), made available under
the Open Database License (ODbL). Boundaries derive from OpenStreetMap,
© OpenStreetMap contributors.

## World map file (world-map/)

`world-map/map.bin` is a derived database of timezone-boundary-builder by Evan Siroky (ODbL; © OpenStreetMap contributors) and of Natural Earth 1:110m land and country border lines (public domain, https://www.naturalearthdata.com). It is published under the ODbL, with its generator and pinned inputs: see `world-map/README.md`.

## Software used to build the data

Not part of the data: H3 (https://github.com/uber/h3, Apache License 2.0)
through its Python binding h3-py, NumPy, SciPy and Shapely (BSD licences).
