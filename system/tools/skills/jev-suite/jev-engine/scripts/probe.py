#!/usr/bin/env python3
"""Dump what is actually on a page, so playbooks are written from facts.

    probe.py <url-substring|tab-id>            what is on that tab now
    probe.py <substring> --click '<css>'       click it, then dump again
    probe.py <substring> --focus '<css>'       focus it, then dump (opens 1Password)
    probe.py <substring> --shot out.png        also save a screenshot
    probe.py --list                            every open tab

Works against Erik's already-authenticated Chrome, so it sees logged-in
screens and browser-extension UI that an external crawler never can. It
reports every interactive element with its label, id, data-testid, and box,
which is exactly what a playbook step needs to address something.

Nothing here changes data. --click and --focus are the only actions, and they
are the ones a playbook would perform anyway.
"""
import argparse, base64, importlib.util, json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("jev_agent", os.path.join(HERE, "jev_agent.py"))
ja = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ja)

PORT = 9334

DUMP = r"""(() => {
  const vis = e => { const r = e.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none'; };
  const box = e => { const r = e.getBoundingClientRect();
    return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; };
  const label = e => (e.getAttribute('aria-label') || (e.labels && e.labels[0] && e.labels[0].innerText) ||
    e.placeholder || e.title || e.name || (e.innerText || e.value || '').replace(/\s+/g, ' ').trim()).slice(0, 70);
  const ident = e => {
    const bits = [];
    if (e.id) bits.push(/^[A-Za-z_-]/.test(e.id) ? '#' + e.id : `[id="${e.id}"]`);   // an id starting with a digit is not a valid bare selector
    if (e.getAttribute('aria-label')) bits.push(`[aria-label="${e.getAttribute('aria-label')}"]`);   // say WHERE the label came from, a title lookalike cost an hour
    for (const a of e.attributes) if (a.name.startsWith('data-') && a.value && a.value.length < 40) bits.push(`[${a.name}="${a.value}"]`);
    if (e.name) bits.push(`[name="${e.name}"]`);
    if (e.title) bits.push(`[title="${e.title}"]`);
    return bits.slice(0, 3);
  };
  const pick = sel => [...document.querySelectorAll(sel)].filter(vis).slice(0, 120).map(e => ({
    tag: e.tagName.toLowerCase(), label: label(e), ident: ident(e), box: box(e),
    cls: (e.className || '').toString().slice(0, 50), type: e.type || null, value: (e.value || '').slice(0, 40) || null,
  }));

  const custom = [...document.querySelectorAll('*')].filter(e => e.tagName.includes('-')).filter(vis)
    .map(e => ({tag: e.tagName.toLowerCase(), box: box(e)}));
  const tables = [...document.querySelectorAll('table, [role=grid], .ag-root, .k-grid')].filter(vis).map(t => ({
    what: t.tagName.toLowerCase() + '.' + (t.className || '').toString().slice(0, 30),
    headers: [...t.querySelectorAll('th, .ag-header-cell, [role=columnheader]')].map(h =>
      (h.getAttribute('col-id') || h.getAttribute('data-field') || (h.innerText || '').replace(/\s+/g, ' ').trim()).slice(0, 30)).slice(0, 40),
    rows: t.querySelectorAll('tbody tr, .ag-row, [role=row]').length,
  }));
  const store = {};
  try { for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i);
    store[k] = (localStorage.getItem(k) || '').slice(0, 120); } } catch (e) {}

  return JSON.stringify({
    url: location.href, title: document.title, ready: document.readyState,
    buttons: pick('button, [role=button], input[type=submit], input[type=button]'),
    links: pick('a[href]').slice(0, 40),
    inputs: pick('input, textarea, select, [contenteditable=true]'),
    menuish: pick('[role=menu], [role=listbox], [role=dialog], [aria-modal=true]'),
    custom_elements: custom.slice(0, 20),
    tables: tables,
    iframes: [...document.querySelectorAll('iframe')].map(f => (f.src || '(inline)').slice(0, 80)),
    localStorage: store,
    text: (document.body ? document.body.innerText : '').replace(/\n{2,}/g, '\n').slice(0, 1500),
  });
})()"""


def gateway():
    return subprocess.run(["ip", "route", "show", "default"],
                          capture_output=True, text=True).stdout.split()[2]


def tabs(gw):
    return json.loads(urllib.request.urlopen(f"http://{gw}:{PORT}/json", timeout=10).read())


def find(gw, needle):
    for t in tabs(gw):
        if t.get("type") != "page":
            continue
        if t.get("id", "").startswith(needle) or needle.lower() in t.get("url", "").lower() or needle.lower() in (t.get("title") or "").lower():
            return t
    sys.exit(f"no open tab matching {needle!r}. Run with --list to see them.")


def evaluate(c, js, tries=12):
    """A page mid-navigation answers with nothing. Wait it out."""
    for _ in range(tries):
        raw = ja.ev(c, js)
        if raw:
            return raw
        time.sleep(0.5)
    return None


def show(d):
    print(f"\n=== {d['title']}  [{d['ready']}]\n=== {d['url']}\n")
    for name in ("inputs", "buttons", "menuish"):
        rows = d.get(name) or []
        if not rows:
            continue
        print(f"--- {name} ({len(rows)})")
        for e in rows:
            ident = " ".join(e["ident"]) or f".{e['cls'].split()[0]}" if e["cls"] else ""
            val = f"  value={e['value']!r}" if e.get("value") else ""
            print(f"  {e['tag']:<9} {e['label'][:44]:<44} {ident[:46]:<46} {e['box']}{val}")
        print()
    if d.get("custom_elements"):
        print("--- custom elements (extension UI lives here)")
        for e in d["custom_elements"]:
            print(f"  {e['tag']:<28} {e['box']}")
        print()
    for t in d.get("tables") or []:
        print(f"--- table {t['what']}  rows={t['rows']}")
        print(f"    headers: {', '.join(h for h in t['headers'] if h)}")
    if d.get("iframes"):
        print("\n--- iframes")
        for f in d["iframes"]:
            print("  " + f)
    if d.get("localStorage"):
        print("\n--- localStorage (scoping often hides here)")
        for k, v in list(d["localStorage"].items())[:15]:
            print(f"  {k[:46]:<46} {v[:70]}")
    print("\n--- text\n" + "\n".join("  " + l for l in (d.get("text") or "").splitlines()[:25]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", nargs="?")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--click", help="CSS of something to click first (trusted click)")
    ap.add_argument("--focus", help="CSS of a field to focus first, which opens 1Password's menu")
    ap.add_argument("--wait", type=float, default=1.5, help="seconds to settle after a click or focus")
    ap.add_argument("--shot", help="save a screenshot here as well")
    ap.add_argument("--json", help="write the raw dump here")
    a = ap.parse_args()

    gw = gateway()
    if a.list or not a.target:
        for t in tabs(gw):
            if t.get("type") == "page":
                print(f"{t['id'][:8]}  {(t.get('title') or '')[:34]:<34} {t['url'][:70]}")
        return 0

    tab = find(gw, a.target)
    try:
        c = ja.CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
        c.send_command("Runtime.enable")
    except Exception as e:
        print(f"that tab is not answering ({type(e).__name__}), it is probably closed or crashed")
        print(f"  {tab['url'][:90]}")
        return 1
    c.send_command("Page.bringToFront")
    time.sleep(0.4)

    for sel, why in ((a.click, "click"), (a.focus, "focus")):
        if not sel:
            continue
        raw = evaluate(c, f"""(() => {{ const e = document.querySelector({json.dumps(sel)}); if (!e) return null;
            e.scrollIntoView({{block: 'center'}}); const r = e.getBoundingClientRect();
            return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}}); }})()""")
        if not raw:
            print(f"!! nothing matches {sel!r} to {why}")
            continue
        p = json.loads(raw)
        for ty in ("mousePressed", "mouseReleased"):
            c.send_command("Input.dispatchMouseEvent", {"type": ty, "x": p["x"], "y": p["y"],
                                                        "button": "left", "clickCount": 1})
            time.sleep(0.05)
        print(f"({why}ed {sel})")
        time.sleep(a.wait)

    raw = evaluate(c, DUMP)
    if not raw:
        print("the page never answered: it is still navigating, or the tab is blank")
        print("tab url per Chrome:", tab.get("url"))
        c.close(); return 1
    d = json.loads(raw)
    show(d)
    if a.json:
        json.dump(d, open(a.json, "w"), indent=2, ensure_ascii=False)
        print(f"\nraw dump: {a.json}")
    if a.shot:
        r = c.send_command("Page.captureScreenshot", {"format": "png"})
        open(a.shot, "wb").write(base64.b64decode(r["result"]["data"]))
        print(f"screenshot: {a.shot}")
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
