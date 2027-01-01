"""ISO 3166-2 codes of the regions (schema 1.2): reads the two tables of names/ and assigns a code to a GeoNames administrative entity.
Used by build.py and corrections-from-subdivisions.py. Standard library only."""
import collections, difflib, gzip, os, re, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLDR_TABLE = os.path.join(ROOT, "names", "cldr-subdivisions.tsv.gz")
WD_TABLE = os.path.join(ROOT, "names", "wikidata-p300.tsv.gz")
TABLES = [CLDR_TABLE, WD_TABLE]
ADM2_COUNTRIES = ("ES", "FR", "IT")

# First level: GeoNames admin1 code -> ISO 3166-2 suffix, for the countries where GeoNames numbers the entities its own way.
ADMIN1_MAP = {
    "AU": dict(zip("01 02 03 04 05 06 07 08".split(), "ACT NSW NT QLD SA TAS VIC WA".split())),
    "BR": dict(zip("01 02 03 04 05 06 07 08 11 13 14 15 16 17 18 20 21 22 23 24 25 26 27 28 29 30 31".split(),
                   "AC AL AP AM BA CE DF ES MS MA MT MG PA PB PR PI RJ RN RS RO RR SC SP SE GO PE TO".split())),
    "CA": dict(zip("01 02 03 04 05 07 08 09 10 11 12 13 14".split(), "AB BC MB NB NL NS ON PE QC SK YT NT NU".split())),
}
ADMIN1_IS_ISO = {"CH", "US"}   # the GeoNames admin1 code is the ISO suffix
# Second level: (cc, GeoNames admin2 code) whose ISO code neither Wikidata nor the GeoNames code gives.
ADMIN2_MAP = {("ES", "ME"): "ES-ML"}

def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="\n") as f:
        next(f)
        for line in f: yield line.rstrip("\n").split("\t")

def table_entry(path):
    import hashlib
    b = open(path, "rb").read()
    return {"sha256": hashlib.sha256(b).hexdigest(), "size": len(b), "rows": sum(1 for _ in _rows(path))}

def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s).casefold() if c.isalnum())

class Subdivisions:
    def __init__(self, cldr=CLDR_TABLE, wd=WD_TABLE):
        self.names = {}; self.regular = set()          # (code, lang) -> CLDR name; codes in use
        for code, lang, name in _rows(cldr):
            if lang == "*": self.regular.add(code)
            else: self.names[(code, lang)] = name
        self.wd = collections.defaultdict(set)
        for gid, code in _rows(wd): self.wd[int(gid)].add(code)
        self.langs = sorted({lang for _, lang in self.names})
        self.by_en = collections.defaultdict(set)
        for (code, lang), name in self.names.items():
            if lang == "en" and code in self.regular: self.by_en[(code[:2], fold(name))].add(code)

    def _ok(self, cc, code): return code in self.regular and code.startswith(cc + "-")

    def _wikidata(self, cc, gid):
        c = [x for x in self.wd.get(gid, ()) if self._ok(cc, x)]
        return c[0] if len(c) == 1 else None

    def admin1(self, cc, a1, gid, names):
        """(code or '', rule). Rules in order: fixed map, GeoNames code (US, CH), Wikidata, English CLDR name."""
        if a1 in ADMIN1_MAP.get(cc, {}): return f"{cc}-{ADMIN1_MAP[cc][a1]}", "map"
        if cc in ADMIN1_IS_ISO and self._ok(cc, f"{cc}-{a1}"): return f"{cc}-{a1}", "geonames"
        w = self._wikidata(cc, gid)
        if w: return w, "wikidata"
        m = set().union(*(self.by_en.get((cc, fold(n)), set()) for n in names))
        return (next(iter(m)), "name") if len(m) == 1 else ("", "none")

    def admin2(self, cc, a2, gid):
        """(code or '', rule) for ES, FR, IT, where the GeoNames admin2 code is usually the ISO suffix (department, province)."""
        if (cc, a2) in ADMIN2_MAP: return ADMIN2_MAP[(cc, a2)], "map"
        w = self._wikidata(cc, gid)
        if w: return w, "wikidata"
        return (f"{cc}-{a2}", "geonames") if self._ok(cc, f"{cc}-{a2}") else ("", "none")

def unique_codes(codes, rules):
    """A code claimed by two entities is kept by the one of the strongest rule only, else by none."""
    order = ["map", "geonames", "wikidata", "name"]
    claim = collections.defaultdict(list)
    for i, c in enumerate(codes):
        if c: claim[c].append(i)
    out = list(codes)
    for c, ix in claim.items():
        if len(ix) < 2: continue
        best = min(order.index(rules[i]) for i in ix); top = [i for i in ix if order.index(rules[i]) == best]
        for i in ix:
            if len(top) != 1 or i != top[0]: out[i] = ""
    return out

# ---- consistency check: does the code carry the name of the entity it is put on? ----
GENERIC = set(("province provincia region regione state governorate department departement county district oblast krai kray prefecture municipality "
               "autonomous republic city capital territory metropolitan canton division voivodeship parish emirate island islands and of the de del la le el al "
               "area community administrative special okrug kingdom union wilaya ostan muhafazah").split())

DIRECTIONS = {"north": "n", "northern": "n", "nord": "n", "south": "s", "southern": "s", "sud": "s", "east": "e", "eastern": "e", "west": "w", "western": "w",
              "upper": "up", "lower": "low", "central": "c"}

def _words(s):
    t = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).casefold()
    w = [x for x in re.split(r"[\W_]+", t) if x]
    return [x for x in w if x not in GENERIC] or w

def name_key(s):
    """Comparable form of a division name: no accents, no punctuation, no administrative words, word order ignored."""
    return "".join(sorted(_words(s)))

def same_name(a, b):
    """True when two names plausibly name the same place: equal, contained, or close in spelling (transliterations).
    Never when they differ by a compass or rank word ("North Khorasan" / "South Khorasan" / "Khorasan")."""
    wa, wb = _words(a), _words(b)
    if not wa or not wb: return False
    if sorted(wa) == sorted(wb): return True
    if {DIRECTIONS[w] for w in wa if w in DIRECTIONS} != {DIRECTIONS[w] for w in wb if w in DIRECTIONS}: return False
    x, y = "".join(wa), "".join(wb)
    if x == y or (min(len(x), len(y)) >= 4 and (x in y or y in x)): return True
    return difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() >= 0.75

def code_name_disagreements(sub, codes, countries, names):
    """codes[i] / countries[i] / names[i] (all the names the dataset and GeoNames give the entity, for one region table).
    -> list of (index, code, CLDR English name, names, codes of the same country whose dataset name is that CLDR name)."""
    out = []
    for i, c in enumerate(codes):
        en = sub.names.get((c, "en")) if c else None
        if en is None or any(name_key(en) == name_key(n) for n in names[i]): continue
        other = [codes[j] for j in range(len(codes)) if j != i and codes[j] and countries[j] == countries[i] and any(name_key(en) == name_key(n) for n in names[j])]
        if not other and any(same_name(en, n) for n in names[i]): continue     # close enough, and not the name of a neighbour
        out.append((i, c, en, names[i], other))
    return out

EXCEPTIONS_TABLE = os.path.join(ROOT, "names", "code-name-exceptions.tsv")

def load_exceptions(path=EXCEPTIONS_TABLE):
    """code<TAB>CLDR English name<TAB>dataset name<TAB>reason; '#' comments, one header line. -> {(code, cldr, name): reason}"""
    with open(path, encoding="utf-8", newline="\n") as f:
        rows = [l.rstrip("\n").split("\t") for l in f if l.strip() and not l.startswith("#")]
    assert rows[0] == ["code", "cldr_en", "name", "reason"] and all(len(r) == 4 and all(r) for r in rows), path
    return {(r[0], r[1], r[2]): r[3] for r in rows[1:]}
