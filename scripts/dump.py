#!/usr/bin/env python3
"""Dump a world-places dataset as TSV, one place per line, for reading by eye or with grep/awk.

Usage: dump.py [--data DIR] [--langs ar,ja,...] [--grep TEXT] [--cc CC] [--near LAT,LON[,KM]] [--limit N] [--regions]
Columns: row, gid, lat, lon, cc, tz, rank(class.pop), region (int name, empty = none), int name, then one column per requested language
(an empty cell = inherits: region -> base language -> international).
Standard library only; the format is FORMAT.md schema 1.1.
--regions prints the region table instead (index, gid, lat, lon, cc, country int name, region int name, places, then --langs columns:
the region name in each language, resolved lang-region, lang, int)."""
import argparse, json, os, struct, sys, zlib, math

def rd_varint(b, p):
    v = s = 0
    while True:
        c = b[p]; p += 1; v |= (c & 0x7F) << s; s += 7
        if c < 0x80: return v, p
def unzz(v): return (v >> 1) ^ -(v & 1)

def load(data):
    b = open(os.path.join(data, "places.bin"), "rb").read()
    assert b[:4] == b"RWP1" and zlib.crc32(b[:-4]) & 0xFFFFFFFF == struct.unpack_from("<I", b, len(b) - 4)[0], "bad places.bin"
    fv, dv, N = struct.unpack_from("<HII", b, 4); p = 14
    tzc, = struct.unpack_from("<H", b, p); p += 2; tzt = []
    for _ in range(tzc):
        n = b[p]; tzt.append(b[p + 1:p + 1 + n].decode("ascii")); p += 1 + n
    ccn, = struct.unpack_from("<H", b, p); p += 2
    cct = [b[p + 2 * i:p + 2 * i + 2].decode("ascii") for i in range(ccn)]; p += 2 * ccn
    def section(p):
        n, = struct.unpack_from("<I", b, p); return b[p + 4:p + 4 + n], p + 4 + n
    cs, p = section(p); tzs, p = section(p); ccs, p = section(p); rks, p = section(p)
    tz = struct.unpack(f"<{N}H", tzs); cc = list(ccs); rk = list(rks)
    lat = [0] * N; lon = [0] * N; q = pa = po = 0
    for i in range(N):
        v, q = rd_varint(cs, q); w, q = rd_varint(cs, q); pa += unzz(v); po += unzz(w); lat[i] = pa; lon[i] = po
    ib = open(os.path.join(data, "ids.bin"), "rb").read()
    ids = struct.unpack_from(f"<{N}I", ib, 14) if ib[:4] == b"RWI1" else [0] * N
    def names(L):
        pth = os.path.join(data, f"names-{L}.txt")
        if not os.path.exists(pth): sys.exit(f"no names-{L}.txt (languages: see MANIFEST.json)")
        with open(pth, encoding="utf-8", newline="") as f: ls = f.read().split("\n")[1:-1]
        assert len(ls) == N, f"names-{L}.txt has {len(ls)} lines, expected {N}"
        return ls
    def region_table():
        """None when the dataset has no regions.bin (schema 1.0)."""
        pth = os.path.join(data, "regions.bin")
        if not os.path.exists(pth): return None
        rb = open(pth, "rb").read()
        assert rb[:4] == b"RWR1" and zlib.crc32(rb[:-4]) & 0xFFFFFFFF == struct.unpack_from("<I", rb, len(rb) - 4)[0], "bad regions.bin"
        _, _, R, n2 = struct.unpack_from("<HIII", rb, 4); assert n2 == N
        tab = [struct.unpack_from("<BIhh", rb, 18 + 9 * i) for i in range(R)]
        return tab, struct.unpack_from(f"<{N}H", rb, 18 + 9 * R)
    def kind_names(kind, L):
        pth = os.path.join(data, f"names-{kind}-{L}.txt")
        if not os.path.exists(pth): return None
        with open(pth, encoding="utf-8", newline="") as f: return f.read().split("\n")[1:-1]
    return dict(N=N, dv=dv, region_table=region_table, kind_names=kind_names, tzt=tzt, cct=cct, tz=tz, cc=cc, rk=rk, lat=lat, lon=lon, ids=ids, names=names)

def resolve(D, kind, L, n):
    """Name chain lang-region, lang, int for the n entries of a regions / countries table."""
    chain = [L] if "-" not in L else [L, L.split("-")[0]]
    cols = [D["kind_names"](kind, c) for c in chain] + [D["kind_names"](kind, "int")]
    return [next((c[i] for c in cols if c and c[i]), "") for i in range(n)]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
    ap.add_argument("--langs", default=""); ap.add_argument("--grep"); ap.add_argument("--cc"); ap.add_argument("--near")
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--regions", action="store_true"); a = ap.parse_args()
    D = load(a.data); intl = D["names"]("int"); langs = [l for l in a.langs.split(",") if l]
    if a.regions:
        rt = D["region_table"]()
        if rt is None: sys.exit("no regions.bin (schema 1.0 dataset)")
        tab, idx = rt; R = len(tab); cnt = [0] * R
        for v in idx:
            if v != 0xFFFF: cnt[v] += 1
        rint = resolve(D, "regions", "int", R); cint = resolve(D, "countries", "int", len(D["cct"])); rl = {L: resolve(D, "regions", L, R) for L in langs}
        print("\t".join(["idx", "gid", "lat", "lon", "cc", "country", "region", "places"] + langs)); out = 0
        for i, (c, g, la, lo) in enumerate(tab):
            cc2 = D["cct"][c]
            if a.cc and cc2 != a.cc.upper(): continue
            row = [str(i), str(g), f"{la / 100:.2f}", f"{lo / 100:.2f}", cc2, cint[c], rint[i], str(cnt[i])] + [rl[L][i] for L in langs]
            if a.grep and not any(a.grep.casefold() in x.casefold() for x in row[5:]): continue
            print("\t".join(row)); out += 1
            if a.limit and out >= a.limit: break
        print(f"# {out} regions of {R} (data version {D['dv']})", file=sys.stderr); return
    cols = {L: D["names"](L) for L in langs}
    rt = D["region_table"](); rn = resolve(D, "regions", "int", len(rt[0])) if rt else None
    near = None
    if a.near:
        parts = [float(x) for x in a.near.split(",")]; near = (parts[0], parts[1], parts[2] if len(parts) > 2 else 50.0)
    print("\t".join(["row", "gid", "lat", "lon", "cc", "tz", "rank", "region", "int"] + langs))
    out = 0; g = a.grep.casefold() if a.grep else None
    for i in range(D["N"]):
        la, lo = D["lat"][i] / 100, D["lon"][i] / 100
        if a.cc and D["cct"][D["cc"][i]] != a.cc.upper(): continue
        if near:
            d = 2 * 6371 * math.asin(math.sqrt(math.sin(math.radians(la - near[0]) / 2) ** 2 + math.cos(math.radians(la)) * math.cos(math.radians(near[0])) * math.sin(math.radians(lo - near[1]) / 2) ** 2))
            if d > near[2]: continue
        row = [str(i), str(D["ids"][i]), f"{la:.2f}", f"{lo:.2f}", D["cct"][D["cc"][i]], D["tzt"][D["tz"][i]], f"{D['rk'][i] >> 2}.{D['rk'][i] & 3}",
               rn[rt[1][i]] if rt and rt[1][i] != 0xFFFF else "", intl[i]] + [cols[L][i] for L in langs]
        if g and not any(g in c.casefold() for c in row[7:]): continue
        print("\t".join(row)); out += 1
        if a.limit and out >= a.limit: break
    print(f"# {out} rows of {D['N']} (data version {D['dv']})", file=sys.stderr)

if __name__ == "__main__": main()
