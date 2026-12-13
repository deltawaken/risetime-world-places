"""Rewrites, inside README.md, the numbers between <!--n:KEY-->...<!--/n--> markers (from data/MANIFEST.json) and the
Downloads table between <!-- releases:start --> and <!-- releases:end --> (from releases.json), with a blank line on each side
so kramdown (GitHub Pages) does not swallow the table into the HTML comment block. Nothing else is touched:
GitHub Pages renders README.md itself. Usage: pages.py"""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def fmt_size(n): return f"{n/1048576:.2f} MB"

def main():
    man = json.load(open(os.path.join(ROOT, "data", "MANIFEST.json"), encoding="utf-8"))
    rp = os.path.join(ROOT, "releases.json")
    rel = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else []
    rows = [f'| {r["version"]} | {r["date"]} | [{r["zip"]}]({r["url"]}) | {fmt_size(r["size"])} | `{r["sha256"]}` |' for r in rel]
    table = "\n".join(["| Version | Date | Zip | Size | SHA-256 |", "|---|---|---|---|---|"] + (rows or ["| No release yet. | | | | |"]))
    gz = lambda k: man["files"][k]["gzip9"]
    langs = [k for k in man["files"] if k.startswith("names-") and k != "names-int.txt" and not k.startswith(("names-regions-", "names-countries-"))]
    nums = {"places": f"{man['count']:,}".replace(",", " "), "countries": str(man["ccUsed"]), "languages": str(len(langs)),
            "mb": f"{(gz('places.bin') + gz('names-int.txt') + gz('names-en.txt')) / 1e6:.1f}"}
    path = os.path.join(ROOT, "README.md")
    s = open(path, encoding="utf-8").read()
    for k, v in nums.items():
        s, n = re.subn(rf"<!--n:{k}-->.*?<!--/n-->", lambda m: f"<!--n:{k}-->{v}<!--/n-->", s)
        if n != 1: raise SystemExit(f"README.md: marker n:{k} found {n} times, expected 1")
    s, n = re.subn(r"<!-- releases:start -->.*?<!-- releases:end -->", lambda m: f"<!-- releases:start -->\n\n{table}\n\n<!-- releases:end -->", s, flags=re.S)
    if n != 1: raise SystemExit("README.md: releases markers not found exactly once")
    open(path, "w", encoding="utf-8").write(s)
    print(f"README.md updated: {nums}, {len(rel)} release(s)")

if __name__ == "__main__":
    main()
