"""Download one Wikimedia Commons photo per landmark into photos/, with credits.

Runs on GitHub Actions (which can reach Commons). For each entry in photos/sources.json it tries the
named file first; if Commons doesn't have it, it searches Commons and takes the first photo.
Writes photos/<key>.jpg and photos/credits.json (title, author, license, page link).
"""
import json, re, urllib.parse, urllib.request, html, pathlib, sys

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "AdoquinGame/1.0 (https://github.com/Luifre/Adoquin)"}
root = pathlib.Path(__file__).resolve().parent.parent / "photos"

def get(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)

def strip(h):
    return html.unescape(re.sub(r"<[^>]+>", "", h or "")).strip()

def info_from(pages):
    for p in pages.values():
        ii = (p.get("imageinfo") or [None])[0]
        if ii:
            md = ii.get("extmetadata", {})
            return {"src": ii.get("thumburl") or ii["url"], "page": ii["descriptionurl"], "title": p["title"],
                    "artist": strip(md.get("Artist", {}).get("value")), "license": strip(md.get("LicenseShortName", {}).get("value"))}
    return None

common = {"action": "query", "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1000}
sources = json.loads((root / "sources.json").read_text())
credits, missing = {}, []
for key, s in sources.items():
    found = None
    try:
        found = info_from(get({**common, "titles": "File:" + s["file"], "redirects": 1})["query"]["pages"])
    except Exception as e:
        print(key, "named lookup failed:", e)
    if not found:
        try:
            q = get({**common, "generator": "search", "gsrnamespace": 6, "gsrlimit": 1, "gsrsearch": s["search"] + " filetype:bitmap"})
            found = info_from(q.get("query", {}).get("pages", {}))
        except Exception as e:
            print(key, "search failed:", e)
    if not found:
        missing.append(key); continue
    with urllib.request.urlopen(urllib.request.Request(found["src"], headers=UA), timeout=60) as r:
        (root / f"{key}.jpg").write_bytes(r.read())
    credits[key] = {k: found[k] for k in ("title", "artist", "license", "page")}
    print(key, "->", found["title"], "|", found["artist"], "|", found["license"])
(root / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2))
print("missing:", missing or "none")
sys.exit(0)
