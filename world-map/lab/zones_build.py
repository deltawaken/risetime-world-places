"""Lab stage: build zones.bin (RWZ1) from tz-boundary-builder 'with oceans' x Natural Earth 110m land.
Writes ONLY the output path given (tmp + rename). Nothing is published.
usage: zones_build.py --tz-zip Z --land-zip L --data-version N --out OUT [--tol 0.2]"""
import argparse, io, json, os, struct, sys, time, zipfile, zlib, tempfile
import numpy as np, shapely
from shapely import wkb
from shapely.geometry import shape

MAGIC = b"RWZ1"

def read_places_tz(path):
    b = open(path, "rb").read()
    assert b[:4] == b"RWP1"
    fmt, dv, n = struct.unpack_from("<HII", b, 4)
    tzc, = struct.unpack_from("<H", b, 14); p = 16; tzt = []
    for _ in range(tzc):
        l = b[p]; tzt.append(b[p + 1:p + 1 + l].decode("ascii")); p += 1 + l
    assert tzt == sorted(tzt)
    return dv, tzt

def load_land(land_zip):
    import shapefile, tempfile
    with tempfile.TemporaryDirectory(prefix="ne-") as d:
        zipfile.ZipFile(land_zip).extractall(d)
        r = shapefile.Reader(os.path.join(d, "ne_110m_land.shp"))
        gs = [shape(s.__geo_interface__) for s in r.shapes()]
    return shapely.union_all(gs)

def load_tz(tz_zip):
    """-> dict tzid -> geometry (valid, merged if several features)"""
    with zipfile.ZipFile(tz_zip) as z:
        name = [n for n in z.namelist() if n.endswith((".json", ".geojson"))][0]
        gj = json.load(io.TextIOWrapper(z.open(name), encoding="utf-8"))
    out = {}
    for f in gj["features"]:
        g = shape(f["geometry"])
        if not g.is_valid: g = shapely.make_valid(g)
        i = f["properties"]["tzid"]
        out[i] = shapely.union(out[i], g) if i in out else g
    return out

def polys(g):
    if g.is_empty: return []
    if g.geom_type == "Polygon": return [g]
    if g.geom_type in ("MultiPolygon", "GeometryCollection"): return [p for x in g.geoms for p in polys(x)]
    return []

def clip_zones(tz, land):
    """exact clip. Etc/* fragments dropped (decision: documented in FORMAT-zones-draft)."""
    out = {}; etc_drop = 0
    shapely.prepare(land)
    for i, g in tz.items():
        c = shapely.intersection(g, land)
        if i.startswith("Etc/"): etc_drop += len(polys(c)); continue
        if not c.is_empty: out[i] = c
    return out, etc_drop

def zz(v): return (v << 1) ^ (v >> 63)
def put_varint(o, z):
    while z >= 128: o.append((z & 127) | 128); z >>= 7
    o.append(z)

def grid(ring, scale):
    c = np.rint(np.array(ring.coords)[:, ::-1] * scale).astype(np.int64)   # (lat, lon)
    c = c[:-1]                                                              # open ring
    keep = np.ones(len(c), bool); keep[1:] = (np.diff(c, axis=0) != 0).any(1)
    c = c[keep]
    if len(c) > 1 and (c[0] == c[-1]).all(): c = c[:-1]
    return c

def encode_zone(g, tol, scale=100):
    """-> (list of polygons, each a list of int64 (n,2) rings) after simplify + grid snap"""
    s = g.simplify(tol, preserve_topology=True) if tol > 0 else g
    out = []
    for p in polys(s):
        rings = []
        o = grid(p.exterior, scale)
        if len(o) < 3: continue
        rings.append(o)
        for h in p.interiors:
            hh = grid(h, scale)
            if len(hh) >= 3: rings.append(hh)
        out.append(rings)
    return out

def build(tz_zip, land_zip, data_version, tol, log=print):
    t0 = time.time()
    tz = load_tz(tz_zip); land = load_land(land_zip); log(f"loaded {len(tz)} zones t={time.time()-t0:.1f}s")
    clipped, etc_drop = clip_zones(tz, land); log(f"clipped {len(clipped)} zones, Etc fragments dropped {etc_drop} t={time.time()-t0:.1f}s")
    tzt = sorted(clipped, key=lambda t: t.encode("utf-8")); tzi = {t: i for i, t in enumerate(tzt)}
    assert len(tzt) < 65536
    zones = []
    for i in tzt:
        ps = encode_zone(clipped[i], tol)
        if ps: zones.append((tzi[i], ps))
    lost = [tzt[k] for k in range(len(tzt)) if k not in {z[0] for z in zones}]
    body = bytearray(MAGIC + struct.pack("<HIHI", 1, data_version, int(round(tol * 100)), len(zones)) + struct.pack("<H", len(tzt)))
    for t in tzt: e = t.encode("utf-8"); body.append(len(e)); body += e
    nv = 0
    for ti, ps in zones:
        allv = np.concatenate([r for p in ps for r in p])
        bb = (int(allv[:, 0].min()), int(allv[:, 1].min()), int(allv[:, 0].max()), int(allv[:, 1].max()))
        assert -9000 <= bb[0] and bb[2] <= 9000 and -18000 <= bb[1] and bb[3] <= 18000
        body += struct.pack("<HHhhhh", ti, len(ps), *bb)
        for rings in ps:
            body += struct.pack("<H", len(rings))
            for r in rings:
                body += struct.pack("<I", len(r)); nv += len(r)
                d = np.diff(r, axis=0, prepend=np.zeros((1, 2), np.int64))
                for v in d.ravel(): put_varint(body, zz(int(v)))
    body += struct.pack("<I", zlib.crc32(bytes(body)))
    info = dict(Z=len(zones), T=len(tzt), tzIds=tzt, idsEmptyAfterSimplify=lost, vertices=nv, bytes=len(body), gz=len(__import__("gzip").compress(bytes(body), 9)),
                dataVersion=data_version, etc_fragments_dropped=etc_drop, tol=tol, build_s=round(time.time() - t0, 1))
    return bytes(body), info

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--tz-zip", required=True); a.add_argument("--land-zip", required=True)
    a.add_argument("--data-version", type=int, default=2026121201); a.add_argument("--out", required=True)
    a.add_argument("--tol", type=float, default=0.2)
    A = a.parse_args()
    data, info = build(A.tz_zip, A.land_zip, A.data_version, A.tol)
    os.makedirs(os.path.dirname(A.out), exist_ok=True)
    tmp = A.out + ".tmp"; open(tmp, "wb").write(data); os.replace(tmp, A.out)
    json.dump(info, open(A.out + ".build.json", "w"), indent=1); print(json.dumps(info, indent=1))
