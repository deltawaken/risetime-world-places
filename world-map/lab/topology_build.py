
"""Lab stage: shared-arc topology (RWT1 prototype) from tz-with-oceans x NE land x NE admin_0 countries. Nothing published.
usage: topology_build.py --res 110|50 --tols 0.2,0.05 --out DIR [--write-final DIR2]   (--write-final writes topology.bin for tz+iso at the FIRST tol)"""
import argparse, gzip, hashlib, io, json, os, struct, sys, tempfile, time, zipfile, zlib
import numpy as np, shapely, shapefile
from shapely import STRtree
from shapely.geometry import shape, LineString
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import zones_build as B
def _cache_dir():
    # --cache DIR (consumed here so every entry script accepts it), else $RWP_CACHE, else ~/.cache/risetime-world-places
    if "--cache" in sys.argv:
        i = sys.argv.index("--cache"); d = sys.argv[i + 1]; del sys.argv[i:i + 2]; return d
    return os.environ.get("RWP_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "risetime-world-places")
C = _cache_dir(); NE = C + "/natural-earth"
TZ = C + "/timezones-with-oceans.geojson.zip"; GRID = 1e-2; SEA = 0xFFFF
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def load_shp(zp):
    with tempfile.TemporaryDirectory(prefix="ne-") as d:
        zipfile.ZipFile(zp).extractall(d)
        f = [x for x in os.listdir(d) if x.endswith(".shp")][0]
        r = shapefile.Reader(os.path.join(d, f)); names = [x[0] for x in r.fields[1:]]
        return [(dict(zip(names, sr.record)), shape(sr.shape.__geo_interface__)) for sr in r.shapeRecords()]
def snap(g):
    g = shapely.set_precision(g, GRID)
    return g if g.is_valid else shapely.make_valid(g)
def iso_of(rec):
    e = rec.get("ISO_A2_EH", "-99"); a = rec.get("ISO_A2", "-99")
    c = e if e != "-99" else a
    return "--" if c == "-99" else c
def zz(v): return (v << 1) ^ (v >> 63)
def vi(o, z):
    while z >= 128: o.append((z & 127) | 128); z >>= 7
    o.append(z)
def gz(b): return len(gzip.compress(bytes(b), 9))

def arcs_from_cells(faces, fid, log):
    """planar-partition cells (polygonize output) + face id per cell (-1 = sea) -> arcs [(coords, L, R)], L on the left. No point sampling."""
    P = shapely.orient_polygons(np.array(faces, dtype=object), exterior_cw=False)
    rings, ci = shapely.get_rings(P, return_index=True)
    co, ri = shapely.get_coordinates(rings, return_index=True)
    same = ri[:-1] == ri[1:]
    A = co[:-1][same]; Bq = co[1:][same]; f = fid[ci[ri[:-1][same]]]
    dk = {}
    for k in np.where(f >= 0)[0]: dk[(A[k, 0], A[k, 1], Bq[k, 0], Bq[k, 1])] = int(f[k])
    grp = {}
    for (ax, ay, bx, by), l in dk.items():
        r = dk.get((bx, by, ax, ay), SEA)
        if r == l: continue
        if r != SEA and l > r: continue
        grp.setdefault((l, r), []).append(((ax, ay), (bx, by)))
    arcs = []
    for (l, r), es in grp.items():
        outd = {}; ind = {}
        for a_, b_ in es: outd.setdefault(a_, []).append(b_); ind[b_] = ind.get(b_, 0) + 1
        used = set()
        def walk(a_, b_):
            ch = [a_, b_]; used.add((a_, b_)); cur = b_
            while len(outd.get(cur, [])) == 1 and ind.get(cur, 0) == 1:
                nx = outd[cur][0]
                if (cur, nx) in used: break
                used.add((cur, nx)); ch.append(nx); cur = nx
            return ch
        for a_, b_ in es:                                  # open chains first: start where a chain cannot be extended backwards
            if (a_, b_) in used: continue
            if len(outd.get(a_, [])) == 1 and ind.get(a_, 0) == 1: continue
            arcs.append((np.array(walk(a_, b_)), l, r))
        for a_, b_ in es:                                  # closed loops
            if (a_, b_) not in used: arcs.append((np.array(walk(a_, b_)), l, r))
    return arcs

def network(clipped, tzi, countries, land, mode, log):
    t0 = time.time()
    zg = [(tzi[i], snap(g)) for i, g in clipped.items()]
    lines = [shapely.boundary(g) for _, g in zg]
    cg = []
    if mode == "tziso":
        for iso, g in countries:
            c = snap(shapely.intersection(g, land))
            if not c.is_empty: cg.append((iso, c)); lines.append(shapely.boundary(c))
    noded = shapely.set_precision(shapely.unary_union(lines), GRID); log(f"  noded t={time.time()-t0:.0f}s")
    faces = [f for f in shapely.polygonize([noded]).geoms]; log(f"  polygonize {len(faces)} cells t={time.time()-t0:.0f}s")
    rp = shapely.point_on_surface(np.array(faces, dtype=object))
    ztree = STRtree([g for _, g in zg]); zi, zj = ztree.query(rp, predicate="intersects")
    ztz = np.full(len(faces), -1)
    for a, b in sorted(zip(zi, zj), key=lambda t: (t[0], zg[t[1]][0]), reverse=True): ztz[a] = zg[b][0]   # lowest tz index wins
    iso = ["" for _ in faces]
    if mode == "tziso":
        ctree = STRtree([g for _, g in cg]); ci, cj = ctree.query(rp, predicate="intersects")
        for a, b in zip(ci, cj):
            if iso[a] == "" : iso[a] = cg[b][0]
        iso = [s if s else "??" for s in iso]
    keys = sorted({(int(ztz[k]), iso[k]) for k in range(len(faces)) if ztz[k] >= 0})
    kid = {k: n for n, k in enumerate(keys)}
    fid = np.array([kid.get((int(ztz[k]), iso[k]), -1) if ztz[k] >= 0 else -1 for k in range(len(faces))])
    keep = np.where(fid >= 0)[0]
    exact = [shapely.union_all([faces[j] for j in keep[fid[keep] == f]]) for f in range(len(keys))]
    arcs = arcs_from_cells(faces, fid, log)
    log(f"  {len(arcs)} arcs, raw vertices {sum(len(a[0]) for a in arcs)} t={time.time()-t0:.0f}s")
    return keys, exact, arcs

def simplify_arcs(arcs, tol):
    out = []
    for c, l, r in arcs:
        s = np.asarray(shapely.simplify(LineString(c), tol, preserve_topology=False).coords) if tol > 0 else c
        q = np.rint(s[:, ::-1] * 100).astype(np.int64)            # (lat, lon)
        k = np.ones(len(q), bool); k[1:] = (np.diff(q, axis=0) != 0).any(1); q = q[k]
        out.append((q, l, r))
    return out

def rings_of(arcs, F):
    """face -> list of rings, each a list of (arc index, reversed)"""
    per = [[] for _ in range(F)]
    for a, (q, l, r) in enumerate(arcs):
        if len(q) < 2: continue
        if l != SEA: per[l].append((a, 0))
        if r != SEA: per[r].append((a, 1))
    res = []
    for f in range(F):
        st = {}
        for a, rv in per[f]:
            s = tuple(arcs[a][0][-1 if rv else 0]); st.setdefault(s, []).append((a, rv))
        used = set(); rings = []
        for a, rv in per[f]:
            if (a, rv) in used: continue
            ring = []; cur = (a, rv); first = tuple(arcs[a][0][-1 if rv else 0])
            while cur is not None and cur not in used:
                used.add(cur); ring.append(cur); q = arcs[cur[0]][0]
                e = tuple(q[0] if cur[1] else q[-1])
                if e == first: break
                cur = next((x for x in st.get(e, []) if x not in used), None)
            rings.append(ring)
        res.append(rings)
    return res

def to_poly_geoms(arcs, rings):
    out = []
    for rs in rings:
        g = None
        for ring in rs:
            pts = []
            for a, rv in ring:
                q = arcs[a][0][::-1] if rv else arcs[a][0]
                pts.extend((x / 100, y / 100) for y, x in (q if not pts else q[1:]))
            if len(pts) < 3: continue
            p = shapely.Polygon(pts)
            if not p.is_valid: p = shapely.make_valid(p)
            g = p if g is None else shapely.symmetric_difference(g, p)
        out.append(g if g is not None else shapely.Polygon())
    return out

def encode(keys, arcs, rings, tzt, dv, tol):
    h = bytearray(b"RWT1" + struct.pack("<HIHH", 1, dv, int(round(tol * 100)), len(tzt)))
    for t in tzt: e = t.encode(); h.append(len(e)); h += e
    h += struct.pack("<II", len(keys), len(arcs))
    sec = {}
    sec["faces"] = b"".join(struct.pack("<H", tz) + iso.encode("ascii") for tz, iso in keys)
    sec["arcsides"] = b"".join(struct.pack("<HH", l if l != SEA else SEA, r if r != SEA else SEA) for _, l, r in arcs)
    o = bytearray()
    for q, l, r in arcs:
        vi(o, len(q)); d = np.diff(q, axis=0, prepend=np.zeros((1, 2), np.int64))
        for v in d.ravel(): vi(o, zz(int(v)))
    sec["coords"] = bytes(o)
    o = bytearray()
    for rs in rings:
        vi(o, len(rs))
        for ring in rs:
            vi(o, len(ring))
            for a, rv in ring: vi(o, (a << 1) | rv)
    sec["rings"] = bytes(o)
    body = bytes(h) + b"".join(sec[k] for k in ("faces", "arcsides", "coords", "rings"))
    body += struct.pack("<I", zlib.crc32(body))
    return body, {k: (len(v), gz(v)) for k, v in sec.items()}

def sliver_count(gs, thr=0.01):
    n = 0
    for g in gs:
        for p in B.polys(g):
            if p.area < thr: n += 1
    return n

def lookup(geoms, Q):
    x = Q[:, 1]; y = Q[:, 0]; z = np.full(len(Q), -1)
    for k, g in enumerate(geoms):
        if g is None or g.is_empty: continue
        x0, y0, x1, y1 = g.bounds
        c = np.where((z < 0) & (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1))[0]
        if len(c) == 0: continue
        shapely.prepare(g); mm = shapely.contains_xy(g, x[c], y[c]); z[c[mm]] = k
    return z

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--res", default="110"); ap.add_argument("--tols", default="0.2,0.05"); ap.add_argument("--out", required=True)
    ap.add_argument("--write-final"); ap.add_argument("--modes", default="tz,tziso"); ap.add_argument("--n", type=int, default=100000)
    A = ap.parse_args(); os.makedirs(A.out, exist_ok=True); T0 = time.time()
    lg = lambda s: print(s, flush=True)
    landf = f"{NE}/ne_{A.res}m_land.zip"; cf = f"{NE}/ne_{A.res}m_admin_0_countries.zip"
    land = shapely.union_all([g for _, g in load_shp(landf)]); countries = [(iso_of(r), g) for r, g in load_shp(cf)]
    # merge same iso
    cm = {}
    for iso, g in countries: cm[iso] = shapely.union(cm[iso], g) if iso in cm else g
    countries = sorted(cm.items())
    tz = B.load_tz(TZ); clipped, etc = B.clip_zones(tz, land); del tz
    tzt = sorted(clipped, key=lambda t: t.encode()); tzi = {t: i for i, t in enumerate(tzt)}
    lg(f"res {A.res}: {len(tzt)} tz ids with land, {len(countries)} iso codes, t={time.time()-T0:.0f}s")
    res = dict(res=A.res, tzIdsWithLand=len(tzt), isoCodes=len(countries), etcFragmentsDropped=etc, sources=[
        dict(file=os.path.basename(p), sha256=sha(p)) for p in (landf, cf)])
    rng = np.random.default_rng(13)
    shapely.prepare(land); pts = []
    while sum(len(p) for p in pts) < A.n:
        la = np.degrees(np.arcsin(rng.uniform(-1, 1, 400000))); lo = rng.uniform(-180, 180, 400000)
        m = shapely.contains_xy(land, lo, la); pts.append(np.stack([la[m], lo[m]], 1))
    Q = np.concatenate(pts)[:A.n]
    tols = [float(x) for x in A.tols.split(",")]
    for mode in A.modes.split(","):
        keys, exact, arcs0 = network(clipped, tzi, countries, land, mode, lg)
        ze = lookup(exact, Q); cov_exact = (ze >= 0)
        ex_sl = sliver_count(exact)
        for tol in tols:
            t1 = time.time()
            arcs = simplify_arcs(arcs0, tol); rings = rings_of(arcs, len(keys))
            body, secs = encode(keys, arcs, rings, tzt, 2026121201, tol)
            dg = to_poly_geoms(arcs, rings); zd = lookup(dg, Q)
            has = cov_exact
            nv = sum(len(a[0]) for a in arcs)
            # per-zone simplification (current approach) on same clipped zones
            pz = sum(sum(len(r) for p in B.encode_zone(g, tol) for r in p) for g in clipped.values()) if mode == "tz" else None
            # (ii) separate land union
            lu = shapely.union_all(exact); lo_ = bytearray(); lv = 0
            for rs in B.encode_zone(lu, tol):
                for r in rs:
                    lv += len(r); vi(lo_, len(r)); d = np.diff(r, axis=0, prepend=np.zeros((1, 2), np.int64))
                    for v in d.ravel(): vi(lo_, zz(int(v)))
            nsl = sliver_count(dg)
            r = dict(faces=len(keys), arcs=len(arcs), arcVerticesRaw=sum(len(a[0]) for a in arcs0), vertices=nv, bytes=len(body), gz=gz(body), sectionsRawGz=secs,
                     perZoneSimplifyVertices=pz, landUnionSeparate=dict(vertices=lv, rawVarintBytes=len(lo_), gz=gz(lo_)),
                     exactFacesNoneCovered=int((~has).sum()), pctPointsFaceMismatch=round(100 * ((zd != ze) & has).sum() / has.sum(), 3),
                     pctPointsUncovered=round(100 * ((zd < 0) & has).sum() / has.sum(), 3), pctPointsDecodedButNoExactFace=round(100 * ((zd >= 0) & ~has).sum() / len(Q), 3),
                     sliversExactLt0_01deg2=ex_sl, sliversDecodedLt0_01deg2=nsl, facesEmptyAfterSimplify=int(sum(1 for g in dg if g.is_empty)), sec=round(time.time() - t1, 1))
            if mode == "tziso": r["isoKeysNoCountry"] = sum(1 for k in keys if k[1] == "??"); r["tzIdsWithFace"] = len({k[0] for k in keys})
            else: r["tzIdsWithFace"] = len(keys)
            res[f"{mode}_tol{tol}"] = r; lg(f"{mode} tol {tol}: " + json.dumps({k: v for k, v in r.items() if k != "sectionsRawGz"}))
            if A.write_final and mode == "tziso" and tol == tols[0]:
                os.makedirs(A.write_final, exist_ok=True); out = os.path.join(A.write_final, "topology.bin")
                open(out + ".tmp", "wb").write(body); os.replace(out + ".tmp", out)
                open(out + ".sha256", "w").write(f"{sha(out)}  topology.bin\n"); res["final"] = dict(path=out, sha256=sha(out), bytes=len(body), gz=gz(body), tol=tol)
                js = dict(dataVersion=2026121201, toleranceDeg=tol, faces=len(keys), arcs=len(arcs), vertices=nv, bytes=len(body), gzBytes=gz(body), sha256=sha(out),
                          sections=secs, tzIdsWithoutFace=[t for t in tzt if tzi[t] not in {k[0] for k in keys}], sources=res["sources"] + [dict(file=os.path.basename(TZ), sha256=sha(TZ), url="https://github.com/evansiroky/timezone-boundary-builder/releases/download/2026f/timezones-with-oceans.geojson.zip", licence="ODbL")],
                          licences="tz ODbL; Natural Earth public domain", verify=r)
                json.dump(js, open(os.path.join(A.write_final, "topology.json"), "w"), indent=1)
    res["total_s"] = round(time.time() - T0, 1)
    json.dump(res, open(os.path.join(A.out, f"topology-{A.res}.json"), "w"), indent=1); lg("done " + str(res["total_s"]))
