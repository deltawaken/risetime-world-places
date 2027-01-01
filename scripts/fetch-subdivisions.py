#!/usr/bin/env python3
"""Refreshes the two subdivision tables of names/ (versioned inputs of the build, pinned in SOURCES.lock "subdivisions"):
  names/cldr-subdivisions.tsv.gz  code<TAB>lang<TAB>name   ISO 3166-2 codes and names of Unicode CLDR (release CLDR_RELEASE, Unicode License v3);
                                                           a row with lang '*' marks a code CLDR lists as regular (not deprecated).
  names/wikidata-p300.tsv.gz      gid<TAB>code             Wikidata items carrying both a GeoNames id (P1566) and an ISO 3166-2 code (P300), CC0.
CLDR is pinned by release tag. Wikidata is a live service: its answer changes over time, so the committed table is the snapshot the build reads.
Run it only to take new data, then: npm run build -- --update-names-lock. No AI.
Usage: fetch-subdivisions.py [--inputs DIR] [--keep-wikidata]"""
import argparse, gzip, io, os, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CLDR_RELEASE = "release-49"
CLDR_LANGS = "ar cs de en es fr id it ja ko ms nl pl pt ru tr".split()
CLDR_URL = f"https://raw.githubusercontent.com/unicode-org/cldr/{CLDR_RELEASE}/common"
SPARQL = "https://query.wikidata.org/sparql"
QUERY = "SELECT ?gn ?code WHERE { ?item wdt:P300 ?code ; wdt:P1566 ?gn . }"
UA = "world-places-fetch/1"

def get(url, data=None, accept=None):
    h = {"User-Agent": UA}
    if accept: h["Accept"] = accept
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=180) as r: return r.read()

def iso(c):
    """CLDR 'fr32' -> 'FR-32'."""
    return f"{c[:2]}-{c[2:]}".upper()

def expand(token):
    """CLDR validity range: 'ad02~8' -> ad02 .. ad08 (the last character runs)."""
    if "~" not in token: return [token]
    a, b = token.split("~")
    return [a[:-1] + chr(c) for c in range(ord(a[-1]), ord(b) + 1)]

def write_gz(path, header, rows):
    b = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=b, mtime=0) as z:
        z.write(("\n".join(["\t".join(header)] + ["\t".join(r) for r in rows]) + "\n").encode("utf-8"))
    with open(path + ".tmp", "wb") as f: f.write(b.getvalue())
    os.replace(path + ".tmp", path); print("wrote", os.path.relpath(path, ROOT), len(rows), "rows")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inputs", default=os.environ.get("WORLD_PLACES_INPUTS", os.path.join(ROOT, "inputs")))
    ap.add_argument("--keep-wikidata", action="store_true", help="refresh the CLDR table only")
    a = ap.parse_args(); d = os.path.join(a.inputs, f"cldr-{CLDR_RELEASE}"); os.makedirs(d, exist_ok=True)
    def cldr(name, url):
        p = os.path.join(d, name)
        if not os.path.exists(p):
            print("download", url); b = get(url)
            with open(p + ".part", "wb") as f: f.write(b)
            os.replace(p + ".part", p)
        return ET.parse(p)
    rows = set()
    for i in cldr("validity.xml", f"{CLDR_URL}/validity/subdivision.xml").iter("id"):
        if i.get("idStatus") != "regular": continue
        for t in i.text.split():
            for c in expand(t): rows.add((iso(c), "*", "regular"))
    for lang in CLDR_LANGS:
        for e in cldr(f"{lang}.xml", f"{CLDR_URL}/subdivisions/{lang}.xml").iter("subdivision"):
            name = " ".join((e.text or "").split())
            if name and not e.get("alt"): rows.add((iso(e.get("type")), lang, name))
    write_gz(os.path.join(ROOT, "names", "cldr-subdivisions.tsv.gz"), ("code", "lang", "name"), sorted(rows))
    if a.keep_wikidata: return
    b = get(SPARQL, urllib.parse.urlencode({"query": QUERY}).encode(), "text/tab-separated-values").decode("utf-8")
    pairs = set()
    for line in b.split("\n")[1:]:
        p = [x.strip().strip('"') for x in line.split("\t")]
        if len(p) == 2 and p[0].isdigit() and p[1]: pairs.add((int(p[0]), p[1].upper()))
    if len(pairs) < 3000: sys.exit(f"Wikidata answered only {len(pairs)} pairs: table not written")
    write_gz(os.path.join(ROOT, "names", "wikidata-p300.tsv.gz"), ("gid", "code"), [(str(g), c) for g, c in sorted(pairs)])

if __name__ == "__main__":
    main()
