#!/usr/bin/env python3
"""Writes the rows of corrections.tsv that shorten the CLDR names of the Italian and Spanish provinces: leading administrative
words ("provincia di Chieti" -> "Chieti"), their trailing forms ("Chieti ili", "Toledo (província)") and footnote marks ("Navarra²").
Reads the region2 table of data/ (gid, code) and names/cldr-subdivisions.tsv.gz, so a second run gives the same file.
Rows of corrections.tsv with another source are kept. No AI. Usage: corrections-from-subdivisions.py [--data DIR] [--date YYYY-MM-DD]"""
import argparse, collections, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import subdivisions as S

CORRECTIONS = os.path.join(ROOT, "corrections.tsv")
SOURCE = "CLDR + règle"
COUNTRIES = ("ES", "IT")
PREP = r"(?:di |del |dello |della |dell[’']|dei |degli |delle |de la |de l[’']|de |des |du |d[’'])"
RULES = {   # lang -> patterns removed
    "ar": [r"^(?:مقاطعة|محافظة|منطقة) ", r"^مدينة ميتروبوليتان، "],
    "cs": [r"^(?:Autonomní provincie|Provincie|Metropolitní město) "],
    "de": [r"^(?:Provinz|Metropolitanstadt|Autonome Provinz|Autonome Gemeinschaft|Autonome Region) "],
    "en": [r" Province$", r"^Province of "],
    "es": [r"^(?:[Pp]rovincia|Ciudad metropolitana) " + PREP.replace("de la |", "")],
    "fr": [r"^(?:[Pp]rovince autonome|[Pp]rovince|[Vv]ille métropolitaine|[Cc]ommunauté forale|[Cc]ommunauté|[Pp]rincipauté|[Rr]égion) " + PREP.replace("de la |", "de la (?!Spezia)|")],
    "id": [r"^Provinsi ", r"^Metropolitan City of "],
    "it": [r"^(?:[Pp]rovincia autonoma|[Pp]rovincia|[Cc]ittà metropolitana|[Ll]ibero consorzio comunale) " + PREP + "?"],
    "ms": [r"^(?:Wilayah|Provinsi|Daearah|Autonomi) ", r"^Metropolitan City of ", r" Province$"],
    "ko": [r" 광역시$"],
    "nl": [r"^Provincie "],
    "pl": [r"^(?:Prowincja|Miejska) "],
    "pt": [r"^(?:Cidade Metropolitana|[Pp]rovíncia [Aa]ut[óô]noma|[Pp]rovíncia|[Aa]ut[óô]noma) (?:de |da |do )?", r" \([^()]*\)$"],
    "ru": [r"^(?:Провинция|метропольный город) "],
    "tr": [r" [İi]li$", r" Province$"],
}
# Removing the article with the administrative word would break these names.
EXCEPTIONS = {("IT-SP", "it"): "La Spezia", ("IT-AQ", "it"): "L’Aquila", ("IT-SP", "fr"): "La Spezia",
              ("IT-GE", "tr"): "Genoa"}   # CLDR tr has only "Metropolitan City" for Genoa: fall back to the international name

def fix(code, lang, name):
    if (code, lang) in EXCEPTIONS: return EXCEPTIONS[(code, lang)]
    n = re.sub("[¹²³]", "", name).strip()
    while True:   # until stable: "Wilayah Autonomi Trentino" carries two words
        m = n
        for p in RULES.get(lang, []): m = re.sub(p, "", m).strip()
        if m == n: break
        n = m
    return n[:1].upper() + n[1:] if n != name else name

def region2(data):
    """[(cc_index, gid)], codes, cc codes of the region2 table of a built data directory."""
    b = open(os.path.join(data, "regions2.bin"), "rb").read()
    R2 = struct.unpack_from("<I", b, 10)[0]
    tab = [struct.unpack_from("<BIhh", b, 22 + 9 * i)[:2] for i in range(R2)]
    with open(os.path.join(data, "codes-regions2.txt"), encoding="utf-8", newline="\n") as f: codes = f.read().split("\n")[1:-1]
    assert len(codes) == R2
    return tab, codes

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default=os.path.join(ROOT, "data")); ap.add_argument("--date", default="2027-01-01")
    a = ap.parse_args(); sub = S.Subdivisions(); tab, codes = region2(a.data); rows = []; counts = collections.Counter()
    for (_, gid), code in zip(tab, codes):
        if code[:2] not in COUNTRIES: continue
        for lang in ["int"] + sub.langs:
            src = "en" if lang == "int" else lang
            name = sub.names.get((code, src))
            if name is None: continue
            new = fix(code, src, name)
            if new == name: continue
            why = "appel_de_note" if re.search("[¹²³]", name) else "mot_administratif"
            rows.append((gid, lang, new, why)); counts[lang] += 1
    with open(CORRECTIONS, encoding="utf-8", newline="\n") as f: old = f.read().split("\n")
    while old and not old[-1]: old.pop()
    kept = [l for l in old if l.startswith("#") or l.startswith("gid\t") or not l or l.split("\t")[3] != SOURCE]
    body = ["\t".join((str(g), lang, new, SOURCE, why, a.date)) for g, lang, new, why in sorted(rows, key=lambda r: (r[1], r[0]))]
    with open(CORRECTIONS, "w", encoding="utf-8", newline="\n") as f: f.write("\n".join(kept + body) + "\n")
    print("rows written", len(body), dict(sorted(counts.items())))

if __name__ == "__main__":
    main()
