"""Lab stage: sizes of the map layers (a) unclipped tz fill, (b) land mask, (c) country border lines, plain vs shared-arc topology. Nothing published.
usage: map_layers.py --out DIR [--tols 0.2] [--write-map DIR2]"""
import argparse, gzip, json, os, struct, sys, time, zipfile, zlib, io
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import shape, LineString
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import zones_build as B, topology_build as T
from topology_build import vi, zz, gz, sha, load_shp, snap, SEA, NE, C, GRID
TZLAND = C + "/timezones.geojson.zip"

def grid_line(c, scale=100, closed=False):
    q = np.rint(np.asarray(c)[:, ::-1] * scale).astype(np.int64)
    if closed and len(q) > 1: q = q[:-1]
    k = np.ones(len(q), bool); k[1:] = (np.diff(q, axis=0) != 0).any(1)
    return q[k]
def put_ring(o, q):
    vi(o, len(q)); d = np.diff(q, axis=0, prepend=np.zeros((1, 2), np.int64))
    for v in d.ravel(): vi(o, zz(int(v)))
def polys_bytes(geoms, tol):
    """list of (Multi)Polygon -> bytes; varint counts; returns (bytes, vertices)"""
    o = bytearray(); nv = 0; pl = []
    for g in geoms:
        s = g.simplify(tol, preserve_topology=True) if tol > 0 else g
        for p in B.polys(s):
            rs = [grid_line(p.exterior.coords, closed=True)] + [grid_line(h.coords, closed=True) for h in p.interiors]
            rs = [r for r in rs if len(r) >= 3]
            if rs: pl.append(rs)
    vi(o, len(pl))
    for rs in pl:
        vi(o, len(rs))
        for r in rs: put_ring(o, r); nv += len(r)
    return bytes(o), nv
def lines_bytes(geoms, tol):
    o = bytearray(); nv = 0; ls = []
    for g in geoms:
        for l in (g.geoms if g.geom_type == "MultiLineString" else [g]):
            s = l.simplify(tol, preserve_topology=False) if tol > 0 else l
            q = grid_line(s.coords)
            if len(q) >= 2: ls.append(q)
    vi(o, len(ls))
    for q in ls: put_ring(o, q); nv += len(q)
    return bytes(o), nv
def rec(b, nv): return dict(vertices=nv, rawBytes=len(b), gz=gz(b))

def net(zones, tzi, border, log):
    """-> keys, arcs0 [(coords,L,R)], border runs [coords] not shared with a zone arc, shared segment count, total border segments"""
    t0 = time.time()
    zg = [(tzi[i], snap(g)) for i, g in zones.items()]
    zl = shapely.set_precision(shapely.unary_union([shapely.boundary(g) for _, g in zg]), GRID); log(f"  zone net noded t={time.time()-t0:.0f}s")
    faces = list(shapely.polygonize([zl]).geoms)
    rp = shapely.point_on_surface(np.array(faces, dtype=object))
    zt = STRtree([g for _, g in zg]); zi, zj = zt.query(rp, predicate="intersects")
    ztz = np.full(len(faces), -1)
    for a, b in sorted(zip(zi, zj), key=lambda t: (t[0], zg[t[1]][0]), reverse=True): ztz[a] = zg[b][0]
    keys = sorted({int(t) for t in ztz if t >= 0}); kid = {k: n for n, k in enumerate(keys)}
    fid = np.array([kid[int(t)] if t >= 0 else -1 for t in ztz])
    arcs = T.arcs_from_cells(faces, fid, log); log(f"  {len(keys)} faces, {len(arcs)} arcs t={time.time()-t0:.0f}s")
    Z = set()
    for q, l, r in arcs:
        for u, v in zip(map(tuple, q[:-1]), map(tuple, q[1:])): Z.add((u, v) if u < v else (v, u))
    runs = []; shared = 0; tot = 0
    for g in border:
        for ln in (g.geoms if g.geom_type == "MultiLineString" else [g]):
            sg = shapely.set_precision(ln, GRID)
            for l2 in (sg.geoms if sg.geom_type == "MultiLineString" else [sg]):
                c = [tuple(x) for x in np.asarray(l2.coords)]; cur = [c[0]] if c else []
                for u, v in zip(c[:-1], c[1:]):
                    tot += 1
                    if ((u, v) if u < v else (v, u)) in Z:
                        shared += 1
                        if len(cur) > 1: runs.append(np.array(cur))
                        cur = [v]
                    else: cur.append(v)
                if len(cur) > 1: runs.append(np.array(cur))
    return keys, arcs, runs, shared, tot

def topo_size(keys, arcs0, runs, tol, tzbytes):
    arcs = []
    for c, l, r in arcs0:
        s = np.asarray(shapely.simplify(LineString(c), tol, preserve_topology=False).coords) if tol > 0 else c
        arcs.append((grid_line(s), l, r))
    o = bytearray(); nv = 0
    for q, *_ in arcs: put_ring(o, q); nv += len(q)
    sides = b"".join(struct.pack("<HH", l if l != SEA else SEA, r if r != SEA else SEA) for _, l, r in arcs)
    rings = T.rings_of(arcs, len(keys)); ro = bytearray()
    for rs in rings:
        vi(ro, len(rs))
        for ring in rs:
            vi(ro, len(ring))
            for a, rv in ring: vi(ro, (a << 1) | rv)
    faces = b"".join(struct.pack("<H", k) for k in keys)
    bo = bytearray(); bnv = 0
    for c in runs:
        s = np.asarray(shapely.simplify(LineString(c), tol, preserve_topology=False).coords) if tol > 0 else c
        q = grid_line(s)
        if len(q) >= 2: put_ring(bo, q); bnv += len(q)
    base = bytes(o) + sides + bytes(ro) + faces + tzbytes
    return dict(faces=len(keys), arcs=len(arcs), vertices=nv, coordsGz=gz(o), sidesGz=gz(sides), ringsGz=gz(ro), facesGz=gz(faces), tzTableGz=gz(tzbytes), totalGzA=gz(base), totalRawA=len(base),
                borderOnlyRuns=len(runs), borderOnlyVertices=bnv, borderOnlyGz=gz(bo), totalGzAplusC=gz(base + bytes(bo)))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--tols", default="0.2"); A = ap.parse_args()
    os.makedirs(A.out, exist_ok=True); lg = lambda s: print(s, flush=True); T0 = time.time(); tols = [float(x) for x in A.tols.split(",")]
    res = {}
    # (b),(c) at 110 and 50
    for rs in ("110", "50"):
        land = [g for _, g in load_shp(f"{NE}/ne_{rs}m_land.zip")]
        bl = [g for _, g in load_shp(f"{NE}/ne_{rs}m_admin_0_boundary_lines_land.zip")]
        for tol in [0.0] + tols:
            res[f"b_land_{rs}m_tol{tol}"] = rec(*polys_bytes(land, tol)); res[f"c_borders_{rs}m_tol{tol}"] = rec(*lines_bytes(bl, tol))
        res[f"sources_{rs}"] = [dict(file=f, sha256=sha(f"{NE}/{f}")) for f in (f"ne_{rs}m_land.zip", f"ne_{rs}m_admin_0_boundary_lines_land.zip")]
    lg("layers b,c done"); lg(json.dumps(res)[:1500])
    # (a) unclipped land-only tz
    tz = B.load_tz(TZLAND); tzt = sorted(tz, key=lambda t: t.encode()); tzi = {t: i for i, t in enumerate(tzt)}
    tzbytes = b"".join(bytes([len(t.encode())]) + t.encode() for t in tzt)
    res["a_tz_ids"] = len(tzt); res["a_tz_table_gz"] = gz(tzbytes)
    for tol in [0.0] + tols:
        o = bytearray(); nv = 0
        for t in tzt:
            ps = B.encode_zone(tz[t], tol)
            if not ps: continue
            allv = np.concatenate([r for p in ps for r in p]); o += struct.pack("<HHhhhh", tzi[t], len(ps), int(allv[:, 0].min()), int(allv[:, 1].min()), int(allv[:, 0].max()), int(allv[:, 1].max()))
            for rs in ps:
                vi(o, len(rs))
                for r in rs: put_ring(o, r); nv += len(r)
        res[f"a_tzfill_landfile_tol{tol}"] = dict(vertices=nv, rawBytes=len(o), gz=gz(o), gzWithTable=gz(bytes(o) + tzbytes))
    lg("layer a done " + json.dumps({k: v for k, v in res.items() if k.startswith("a_")}))
    # topology of (a) and (a)+(c) at 110m
    bl110 = [g for _, g in load_shp(f"{NE}/ne_110m_admin_0_boundary_lines_land.zip")]
    keys, arcs0, runs, shared, tot = net(tz, tzi, bl110, lg)
    res["border_segments_total_snapped"] = tot; res["border_segments_shared_with_zone_arcs"] = shared
    for tol in tols:
        r = topo_size(keys, arcs0, runs, tol, tzbytes); res[f"topo_tol{tol}"] = r; lg(f"topo {tol}: {r}")
    res["total_s"] = round(time.time() - T0, 1)
    json.dump(res, open(os.path.join(A.out, "layers.json"), "w"), indent=1); lg("done")
