"""Lab stage: map.bin (RWM1) = (a) unclipped tz fill + (b) land mask + (c) country border lines, plain layers, one file. Nothing published.
usage: map_pack.py --outdir D [--tol 0.2]"""
import argparse, gzip, json, os, struct, sys, zlib
import numpy as np, shapely
from shapely.geometry import Polygon, LineString
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import zones_build as B, map_layers as M
from topology_build import vi, zz, gz, sha, load_shp, NE, C
DV = 2026121201
def build(tol):
    tz = B.load_tz(M.TZLAND); tzt = sorted(tz, key=lambda t: t.encode()); tzi = {t: i for i, t in enumerate(tzt)}
    s1 = bytearray(); z = 0; nv1 = 0; body = bytearray()
    for t in tzt:
        ps = B.encode_zone(tz[t], tol)
        if not ps: continue
        z += 1; allv = np.concatenate([r for p in ps for r in p])
        body += struct.pack("<HHhhhh", tzi[t], len(ps), int(allv[:, 0].min()), int(allv[:, 1].min()), int(allv[:, 0].max()), int(allv[:, 1].max()))
        for rs in ps:
            vi(body, len(rs))
            for r in rs: M.put_ring(body, r); nv1 += len(r)
    vi(s1, z); s1 += body
    land = [g for _, g in load_shp(f"{NE}/ne_110m_land.zip")]
    s2, nv2 = M.polys_bytes(land, tol)
    bl = [g for _, g in load_shp(f"{NE}/ne_110m_admin_0_boundary_lines_land.zip")]
    s3, nv3 = M.lines_bytes(bl, tol)
    h = bytearray(b"RWM1" + struct.pack("<HIHH", 1, DV, int(round(tol * 100)), len(tzt)))
    for t in tzt: e = t.encode(); h.append(len(e)); h += e
    out = bytes(h) + b"".join(struct.pack("<I", len(s)) + bytes(s) for s in (s1, s2, s3))
    out += struct.pack("<I", zlib.crc32(out))
    return out, dict(tzIds=len(tzt), zones=z, tzVertices=nv1, landVertices=nv2, borderVertices=nv3, sections=dict(tz=(len(s1), gz(s1)), land=(len(s2), gz(s2)), borders=(len(s3), gz(s3))), tzt=tzt), tz

def decode_check(b, tz, tzt):
    assert zlib.crc32(b[:-4]) == struct.unpack_from("<I", b, len(b) - 4)[0]; assert b[:4] == b"RWM1"
    fmt, dv, tol, T = struct.unpack_from("<HIHH", b, 4); p = 14
    for _ in range(T): p += 1 + b[p]
    secs = []
    for _ in range(3):
        n, = struct.unpack_from("<I", b, p); secs.append(b[p + 4:p + 4 + n]); p += 4 + n
    assert p == len(b) - 4
    def rd(buf):
        pos = [0]
        def v():
            s = 0; zv = 0
            while True:
                c = buf[pos[0]]; pos[0] += 1; zv |= (c & 127) << s; s += 7
                if c < 128: return zv
        return v, pos
    def ring(v):
        n = v(); la = lo = 0; pts = []
        for _ in range(n):
            a = v(); la += (a >> 1) ^ -(a & 1); a = v(); lo += (a >> 1) ^ -(a & 1); pts.append((lo / 100, la / 100))
        return pts
    v, pos = rd(secs[0]); Z = v(); geoms = {}
    for _ in range(Z):
        ti, npl, *bb = struct.unpack_from("<HHhhhh", secs[0], pos[0]); pos[0] += 12; ps = []
        for _ in range(npl):
            rc = v(); rs = [ring(v) for _ in range(rc)]
            pg = Polygon(rs[0], rs[1:]); ps.append(pg if pg.is_valid else shapely.make_valid(pg))
        geoms[ti] = shapely.union_all(ps)
    v, pos = rd(secs[1]); npoly = v(); land = []
    for _ in range(npoly):
        rc = v(); rs = [ring(v) for _ in range(rc)]; pg = Polygon(rs[0], rs[1:]); land.append(pg if pg.is_valid else shapely.make_valid(pg))
    v, pos = rd(secs[2]); nl = v(); lines = [ring(v) for _ in range(nl)]
    return geoms, land, lines

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--outdir", required=True); a.add_argument("--tol", type=float, default=0.2); A = a.parse_args()
    os.makedirs(A.outdir, exist_ok=True)
    data, info, tz = build(A.tol); tzt = info.pop("tzt")
    geoms, land, lines = decode_check(data, tz, tzt)
    tzi = {t: i for i, t in enumerate(tzt)}
    rng = np.random.default_rng(13); L = shapely.union_all([g for _, g in load_shp(f"{NE}/ne_110m_land.zip")]); shapely.prepare(L); pts = []
    while sum(len(p) for p in pts) < 100000:
        la = np.degrees(np.arcsin(rng.uniform(-1, 1, 400000))); lo = rng.uniform(-180, 180, 400000); m = shapely.contains_xy(L, lo, la); pts.append(np.stack([la[m], lo[m]], 1))
    Q = np.concatenate(pts)[:100000]
    import topology_build as T
    ze = T.lookup([tz[t] for t in tzt], Q); zd = T.lookup([geoms.get(i) for i in range(len(tzt))], Q)
    has = ze >= 0
    ver = dict(crc="ok", landPolygonsDecoded=len(land), borderLinesDecoded=len(lines), tzZonesDecoded=len(geoms),
               landPts=100000, landPtsWithExactZone=int(has.sum()), pctUncovered=round(100 * ((zd < 0) & has).sum() / has.sum(), 3), pctMiszoned=round(100 * ((zd >= 0) & has & (zd != ze)).sum() / has.sum(), 3))
    out = os.path.join(A.outdir, "map.bin"); open(out + ".tmp", "wb").write(data); os.replace(out + ".tmp", out)
    h = sha(out); open(out + ".sha256", "w").write(f"{h}  map.bin\n")
    js = dict(dataVersion=DV, toleranceDeg=A.tol, bytes=len(data), gzBytes=gz(data), sha256=h, **info, verify=ver,
              sources=[dict(file="timezones.geojson.zip (land file, 2026f, pinned in SOURCES.lock)", sha256=sha(M.TZLAND), licence="ODbL"),
                       dict(file="ne_110m_land.zip", sha256=sha(f"{NE}/ne_110m_land.zip"), licence="public domain"),
                       dict(file="ne_110m_admin_0_boundary_lines_land.zip", sha256=sha(f"{NE}/ne_110m_admin_0_boundary_lines_land.zip"), licence="public domain")])
    json.dump(js, open(os.path.join(A.outdir, "map.json"), "w"), indent=1); print(json.dumps(js, indent=1))
