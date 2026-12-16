---
title: World map file (map.bin, RWM1)
permalink: /world-map/
---

# World map file (`map.bin`, format RWM1)

`map.bin` is a 65 417-byte vector map: the time zone boundaries clipped to land, the land outline and the country border lines, simplified to a 0.2 degree tolerance and stored on a 0.01 degree grid. The Risetime app embeds this file to draw its location picker map and to find the time zone of a point.

It is a derived database of [timezone-boundary-builder](https://github.com/evansiroky/timezone-boundary-builder) (by Evan Siroky, ODbL, built from OpenStreetMap data), plus Natural Earth 1:110m (public domain). Under ODbL 1.0 section 4.6 this directory publishes both the file and the method that produced it.

| file | what |
|---|---|
| [`map.bin`](map.bin) | the database. sha256 `9944353b56923e9a42df8336685e93586ade3648c197679637120011f760452a` |
| [`map.provenance.json`](map.provenance.json) | sizes, input pins, generator pins (sha256 of each script) |
| [`ref/map-v1-2026121201.bin`](ref/map-v1-2026121201.bin) | the previous map.bin (dataVersion 2026121201, 64 332 bytes), an input of the build. sha256 `8a963fd934ab048261b1c6dfea2af944e9a858e0b78eecc85d709a2e15c82957` |
| [`lab/`](lab/) | the generator scripts (Python) |

## Format RWM1 (little endian)

```
"RWM1"  u16 formatVersion=1  u32 dataVersion  u16 toleranceDeg*100  u16 T
T x ( u8 length, ASCII time zone id )          sorted by UTF-8 bytes; the index in this table is the zone id
3 x ( u32 byteLength, section )                a) time zones  b) land  c) border lines
u32 CRC32 of every preceding byte
```

Coordinates are integers in hundredths of a degree, stored as (lat, lon), delta coded from the previous vertex (first vertex from 0,0), each delta zigzag then LEB128 varint. A ring is `varint n` followed by n x (dlat, dlon).

- Section a: `varint zoneCount`, then per zone `u16 tzIndex, u16 polygonCount, i16 latMin, lonMin, latMax, lonMax`, then per polygon `varint ringCount` and its rings (outer ring first, then holes).
- Section b: `varint polygonCount`, then per polygon `varint ringCount` and its rings.
- Section c: `varint lineCount`, then per line one ring-coded polyline (open).

A reader is `decode_check` in `lab/map_pack.py`. In this release: 419 time zone ids, 418 with a polygon (`Asia/Urumqi` has no face of its own in the shared-arc partition), 13 356 zone vertices.

## Inputs

| input | version | sha256 | download |
|---|---|---|---|
| `timezones.geojson.zip` (land, no oceans) | timezone-boundary-builder 2026f | `2d160501c844d382233f30b0cd0db2533fe17f93a118a3d38959fe73e3ac20c3` | <https://github.com/evansiroky/timezone-boundary-builder/releases/download/2026f/timezones.geojson.zip> |
| `natural-earth/ne_110m_land.zip` | Natural Earth 110m physical | `1926c621afd6ac67c3f36639bb1236134a48d82226dc675d3e3df53d02d2a3de` | <https://naciscdn.org/naturalearth/110m/physical/ne_110m_land.zip> |
| `natural-earth/ne_110m_admin_0_boundary_lines_land.zip` | Natural Earth 110m cultural | `bb2954981570498a4b4344f8e83fa54caa5858e15e800094112407d2bd2f940d` | <https://naciscdn.org/naturalearth/110m/cultural/ne_110m_admin_0_boundary_lines_land.zip> |
| `ref/map-v1-2026121201.bin` | this repository | `8a963fd934ab048261b1c6dfea2af944e9a858e0b78eecc85d709a2e15c82957` | in this directory |

The build copies sections b and c byte for byte from the reference file (`--ref`) and rebuilds section a from the time zone boundaries; the header is taken from the reference except `dataVersion`.

Put the three downloaded files in a cache directory laid out as above (the Natural Earth files in a `natural-earth/` subfolder). The scripts look for it at, in order: `--cache DIR`, the environment variable `RWP_CACHE`, `~/.cache/risetime-world-places`. Nothing is downloaded by the scripts. Check each sha256 first.

## Build

Python 3 with these exact pins:

```
python3 -m venv venv
venv/bin/pip install shapely==2.2.0 numpy==2.5.5 pyshp==3.1.14
cd world-map/lab
../../venv/bin/python map_zones_shared.py --work ../work --cache ~/.cache/risetime-world-places
../../venv/bin/python map_pack_shared.py --work ../work --cache ~/.cache/risetime-world-places \
    --ref ../ref/map-v1-2026121201.bin --out ../work/map.bin --data-version 2026121301 --skip-grid
sha256sum ../work/map.bin
```

Expected sha256: `9944353b56923e9a42df8336685e93586ade3648c197679637120011f760452a` (65 417 bytes). About one minute. Reproduced bit for bit with python 3, shapely 2.2.0, numpy 2.5.5, pyshp 3.1.14.

`lab/` is the generator as used to produce the file. Only one line differs from the copy used for the release: the line of `topology_build.py` that sets the inputs directory, which was an absolute path and is now `--cache` / `RWP_CACHE` / `~/.cache/risetime-world-places`. The output is unchanged. The sha256 of each script is in `map.provenance.json`.

## Licence and credit

- `map.bin` and `ref/map-v1-2026121201.bin` are derivative databases of timezone-boundary-builder and are made available under the [Open Database License (ODbL) 1.0](../LICENSE-DATA.md). Contains information from OpenStreetMap, © OpenStreetMap contributors (<https://www.openstreetmap.org/copyright>), through timezone-boundary-builder by Evan Siroky.
- Natural Earth data (land outline, country border lines) is public domain (<https://www.naturalearthdata.com>).
- The scripts in `lab/` are under the repository [MIT licence](../LICENSE).
- Full notices: [ATTRIBUTION.md](../ATTRIBUTION.md).
