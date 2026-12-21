#!/usr/bin/env python3
"""Copy the HTML pages of Erik's recent Apps Script projects into references/erik-pages/ for reference.
   pull-pages.py [--days 30] [--user default]
Uses clasp's saved Google login (~/.clasprc.json, account erik@mymagichealer.com). If Google answers
invalid_grant / invalid_rapt, Erik must run `! clasp login` first. Prints project names only, never tokens.
Writes references/erik-pages/<project>/<file>.html plus INDEX.md (name, edited, script id, files).
Skipped on purpose: the FedEx dispute bot guide (Erik, 2026-10-25: do not use it as a reference)."""
import argparse, datetime as dt, json, os, re, urllib.parse, urllib.request

SKIP = re.compile(r"fedex.*dispute|dispute.*bot", re.I)
ap = argparse.ArgumentParser(); ap.add_argument("--days", type=int, default=30); ap.add_argument("--user", default="default")
a = ap.parse_args()
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "erik-pages")

def call(url, token=None, data=None):
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise SystemExit(f"Google refused ({e.code}): {body[:300]}\nIf it says invalid_grant or invalid_rapt, run: ! clasp login")

t = json.load(open(os.path.expanduser("~/.clasprc.json")))["tokens"][a.user]
tok = call("https://oauth2.googleapis.com/token", data=urllib.parse.urlencode({
    "client_id": t["client_id"], "client_secret": t["client_secret"],
    "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}).encode())["access_token"]
since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
q = f"mimeType='application/vnd.google-apps.script' and modifiedTime > '{since}' and trashed=false"
files, page = [], ""
while True:
    r = call("https://www.googleapis.com/drive/v3/files?" + urllib.parse.urlencode(
        {"q": q, "fields": "nextPageToken,files(id,name,modifiedTime)", "pageSize": 100, "orderBy": "modifiedTime desc", "pageToken": page}), tok)
    files += r.get("files", []); page = r.get("nextPageToken")
    if not page: break

os.makedirs(OUT, exist_ok=True)
rows = []
for f in files:
    if SKIP.search(f["name"]): print(f"skip  {f['name']} (excluded)"); continue
    content = call(f"https://script.googleapis.com/v1/projects/{f['id']}/content", tok)
    htmls = [x for x in content.get("files", []) if x.get("type") == "HTML"]
    if not htmls: print(f"none  {f['name']} (no HTML)"); continue
    d = os.path.join(OUT, re.sub(r"[^\w.-]+", "-", f["name"]).strip("-"))
    os.makedirs(d, exist_ok=True)
    for x in htmls: open(os.path.join(d, x["name"] + ".html"), "w", encoding="utf-8").write(x["source"])
    rows.append(f"| {f['name']} | {f['modifiedTime'][:10]} | `{f['id']}` | {', '.join(x['name'] + '.html' for x in htmls)} |")
    print(f"saved {f['name']} ({len(htmls)} html)")

open(os.path.join(OUT, "INDEX.md"), "w").write(
    f"# Erik's Apps Script pages (pulled {dt.date.today()}, edited in the last {a.days} days)\n\n"
    "Reference and inspiration only. Read them for layout, density and wording. Do not copy business data.\n"
    "The FedEx dispute bot guide is excluded on purpose.\n\n| Project | Edited | Script id | Files |\n| --- | --- | --- | --- |\n"
    + "\n".join(rows) + "\n")
print(f"{len(rows)} projects -> {os.path.abspath(OUT)}")
