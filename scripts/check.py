"""Cheap freshness check (HEAD requests only, no download). One line per source: up to date / changed / unknown, plus data age.
Compares what the servers advertise with SOURCES.lock (the lock stores the HEAD metadata seen by fetch.py).
Exit 0 always, unless --strict (non-zero when something changed or the data is older than --max-age-days, default 180).
Usage: check.py [--strict] [--max-age-days N] [--timeout S]"""
import argparse, datetime, json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
UA = "world-places-check/1"
GEONAMES = ["allCountries.zip", "alternateNamesV2.zip", "countryInfo.txt"]

def head(url, timeout):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r: return dict(r.headers)

def get_json(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true"); ap.add_argument("--max-age-days", type=int, default=180)
    ap.add_argument("--timeout", type=float, default=20)
    a = ap.parse_args()
    lp = os.path.join(ROOT, "SOURCES.lock")
    if not os.path.exists(lp): print("unknown: SOURCES.lock missing (npm run fetch)"); sys.exit(1 if a.strict else 0)
    lock = json.load(open(lp)); bad = 0
    age = (datetime.date.today() - datetime.date.fromisoformat(lock["fetchedOn"])).days
    for n in GEONAMES:
        meta = lock["inputs"].get(n, {}); seen = meta.get("head", {})
        try:
            h = {k.lower(): v for k, v in head(meta.get("url", f"https://download.geonames.org/export/dump/{n}"), a.timeout).items()}
            now = {k: h.get(k) for k in ("last-modified", "etag", "content-length")}
            if not seen: st = "unknown (the lock has no HEAD metadata; rerun fetch --update-lock)"
            elif now == seen: st = "up to date"
            else: st = f"changed (server {now.get('last-modified')} / lock {seen.get('last-modified')})"
        except Exception as e: st = f"unknown ({type(e).__name__})"
        print(f"{n}: {st}"); bad += not st.startswith("up to date")
    tz = lock["inputs"].get("timezones.geojson.zip", {}); pinned = tz.get("url", "").split("/download/")[-1].split("/")[0]
    try:
        tag = get_json("https://api.github.com/repos/evansiroky/timezone-boundary-builder/releases/latest", a.timeout)["tag_name"]
        st = "up to date" if tag == pinned else f"changed (latest {tag}, pinned {pinned})"
    except Exception as e: st = f"unknown ({type(e).__name__})"
    print(f"timezone-boundary-builder: {st}"); bad += not st.startswith("up to date")
    for n, v in sorted(lock["inputs"].items()):   # OSM / Wikidata plug-ins: no server check, age only
        if n.startswith(("osm", "wikidata")): print(f"{n}: age {age} d (no server check)")
    print(f"data age: {age} days (fetchedOn {lock['fetchedOn']}, limit {a.max_age_days})")
    if age > a.max_age_days: bad += 1; print("data too old")
    if a.strict and bad: sys.exit(2)

if __name__ == "__main__":
    main()
