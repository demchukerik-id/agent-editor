"""Fetch ElevenLabs voices (your own + the shared library) into voices.json for the voice picker page."""
import json, os, sys, time, urllib.request, urllib.parse
KEY = os.environ["ELEVENLABS_API_KEY"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voices.json")

def get(path, **q):
    url = "https://api.elevenlabs.io" + path + ("?" + urllib.parse.urlencode(q) if q else "")
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"xi-api-key": KEY})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:
            print("retry", attempt, e, file=sys.stderr); time.sleep(2 + attempt * 3)
    raise SystemExit("failed: " + url)

rows = []
for v in get("/v1/voices", show_legacy="false")["voices"]:
    l = v.get("labels") or {}
    rows.append({"id": v["voice_id"], "owner": "", "name": v["name"], "g": l.get("gender", ""), "a": l.get("age", ""),
                 "acc": l.get("accent", ""), "use": l.get("use_case", ""), "desc": (v.get("description") or l.get("descriptive", ""))[:160],
                 "lang": l.get("language", "en"), "cat": "mine", "prev": v.get("preview_url", ""), "clones": 0, "use7": 0, "date": 0})
mine = {r["id"] for r in rows}
page, sort_id = 0, None
while True:
    q = {"page_size": 100, "page": page}
    d = get("/v1/shared-voices", **q)
    for v in d["voices"]:
        if v["voice_id"] in mine: continue
        rows.append({"id": v["voice_id"], "owner": v["public_owner_id"], "name": v["name"], "g": v.get("gender") or "",
                     "a": v.get("age") or "", "acc": v.get("accent") or "", "use": v.get("use_case") or "",
                     "desc": (v.get("description") or v.get("descriptive") or "")[:160], "lang": v.get("language") or "",
                     "cat": v.get("category") or "", "prev": v.get("preview_url") or "", "clones": v.get("cloned_by_count") or 0,
                     "use7": v.get("usage_character_count_7d") or 0, "date": v.get("date_unix") or 0})
    page += 1
    if page % 20 == 0: print("page", page, len(rows), file=sys.stderr)
    if not d.get("has_more"): break
seen, out = set(), []
for r in rows:
    if r["id"] not in seen: seen.add(r["id"]); out.append(r)
json.dump({"fetched": time.strftime("%Y-%m-%d %H:%M"), "voices": out}, open(OUT, "w"), separators=(",", ":"))
print(len(out), "voices ->", OUT)
