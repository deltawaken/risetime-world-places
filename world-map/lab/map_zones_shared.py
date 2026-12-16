"""Lab stage: zone layer (a) of map.bin simplified on SHARED ARCS (neighbours carry identical edges). Nothing published.
usage: map_zones_shared.py --work DIR [--tol 0.2] [--prec 1e-7]
Writes DIR/shared.pkl: dict(tzt, arcs0, keys, zonegeoms(list per tz index of Polygon|MultiPolygon|None), fallback ids)."""
import argparse, os, pickle, sys, time
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import LineString, Polygon
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import zones_build as B, topology_build as T
from topology_build import SEA
import map_layers as M

def partition(tz, tzi, prec, log):
    t0 = time.time()
    zl = shapely.set_precision(shapely.unary_union([shapely.boundary(g if g.is_valid else shapely.make_valid(g)) for g in tz.values()]), prec) if prec else shapely.unary_union([shapely.boundary(g) for g in tz.values()])
    log(f"  net noded t={time.time()-t0:.0f}s")
    faces = list(shapely.polygonize([zl]).geoms)
    rp = shapely.point_on_surface(np.array(faces, dtype=object))
    items = [(tzi[i], g) for i, g in tz.items()]
    tree = STRtree([g for _, g in items]); fi, gj = tree.query(rp, predicate="intersects")
    ftz = np.full(len(faces), -1)
    for a, b in sorted(zip(fi, gj), key=lambda t: (t[0], items[t[1]][0]), reverse=True): ftz[a] = items[b][0]   # lowest tz index wins
    keys = sorted({int(t) for t in ftz if t >= 0}); kid = {k: n for n, k in enumerate(keys)}
    fid = np.array([kid[int(t)] if t >= 0 else -1 for t in ftz])
    arcs = T.arcs_from_cells(faces, fid, log); log(f"  {len(faces)} cells, {len(keys)} faces, {len(arcs)} arcs t={time.time()-t0:.0f}s")
    return keys, arcs, faces, ftz

def rebuild(arcs, keys, tol, raw_faces=()):
    """simplify each arc once (endpoints kept), then per face assemble rings; returns list per face of geometry (floats, lon/lat)"""
    sa = []
    for c, l, r in arcs:
        c = np.asarray(c); keep = (l in raw_faces) or (r in raw_faces)   # arcs touching a face that would vanish stay unsimplified
        s = np.asarray(shapely.simplify(LineString(c), tol, preserve_topology=False).coords) if tol > 0 and len(c) > 2 and not keep else c
        sa.append((s, l, r))
    rings = T.rings_of(sa, len(keys)); out = []
    for rs in rings:
        g = None
        for ring in rs:
            pts = []
            for a, rv in ring:
                q = sa[a][0][::-1] if rv else sa[a][0]
                pts.extend(map(tuple, (q if not pts else q[1:])))
            if len(pts) < 4: continue
            p = Polygon(pts)
            if not p.is_valid: p = shapely.make_valid(p)
            g = p if g is None else shapely.symmetric_difference(g, p)
        out.append(g if g is not None and not g.is_empty else None)
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--tol", type=float, default=0.2); ap.add_argument("--prec", type=float, default=1e-7); A = ap.parse_args()
    os.makedirs(A.work, exist_ok=True); lg = lambda s: print(s, flush=True)
    tz = B.load_tz(M.TZLAND); tzt = sorted(tz, key=lambda t: t.encode()); tzi = {t: i for i, t in enumerate(tzt)}
    keys, arcs, faces, ftz = partition(tz, tzi, A.prec, lg)
    pickle.dump(dict(tzt=tzt, keys=keys, arcs=arcs), open(os.path.join(A.work, "partition.pkl"), "wb"))
    lg("zones with no face: " + str([tzt[k] for k in range(len(tzt)) if k not in set(keys)]))
