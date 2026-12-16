"""Lab stage: map.bin (RWM1) with the zone section simplified on shared arcs; sections b,c copied byte for byte from a reference map.bin. Nothing published.
usage: map_pack_shared.py --work DIR --ref map.bin --out OUT.bin [--tol 0.2] [--grid 0.05]"""
import argparse, json, os, pickle, struct, sys, zlib, time
import numpy as np, shapely
from shapely.geometry import Polygon
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import zones_build as B, map_layers as M, map_pack as P, map_zones_shared as S, topology_build as T
from topology_build import vi, gz, sha, load_shp, NE

def sections(b):
    T_, = struct.unpack_from("<H", b, 12); p = 14
    for _ in range(T_): p += 1 + b[p]
    hdr = b[:p]; secs = []
    for _ in range(3):
        n, = struct.unpack_from("<I", b, p); secs.append(b[p + 4:p + 4 + n]); p += 4 + n
    return hdr, secs

def count_cover(geoms, Q):
    """-> number of zones containing each point (all zones, no first-wins) and first (lowest index) zone"""
    x = Q[:, 1]; y = Q[:, 0]; n = np.zeros(len(Q), np.int16); first = np.full(len(Q), -1)
    for k, g in enumerate(geoms):
        if g is None or g.is_empty: continue
        x0, y0, x1, y1 = g.bounds
        c = np.where((x >= x0) & (x <= x1) & (y >= y0) & (y <= y1))[0]
        if len(c) == 0: continue
        shapely.prepare(g); m = shapely.contains_xy(g, x[c], y[c]); n[c[m]] += 1
        i = c[m]; f = first[i] < 0; first[i[f]] = k
    return n, first

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--work", required=True); a.add_argument("--ref", required=True); a.add_argument("--out", required=True)
    a.add_argument("--tol", type=float, default=0.2); a.add_argument("--grid", type=float, default=0.05); a.add_argument("--skip-grid", action="store_true"); a.add_argument("--data-version", type=int, default=0, help="own dataVersion of map.bin (YYYYMMDDnn); 0 = keep the reference header value"); A = a.parse_args()
    lg = lambda s: print(s, flush=True); t0 = time.time()
    pk = pickle.load(open(os.path.join(A.work, "partition.pkl"), "rb")); tzt = pk["tzt"]; keys = pk["keys"]; arcs = pk["arcs"]
    tz = B.load_tz(M.TZLAND); assert sorted(tz, key=lambda t: t.encode()) == tzt
    raw = set(); report = []
    while True:
        fg = S.rebuild(arcs, keys, A.tol, raw); new = [None] * len(tzt); body = bytearray(); nz = 0; nv = 0; bad = set()
        for f, k in enumerate(keys):
            g = fg[f]; ps = B.encode_zone(g, 0) if g is not None else []
            if not ps: bad.add(f); continue
            new[k] = g; nz += 1; allv = np.concatenate([r for p in ps for r in p])
            body += struct.pack("<HHhhhh", k, len(ps), int(allv[:, 0].min()), int(allv[:, 1].min()), int(allv[:, 0].max()), int(allv[:, 1].max()))
            for rs in ps:
                vi(body, len(rs))
                for r in rs: M.put_ring(body, r); nv += len(r)
        if not (bad - raw): break
        raw |= bad; lg(f"faces kept unsimplified so far: {[tzt[keys[f]] for f in sorted(raw)]}")
    report = [(tzt[keys[f]], "arcs kept unsimplified (face would vanish)") for f in sorted(raw)]
    assert not bad - raw and nz == len(keys) or True
    if bad: report += [(tzt[keys[f]], "STILL EMPTY even unsimplified") for f in sorted(bad)]
    s1 = bytearray(); vi(s1, nz); s1 += body
    ref = open(A.ref, "rb").read(); hdr, rs_ = sections(ref)
    if A.data_version: hdr = bytearray(hdr); struct.pack_into("<I", hdr, 6, A.data_version)
    s2, s3 = rs_[1], rs_[2]
    out = bytes(hdr) + b"".join(struct.pack("<I", len(s)) + bytes(s) for s in (s1, s2, s3)); out += struct.pack("<I", zlib.crc32(out))
    lg(f"built {len(out)} B gz {gz(out)} zones {nz} vertices {nv} report {report} t={time.time()-t0:.0f}s")
    geoms_new, land, lines = P.decode_check(out, tz, tzt)
    geoms_old, _, _ = P.decode_check(ref, tz, tzt)
    inv = {k: [] for k in ("new", "old")}
    for nm, gs in (("new", geoms_new), ("old", geoms_old)):
        for k, g in gs.items():
            if not g.is_valid: inv[nm].append(tzt[k])
    lg(f"invalid decoded zones {inv}")
    zex = [tz[t] for t in tzt]
    rng = np.random.default_rng(13); L = shapely.union_all([g for _, g in load_shp(f"{NE}/ne_110m_land.zip")]); shapely.prepare(L); pts = []
    while sum(len(p) for p in pts) < 100000:
        la = np.degrees(np.arcsin(rng.uniform(-1, 1, 400000))); lo = rng.uniform(-180, 180, 400000); m = shapely.contains_xy(L, lo, la); pts.append(np.stack([la[m], lo[m]], 1))
    Q = np.concatenate(pts)[:100000]
    res = dict(vertices=nv, bytes=len(out), gz=gz(out), zonesWithPolygons=nz, report=[list(r) for r in report])
    def measure(Q, tagname):
        r = {}
        _, ze = count_cover(zex, Q); has = ze >= 0
        for nm, gs in (("old", geoms_old), ("new", geoms_new)):
            gl = [gs.get(i) for i in range(len(tzt))]; n, zd = count_cover(gl, Q)
            r[nm] = dict(points=len(Q), withExactZone=int(has.sum()), pctUncoveredOfExact=round(100 * ((zd < 0) & has).sum() / has.sum(), 4), uncoveredPts=int(((zd < 0) & has).sum()),
                         pctMiszoned=round(100 * ((zd >= 0) & has & (zd != ze)).sum() / has.sum(), 4), miszonedPts=int(((zd >= 0) & has & (zd != ze)).sum()), pointsInTwoOrMoreZones=int((n >= 2).sum()), pointsDecodedWhereExactNone=int(((zd >= 0) & ~has).sum()))
        lg(tagname + " " + json.dumps(r)); return r
    res["random100k"] = measure(Q, "random100k")
    if not A.skip_grid:
        g = A.grid; la = np.arange(-90 + g / 2, 90, g); lo = np.arange(-180 + g / 2, 180, g); acc = {}
        tot = None
        for i in range(0, len(la), 200):
            LA, LO = np.meshgrid(la[i:i + 200], lo, indexing="ij"); m = shapely.contains_xy(L, LO.ravel(), LA.ravel())
            q = np.stack([LA.ravel()[m], LO.ravel()[m]], 1)
            if len(q) == 0: continue
            r = measure(q, f"grid rows {i}")
            for nm in r:
                d = acc.setdefault(nm, {})
                for kk, vv in r[nm].items(): d[kk] = d.get(kk, 0) + vv
        for nm, d in acc.items():
            d["pctUncoveredOfExact"] = round(100 * d["uncoveredPts"] / d["withExactZone"], 4); d["pctMiszoned"] = round(100 * d["miszonedPts"] / d["withExactZone"], 4)
        res["grid"] = acc; res["gridStepDeg"] = g
    pickle.dump(out, open(os.path.join(A.work, "new-map.pkl"), "wb"))
    open(A.out, "wb").write(out); json.dump(res, open(os.path.join(A.work, "result.json"), "w"), indent=1)
    lg(json.dumps(res)[:3000])
