"""Builds dist/world-places-<dataVersion>.zip from data/ + FORMAT.md + LICENSE-DATA.md + ATTRIBUTION.md, prints sha256 and size,
and adds/updates the entry in releases.json. The zip is deterministic (sorted names, fixed timestamps).
Usage: package.py"""
import datetime, hashlib, json, os, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "deltawaken/risetime-world-places"

def main():
    man = json.load(open(os.path.join(ROOT, "data", "MANIFEST.json"), encoding="utf-8"))
    dv = man["dataVersion"]; name = f"world-places-{dv}.zip"
    dist = os.path.join(ROOT, "dist"); os.makedirs(dist, exist_ok=True); path = os.path.join(dist, name)
    members = [(f"data/{f}", os.path.join(ROOT, "data", f)) for f in sorted(os.listdir(os.path.join(ROOT, "data")))]
    members += [(f, os.path.join(ROOT, f)) for f in ("FORMAT.md", "LICENSE-DATA.md", "ATTRIBUTION.md")]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for arc, p in sorted(members):
            zi = zipfile.ZipInfo(arc, (1980, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = 0o644 << 16
            z.writestr(zi, open(p, "rb").read(), compresslevel=9)
    h = hashlib.sha256(open(path, "rb").read()).hexdigest(); size = os.path.getsize(path)
    d = str(dv)
    entry = {"version": man["dataVersionText"], "dataVersion": dv, "tag": f"v{dv}", "date": f"{d[0:4]}-{d[4:6]}-{d[6:8]}", "zip": name,
             "url": f"https://github.com/{REPO}/releases/download/v{dv}/{name}", "size": size, "sha256": h,
             "places": man["count"], "schema": man["schema"]}
    rp = os.path.join(ROOT, "releases.json")
    rel = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else []
    rel = [r for r in rel if r["dataVersion"] != dv] + [entry]; rel.sort(key=lambda r: r["dataVersion"], reverse=True)
    with open(rp, "w", encoding="utf-8") as f: json.dump(rel, f, indent=1, ensure_ascii=False); f.write("\n")
    cp = os.path.join(ROOT, "CHANGELOG-DATA.md"); cl = open(cp, encoding="utf-8").read()
    if f"## {man['dataVersionText']} " not in cl:
        e = (f"## {man['dataVersionText']} (schema {man['schema']})\n- Sources: see `SOURCES.lock` and `data/SOURCES.md`.\n"
             f"- Places: {man['count']}.\n- Zip: `{name}`, sha256 `{h}`.\n\n")
        i = cl.find("\n## "); cl = (cl[:i + 1] + e + cl[i + 1:]) if i >= 0 else cl.rstrip("\n") + "\n\n" + e
        open(cp, "w", encoding="utf-8").write(cl)
    print(f"{name} {size} bytes sha256 {h}")

if __name__ == "__main__":
    main()
