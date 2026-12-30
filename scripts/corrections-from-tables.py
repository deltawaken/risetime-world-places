#!/usr/bin/env python3
"""Writes the rows of corrections.tsv from reviewed correction tables (tab separated, addressed by file line number).

The tables are read against the data of --base-ref (default: the commit of data version 2026.12.12+r01), not against
the working tree, so a second run gives the same file. Every table row must find in that data the text it says it
replaces; otherwise nothing is written. Rows of corrections.tsv written by hand (another source) are kept.

Tables of the directory:
- noms-neuf-pays-complets.tsv: region names (columns ligne_fichier, lang, actuel, nom, etat).
- noms-villes-<lang>.tsv: city names (columns ligne_fichier, actuel, nom_affiche, motif), the motifs of CITY_MOTIFS
  only. `nom_affiche` is the name a reader must see.
- noms-villes-pt-couches.tsv, noms-regions-pt-couches.tsv: Portuguese, addressed by gid (columns gid, couche, action,
  nom, and motif for cities). couche is pt (European file) or pt-br (Brazilian file over it). A pt-br row of action
  "retirer" carries the name of the pt layer: the build then leaves the Brazilian line empty.
Rows that do not change anything are left out.

A regional English file (en-ca, en-gb, en-us) whose source name is the replaced English name gets the same
correction: it would otherwise keep showing the old one.

Usage: corrections-from-tables.py TABLES_DIR [--base-ref REF] [--date YYYY-MM-DD]
"""
import argparse, collections, csv, gzip, os, struct, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORRECTIONS = os.path.join(ROOT, "corrections.tsv")
SOURCE = "Ferdi (CLDR + règle)"
LANGS = "ar cs de en es fr id it ja ko ms nl pl ru tr".split()
CITY_MOTIFS = {"precision_en_trop", "pays_repete", "minuscule_ou_mot_administratif", "autre_ecriture"}
EXTRA_MOTIFS = {"en": {"mot_administratif_en"}}
REGIONAL = {"en": ("en-ca", "en-gb", "en-us")}
# Rows the build of 2026.12.12+r02 reported as "correction no longer needed" (GeoNames already gives the name).
NOT_NEEDED = {(2966022, "pt-br"), (5134693, "pt-br"), (5744337, "pt-br")}

SWISS_EN_CA = (2657895, 2657907, 2658563, 2658760, 2659495, 2659810, 2660207)

def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tables"); ap.add_argument("--base-ref", default="04e78a3"); ap.add_argument("--date", default="2026-12-30")
    A = ap.parse_args()

    def blob(name):
        return subprocess.run(["git", "-C", ROOT, "show", f"{A.base_ref}:data/{name}"], capture_output=True, check=True).stdout
    cache = {}
    def lines(name):
        if name not in cache: cache[name] = blob(name).decode("utf-8").split("\n")[1:-1]
        return cache[name]
    b = blob("ids.bin"); n = struct.unpack_from("<I", b, 10)[0]; place_gids = struct.unpack_from(f"<{n}I", b, 14)
    b = blob("regions.bin"); n = struct.unpack_from("<I", b, 10)[0]; region_gids = [struct.unpack_from("<BIhh", b, 18 + 9 * i)[1] for i in range(n)]

    wanted = []   # (kind, lang, line, actuel, nom, reason, where)
    name = "noms-neuf-pays-complets.tsv"
    for r in rows(os.path.join(A.tables, name)):
        if r["lang"] in LANGS and r["lang"] != "pt":
            wanted.append(("regions", r["lang"], int(r["ligne_fichier"]), r["actuel"], r["nom"], "region_" + r["etat"], name))
    for lang in (l for l in LANGS if l != "pt"):
        name = f"noms-villes-{lang}.tsv"
        keep = CITY_MOTIFS | EXTRA_MOTIFS.get(lang, set())
        for r in rows(os.path.join(A.tables, name)):
            if r["motif"] in keep:
                wanted.append(("places", lang, int(r["ligne_fichier"]), r["actuel"], r["nom_affiche"], r["motif"], name))

    source_names = {}   # (gid, regional code) -> name of the name tables
    codes = {c for v in REGIONAL.values() for c in v} | {"pt-br"}
    for table in ("places.tsv.gz", "admin.tsv.gz"):
        with gzip.open(os.path.join(ROOT, "names", table), "rt", encoding="utf-8", newline="\n") as f:
            for line in f:
                p = line.rstrip("\n").split("\t")
                if len(p) >= 3 and p[1] in codes: source_names[(int(p[0]), p[1])] = p[2]

    out = {}; errors = []; counts = collections.Counter()
    for kind, lang, line, actuel, nom, reason, where in wanted:
        stem = "names-" if kind == "places" else "names-regions-"
        gids = place_gids if kind == "places" else region_gids
        i = line - 2
        if not 0 <= i < len(gids): errors.append(f"{where}:{line}: out of the file"); continue
        current = lines(f"{stem}{lang}.txt")[i]; intl = lines(f"{stem}int.txt")[i]
        if current != actuel: errors.append(f"{where}:{line}: expected {actuel!r}, found {current!r}"); continue
        old, new = current or intl, nom or intl
        if old == new: counts[kind, "unchanged"] += 1; continue
        key = (gids[i], lang)
        if key in out and out[key][0] != new: errors.append(f"{where}:{line}: second name for {key}"); continue
        out[key] = (new, reason); counts[kind, "written"] += 1
        for code in REGIONAL.get(lang, ()):
            if source_names.get((gids[i], code)) == old:
                out[(gids[i], code)] = (new, reason); counts[kind, "regional"] += 1
    for kind, name in (("places", "noms-villes-pt-couches.tsv"), ("regions", "noms-regions-pt-couches.tsv")):
        stem = "names-" if kind == "places" else "names-regions-"
        index = {g: i for i, g in enumerate(place_gids if kind == "places" else region_gids) if g}
        for r in rows(os.path.join(A.tables, name)):
            g, layer, nom = int(r["gid"]), r["couche"], r["nom"]
            if g not in index or layer not in ("pt", "pt-br") or not nom: errors.append(f"{name}: bad row {g} {layer}"); continue
            i = index[g]
            pt = lines(f"{stem}pt.txt")[i] or lines(f"{stem}int.txt")[i]
            current = pt if layer == "pt" else lines(f"{stem}pt-br.txt")[i] or pt
            if r["actuel_couche"] not in (current, lines(f"{stem}{layer}.txt")[i]):
                errors.append(f"{name}: {g} {layer}: expected {r['actuel_couche']!r}, found {current!r}"); continue
            unchanged = current == nom if layer == "pt" else source_names.get((g, "pt-br")) == nom
            if unchanged: counts[kind, "unchanged"] += 1; continue
            if (g, layer) in out: errors.append(f"{name}: second row for {g} {layer}"); continue
            out[(g, layer)] = (nom, r.get("motif") or f"{layer}_{r['action']}"); counts[kind, "written " + layer] += 1
    if errors: sys.exit("nothing written:\n" + "\n".join(errors[:40]) + f"\n{len(errors)} error(s)")

    for key in NOT_NEEDED & out.keys(): del out[key]
    # No macron on Japanese names: the Brazilian layer would otherwise inherit "Hyōgo" under the corrected pt name.
    out[(1862047, "pt-br")] = ("Hyogo", "pt-br_sans_macron")
    # Swiss cantons: en-ca follows en (GeoNames gives it "Canton of ...", not found in the name tables).
    for g in SWISS_EN_CA: out[(g, "en-ca")] = out[(g, "en")]
    with open(CORRECTIONS, encoding="utf-8", newline="\n") as f: old_lines = f.read().split("\n")
    head = [l for l in old_lines if l.startswith("#") or l.startswith("gid\t")]
    manual = [l for l in old_lines if l and l not in head and l.split("\t")[3] != SOURCE]
    body = ["\t".join((str(g), lang, new, SOURCE, reason, A.date)) for (g, lang), (new, reason) in sorted(out.items(), key=lambda kv: (kv[0][1], kv[0][0]))]
    with open(CORRECTIONS, "w", encoding="utf-8", newline="\n") as f: f.write("\n".join(head + manual + body) + "\n")
    for k, v in sorted(counts.items()): print(*k, v, sep="\t")
    print("rows written", len(body), "manual rows kept", len(manual))

if __name__ == "__main__":
    main()
