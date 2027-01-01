#!/usr/bin/env python3
"""Writes a review table of the first-level region names as a reader of the dataset shows them, one row per region of regions.bin:
the language's name, else the international name. The CLDR English name is a hint only (no reader reads CLDR).
'pt' is the Brazilian reading (names-regions-pt-br over names-regions-pt), as the Risetime app layers them.
homonym_groups = number of groups (same country, same international place name once folded, two places or more) with a place in the region.
Standard library only. Usage: export-regions-review.py --langs cs,tr,ar --out FILE.tsv [--data DIR]"""
import argparse, collections, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import dump, subdivisions as S

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--langs", required=True); ap.add_argument("--out", required=True); ap.add_argument("--data", default=os.path.join(ROOT, "data"))
    a = ap.parse_args(); D = dump.load(a.data); sd = S.Subdivisions(); why = S.load_exceptions()
    rb = open(os.path.join(a.data, "regions.bin"), "rb").read(); R, N = struct.unpack_from("<II", rb, 10)
    tab = [struct.unpack_from("<BIhh", rb, 18 + 9 * i) for i in range(R)]; idx = struct.unpack_from(f"<{N}H", rb, 18 + 9 * R)
    with open(os.path.join(a.data, "codes-regions.txt"), encoding="utf-8", newline="\n") as f: codes = f.read().split("\n")[1:-1]
    groups = collections.defaultdict(list)
    for i, name in enumerate(D["names"]("int")): groups[(D["cc"][i], S.fold(name))].append(i)
    used = collections.Counter(); n_groups = 0
    for places in groups.values():
        if len(places) < 2: continue
        n_groups += 1
        for r in {idx[i] for i in places}:
            if r != 0xFFFF: used[r] += 1
    intl = D["kind_names"]("regions", "int"); en = D["kind_names"]("regions", "en"); langs = a.langs.split(",")
    cols = {}
    for L in langs:
        chain = [D["kind_names"]("regions", c) for c in (("pt-br", "pt") if L == "pt" else (L,))]
        cols[L] = [next(((c[i], "lang") for c in chain if c and c[i]), (intl[i], "intl")) for i in range(R)]
    head = ["gid", "iso_code", "country", "homonym_groups"] + [x for L in langs for x in (L, f"{L}_source")] + ["cldr_en_hint", "note"]
    rows = []
    for i, (c, gid, _, _) in enumerate(tab):
        cc = D["cct"][c]; code = codes[i]; hint = sd.names.get((code, "en"), "")
        note = why.get((code, hint, en[i] or intl[i]), "")
        rows.append([str(gid), code, cc, str(used[i])] + [x for L in langs for x in cols[L][i]] + [hint, note])
    rows.sort(key=lambda r: (-int(r[3]), r[2], r[1], int(r[0])))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f: f.write("".join("\t".join(r) + "\n" for r in [head] + rows))
    print(a.out, len(rows), "regions;", n_groups, "homonym groups;", sum(1 for r in rows if r[3] != "0"), "regions used by one")

if __name__ == "__main__":
    main()
