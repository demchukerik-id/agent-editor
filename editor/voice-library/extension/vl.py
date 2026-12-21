"""Voice Library data helper (runs in WSL, started by extension.js only while the page is open).

  vl.py list                 the voices on the page (saved or in use by an agent), as JSON
  vl.py popular [N|all]      the N (40) most cloned top catalog voices, or all of them, for the find screen
  vl.py refresh              fetch the ElevenLabs catalog with each voice's verified models (a few minutes, run by hand)
  vl.py assign NAME ID [VOICE]   changes go through the `agent-voice` CLI, then print `list`;
  vl.py add NAME ID              assign saves a catalog voice to the library first, as VOICE
  vl.py order ID...              the user's order of the cards, kept beside voices.json
  vl.py volume ID 0-100          how loud that voice plays for every agent using it
  vl.py drop ID                  delete a voice: out of the library, and its agents get another voice

Reads ~/.config/agent-voice/voices.json through agent-voice's own code, never writes it. The card order
is this page's own file, voice-library-order.json in the same folder.
Voice names, taglines and preview clips come from the catalog; voices missing there are looked up
once on ElevenLabs and kept in ~/.cache/voice-library/meta.json.
"""
import json, os, pickle, subprocess, sys, time
from importlib.machinery import SourceFileLoader

HOME = os.path.expanduser("~")
CLI = os.environ.get("VOICE_LIBRARY_CLI", os.path.join(HOME, ".local/bin/agent-voice"))
# Voice Library's own catalog (vl.py refresh) has each voice's verified models; agent-voice's voice-picker
# catalog is the fallback until the first refresh.
OWN_CATALOG = os.path.join(HOME, ".cache/voice-library/catalog.json")
CATALOG = os.environ.get("VOICE_LIBRARY_CATALOG") or (OWN_CATALOG if os.path.exists(OWN_CATALOG)
                                                      else os.path.join(HOME, "agent-editor/tools/claude-code/agent-voice/voice-picker/voices.json"))
# The find screen lists only the best voices: professional clones verified in English for this model,
# the one agent-voice speaks with (ElevenLabs' newest).
TOP_MODEL = "eleven_v4_turbo"
META = os.environ.get("VOICE_LIBRARY_META", os.path.join(HOME, ".cache/voice-library/meta.json"))
RETRY_MISS = 86400      # a voice ElevenLabs did not know is asked about again after a day
RETRY_OFFLINE = 600     # a lookup that could not reach ElevenLabs waits 10 minutes, so offline opens stay fast
MAX_FETCH = 4           # ElevenLabs lookups per run (5 s each at most); the rest wait for the next open
MAX_META = 2000         # meta cache cap: oldest entries dropped past this

av = SourceFileLoader("agent_voice", os.path.realpath(CLI)).load_module()


def split_name(full):
    name, _, tag = full.partition(" - ")
    return name.strip(), tag.strip()


SLIM = os.path.join(HOME, ".cache/voice-library/catalog.pickle")
SLIM_VERSION = 6        # bump when FIELDS change
FIELDS = ("id", "name", "acc", "use", "desc", "prev", "clones", "cat", "models")


def catalog_rows():
    """The voice-picker catalog, read from a slim copy in the cache (about 6x faster than the 13 MB
    JSON), which is rebuilt whenever the catalog file is newer."""
    try:
        src = os.path.getmtime(CATALOG)       # any change, older or newer, rebuilds
        with open(SLIM, "rb") as f:
            slim = pickle.load(f)
        if slim["v"] == SLIM_VERSION and slim["src"] == src:
            return slim["rows"]
    except Exception:                           # missing, stale, garbled or an older layout: rebuild
        pass
    try:
        with open(CATALOG) as f:
            rows = [{k: r.get(k, "") for k in FIELDS} for r in json.load(f)["voices"]]
        for r in rows:
            r["_t"] = top(r)
            del r["models"], r["cat"]
    except (OSError, ValueError, KeyError):
        return []
    os.makedirs(os.path.dirname(SLIM), exist_ok=True)
    tmp = f"{SLIM}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        pickle.dump({"v": SLIM_VERSION, "src": src, "rows": rows}, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, SLIM)
    return rows


def fetch_meta(vid):
    """One voice from ElevenLabs (your account first, then the shared library): its metadata,
    {"miss": 1} when ElevenLabs answered and does not know it, None when it could not be asked."""
    import urllib.error, urllib.request         # only here: the import costs ~24 ms on every other call
    key = av.api_key()
    if not key:
        return None
    for url in (f"https://api.elevenlabs.io/v1/voices/{vid}", f"https://api.elevenlabs.io/v1/shared-voices?voice_id={vid}"):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"xi-api-key": key}), timeout=5))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 422):
                continue
            return None
        except Exception:
            return None
        if "voices" in d:                       # the search can return other voices: keep only this id
            d = next((v for v in d["voices"] if v.get("voice_id") == vid), None)
        if not d or d.get("voice_id") != vid:
            continue
        labels = d.get("labels") or {}
        name, tag = split_name(d.get("name", ""))
        return {"name": name, "tag": tag or (d.get("description") or "")[:80],
                "acc": d.get("accent") or labels.get("accent", ""), "prev": d.get("preview_url") or ""}
    return {"miss": 1}


def load_meta(ids, recheck=False):
    try:
        with open(META) as f:
            meta = json.load(f)
    except (OSError, ValueError):
        meta = {}
    now = time.time()
    need = [i for i in ids if i not in meta or (meta[i].get("miss") and now - meta[i]["t"] > RETRY_MISS)
            or (meta[i].get("offline") and (recheck or now - meta[i]["t"] > RETRY_OFFLINE))]
    if not need:
        return meta
    rows = {r["id"]: r for r in catalog_rows() if r["id"] in need}
    fetches = 0
    for i in need:
        r = rows.get(i)
        if r:
            name, tag = split_name(r["name"])
            m = {"name": name, "tag": tag, "acc": r.get("acc", ""), "prev": r.get("prev", "")}
        elif fetches < MAX_FETCH:
            fetches += 1
            m = fetch_meta(i) or {"offline": 1}  # offline or no key: asked again after RETRY_OFFLINE
        else:
            continue
        m["t"] = time.time()
        meta[i] = m
    if len(meta) > MAX_META:
        meta = dict(sorted(meta.items(), key=lambda kv: kv[1].get("t", 0))[-MAX_META:])
    os.makedirs(os.path.dirname(META), exist_ok=True)
    with open(META + ".tmp", "w") as f:
        json.dump(meta, f)
    os.replace(META + ".tmp", META)
    return meta


def listing():
    cfg = av.load_cfg()
    lib = {}                                    # id -> its library names (one id can be saved twice)
    for n, i in cfg["library"].items():
        lib.setdefault(i, []).append(n)
    # Only voices in use or saved: the unused pool voices stay in the config for new agents, off the page (Erik, 2026-11-08).
    ids = list(dict.fromkeys(list(cfg["library"].values()) + list(cfg["agents"].values())))
    # The user's order first (cards they moved), then any voice it does not name yet, in config order.
    rank = {i: n for n, i in enumerate(load_order())}
    ids.sort(key=lambda i: rank.get(i, len(rank)))
    meta = load_meta(ids)
    voices = []
    for i in ids:
        m = meta.get(i, {})
        voices.append({"id": i, "name": (lib.get(i) or [None])[0] or av.VOICE_NAMES.get(i) or m.get("name") or i,
                       "tag": m.get("tag", ""), "acc": m.get("acc", ""), "prev": m.get("prev", ""),
                       "lib": lib.get(i, []), "agents": sorted(a for a, v in cfg["agents"].items() if v == i),
                       "vol": cfg.get("voice_volume", {}).get(i, 1)})
    return {"voices": voices}


def order_file():
    return os.path.join(os.path.dirname(av.CFG), "voice-library-order.json")


def load_order():
    try:
        with open(order_file()) as f:
            return [i for i in json.load(f) if isinstance(i, str)]
    except (OSError, ValueError, TypeError):
        return []


def save_order(ids):
    p = order_file()
    with open(p + ".tmp", "w") as f:
        json.dump(list(dict.fromkeys(ids)), f)
    os.replace(p + ".tmp", p)


def drop(vid):
    """Delete a voice: its library names and its volume go, an agent that is open now moves to a free
    pool voice, and an agent that is gone loses its entry (it would get a pool voice if it ever spoke again)."""
    cfg, live = av.load_cfg(), av.live_agents()
    for name in [n for n, i in cfg["library"].items() if i == vid]:
        cli("library", "rm", name)
    taken = set(cfg["agents"].values()) - {vid}
    for a in [a for a, v in cfg["agents"].items() if v == vid]:
        pick = a in live and (next((p for p in cfg["pool"] if p != vid and p not in taken), None)
                              or next((p for p in cfg["pool"] if p != vid), None))
        if pick:
            cli("assign", a, pick)
            taken.add(pick)
        else:
            cli("unassign", a)
    cli("voice-volume", vid, "100")            # its own level goes with it (100 removes the entry)


def top(r):
    """One of the highest-quality voices (see TOP_MODEL); every voice counts when the catalog has no model data."""
    if "_t" in r:                               # worked out once when the slim copy was built
        return r["_t"]
    return "models" not in r or r["models"] == "" or (r["cat"] in ("professional", "mine") and TOP_MODEL in r["models"])


def refresh():
    """Fetch every shared ElevenLabs voice (and the account's own) with the models it is verified for
    in English, into OWN_CATALOG. 220 pages of 100; about 3 minutes."""
    import urllib.parse, urllib.request
    key = av.api_key()
    if not key:
        raise SystemExit("No ElevenLabs key.")

    def get(path, **q):
        url = "https://api.elevenlabs.io" + path + ("?" + urllib.parse.urlencode(q) if q else "")
        for attempt in range(4):
            try:
                return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"xi-api-key": key}), timeout=60))
            except Exception:
                time.sleep(2 + attempt * 3)
        raise SystemExit("ElevenLabs did not answer: " + url)

    def models(v):
        return sorted({m.get("model_id", "") for m in v.get("verified_languages") or [] if m.get("language") == "en"})

    rows, seen = [], set()
    for v in get("/v1/voices", show_legacy="false")["voices"]:
        l = v.get("labels") or {}
        rows.append({"id": v["voice_id"], "name": v["name"], "g": l.get("gender", ""), "a": l.get("age", ""), "acc": l.get("accent", ""),
                     "use": l.get("use_case", ""), "desc": (v.get("description") or l.get("descriptive", ""))[:200], "lang": l.get("language", "en"),
                     "prev": v.get("preview_url") or "", "clones": 0, "cat": "mine", "models": [TOP_MODEL]})
        seen.add(v["voice_id"])
    page = 0
    while True:
        d = get("/v1/shared-voices", page_size=100, page=page)
        for v in d["voices"]:
            if v["voice_id"] in seen:
                continue
            seen.add(v["voice_id"])
            rows.append({"id": v["voice_id"], "name": v["name"], "g": v.get("gender") or "", "a": v.get("age") or "",
                         "acc": v.get("accent") or "", "use": v.get("use_case") or "",
                         "desc": (v.get("description") or v.get("descriptive") or "")[:200], "lang": v.get("language") or "",
                         "prev": v.get("preview_url") or "", "clones": v.get("cloned_by_count") or 0,
                         "cat": v.get("category") or "", "models": models(v)})
        page += 1
        if not d.get("has_more"):
            break
    os.makedirs(os.path.dirname(OWN_CATALOG), exist_ok=True)
    with open(OWN_CATALOG + ".tmp", "w") as f:
        json.dump({"fetched": time.strftime("%Y-%m-%d %H:%M"), "voices": rows}, f, separators=(",", ":"))
    os.replace(OWN_CATALOG + ".tmp", OWN_CATALOG)
    return {"voices": len(rows), "top": sum(map(top, rows))}


def row_out(r):
    """A catalog row as the page shows it."""
    name, tag = split_name(r["name"])
    return {"id": r["id"], "name": name, "tag": tag or r.get("desc", "")[:80], "acc": r.get("acc", ""),
            "use": r.get("use", "").replace("_", " "), "prev": r.get("prev", "")}


def popular(n=40):
    return [row_out(r) for r in sorted(filter(top, catalog_rows()), key=lambda r: -r.get("clones", 0))[:n]]


def cli(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True, timeout=10)
    if r.returncode:
        raise SystemExit((r.stderr or r.stdout).strip() or f"agent-voice {args[0]} failed")


def main(argv):
    cmd, rest = (argv[0], argv[1:]) if argv else ("list", [])
    if cmd == "refresh":
        out = refresh()
    elif cmd == "popular":            # popular [N|all]: the N most cloned (40 by default)
        out = popular(None if rest[:1] == ["all"] else int(rest[0]) if rest and rest[0].isdigit() else 40)
    else:
        if cmd == "assign" and len(rest) in (2, 3):
            # A voice in use is always in the library: one from the catalog is saved there first.
            cfg = av.load_cfg()
            if len(rest) == 3 and rest[1] not in cfg["library"].values() and rest[1] not in cfg["pool"] \
                    and rest[1] not in av.VOICE_NAMES:
                taken, name, i = {n.lower() for n in cfg["library"]}, rest[2].strip()[:40] or "Voice", 2
                base = name
                while name.lower() in taken:
                    name, i = f"{base} {i}", i + 1
                cli("library", "add", name, rest[1])
            cli("assign", *rest[:2])
        elif cmd == "add" and len(rest) == 2:
            m = load_meta([rest[1]], recheck=True).get(rest[1])
            if not m or m.get("offline"):
                raise SystemExit("Could not reach ElevenLabs to check this voice id. Try again later.")
            if m.get("miss"):
                raise SystemExit(f"ElevenLabs has no voice with id {rest[1]}.")
            cli("library", "add", *rest)
        elif cmd == "order" and rest:
            save_order(rest)
        elif cmd == "volume" and len(rest) == 2:
            cli("voice-volume", *rest)
        elif cmd == "drop" and len(rest) == 1:
            drop(rest[0])
        elif cmd != "list":
            raise SystemExit(__doc__)
        out = listing()
    json.dump(out, sys.stdout, separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1:])
