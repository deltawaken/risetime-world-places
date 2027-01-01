#!/usr/bin/env python3
"""Writes the rows of corrections.tsv for a reviewed table of region names (tab separated: gid, lang, name, actuel, ...).
`actuel` must be the text a reader of the data of --base-ref shows (the language's name, else the international name); a row
whose `actuel` differs is not applied and is listed. 'pt' rows of the table are written to the Brazilian layer pt-br, which
is read over pt. A row replaces any earlier correction of the same (gid, lang); other rows are kept. A German or English row also reaches the
regional layers (de-at, de-ch, en-ca, en-gb, en-us) whose source (corrections, name tables, GeoNames) still gives the replaced text, which would otherwise
show again over the new name. The data is read from git, so a second run gives the same file. No AI. Usage: corrections-from-review.py TABLE --base-ref REF --source LABEL [--date YYYY-MM-DD] [--inputs DIR]"""
import argparse, collections, csv, gzip, os, struct, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORRECTIONS = os.path.join(ROOT, "corrections.tsv")
LAYERS = {"de": ("de-at", "de-ch"), "en": ("en-ca", "en-gb", "en-us")}   # regional layers a corrected base name must also reach

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("table"); ap.add_argument("--base-ref", required=True); ap.add_argument("--source", required=True); ap.add_argument("--date", default="2027-01-01")
    ap.add_argument("--inputs", default=os.environ.get("WORLD_PLACES_INPUTS", os.path.join(ROOT, "inputs")))
    a = ap.parse_args()
    def blob(name):
        p = subprocess.run(["git", "-C", ROOT, "show", f"{a.base_ref}:data/{name}"], capture_output=True)
        return p.stdout if p.returncode == 0 else None
    def lines(name):
        b = blob(name)
        return None if b is None else b.decode("utf-8").split("\n")[1:-1]
    b = blob("regions.bin"); R = struct.unpack_from("<I", b, 10)[0]
    index = {struct.unpack_from("<BIhh", b, 18 + 9 * i)[1]: i for i in range(R)}
    intl = lines("names-regions-int.txt"); files = {}
    def shown(lang, i):
        for code in (("pt-br", "pt") if lang == "pt" else (lang,)):
            if code not in files: files[code] = lines(f"names-regions-{code}.txt")
            if files[code] and files[code][i]: return files[code][i]
        return intl[i]
    with open(a.table, encoding="utf-8", newline="") as f: table = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    out = {}; mismatches = []; counts = collections.Counter()
    for r in table:
        gid, lang, name = int(r["gid"]), r["lang"], r["name"].strip()
        if gid not in index: mismatches.append((gid, lang, "gid is not a region", r["actuel"])); continue
        now = shown(lang, index[gid])
        if now != r["actuel"]: mismatches.append((gid, lang, now, r["actuel"])); continue
        key = (gid, "pt-br" if lang == "pt" else lang)
        if key in out: sys.exit(f"two rows for {key}")
        out[key] = (name, r.get("motif") or "relecture"); counts[lang] += 1
    with open(CORRECTIONS, encoding="utf-8", newline="\n") as f: old = f.read().split("\n")
    while old and not old[-1]: old.pop()
    for base, layers in LAYERS.items():
        fixed = {g: (name, why) for (g, lang), (name, why) in out.items() if lang == base}
        if not fixed: continue
        sys.path.insert(0, os.path.join(ROOT, "scripts")); import build
        source = {k: v for k, v in build.load_alt(os.path.join(a.inputs, "alternateNamesV2.zip"), set(fixed)).items() if k[1] in layers}
        with gzip.open(os.path.join(ROOT, "names", "admin.tsv.gz"), "rt", encoding="utf-8", newline="\n") as f:
            for line in f:
                p = line.rstrip("\n").split("\t")
                if len(p) >= 3 and p[0].isdigit() and p[1] in layers and int(p[0]) in fixed: source[(int(p[0]), p[1])] = p[2]
        for l in old:
            p = l.split("\t")
            if p[0].isdigit() and p[1] in layers and int(p[0]) in fixed and p[3] != a.source: source[(int(p[0]), p[1])] = p[2]
        before = {int(r["gid"]): r["actuel"] for r in table if r["lang"] == base}
        for (g, layer), v in sorted(source.items()):
            v = build.clean(v)
            if v == before[g]: out[(g, layer)] = fixed[g]; counts[layer] += 1
            elif v != fixed[g][0]: print("LAYER KEPT", g, layer, repr(v), "| old", repr(before[g]), "| new", repr(fixed[g][0]), sep="\t")
    kept = []; replaced = 0
    for l in old:
        p = l.split("\t")
        if l and not l.startswith("#") and p[0].isdigit():
            if (int(p[0]), p[1]) in out: replaced += p[3] != a.source; continue
        kept.append(l)
    body = ["\t".join((str(g), lang, n, a.source, why, a.date)) for (g, lang), (n, why) in sorted(out.items(), key=lambda kv: (kv[0][1], kv[0][0]))]
    with open(CORRECTIONS, "w", encoding="utf-8", newline="\n") as f: f.write("\n".join(kept + body) + "\n")
    print("rows written", len(body), dict(sorted(counts.items())), "| earlier rows replaced", replaced, "| mismatches", len(mismatches))
    for m in mismatches: print("MISMATCH", *m, sep="\t")

if __name__ == "__main__":
    main()
