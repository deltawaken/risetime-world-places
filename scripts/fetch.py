"""Downloads the pinned inputs into the inputs directory and writes/checks SOURCES.lock.
Inputs dir: --inputs DIR or env WORLD_PLACES_INPUTS (default ./inputs). Existing files are reused when their sha256 matches the lock.
Without a lock: downloads, then WRITES the lock (first run of a new data version). With a lock: any sha256 mismatch is an error
unless --update-lock (GeoNames dumps change daily: refreshing the data = --update-lock, then review the diff of SOURCES.lock).
--update-lock RE-DOWNLOADS every input (new data version) and resolves the latest timezone-boundary-builder release tag
through the GitHub API (releases/latest, field tag_name); without --update-lock the tag pinned in SOURCES.lock is used (no network lookup). --offline hashes the files already in the inputs dir.
Usage: fetch.py [--inputs DIR] [--update-lock] [--offline]"""
import argparse, datetime, hashlib, json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
LOCK = os.path.join(ROOT, "SOURCES.lock")
TZBB_API = "https://api.github.com/repos/evansiroky/timezone-boundary-builder/releases/latest"

def latest_tzbb():
    """Latest timezone-boundary-builder release tag (e.g. '2026f') from the GitHub API."""
    hdr = {"User-Agent": "world-places-fetch/1", "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"): hdr["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        with urllib.request.urlopen(urllib.request.Request(TZBB_API, headers=hdr), timeout=60) as r: tag = json.load(r)["tag_name"]
    except Exception as e:
        sys.exit(f"cannot resolve the latest timezone-boundary-builder release ({TZBB_API}): {e}")
    if not tag or not all(c.isalnum() or c in "._-" for c in tag): sys.exit(f"unexpected tag_name {tag!r}")
    return tag

def pinned_tzbb(lock):
    """Tag of the timezone input pinned in the lock, or None."""
    u = (lock or {}).get("inputs", {}).get("timezones.geojson.zip", {}).get("url", "")
    parts = u.split("/releases/download/")
    return parts[1].split("/")[0] if len(parts) == 2 else None

def inputs_for(TZBB):
    return {
    "allCountries.zip": {"url": "https://download.geonames.org/export/dump/allCountries.zip", "release": "GeoNames daily dump"},
    "alternateNamesV2.zip": {"url": "https://download.geonames.org/export/dump/alternateNamesV2.zip", "release": "GeoNames daily dump"},
    "countryInfo.txt": {"url": "https://download.geonames.org/export/dump/countryInfo.txt", "release": "GeoNames daily dump"},
    "timezones.geojson.zip": {
        "url": f"https://github.com/evansiroky/timezone-boundary-builder/releases/download/{TZBB}/timezones.geojson.zip",
        "release": f"timezone-boundary-builder {TZBB} (land)"},
    }

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def head_meta(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "world-places-fetch/1"})
        with urllib.request.urlopen(req, timeout=20) as r:
            h = {k.lower(): v for k, v in r.headers.items()}
        return {k: h.get(k) for k in ("last-modified", "etag", "content-length")}
    except Exception:
        return {}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inputs", default=os.environ.get("WORLD_PLACES_INPUTS", os.path.join(ROOT, "inputs")))
    ap.add_argument("--update-lock", action="store_true"); ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(); os.makedirs(a.inputs, exist_ok=True)
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else None
    tz = latest_tzbb() if (a.update_lock or lock is None or not pinned_tzbb(lock)) else pinned_tzbb(lock)
    INPUTS = inputs_for(tz); print("timezone-boundary-builder release", tz)
    new = {"lockVersion": 1, "fetchedOn": datetime.date.today().isoformat(), "inputs": {}}
    if lock and not a.update_lock: new["fetchedOn"] = lock["fetchedOn"]
    bad = 0
    for name, meta in INPUTS.items():
        p = os.path.join(a.inputs, name); want = lock["inputs"][name]["sha256"] if lock and name in lock["inputs"] and not a.update_lock else None
        if not os.path.exists(p) or (a.update_lock and not a.offline) or (want and sha256(p) != want and not a.offline):
            if a.offline: sys.exit(f"missing {p} (--offline)")
            print("download", meta["url"]); urllib.request.urlretrieve(meta["url"], p + ".part"); os.replace(p + ".part", p)
        h = sha256(p)
        if want and h != want:
            print(f"MISMATCH {name}: lock {want} file {h}"); bad += 1
        new["inputs"][name] = {"url": meta["url"], "release": meta["release"], "sha256": h, "size": os.path.getsize(p)}
        if name.endswith(("countryInfo.txt", "Countries.zip", "V2.zip")):
            new["inputs"][name]["head"] = head_meta(meta["url"])
        elif lock and name in lock["inputs"] and "head" in lock["inputs"][name] and h == lock["inputs"][name]["sha256"]:
            new["inputs"][name]["head"] = lock["inputs"][name]["head"]
        print("ok" if not want or h == want else "BAD", name, h[:12], os.path.getsize(p))
    for k in ("names", "subdivisions"):   # pins of names/, maintained by build.py --update-names-lock
        if lock and k in lock: new[k] = lock[k]
    if bad: sys.exit("inputs differ from SOURCES.lock; rerun with --update-lock to accept the new data (new data version)")
    if lock is None or a.update_lock:
        with open(LOCK + ".tmp", "w") as f: json.dump(new, f, indent=1, sort_keys=True); f.write("\n")
        os.replace(LOCK + ".tmp", LOCK); print("wrote", LOCK)

if __name__ == "__main__":
    main()
