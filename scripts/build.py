"""Generates the Risetime world-places files from the pinned inputs (FORMAT.md is the contract). No AI, no network.
Stages: parse GeoNames -> keep one place per H3 res-5 cell + all PPLC/PPLA + PPLA2 with unknown pop or pop>=5000 + pop>=15000 + remote class S sites (> 100 km from every place kept by the other rules) -> time zone by polygon (tzbb land)
-> sort by 1-degree cell -> write out/. Deterministic: same inputs + same pins => byte-identical outputs.
Every output file is written to '<name>.tmp' in its own directory and renamed with os.replace, so a reader never sees a half file.
corrections.tsv (repo root, optional): gid<TAB>lang<TAB>name<TAB>source<TAB>reason<TAB>date, header line, '#' comments; lang is a code or 'int'. Applied LAST,
  over the name tables, to places, regions and countries. A line whose name the build would produce anyway is reported as 'correction no longer needed: <gid> <lang>'.
Usage: build.py [--inputs DIR] [--out DIR] [--work DIR] [--rev N] [--names-override tsv[.gz]]... [--update-names-lock] [--update-lock] [--force]
  --names-override (repeatable, a later file wins a clash): gid<TAB>lang<TAB>name lines (a header or # comment line is skipped; lang 'int' or a language code); wins over GeoNames names (OSM/Wikidata hook; default names/places.tsv.gz + names/admin.tsv.gz).
  --subset FILE: one GeoNames id per line ('#' comments). Selection = exactly those ids found in the parsed GeoNames input (others are
    reported as missing, non-fatal); everything else (format, time zone, names) is unchanged. Without --langs the languages are still
    discovered with MIN_NAMES applied, which on a few hundred places gives only 'en'. A subset build never writes BUILD.lock, never takes
    the up-to-date shortcut, ignores --update-lock, and (unless --work is given) works in '<out>.work' so work/ stays untouched.
    MANIFEST.json gets "subset": true and "subsetSource": <basename of FILE>.
  --langs a,b,c: force the language set (bypasses MIN_NAMES / MIN_REGION_NAMES; each listed language ships even if short or empty,
    'en' always ships, 'int' is accepted and ignored since names-int.txt always ships; a region code still needs its base)."""
import argparse, csv, re, gzip, hashlib, io, json, os, struct, sys, time, unicodedata, zipfile, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import subdivisions as S

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SCHEMA = "1.2"            # FORMAT.md; major == places.bin formatVersion == the digit in the RWP magic
SKIP_LANGS = {"link", "wkdt", "post", "iata", "icao", "faac", "abbr", "unlc", "phon", "piny", "tcid"}
MIN_REGION_NAMES = 100   # a region file (pt-br, zh-tw...) ships from this many non-empty lines, and only if its base language ships
MIN_ADMIN_NAMES = 1       # a regions / countries names file ships from this many non-empty lines (the files are tiny; "en" always ships)
MIN_NAMES = 1000          # a language ships only with at least this many non-empty lines ("en" always ships)
def region_base(c):
    """'pt-br' -> 'pt' (two letters or three digits after the base = a region); script subtags (zh-hant, sr-latn) and others -> None."""
    m = re.fullmatch(r"([a-z]{2,3})-([a-z]{2}|[0-9]{3})", c)
    return m.group(1) if m else None
def valid_lang(c): return re.fullmatch(r"[a-z]{2,3}(-[a-z0-9]{2,8})*", c) is not None and c not in SKIP_LANGS
DROP = {"PPLX", "PPLH", "PPLQ", "PPLW", "PPLCH"}
# Remote-site rule (since 2026-12-12): GeoNames class S sites with these codes (research, weather, experiment, coast-guard, radio, whaling stations; camps)
# are candidates, kept only when no place kept by the normal rules lies within SITE_KM of them.
SITES = {"STNB", "STNM", "STNE", "STNC", "STNR", "STNW", "CMP"}
SITE_KM = 100.0
FC_RANK = ["PPLC", "PPLA", "PPLA2", "PPLA3", "PPLA4", "PPLA5", "PPLG", "PPL", "PPLS", "PPLF", "PPLR", "PPLL"]
H3_RES = 5
NO_REGION = 0xFFFF   # regions.bin: a place without a region
SOURCES = ["allCountries.zip", "alternateNamesV2.zip", "countryInfo.txt", "timezones.geojson.zip"]

def log(*a): print(time.strftime("%H:%M:%S"), *a, file=sys.stderr, flush=True)
def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
def atomic_write(path, data, text=False):
    """Write to <path>.tmp in the same directory, fsync, then os.replace: readers see the old file or the new one, never a partial one."""
    tmp = path + ".tmp"
    with (open(tmp, "w", encoding="utf-8", newline="\n") if text else open(tmp, "wb")) as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
def write_json(path, obj, **kw): atomic_write(path, json.dumps(obj, **kw) + "\n", True)
def zz(n): return (n << 1) ^ (n >> 63)
def varint(n, out):
    while n >= 0x80:
        out.append((n & 0x7F) | 0x80); n >>= 7
    out.append(n)
_latin = {}
def is_latin(s):
    for ch in s:
        if ch.isalpha():
            v = _latin.get(ch)
            if v is None: v = _latin[ch] = unicodedata.name(ch, "").startswith("LATIN")
            if not v: return False
    return True
def clean(s): return " ".join(s.replace("\r", " ").replace("\n", " ").replace("\t", " ").split())
def sec(b): return struct.pack("<I", len(b)) + b
def gzlen(b): return len(gzip.compress(b, 9))

def parse_geonames(path, names_tsv, adm1_out=None, adm2_out=None):
    """Numeric columns kept compact (array module + small code tables); names streamed to names_tsv (gid, name, asciiname)."""
    from array import array
    g = array("i"); la = array("f"); lo = array("f"); pop = array("q"); nalt = array("h")
    site = array("b"); ccs, fcs, tzs, a1s = {}, {}, {}, {}; cc = array("H"); fc = array("H"); tz = array("H"); a1 = array("H"); a2s = {}; a2 = array("I")
    def code(d, k): return d.setdefault(k, len(d))
    with zipfile.ZipFile(path) as zf, zf.open("allCountries.txt") as f, open(names_tsv, "w", encoding="utf-8", newline="\n") as nf:
        for line in io.TextIOWrapper(f, encoding="utf-8", newline="\n"):
            p = line.rstrip("\n").split("\t")
            if len(p) < 19: continue
            if p[7] == "ADM1" and adm1_out is not None:      # first-level administrative entities (regions); lowest GeoNames id wins a (cc, code) clash
                k = (p[8], p[10]); old = adm1_out.get(k)
                if old is None or int(p[0]) < old[0]: adm1_out[k] = (int(p[0]), p[1].replace(chr(9), " "), p[2].replace(chr(9), " "), float(p[4]), float(p[5]))
                continue
            if p[7] == "ADM2" and adm2_out is not None and p[8] in S.ADM2_COUNTRIES:   # second level, these countries only; lowest id wins too
                k = (p[8], p[10], p[11]); old = adm2_out.get(k)
                if old is None or int(p[0]) < old[0]: adm2_out[k] = (int(p[0]), p[1].replace(chr(9), " "), p[2].replace(chr(9), " "), float(p[4]), float(p[5]))
                continue
            is_s = p[6] == "S" and p[7] in SITES
            if not is_s and (p[6] != "P" or p[7] in DROP): continue
            site.append(1 if is_s else 0)
            g.append(int(p[0])); la.append(float(p[4])); lo.append(float(p[5])); pop.append(int(p[14] or 0))
            nalt.append(len(p[3].split(",")) if p[3] else 0)
            cc.append(code(ccs, p[8])); a1.append(code(a1s, p[10])); a2.append(code(a2s, p[11])); fc.append(code(fcs, p[7])); tz.append(code(tzs, p[17]))
            nf.write(f"{p[0]}\t{p[1].replace(chr(9), ' ')}\t{p[2].replace(chr(9), ' ')}\n")
    def lst(d): return np.array(sorted(d, key=d.get))
    return dict(gid=np.frombuffer(g, np.int32), lat=np.frombuffer(la, np.float32), lon=np.frombuffer(lo, np.float32),
                pop=np.frombuffer(pop, np.int64), nalt=np.frombuffer(nalt, np.int16),
                cc=lst(ccs)[np.frombuffer(cc, np.uint16)], a1=lst(a1s)[np.frombuffer(a1, np.uint16)], a2=lst(a2s)[np.frombuffer(a2, np.uint32)], fc=lst(fcs)[np.frombuffer(fc, np.uint16)], tz=lst(tzs)[np.frombuffer(tz, np.uint16)], site=np.frombuffer(site, np.int8).astype(bool))

def load_names(names_tsv, gids):
    out = {}
    with open(names_tsv, encoding="utf-8", newline="\n") as f:
        for line in f:
            g, n, an = line.rstrip("\n").split("\t")
            if int(g) in gids: out[int(g)] = (n, an)
    return out

def select(P):
    """Normal rules on the inhabited rows, then the remote-site rule. Returns ascending row indices into P."""
    from scipy.spatial import cKDTree
    site = P["site"]; pi = np.nonzero(~site)[0]; si = np.nonzero(site)[0]
    Pp = {k: v[pi] for k, v in P.items()}
    ki = pi[select_p(Pp)]
    def xyz(r):
        la, lo = np.radians(P["lat"][r].astype(np.float64)), np.radians(P["lon"][r].astype(np.float64))
        return np.stack([np.cos(la)*np.cos(lo), np.cos(la)*np.sin(lo), np.sin(la)], 1)
    d, _ = cKDTree(xyz(ki)).query(xyz(si), k=1)
    far = 2 * 6371.0088 * np.arcsin(np.minimum(d / 2, 1.0)) > SITE_KM
    log("remote sites:", len(si), "candidates,", int(far.sum()), "kept")
    # a site with an empty country code (2 of 154: Antarctic / Heard Island) takes the country code of the nearest other kept place (FORMAT.md needs 2 letters)
    _, nn = cKDTree(xyz(ki)).query(xyz(si), k=1)
    P["cc"] = P["cc"].astype(object); emp = si[(P["cc"][si] == "")]
    P["cc"][emp] = P["cc"][ki[nn[np.searchsorted(si, emp)]]]; P["cc"] = P["cc"].astype(str)
    return np.sort(np.concatenate([ki, si[far]]))

def select_p(P):
    import h3.api.basic_int as h3i
    lat = P["lat"].astype(np.float64); lon = P["lon"].astype(np.float64)
    cells = np.fromiter((h3i.latlng_to_cell(a, b, H3_RES) for a, b in zip(lat, lon)), dtype=np.uint64, count=len(lat))
    fc = P["fc"]; fl, finv = np.unique(fc, return_inverse=True)
    rka = np.array([FC_RANK.index(f) if f in FC_RANK else len(FC_RANK) for f in fl], dtype=np.int8)[finv]
    uc, cinv = np.unique(cells, return_inverse=True)
    cll = np.array([h3i.cell_to_latlng(int(c)) for c in uc], dtype=np.float64)
    la, lo = np.radians(lat), np.radians(lon); cla, clo = np.radians(cll[cinv, 0]), np.radians(cll[cinv, 1])
    d = np.stack([np.cos(la)*np.cos(lo) - np.cos(cla)*np.cos(clo), np.cos(la)*np.sin(lo) - np.cos(cla)*np.sin(clo), np.sin(la) - np.sin(cla)], 1)
    dist = np.sqrt((d*d).sum(1)).astype(np.float32)    # chord distance to the cell centre
    order = np.lexsort((P["gid"], dist, rka, -P["pop"], cells))
    cs = cells[order]; first = np.ones(len(order), bool); first[1:] = cs[1:] != cs[:-1]
    kept = np.zeros(len(order), bool); kept[order[first]] = True
    # PPLA2 forced only when its population is unknown (0) or >= 5000 (since 2026-12-12)
    a2 = (fc == "PPLA2") & ((P["pop"] == 0) | (P["pop"] >= 5000))
    kept |= np.isin(fc, ["PPLC", "PPLA"]) | a2 | (P["pop"] >= 15000)
    return np.nonzero(kept)[0]    # ascending row = file order; final order is re-sorted anyway

def zones_for(tz_zip, lon, lat):
    import json as _j, shapely
    from shapely import STRtree, Polygon
    with zipfile.ZipFile(tz_zip) as z:
        name = [n for n in z.namelist() if n.endswith(".json") or n.endswith(".geojson")][0]
        gj = _j.load(io.TextIOWrapper(z.open(name), encoding="utf-8"))
    zones, polys, zidx = [], [], []
    for f in gj["features"]:
        zi = len(zones); zones.append(f["properties"]["tzid"]); gg = f["geometry"]
        for rings in (gg["coordinates"] if gg["type"] == "MultiPolygon" else [gg["coordinates"]]):
            polys.append(Polygon(rings[0], rings[1:])); zidx.append(zi)
    del gj
    tree = STRtree(polys); z_ = np.asarray(zidx); area = shapely.area(np.array(polys, dtype=object))
    pts = shapely.points(lon, lat); pi, gi = tree.query(pts, predicate="intersects")
    out = np.full(len(pts), -1, np.int32)
    o = np.lexsort((area[gi], pi)); pi, gi = pi[o], gi[o]   # overlap: smallest polygon wins
    u, first = np.unique(pi, return_index=True); out[u] = z_[gi[first]]
    gap = out < 0; ngap = int(gap.sum())
    if ngap:                                                 # no polygon contains it (coast): nearest polygon
        idx = np.where(gap)[0]; r = tree.query_nearest(pts[idx], all_matches=False); out[idx[r[0]]] = z_[r[1]]
    return np.array(zones)[out], ngap

def txt_k(kind, h, dv, lines): return (f"#RWP1 {h} {dv} {len(lines)}\n" + "\n".join(lines) + "\n").encode("utf-8")

def read_country_info(path):
    """countryInfo.txt -> {cc: (English name, GeoNames id)}."""
    out = {}
    for line in open(path, encoding="utf-8", newline="\n"):
        if line.startswith("#") or not line.strip(): continue
        p = line.rstrip("\n").split("\t")
        if len(p) > 16: out[p[0]] = (p[4], int(p[16]) if p[16].strip().isdigit() else 0)
    return out

def load_alt(path, gids):
    alt = {}
    with zipfile.ZipFile(path) as zf, zf.open("alternateNamesV2.txt") as f:
        for line in io.TextIOWrapper(f, encoding="utf-8", newline="\n"):
            p = line.rstrip("\n").split("\t")
            if len(p) < 4: continue
            p[2] = p[2].lower()
            if not valid_lang(p[2]): continue
            try: g = int(p[1])
            except ValueError: continue
            if g not in gids: continue
            if (len(p) > 6 and p[6] == "1") or (len(p) > 7 and p[7] == "1"): continue   # colloquial / historic
            pref = len(p) > 4 and p[4] == "1"; k = (g, p[2]); old = alt.get(k)
            if old is None or (pref and not old[0]): alt[k] = (pref, p[3])
    return {k: v[1] for k, v in alt.items()}

def check_lock(inputs, update):
    lp = os.path.join(ROOT, "SOURCES.lock")
    if not os.path.exists(lp): sys.exit("SOURCES.lock missing: run fetch first")
    lock = json.load(open(lp)); bad = []
    for n in SOURCES:
        p = os.path.join(inputs, n)
        if not os.path.exists(p): sys.exit(f"missing input {p}: run fetch")
        h = sha256(p)
        if lock["inputs"].get(n, {}).get("sha256") != h:
            if update: lock["inputs"].setdefault(n, {})["sha256"] = h; lock["inputs"][n]["size"] = os.path.getsize(p)
            else: bad.append(n)
    if bad: sys.exit(f"inputs differ from SOURCES.lock: {bad}. Run fetch --update-lock (new data) or restore the files.")
    if update: write_json(lp, lock, indent=1, sort_keys=True)
    return lock

BLOCK = os.path.join(ROOT, "BUILD.lock")

NAMES_DIR = os.path.join(ROOT, "names")
DEFAULT_OVERRIDES = [os.path.join(NAMES_DIR, "places.tsv.gz"), os.path.join(NAMES_DIR, "admin.tsv.gz")]   # versioned inputs, pinned by the "names" key of SOURCES.lock

def open_names(path):
    """Text reader for a names table, plain or gzip (by extension)."""
    return gzip.open(path, "rt", encoding="utf-8", newline="\n") if path.endswith(".gz") else open(path, encoding="utf-8", newline="\n")

def names_entry(path):
    n = 0
    with open_names(path) as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) in (3, 4) and p[0].isdigit(): n += 1
    return {"sha256": sha256(path), "size": os.path.getsize(path), "rows": n}

def check_names_lock(override, update=False):
    """The default tables must match the "names" pins of SOURCES.lock (--update-names-lock rewrites the pins)."""
    lp = os.path.join(ROOT, "SOURCES.lock"); lock = json.load(open(lp)); cur = {os.path.basename(o): names_entry(o) for o in override}
    if update:
        lock["names"] = cur; write_json(lp, lock, indent=1, sort_keys=True); return
    if lock.get("names") != cur: sys.exit("names/ tables differ from the pins of SOURCES.lock (restore them, or --update-names-lock if the maintainers refreshed them)")

CORRECTIONS = os.path.join(ROOT, "corrections.tsv")
CORR_HEADER = ["gid", "lang", "name", "source", "reason", "date"]

def check_subdivisions_lock(update=False):
    """The subdivision tables of names/ must match the "subdivisions" pins of SOURCES.lock (--update-names-lock rewrites the pins)."""
    lp = os.path.join(ROOT, "SOURCES.lock"); lock = json.load(open(lp)); cur = {os.path.basename(p): S.table_entry(p) for p in S.TABLES}
    if update:
        lock["subdivisions"] = cur; write_json(lp, lock, indent=1, sort_keys=True); return
    if lock.get("subdivisions") != cur: sys.exit("names/ subdivision tables differ from the pins of SOURCES.lock (restore them, or --update-names-lock)")

def coord100(la_, lo_):
    """Same rounding as the places (FORMAT.md section 2)."""
    l1 = int(np.rint(float(f"{np.float32(la_):.5f}") * 100)); l2 = float(f"{np.float32(lo_):.5f}"); l2 = l2 - 360.0 if l2 >= 180.0 else l2
    l2 = int(np.rint(l2 * 100))
    return l1, -18000 if l2 == 18000 else l2

def load_corrections(path):
    """-> list of (gid, lang, name) in file order (a later line wins a clash). Header line required, '#' lines and blank lines skipped; every row needs the 6 columns."""
    rows = []
    if not path or not os.path.exists(path): return rows
    seen_header = False
    for n, line in enumerate(open(path, encoding="utf-8", newline="\n"), 1):
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"): continue
        p = line.split("\t")
        if not seen_header:
            if p != CORR_HEADER: sys.exit(f"{path}:{n}: first non-comment line must be the header {chr(9).join(CORR_HEADER)}")
            seen_header = True; continue
        if len(p) != 6 or not p[0].isdigit() or not all(x.strip() for x in p): sys.exit(f"{path}:{n}: expected 6 non-empty tab-separated columns with a numeric gid")
        if p[1] != "int" and not valid_lang(p[1]): sys.exit(f"{path}:{n}: bad language code {p[1]!r}")
        if not clean(p[2]): sys.exit(f"{path}:{n}: empty name")
        rows.append((int(p[0]), p[1], clean(p[2])))
    return rows

def corrections_entry(path):
    return {"sha256": sha256(path), "rows": len(load_corrections(path))} if path and os.path.exists(path) else None

def build_params(lock, rev, override):
    """Everything that decides the output besides the code's own text: pins, rev, override file, generator + schema."""
    return {"schema": SCHEMA, "rev": rev, "h3Res": H3_RES, "langs": "all", "minNames": MIN_NAMES, "minRegionNames": MIN_REGION_NAMES, "minAdminNames": MIN_ADMIN_NAMES, "override": [sha256(o) for o in override] if override else None, "corrections": corrections_entry(CORRECTIONS),
            "generator": sha256(os.path.abspath(__file__)), "inputs": {k: v["sha256"] for k, v in sorted(lock["inputs"].items())},
            "fetchedOn": lock["fetchedOn"],
            "subdivisions": {os.path.basename(p): sha256(p) for p in S.TABLES}, "subdivisionsCode": sha256(S.__file__)}

def up_to_date(out, params):
    if not os.path.exists(BLOCK): return None
    b = json.load(open(BLOCK))
    if b.get("params") != params: return None
    for k, h in b["outputs"].items():
        p = os.path.join(out, k)
        if not os.path.exists(p) or sha256(p) != h: return None
    return b

def build(inputs, out, work, rev=1, override=None, update_lock=False, force=False, record=True, subset=None, langs_forced=None):
    if subset: record = False; force = True; update_lock = False
    t0 = time.time(); os.makedirs(out, exist_ok=True); os.makedirs(work, exist_ok=True)
    lock = check_lock(inputs, update_lock)
    params = build_params(lock, rev, override)
    if not force:
        b = up_to_date(out, params)
        if b:
            print(f"up to date (data version {b['dataVersionText']}), nothing to regenerate (--force to rebuild)")
            return json.load(open(os.path.join(out, "MANIFEST.json")))
    dv = int(lock["fetchedOn"].replace("-", "")) * 100 + rev
    log("parse"); ntsv = os.path.join(work, "names.tsv"); ADM1 = {}; ADM2 = {}; check_subdivisions_lock(); sd = S.Subdivisions(); P = parse_geonames(os.path.join(inputs, "allCountries.zip"), ntsv, ADM1, ADM2); log("places", len(P["gid"]))
    if subset:
        want = set()
        for line in open(subset, encoding="utf-8"):
            line = line.split("#", 1)[0].strip()
            if line: want.add(int(line))
        ki = np.nonzero(np.isin(P["gid"], np.array(sorted(want), dtype=np.int64)))[0]; N = len(ki)
        miss = sorted(want - set(P["gid"][ki].tolist())); log("subset", len(want), "ids,", N, "found,", len(miss), "missing", miss[:50])
        assert N > 0
    else: ki = select(P); N = len(ki)
    log("kept", N)
    gid = P["gid"][ki].astype(np.int64); latf = P["lat"][ki]; lonf = P["lon"][ki]
    zn, ngap = zones_for(os.path.join(inputs, "timezones.geojson.zip"), lonf.astype(np.float64), latf.astype(np.float64))
    tzs = [str(x) for x in zn]
    lat = np.array([float(f"{x:.5f}") for x in latf]); lon = np.array([float(f"{x:.5f}") for x in lonf])
    lon = np.where(lon >= 180.0, lon - 360.0, lon)
    la = np.rint(lat * 100).astype(np.int64); lo = np.rint(lon * 100).astype(np.int64); lo = np.where(lo == 18000, -18000, lo)
    cell = ((la // 100) + 90) * 360 + ((lo // 100) + 180)
    a1c = P["a1"][ki]; a2c = P["a2"][ki]; pop = P["pop"][ki]; fcs = [str(x) for x in P["fc"][ki]]; ccs = [str(x) for x in P["cc"][ki]]
    cls = np.array([{"PPLC": 3, "PPLA": 2, "PPLA2": 1}.get(f, 0) for f in fcs])
    pc = np.where(pop < 15000, 0, np.where(pop < 100000, 1, np.where(pop < 1000000, 2, 3)))
    rank = (cls << 2 | pc).astype(np.int64)
    order = np.lexsort((gid, -rank, lo, la, cell))
    gid, la, lo, cell, rank, a1c = gid[order], la[order], lo[order], cell[order], rank[order], a1c[order]
    a2c = a2c[order]
    tzs = [tzs[i] for i in order]; ccs = [ccs[i] for i in order]; fcs = [fcs[i] for i in order]
    tzt = sorted(set(tzs)); tzi = {t: i for i, t in enumerate(tzt)}; cct = sorted(set(ccs)); cci = {c: i for i, c in enumerate(cct)}
    assert len(tzt) < 65536 and len(cct) < 256
    head = bytearray(b"RWP1" + struct.pack("<HII", 1, dv, N)) + struct.pack("<H", len(tzt))
    for t in tzt: b = t.encode("ascii"); head.append(len(b)); head += b
    head += struct.pack("<H", len(cct))
    for c in cct: head += c.encode("ascii")
    cs = bytearray(); pa = po = 0
    for a, b in zip(la.tolist(), lo.tolist()):
        varint(zz(a - pa), cs); varint(zz(b - po), cs); pa, po = a, b
    body = bytes(head) + sec(bytes(cs)) + sec(np.array([tzi[t] for t in tzs], "<u2").tobytes()) \
        + sec(np.array([cci[c] for c in ccs], "u1").tobytes()) + sec(rank.astype("u1").tobytes())
    files = {"places.bin": body + struct.pack("<I", zlib.crc32(body) & 0xFFFFFFFF)}
    ib = b"RWI1" + struct.pack("<HII", 1, dv, N) + gid.astype("<u4").tobytes()   # ids.bin: stable GeoNames id per place, same order as places.bin
    files["ids.bin"] = ib + struct.pack("<I", zlib.crc32(ib) & 0xFFFFFFFF)
    # regions (schema 1.1): ADM1 entities that own at least one kept place, one u16 region index per place
    rkeys = sorted({(c, a) for c, a in zip(ccs, a1c.tolist()) if (c, a) in ADM1}, key=lambda k: (cci[k[0]], k[1]))
    R_ = len(rkeys); assert R_ < NO_REGION; rix = {k: i for i, k in enumerate(rkeys)}
    pr = np.array([rix.get((c, a), NO_REGION) for c, a in zip(ccs, a1c.tolist())], "<u2"); n_with = int((pr != NO_REGION).sum())
    log("regions", R_, "of", sum(1 for k in ADM1 if k[0] in cci), "ADM1 entities in the country table; places with a region", n_with, "of", N)
    rb = bytearray(b"RWR1" + struct.pack("<HIII", 1, dv, R_, N)); rgid = []
    for k in rkeys:
        g_, _n, _an, la_, lo_ = ADM1[k]; rgid.append(g_)
        rb += struct.pack("<BIhh", cci[k[0]], g_, *coord100(la_, lo_))
    rb += pr.tobytes(); files["regions.bin"] = bytes(rb) + struct.pack("<I", zlib.crc32(bytes(rb)) & 0xFFFFFFFF)
    # second level (schema 1.2): ADM2 entities of ADM2_COUNTRIES that own at least one kept place, sparse place index
    keys2 = list(zip(ccs, a1c.tolist(), a2c.tolist()))
    r2keys = sorted({k for k in keys2 if k in ADM2}, key=lambda k: (cci[k[0]], k[1], k[2])); R2 = len(r2keys); rix2 = {k: i for i, k in enumerate(r2keys)}
    pairs = bytearray(); prev = 0; n2 = 0
    for i, k in enumerate(keys2):
        if k in rix2: varint(i - prev, pairs); varint(rix2[k], pairs); prev = i; n2 += 1
    rb2 = bytearray(b"RWR2" + struct.pack("<HIIII", 1, dv, R2, N, n2)); rgid2 = []
    for k in r2keys:
        g_, _n, _an, la_, lo_ = ADM2[k]; rgid2.append(g_); rb2 += struct.pack("<BIhh", cci[k[0]], g_, *coord100(la_, lo_))
    rb2 += sec(bytes(pairs)); files["regions2.bin"] = bytes(rb2) + struct.pack("<I", zlib.crc32(bytes(rb2)) & 0xFFFFFFFF)
    log("second level", R2, "entities; places with one", n2)
    # ISO 3166-2 codes (schema 1.2), one line per entry of each region table
    got = [sd.admin1(k[0], k[1], ADM1[k][0], (ADM1[k][1], ADM1[k][2])) for k in rkeys]
    codes1 = S.unique_codes([c for c, _ in got], [r for _, r in got])
    got2 = [sd.admin2(k[0], k[2], ADM2[k][0]) for k in r2keys]
    codes2 = S.unique_codes([c for c, _ in got2], [r for _, r in got2])
    files["codes-regions.txt"] = txt_k("codes", "codes", dv, codes1); files["codes-regions2.txt"] = txt_k("codes", "codes", dv, codes2)
    log("codes: first level", sum(map(bool, codes1)), "of", R_, "| second level", sum(map(bool, codes2)), "of", R2)
    # names
    gset = set(gid.tolist()); NM = load_names(ntsv, gset)
    cinfo = read_country_info(os.path.join(inputs, "countryInfo.txt")); cgid = [cinfo.get(c, (c, 0))[1] for c in cct]
    eset = set(rgid) | {g for g in cgid if g}; alt = load_alt(os.path.join(inputs, "alternateNamesV2.zip"), gset | eset)
    alt_e = {k: v for k, v in alt.items() if k[0] in eset and k[0] not in gset}; alt = {k: v for k, v in alt.items() if k[0] in gset}
    ov = {}
    for ofile in override or []:                                                  # several files allowed, a later file wins a clash
        for line in open_names(ofile):
            p = line.rstrip("\n").split("\t")
            if len(p) in (3, 4) and p[0].isdigit(): ov[(int(p[0]), p[1])] = p[2]   # header / comment lines skipped; optional 4th column = source, ignored
    # corrections.tsv, applied LAST over the tables (places, regions, countries): first note what the build gives WITHOUT them
    corr = load_corrections(CORRECTIONS) if not subset else []; ov0 = dict(ov); notneeded = []
    rinfo = {ADM1[k][0]: (ADM1[k][1], ADM1[k][2]) for k in rkeys}
    # second-level names: names tables and corrections, else CLDR by code (int: CLDR English, else the GeoNames name)
    r2info = {ADM2[k][0]: (ADM2[k][1], ADM2[k][2], c) for k, c in zip(r2keys, codes2)}; d2set = set(rgid2)
    def int2(g, table):
        n, an, c = r2info[g]
        v = table.get((g, "int")) or sd.names.get((c, "en")) or (n if is_latin(n) else an)
        return clean(v) or clean(an)
    def generated(g, L):
        """The name the build produces for (gid, lang) without the corrections, or None."""
        if g in d2set:
            if L == "int": return int2(g, ov0)
            v = ov0.get((g, L)) or sd.names.get((r2info[g][2], L))
            return clean(v) if v else None
        if L == "int":
            if g in gset: n = NM[g][0]; an = NM[g][1]
            elif g in rinfo: n, an = rinfo[g]
            else:
                c = next((c for c, i in zip(cct, cgid) if i == g), None)
                if c is None: return None
                n = an = cinfo.get(c, (c, 0))[0]
            if g in gset or g in rinfo:
                if not is_latin(n): n = (alt if g in gset else alt_e).get((g, "en")) or an
            return clean(ov0.get((g, "int"), n)) or clean(an)
        v = ov0.get((g, L)) or (alt if g in gset else alt_e).get((g, L))
        return clean(v) if v else None
    for g, L, n in corr:
        if g not in gset and g not in eset and g not in d2set: log("WARNING correction for a gid that is not in this build:", g, L); continue
        if generated(g, L) == n: notneeded.append((g, L))
        ov[(g, L)] = n
    for g, L in notneeded: print(f"correction no longer needed: {g} {L}")
    intl = []
    for g in gid.tolist():
        n = NM[g][0]
        if not is_latin(n): n = alt.get((g, "en")) or NM[g][1]
        intl.append(clean(ov.get((g, "int"), n)) or clean(NM[g][1]))
    assert all(intl)
    def txt(h, lines): return (f"#RWP1 {h} {dv} {N}\n" + "\n".join(lines) + "\n").encode("utf-8")
    files["names-int.txt"] = txt("int", intl); pct = {}
    byl = {}
    for (g, L), v in alt.items(): byl.setdefault(L, {})[g] = v
    del alt
    for (g, L), v in ov.items():
        if L != "int" and valid_lang(L) and g in gset: byl.setdefault(L, {})[g] = v   # place rows only; region / country rows are applied below
    langs = {}; bases = {}; base_of = {}
    forced = None
    if langs_forced:
        forced = set(langs_forced) - {"int"}; forced.add("en")
        for L in forced: byl.setdefault(L, {})
    for L in sorted(byl, key=lambda c: (region_base(c) is not None, c)):    # base languages first, then their regions
        if forced is not None and L not in forced: continue
        m = byl[L]; rb = region_base(L); ls = []; ne = 0
        ref = bases.get(rb) if rb else None
        if rb and ref is None: continue                                       # region file only when its base ships
        for i, (g, b) in enumerate(zip(gid.tolist(), intl)):
            v = clean(m.get(g, ""))
            eff = ref[i] or b if ref else b                                   # what a reader shows without this file
            if not v or v == eff: v = ""
            else: ne += 1
            ls.append(v)
        if forced is not None or (rb and ne >= MIN_REGION_NAMES) or (not rb and (ne >= MIN_NAMES or L == "en")):
            files[f"names-{L}.txt"] = txt(L, ls); pct[L] = round(100 * ne / N, 1); langs[L] = ne
            if rb: base_of[L] = rb
            else: bases[L] = ls
    assert "en" in langs
    del byl
    # regions / countries names (schema 1.1): same conventions as the places files, own tables
    rint = []
    for k in rkeys:
        g_, n_, an_, _, _ = ADM1[k]
        if not is_latin(n_): n_ = alt_e.get((g_, "en")) or an_
        rint.append(clean(ov.get((g_, "int"), n_)) or clean(an_)); assert rint[-1]
    cint = []
    for c in cct:
        nm = cinfo.get(c, (c, 0))[0]
        if c not in cinfo: log("WARNING country", c, "not in countryInfo.txt: international name = the code")
        cint.append(clean(ov.get((cgid[len(cint)], "int"), nm)) or clean(nm) or c)
    man_names = {}
    for kind, ids, ints in (("regions", rgid, rint), ("countries", cgid, cint)):
        files[f"names-{kind}-int.txt"] = txt_k(kind, "int", dv, ints)
        bye = {}
        for (g_, L), v in alt_e.items(): bye.setdefault(L, {})[g_] = v
        for (g_, L), v in ov.items():                                              # the override also names regions and countries (wins over GeoNames)
            if L != "int" and valid_lang(L) and g_ in eset and g_ not in gset: bye.setdefault(L, {})[g_] = v
        for L in [x for x in (langs_forced or []) if x != "int"] + ["en"]: bye.setdefault(L, {})
        kl = {}; kb = {}; kbase = {}
        for L in sorted(bye, key=lambda c: (region_base(c) is not None, c)):
            if forced is not None and L not in forced: continue
            rb_ = region_base(L); ref = kb.get(rb_) if rb_ else None
            if rb_ and ref is None: continue
            ls = []; ne = 0
            for i, (g_, b_) in enumerate(zip(ids, ints)):
                v = clean(bye[L].get(g_, "")) if g_ else ""
                eff = ref[i] or b_ if ref else b_
                if not v or v == eff: v = ""
                else: ne += 1
                ls.append(v)
            if forced is not None or ne >= MIN_ADMIN_NAMES or L == "en":
                files[f"names-{kind}-{L}.txt"] = txt_k(kind, L, dv, ls); kl[L] = ne
                if rb_: kbase[L] = rb_
                else: kb[L] = ls
        man_names[kind] = (kl, kbase)
    # second-level names
    r2int = [int2(g, ov) for g in rgid2]; assert all(r2int)
    files["names-regions2-int.txt"] = txt_k("regions2", "int", dv, r2int); kl2 = {}
    for L in sorted(set(sd.langs) | {L for g, L in ov if g in d2set and L != "int"} | {"en"}):
        if forced is not None and L not in forced: continue
        if region_base(L): continue
        ls = []; ne = 0
        for g, b_ in zip(rgid2, r2int):
            v = clean(ov.get((g, L)) or sd.names.get((r2info[g][2], L), ""))
            if v == b_: v = ""
            ne += bool(v); ls.append(v)
        if forced is not None or ne >= MIN_ADMIN_NAMES or L == "en": files[f"names-regions2-{L}.txt"] = txt_k("regions2", L, dv, ls); kl2[L] = ne
    for old in os.listdir(out):
        if (old.startswith("names-") or old.startswith("codes-") or old in ("regions.bin", "regions2.bin")) and old not in files: os.remove(os.path.join(out, old))   # a language that dropped below the threshold
    for k, b in files.items(): atomic_write(os.path.join(out, k), b)
    kbuf = io.StringIO(newline="")                                                       # debug/verify reference, not shipped
    w = csv.writer(kbuf); w.writerow(["row", "gid", "cc", "tz", "lat100", "lon100", "rank", "name"])
    for i in range(N): w.writerow([i, gid[i], ccs[i], tzs[i], la[i], lo[i], rank[i], intl[i]])
    atomic_write(os.path.join(work, "kept.csv"), kbuf.getvalue(), True)
    dvs = f"{dv // 1000000}.{dv // 10000 % 100:02d}.{dv // 100 % 100:02d}"   # 2026.12.12
    man = {"schema": SCHEMA, "dataVersion": dv, "dataVersionText": f"{dvs}+r{dv % 100:02d}", "count": N,
           "tzUsed": len(tzt), "ccUsed": len(cct), "cellsNonEmpty": int(len(np.unique(cell))), "tzPolygonGap": ngap,
           "nonEmptyPct": pct, "languages": {L: ({"nonEmpty": langs[L], "base": base_of[L]} if L in base_of else {"nonEmpty": langs[L]}) for L in sorted(langs)}, "files": {k: {"bytes": len(b), "gzip9": gzlen(b), "sha256": hashlib.sha256(b).hexdigest()}
                                         for k, b in sorted(files.items())}}
    for L in man["languages"]: man["languages"][L].update(bytes=man["files"][f"names-{L}.txt"]["bytes"], gzip9=man["files"][f"names-{L}.txt"]["gzip9"])
    for kind, cnt in (("regions", R_), ("countries", len(cct))):
        kl, kbase = man_names[kind]
        man[kind] = {"count": cnt, "languages": {L: dict({"nonEmpty": kl[L]}, **({"base": kbase[L]} if L in kbase else {}), bytes=man["files"][f"names-{kind}-{L}.txt"]["bytes"], gzip9=man["files"][f"names-{kind}-{L}.txt"]["gzip9"]) for L in sorted(kl)}}
    man["regions"]["placesWithRegion"] = n_with
    man["regions"]["codes"] = sum(map(bool, codes1))
    man["regions2"] = {"count": R2, "codes": sum(map(bool, codes2)), "countries": list(S.ADM2_COUNTRIES), "placesWithRegion": n2,
                       "languages": {L: {"nonEmpty": kl2[L], "bytes": man["files"][f"names-regions2-{L}.txt"]["bytes"], "gzip9": man["files"][f"names-regions2-{L}.txt"]["gzip9"]} for L in sorted(kl2)}}
    man["inputs"] = {k: v["sha256"] for k, v in sorted(lock["inputs"].items())}
    man["inputs"]["names"] = {os.path.basename(o): names_entry(o) for o in (override or [])}      # sha256 / size / rows of each names table
    man["inputs"]["subdivisions"] = {os.path.basename(p): S.table_entry(p) for p in S.TABLES}
    ce = corrections_entry(CORRECTIONS) if not subset else None
    if ce: man["inputs"]["corrections"] = ce
    if subset: man["subset"] = True; man["subsetSource"] = os.path.basename(subset)
    write_json(os.path.join(out, "MANIFEST.json"), man, indent=1, sort_keys=True)
    src = ["# SOURCES (generated from SOURCES.lock by build.py)", "", f"Data version {man['dataVersionText']} (schema {SCHEMA}), inputs fetched {lock['fetchedOn']}.", ""]
    for k, v in sorted(lock["inputs"].items()):
        src.append(f"- {k}: {v['release']} | {v['url']} | sha256 {v['sha256']} | {v['size']} bytes")
    src += ["", f"Parameters: H3 resolution {H3_RES}, one place per cell (population, then feature rank, then distance to the cell centre, then GeoNames id), plus every PPLC and PPLA, every PPLA2 whose population is unknown or >= 5000, every place with population >= 15000, and every GeoNames class S site with feature code {' '.join(sorted(SITES))} that lies more than {int(SITE_KM)} km from every place kept by those rules; GeoNames feature codes dropped: {' '.join(sorted(DROP))}; coordinates round(x*100); every language with at least {MIN_NAMES} non-empty names, and every regional file (pt-br, zh-tw...) with at least {MIN_REGION_NAMES} non-empty names when its base language ships ({len(langs)}: {' '.join(sorted(langs))}).",
            f"Regions (schema 1.1): GeoNames first-level administrative divisions (feature code ADM1) that own at least one kept place ({R_} regions, {n_with} places with a region); countries: the {len(cct)} codes of places.bin; names in every language with at least {MIN_ADMIN_NAMES} non-empty names.",
            f"Second level (schema 1.2): GeoNames ADM2 entities of {' '.join(S.ADM2_COUNTRIES)} that own at least one kept place ({R2} entities, {n2} places); names from Unicode CLDR and corrections.tsv.",
            f"ISO 3166-2 codes (schema 1.2): {sum(map(bool, codes1))} of {R_} regions, {sum(map(bool, codes2))} of {R2} second-level entities, from Unicode CLDR (names/cldr-subdivisions.tsv.gz), Wikidata (names/wikidata-p300.tsv.gz, CC0) and the GeoNames codes.",
            "Time zone: tz-boundary-builder land polygons, smallest polygon wins, nearest polygon when none contains the point.",
            "GeoNames data: CC BY 4.0, https://www.geonames.org. tz-boundary-builder: ODbL. Names added from OpenStreetMap (ODbL, (c) OpenStreetMap contributors) and Wikidata (CC0) are in the names/ tables."]
    atomic_write(os.path.join(out, "SOURCES.md"), "\n".join(src) + "\n", True)
    if record:
        outs = {k: sha256(os.path.join(out, k)) for k in sorted(files) + ["SOURCES.md", "MANIFEST.json"]}
        write_json(BLOCK, {"dataVersion": dv, "dataVersionText": man["dataVersionText"], "params": params, "outputs": outs}, indent=1, sort_keys=True)
    log("build done", round(time.time() - t0, 1), "s")
    return man

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inputs", default=os.environ.get("WORLD_PLACES_INPUTS", os.path.join(ROOT, "inputs")))
    ap.add_argument("--out", default=os.path.join(ROOT, "data")); ap.add_argument("--work", default=os.path.join(ROOT, "work"))
    ap.add_argument("--rev", type=int, default=1); ap.add_argument("--names-override", action="append", help="default: names/places.tsv.gz and names/admin.tsv.gz (pinned in SOURCES.lock)"); ap.add_argument("--update-names-lock", action="store_true"); ap.add_argument("--update-lock", action="store_true"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--subset"); ap.add_argument("--langs")
    a = ap.parse_args()
    if a.subset and not any(x.startswith("--work") for x in sys.argv[1:]): a.work = a.out.rstrip("/") + ".work"
    if a.update_names_lock: check_names_lock(DEFAULT_OVERRIDES, True); check_subdivisions_lock(True)
    if a.names_override is None: check_names_lock(DEFAULT_OVERRIDES); a.names_override = DEFAULT_OVERRIDES
    m = build(a.inputs, a.out, a.work, a.rev, a.names_override, a.update_lock, a.force,
              subset=a.subset, langs_forced=[x for x in a.langs.split(",") if x] if a.langs else None)
    print(json.dumps({k: v for k, v in m.items() if k not in ("inputs",)}, indent=1))

if __name__ == "__main__":
    main()
