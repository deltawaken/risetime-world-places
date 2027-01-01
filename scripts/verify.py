"""Checks the generated files against FORMAT.md, reads them back like a reader, runs the nearest-place query against brute force,
and (unless --no-rebuild) rebuilds from the same inputs into a temp dir and requires byte-identical outputs.
Usage: verify.py [--out DIR] [--work DIR] [--inputs DIR] [--no-rebuild]"""
import argparse, csv, hashlib, json, math, os, random, shutil, struct, sys, tempfile, time, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--out", default=os.path.join(ROOT, "data")); ap.add_argument("--work", default=os.path.join(ROOT, "work"))
ap.add_argument("--inputs", default=os.environ.get("WORLD_PLACES_INPUTS", os.path.join(ROOT, "inputs"))); ap.add_argument("--no-rebuild", action="store_true")
ap.add_argument("--names-override", action="append", help="the same override files the build used (default names/places.tsv.gz + names/admin.tsv.gz); the rebuild must get them to be byte-identical")
A = ap.parse_args(); OUT = A.out
R = 6371.0088
SUPPORTED_MAJOR = 1
fails = []
def check(c, m):
    if not c: fails.append(m); print("FAIL", m)

def rd_varint(b, p):
    s = 0; r = 0
    while True:
        x = b[p]; p += 1; r |= (x & 0x7F) << s; s += 7
        if x < 0x80: return r, p
def unzz(v): return (v >> 1) ^ -(v & 1)

man_pre = json.load(open(os.path.join(OUT, "MANIFEST.json")))
t0 = time.time()
b = open(os.path.join(OUT, "places.bin"), "rb").read()
check(zlib.crc32(b[:-4]) & 0xFFFFFFFF == struct.unpack_from("<I", b, len(b) - 4)[0], "crc32")
check(b[:4] == b"RWP1", "magic")
fv, dv, N = struct.unpack_from("<HII", b, 4); p = 14
check(fv == SUPPORTED_MAJOR, "formatVersion (unknown schema major => a reader refuses)")
tzc, = struct.unpack_from("<H", b, p); p += 2; tzt = []
for _ in range(tzc):
    n = b[p]; tzt.append(b[p + 1:p + 1 + n].decode("ascii")); p += 1 + n
ccn, = struct.unpack_from("<H", b, p); p += 2
cct = [b[p + 2 * i:p + 2 * i + 2].decode("ascii") for i in range(ccn)]; p += 2 * ccn
check(tzt == sorted(tzt) and cct == sorted(cct), "tables sorted")
def section():
    global p
    n, = struct.unpack_from("<I", b, p); s = b[p + 4:p + 4 + n]; p += 4 + n; return s
cs = section(); tz = np.frombuffer(section(), "<u2"); cc = np.frombuffer(section(), "u1"); rk = np.frombuffer(section(), "u1")
check(p + 4 == len(b), "trailing bytes")
check(len(tz) == len(cc) == len(rk) == N, "column lengths")
lat = np.empty(N, np.int64); lon = np.empty(N, np.int64); q = 0; pa = po = 0
for i in range(N):
    v, q = rd_varint(cs, q); w, q = rd_varint(cs, q); pa += unzz(v); po += unzz(w); lat[i] = pa; lon[i] = po
check(q == len(cs), "coords fully consumed")
t_dec = time.time() - t0
print("decode places.bin s", round(t_dec, 2), "N", N)
# names files (the language set is open: read from the manifest, "en" always present)
LANGS = sorted(json.load(open(os.path.join(OUT, "MANIFEST.json")))["languages"]); check("en" in LANGS, "en present")
for L, v in json.load(open(os.path.join(OUT, "MANIFEST.json")))["languages"].items():
    if "base" in v: check(v["base"] in LANGS and "-" not in v["base"], f"region file {L} has its base {v['base']}")
for nm in ["names-int.txt"] + [f"names-{L}.txt" for L in LANGS]:
    L = nm[6:-4]
    with open(os.path.join(OUT, nm), encoding="utf-8", newline="") as f: txt = f.read()
    ls = txt.split("\n"); check(ls[-1] == "", nm + " final newline"); ls = ls[:-1]
    check(ls[0] == f"#RWP1 {L} {dv} {N}", nm + " header " + ls[0])
    check(len(ls) - 1 == N, f"{nm} lines {len(ls)-1} != {N}")
    if L == "int": intl = ls[1:]; check(all(intl), "int names never empty")
# order check
cell = ((lat // 100) + 90) * 360 + ((lon // 100) + 180)
check((np.diff(cell) >= 0).all(), "cell order")
check(lat.min() >= -9000 and lat.max() <= 9000 and lon.min() >= -18000 and lon.max() < 18000, "ranges")
# compare ALL places with the build's reference table (work/kept.csv: row, gid, cc, tz, lat100, lon100, rank, name)
ref = list(csv.DictReader(open(os.path.join(A.work, "kept.csv"), encoding="utf-8", newline="")))
check(len(ref) == N, "reference rows")
bad = 0
for i, r in enumerate(ref):
    if not (int(r["lat100"]) == lat[i] and int(r["lon100"]) == lon[i] and r["cc"] == cct[cc[i]] and r["tz"] == tzt[tz[i]]
            and int(r["rank"]) == rk[i] and r["name"] == intl[i]): bad += 1
check(bad == 0, f"{bad} places differ from the reference (lat/lon/cc/tz/rank/name)")
ib = open(os.path.join(OUT, "ids.bin"), "rb").read()
check(ib[:4] == b"RWI1" and struct.unpack_from("<HII", ib, 4) == (1, dv, N), "ids.bin header")
check(len(ib) == 14 + 4 * N + 4 and zlib.crc32(ib[:-4]) & 0xFFFFFFFF == struct.unpack_from("<I", ib, len(ib) - 4)[0], "ids.bin length/crc")
ids = struct.unpack_from(f"<{N}I", ib, 14)
check(len(set(ids)) == N, "ids.bin ids unique")
check(all(int(r["gid"]) == ids[i] for i, r in enumerate(ref)), "ids.bin ids match the reference table (same order as places.bin)")
# regions.bin (schema 1.1) and the regions / countries names files
rbin = open(os.path.join(OUT, "regions.bin"), "rb").read()
check(rbin[:4] == b"RWR1" and struct.unpack_from("<HIII", rbin, 4) == (1, dv, struct.unpack_from("<I", rbin, 10)[0], N), "regions.bin header")
RN = struct.unpack_from("<I", rbin, 10)[0]
check(len(rbin) == 18 + 9 * RN + 2 * N + 4 and zlib.crc32(rbin[:-4]) & 0xFFFFFFFF == struct.unpack_from("<I", rbin, len(rbin) - 4)[0], "regions.bin length/crc")
rtab = [struct.unpack_from("<BIhh", rbin, 18 + 9 * i) for i in range(RN)]
ridx = np.frombuffer(rbin, "<u2", N, 18 + 9 * RN)
check(all(t[0] < ccn for t in rtab) and [t[0] for t in rtab] == sorted(t[0] for t in rtab), "regions: cc index valid and table sorted by country")
check(len({t[1] for t in rtab}) == RN, "regions: GeoNames ids unique")
check(all(-9000 <= t[2] <= 9000 and -18000 <= t[3] < 18000 for t in rtab), "regions: coordinate ranges")
has = ridx != 0xFFFF
check(bool(((ridx < RN) | ~has).all()), "regions: every index < R or 0xFFFF")
rcc = np.array([t[0] for t in rtab] or [0], "u1")
cc_mismatch = int((rcc[np.minimum(ridx, max(RN - 1, 0))][has] != cc[has]).sum())
check(cc_mismatch == 0, f"regions: {cc_mismatch} places whose country differs from the country of their region")
check(len(np.unique(ridx[has])) == RN, "regions: every listed region owns at least one place")
for kind, cnt in (("regions", RN), ("countries", ccn)):
    check(man_pre[kind]["count"] == cnt, f"manifest {kind} count")
    for L in ["int"] + sorted(man_pre[kind]["languages"]):
        nm = f"names-{kind}-{L}.txt"
        with open(os.path.join(OUT, nm), encoding="utf-8", newline="") as f: ls = f.read().split("\n")
        check(ls[-1] == "" and ls[0] == f"#RWP1 {L} {dv} {cnt}" and len(ls) - 2 == cnt, nm + " header / line count")
        if L == "int": check(all(ls[1:-1]), nm + " never empty")
        elif "base" in man_pre[kind]["languages"][L]: check(man_pre[kind]["languages"][L]["base"] in man_pre[kind]["languages"], nm + " base ships")
check(man_pre["regions"]["placesWithRegion"] == int(has.sum()), "manifest placesWithRegion")
print("regions", RN, "| places with a region", int(has.sum()), "of", N, "| country mismatches", cc_mismatch)
print("all places compared with reference:", N - bad, "/", N, "| tz used", len(tzt), "| cc used", len(cct))
# second level and ISO codes (schema 1.2)
import subdivisions as S
def lines_k(nm, head, cnt):
    with open(os.path.join(OUT, nm), encoding="utf-8", newline="") as f: ls = f.read().split("\n")
    check(ls[-1] == "" and ls[0] == f"#RWP1 {head} {dv} {cnt}" and len(ls) - 2 == cnt, nm + " header / line count")
    return ls[1:-1]
b2 = open(os.path.join(OUT, "regions2.bin"), "rb").read()
check(b2[:4] == b"RWR2" and struct.unpack_from("<HI", b2, 4) == (1, dv), "regions2.bin header")
R2, N2, M2 = struct.unpack_from("<III", b2, 10)
check(N2 == N and zlib.crc32(b2[:-4]) & 0xFFFFFFFF == struct.unpack_from("<I", b2, len(b2) - 4)[0], "regions2.bin count/crc")
t2 = [struct.unpack_from("<BIhh", b2, 22 + 9 * i) for i in range(R2)]
L2, = struct.unpack_from("<I", b2, 22 + 9 * R2); check(len(b2) == 22 + 9 * R2 + 4 + L2 + 4, "regions2.bin length")
s2 = b2[26 + 9 * R2:26 + 9 * R2 + L2]; q = 0; i = 0; idx2 = {}
for k in range(M2):
    d, q = rd_varint(s2, q); r, q = rd_varint(s2, q); check(k == 0 or d > 0, "regions2: places strictly ascending"); i += d; idx2[i] = r
check(q == L2 and len(idx2) == M2 and all(p_ < N and r < R2 for p_, r in idx2.items()), "regions2: index fully consumed and in range")
check(len({t[1] for t in t2}) == R2 and len(set(idx2.values())) == R2, "regions2: ids unique, every entity owns a place")
check([t[0] for t in t2] == sorted(t[0] for t in t2), "regions2: table sorted by country")
check(all(cc[p_] == t2[r][0] and cct[t2[r][0]] in S.ADM2_COUNTRIES for p_, r in idx2.items()), "regions2: country of the place")
sd = S.Subdivisions()
for kind, tab in (("regions", rtab), ("regions2", t2)):
    codes = lines_k(f"codes-{kind}.txt", "codes", len(tab))
    have = [c for c in codes if c]
    check(len(have) == len(set(have)), f"codes {kind}: unique")
    check(all(not c or (c in sd.regular and c[:3] == cct[t[0]] + "-") for c, t in zip(codes, tab)), f"codes {kind}: regular ISO 3166-2 code of the country")
    check(man_pre[kind]["codes"] == len(have), f"manifest {kind} codes")
    print("codes", kind, len(have), "of", len(tab))
check(man_pre["regions2"]["count"] == R2 and man_pre["regions2"]["placesWithRegion"] == M2, "manifest regions2 counts")
# a code must carry the name of the entity it is put on (CLDR English against the international / en name), else be listed with a reason
exceptions = S.load_exceptions(); used = set()
for kind, tab in (("regions", rtab), ("regions2", t2)):
    codes = lines_k(f"codes-{kind}.txt", "codes", len(tab))
    intl_k = lines_k(f"names-{kind}-int.txt", "int", len(tab)); en_k = lines_k(f"names-{kind}-en.txt", "en", len(tab))
    names = [[intl_k[i], en_k[i] or intl_k[i]] for i in range(len(tab))]
    for i, c, en, n, other in S.code_name_disagreements(sd, codes, [cct[t[0]] for t in tab], names):
        key = (c, en, names[i][1]); used.add(key)
        check(key in exceptions, f"{c} is on {names[i][1]!r} but CLDR calls it {en!r}" + (f" (the name of {', '.join(other)})" if other else "")
              + ": check the code, then list it in names/code-name-exceptions.tsv")
print("code / name exceptions used", len(used), "of", len(exceptions))
for k in sorted(set(exceptions) - used): print("WARNING exception no longer needed:", *k)
for L in ["int"] + sorted(man_pre["regions2"]["languages"]):
    ls = lines_k(f"names-regions2-{L}.txt", L, R2)
    if L == "int": check(all(ls), "names-regions2-int never empty")
    for g_, n_ in zip((t[1] for t in t2), ls):
        cc_ = cct[next(t[0] for t in t2 if t[1] == g_)]
        if cc_ in ("ES", "IT"): check(not any(ch in n_ for ch in "¹²³") and not n_.casefold().startswith(("provincia ", "provincia de", "province ", "provinz ")), f"names-regions2-{L}: administrative word or mark in {n_!r}")
print("second level", R2, "| places", M2)
# manifest
man = json.load(open(os.path.join(OUT, "MANIFEST.json")))
check(man["dataVersion"] == dv and man["count"] == N, "manifest version/count")
for k, v in man["files"].items():
    check(hashlib.sha256(open(os.path.join(OUT, k), "rb").read()).hexdigest() == v["sha256"], "manifest sha256 " + k)
# corrections.tsv: every correction must show in the output (places, regions, countries); a blank cell is fine only when the name equals what a reader shows without the file
import build as BC
corr = BC.load_corrections(BC.CORRECTIONS); man_in = man.get("inputs", {})
check((BC.corrections_entry(BC.CORRECTIONS) or None) == man_in.get("corrections"), "manifest inputs.corrections matches corrections.tsv")
rgids = [t[1] for t in rtab]
try: cg = [BC.read_country_info(os.path.join(A.inputs, "countryInfo.txt")).get(c, (c, 0))[1] for c in cct]
except OSError: cg = []
_lines = {}
def lines_of(nm):
    if nm not in _lines:
        with open(os.path.join(OUT, nm), encoding="utf-8", newline="") as fh: _lines[nm] = fh.read().split("\n")[1:-1]
    return _lines[nm]
rows_of = {kind: {g: i for i, g in enumerate(idl) if g} for kind, idl in (("places", list(ids)), ("regions", rgids), ("countries", cg), ("regions2", [t[1] for t in t2]))}
def shown(kind, g, L):
    """What a reader gets for (g, L): the language file, else the base file of a regional code, else int."""
    i = rows_of[kind][g]; pre = "names-" if kind == "places" else f"names-{kind}-"
    for code in (L, L.split("-")[0] if BC.region_base(L) else None, "int"):
        if code is None: continue
        fn = f"{pre}{code}.txt"
        if os.path.exists(os.path.join(OUT, fn)):
            v = lines_of(fn)[i]
            if v: return v
    return ""
ncorr = 0
for g, L, n in corr:
    kind = next((k for k, m in rows_of.items() if g in m), None)
    if kind is None: continue
    got = shown(kind, g, L) if L != "int" else lines_of({"places": "names-int.txt"}.get(kind, f"names-{kind}-int.txt"))[rows_of[kind][g]]
    check(got == n, f"corrections.tsv: {g} {L} shows {got!r}, expected {n!r}"); ncorr += 1
print("corrections checked:", ncorr, "of", len(corr))
# grid index + nearest
cellStart = np.zeros(65161, np.int64); np.add.at(cellStart, cell + 1, 1); cellStart = np.cumsum(cellStart)
print("grid cells non-empty", int((np.diff(cellStart) > 0).sum()))
latd = lat / 100.0; lond = lon / 100.0
def hav(la1, lo1, la2, lo2):
    a = np.radians; dl = a(la2 - la1); do = a(lo2 - lo1)
    h = np.sin(dl / 2) ** 2 + np.cos(a(la1)) * np.cos(a(la2)) * np.sin(do / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(np.minimum(1, h)))
def hv(la1, lo1, la2, lo2):
    r = math.radians; dl = r(la2 - la1); do = r(lo2 - lo1)
    h = math.sin(dl / 2) ** 2 + math.cos(r(la1)) * math.cos(r(la2)) * math.sin(do / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))
def rect_min(la, lo, r0, c0):
    """Exact min distance (km) from point to cell [lat0,lat0+1]x[lon0,lon0+1]."""
    lat0 = r0 - 90; lat1 = min(lat0 + 1, 90); lon0 = c0 - 180; lon1 = lon0 + 1
    dl = (lo - lon0 + 180) % 360 - 180  # offset from west edge, in (-180,180]
    if 0 <= dl <= 1:  # inside lon span
        if la < lat0: return (lat0 - la) * math.pi / 180 * R
        if la > lat1: return (la - lat1) * math.pi / 180 * R
        return 0.0
    # nearest meridian edge
    dw = abs(dl); de = abs(dl - 1); dw = min(dw, 360 - dw); de = min(de, 360 - de)
    if dw <= de: elon, d = lon0, dw
    else: elon, d = lon1, de
    best = min(hv(la, lo, lat0, elon), hv(la, lo, lat1, elon))
    if d < 90:
        sphi = math.radians(la)
        # foot of perpendicular on the meridian
        phif = math.degrees(math.atan2(math.tan(sphi), math.cos(math.radians(d))))
        if lat0 <= phif <= lat1:
            best = min(best, math.asin(min(1.0, math.cos(sphi) * math.sin(math.radians(d)))) * R)
    return best
def nearest(la, lo):
    if lo >= 180: lo -= 360
    r = int(math.floor(la)) + 90; c = int(math.floor(lo)) + 180
    best = 1e18; bi = -1; cells = 0
    for k in range(0, 181):
        ringmin = 1e18
        rr = set()
        for dr in range(-k, k + 1):
            rw = r + dr
            if rw < 0 or rw > 180: continue
            if abs(dr) == k: cols = range(-k, k + 1)
            else: cols = (-k, k) if k else (0,)
            for dc in cols: rr.add((rw, (c + dc) % 360))
        for rw, cl in rr:
            cid = rw * 360 + cl; s, e = cellStart[cid], cellStart[cid + 1]
            d = rect_min(la, lo, rw, cl)
            ringmin = min(ringmin, d)
            if e == s or d > best: continue
            cells += 1
            ds = hav(la, lo, latd[s:e], lond[s:e]); j = int(np.argmin(ds))
            if ds[j] < best: best = float(ds[j]); bi = s + j
        if ringmin > best: break
    return bi, best
t1 = time.time(); rnd = random.Random(7); pts = []
for _ in range(700):
    j = rnd.randrange(N); pts.append((max(-90, min(90, latd[j] + rnd.uniform(-2, 2))), lond[j] + rnd.uniform(-2, 2)))
for _ in range(300): pts.append((math.degrees(math.asin(rnd.uniform(-1, 1))), rnd.uniform(-180, 180)))
pts = [(la, ((lo + 180) % 360) - 180) for la, lo in pts]
tq = 0; mism = 0; worst = 0
for la, lo in pts:
    s0 = time.time(); bi, bd = nearest(la, lo); tq += time.time() - s0
    bf = hav(la, lo, latd, lond); j = int(np.argmin(bf))
    if abs(bf[j] - bd) > 1e-6: mism += 1; print("MISMATCH", la, lo, bd, bf[j], bi, j)
    worst = max(worst, bd)
check(mism == 0, f"nearest mismatches {mism}")
print("nearest 1000 pts: mismatches", mism, "| total s", round(tq, 2), "| ms/query", round(tq, 2), "(avg %.1f ms)" % (tq), "| worst dist km", round(worst))
print("nearest avg ms:", round(tq / len(pts) * 1000, 2), "(python+numpy)")
if not A.no_rebuild:
    import build as B
    if A.names_override is None: B.check_names_lock(B.DEFAULT_OVERRIDES); A.names_override = B.DEFAULT_OVERRIDES
    tmp = tempfile.mkdtemp(prefix="rwp-verify-"); t1 = time.time()
    B.build(A.inputs, os.path.join(tmp, "out"), os.path.join(tmp, "work"), man["dataVersion"] % 100, A.names_override, False, True, False)
    same = 0
    for k in sorted(os.listdir(OUT)):
        h1 = hashlib.sha256(open(os.path.join(OUT, k), "rb").read()).hexdigest()
        h2 = hashlib.sha256(open(os.path.join(tmp, "out", k), "rb").read()).hexdigest()
        check(h1 == h2, "rebuild not byte-identical: " + k); same += h1 == h2
    print("rebuild byte-identical files:", same, "/", len(os.listdir(OUT)), "| s", round(time.time() - t1))
    shutil.rmtree(tmp, ignore_errors=True)
f = man["files"]; user = f["places.bin"]["gzip9"] + f["names-int.txt"]["gzip9"] + f["names-en.txt"]["gzip9"]
print(f"DATA VERSION {man['dataVersionText']} schema {man['schema']} places {N} tz {len(tzt)} cc {len(cct)} cells {int((np.diff(cellStart) > 0).sum())}"
      f" | gz places.bin {f['places.bin']['gzip9']} names-int {f['names-int.txt']['gzip9']} per user (+en) {user} | {'FAIL' if fails else 'OK'}")
sys.exit(1 if fails else 0)
