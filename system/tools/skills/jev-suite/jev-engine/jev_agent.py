#!/usr/bin/env python3
"""
Jev drives the whole run. Every decision is a typed choice from Jev:
which element, whether to type, which words to type, whether to submit,
when to stop. This file only opens the tab and dispatches the events.

The text Jev types is never invented. Candidate strings are slices of the
goal sentence you wrote, so Jev picks words back out of your own instruction.

  source ~/.config/api-keys/load.sh typesafe
  python3 jev_agent.py --start https://www.google.com \
    --goal "search for dota2protracker then open the Phantom Lancer hero page"
"""
from __future__ import annotations

import argparse, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.join(
    os.environ.get("BRIDGE_REPO",
                   os.path.expanduser("~/agent-editor/tools/bridge")),
    "daemon"))
from cdp import CDPClient  # noqa: E402

API_URL = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.13.0"
MAX_ELEMENTS = 35
MAX_TEXT = 3000

STOP = {"a", "an", "the", "for", "then", "and", "to", "of", "on", "in", "open",
        "search", "find", "go", "click", "page", "with", "my", "me"}

COLLECT_JS = r"""
(() => {
  const PRIVATE = __PRIVATE__;
  const sel = 'a[href], button, input, select, textarea, [role="button"], [role="link"], [role="combobox"], [role="searchbox"], [onclick], [contenteditable="true"], [role="textbox"]';
  // G5: when a modal is open the actionable controls are inside it, and on a
  // big app they sit far down the DOM where the element cap would drop them.
  // Scope collection to the visible dialog so the choice set is the dialog.
  const dialogs = [...document.querySelectorAll('div[role="dialog"]')].filter(d => {
    const r = d.getBoundingClientRect(); return r.width > 80 && r.height > 80;
  });
  const root = dialogs.length ? dialogs[dialogs.length - 1] : document;
  const out = []; let i = 0;
  for (const el of root.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none') continue;
    // PRIVATE mode: never let message rows or page prose reach the API.
    if (PRIVATE && el.closest('tr.zA, [role="row"], [role="listitem"], article')) continue;
    const tag = el.tagName.toLowerCase();
    const typable = tag === 'input' || tag === 'textarea' || el.isContentEditable ||
                    el.getAttribute('role') === 'combobox' || el.getAttribute('role') === 'searchbox';
    let label = (el.innerText || el.value || el.getAttribute('aria-label') ||
                 el.getAttribute('placeholder') || el.getAttribute('title') ||
                 el.getAttribute('name') || '').replace(/\s+/g, ' ').trim().slice(0, 110);
    // A search box often has no text at all; keep it anyway, it is the point.
    if (!label) {
      const holder = el.closest('[aria-label]');
      if (holder) label = (holder.getAttribute('aria-label') || '').trim().slice(0, 110);
    }
    if (!label && typable) label = '(empty ' + tag + ' field)';
    if (!label) continue;
    el.setAttribute('data-jev-idx', String(i));
    out.push({idx: i, tag: tag, typable: typable, label: label,
              href: (el.getAttribute('href') || '').slice(0, 120)});
    i++;
  }
  return JSON.stringify({
    url: location.href, title: document.title,
    dialog_open: dialogs.length,
    text: (document.body.innerText || '').replace(/\n{3,}/g, '\n\n').slice(0, __MAX_TEXT__),
    elements: out.slice(0, __MAX_ELEMENTS__)});
})()
"""


def spans_from_goal(goal: str) -> list[str]:
    """Candidate strings to type: quoted phrases, then 1-3 word runs of the goal."""
    out: list[str] = []
    for q in re.findall(r'"([^"]+)"', goal):
        out.append(q)
    words = re.findall(r"[\w.\-']+", goal)
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            span = " ".join(words[i:i + n])
            if all(w.lower() in STOP for w in words[i:i + n]):
                continue
            out.append(span)
    seen, uniq = set(), []
    for s in out:
        k = s.lower()
        if k not in seen:
            seen.add(k); uniq.append(s)
    return uniq[:14]


def phases_from_goal(goal: str) -> list[str]:
    """Ordered clauses of the goal. Jev picks which one is current before it
    picks an action, so it cannot skip ahead to a later clause whose target
    does not exist on screen yet."""
    parts = re.split(r"\s*,?\s*\bthen\b\s*", goal)
    out = []
    for p in parts:
        p = p.strip(" ,.")
        if p:
            out.append(p[:90])
    return out[:6]


def call_jev(body: dict) -> dict:
    req = urllib.request.Request(
        API_URL, data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['TYPESAFE_API_KEY']}",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Jev HTTP {e.code}: {e.read().decode()[:400]}")


def _reconnect(c):
    """Reopen a tab socket that dropped between two commands.

    Only for "CDP client not connected", which cdp.py raises BEFORE sending,
    so the command never reached the page and resending it cannot click
    twice. A socket lost while awaiting a reply is left to fail: that command
    may already have run (2026-09-21, MMH-012: three disputes in a row died
    on "CDP client not connected" at the dispute form)."""
    print(f"    reconnect tab socket (reader: {getattr(c, '_reader_error', None)})", file=sys.stderr)
    c._closed = False
    c._reader_error = None
    c._leftover = bytearray()
    with c._inbox_lock:
        c._responses.clear()
    c.connect()


def ev(c, expr, await_promise=False):
    params = {"expression": expr, "returnByValue": True, "awaitPromise": await_promise}
    try:
        r = c.send_command("Runtime.evaluate", params)
    except ConnectionError as e:
        if "not connected" not in str(e):
            raise
        _reconnect(c)
        r = c.send_command("Runtime.evaluate", params)
    # A click that navigates (FedEx LOG IN, 2026-09-28) tears the page down
    # mid-evaluate: Chrome answers with an error and no "result". Treat it as
    # "no value yet" so done_if / wait_until polls simply ask again.
    if "result" not in r or "result" not in r["result"]:
        return None
    return r["result"]["result"].get("value")


def wait_load(c, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        if ev(c, "document.readyState") == "complete":
            time.sleep(0.5); return
        time.sleep(0.3)


def top3(probs: dict) -> str:
    return "  ".join(f"{k}={v:.3f}" for k, v in
                     sorted(probs.items(), key=lambda kv: -kv[1])[:3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="https://www.google.com")
    ap.add_argument("--goal", required=True)
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--private", action="store_true",
                    help="drop page text and list rows before anything is sent to TypeSafe")
    ap.add_argument("--cdp-port", type=int, default=9334)
    args = ap.parse_args()
    if not os.environ.get("TYPESAFE_API_KEY"):
        sys.exit("source ~/.config/api-keys/load.sh typesafe")

    import subprocess
    gw = subprocess.run(["ip", "route", "show", "default"],
                        capture_output=True, text=True).stdout.split()[2]
    spans = spans_from_goal(args.goal)
    phases = phases_from_goal(args.goal)
    history: list[str] = []
    print(f"goal: {args.goal}")
    print(f"typeable spans Jev may choose from: {spans}")
    print(f"goal phases Jev picks between: {phases}\n")

    new = json.loads(urllib.request.urlopen(
        urllib.request.Request(
            f"http://{gw}:{args.cdp_port}/json/new?{urllib.parse.quote(args.start, safe='')}",
            method="PUT"), timeout=10).read())
    c = CDPClient(new["webSocketDebuggerUrl"]); c.connect()
    try:
        c.send_command("Page.enable"); c.send_command("Runtime.enable")
        for step in range(1, args.steps + 1):
            wait_load(c); time.sleep(1.2)
            js = (COLLECT_JS
                  .replace("__PRIVATE__", "true" if args.private else "false")
                  .replace("__MAX_TEXT__", "0" if args.private else str(MAX_TEXT))
                  .replace("__MAX_ELEMENTS__", str(MAX_ELEMENTS)))
            page = json.loads(ev(c, js))
            els = page["elements"]
            if not els:
                print("no elements; stopping"); return

            criteria = {}
            for e in els:
                key = f"type_into_{e['idx']}" if e["typable"] else f"click_{e['idx']}"
                desc = f"{e['tag']}: {e['label']}" + (f" -> {e['href']}" if e["href"] else "")
                criteria[key] = ("type text into this field — " + desc) if e["typable"] else desc
            criteria["press_tab"] = ("press Tab to COMMIT what was just typed in the focused field "
                                     "and move to the next one — a recipient address typed into a To "
                                     "field stays raw text and is silently discarded unless this is done")
            criteria["press_enter"] = "submit what is already typed in the focused field"
            criteria["scroll_down"] = "nothing useful visible yet, reveal more of the page"
            criteria["done"] = "the goal is already satisfied by this page"

            # Call 1: where are we. Answered before the action question so the
            # action can be constrained to the current clause.
            first = call_jev({
                "model": MODEL,
                "state": {"goal": args.goal, "url": page["url"], "title": page["title"],
                          "page_text": page["text"],
                          "actions_already_taken": history or ["none yet"],
                          "open_dialogs": page.get("dialog_open", 0),
                          "elements": [f"[{e['idx']}] {e['tag']}: {e['label']}" for e in els]},
                "questions": {
                    "current_phase": {"type": "choice",
                                      "instructions": ("Which clause of the goal should be worked on RIGHT NOW, "
                                                       "given what is on screen and what has already been done? "
                                                       "Do not pick a later clause while an earlier one is unfinished."),
                                      "criteria": {**{f"phase_{i}": p for i, p in enumerate(phases)},
                                                   "all_phases_done": "every clause of the goal is complete"}},
                    "goal_complete": {"type": "noul",
                                      "instructions": f"This page already satisfies the whole goal: {args.goal}"}},
            })["answers"]
            ph, comp = first["current_phase"], first["goal_complete"]
            ph_label = ("all clauses done" if ph["choice"] == "all_phases_done"
                        else phases[int(ph["choice"].split("_")[1])])

            # Call 2: what to do about THAT clause only.
            out = call_jev({
                "model": MODEL,
                "state": {"goal": args.goal, "current_step": ph_label,
                          "url": page["url"], "title": page["title"],
                          "page_text": page["text"],
                          "actions_already_taken": history or ["none yet"],
                          "open_dialogs": page.get("dialog_open", 0),
                          "elements": [f"[{e['idx']}] {e['tag']}: {e['label']}" for e in els]},
                "questions": {
                    "next_action": {"type": "choice",
                                    "instructions": (f"The current step is: {ph_label}. Pick the single best action "
                                                     f"for THAT step only. Do not act on a later part of the goal. "
                                                     f"If the control that step needs is not on screen, pick the "
                                                     f"action that makes it appear."),
                                    "criteria": criteria},
                    "text_to_type": {"type": "choice",
                                     "instructions": f"If typing into a field for this step ({ph_label}), which exact string should be typed?",
                                     "criteria": {s2: s2 for s2 in spans}}},
            })["answers"]
            act, txt = out["next_action"], out["text_to_type"]

            print(f"--- step {step} | {page['title'][:55]}")
            print(f"    phase    {ph_label!r}  conf {ph['confidence']:.3f}")
            print(f"    action   {act['choice']}  conf {act['confidence']:.3f}   [{top3(act['probabilities'])}]")
            print(f"    complete {comp['noul']:.3f}")

            if act["choice"] == "done" or comp["noul"] > 0.85:
                print(f"\nJev stopped. final url: {page['url']}")
                return

            label = next((e["label"] for e in els
                          if act["choice"].endswith(f"_{e['idx']}")), act["choice"])
            before = (page["url"], len(els))

            if act["choice"].startswith("type_into_"):
                idx = act["choice"].rsplit("_", 1)[1]
                print(f"    typing   {txt['choice']!r}  conf {txt['confidence']:.3f}   [{top3(txt['probabilities'])}]")
                ok = ev(c, f"""
                  (() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]');
                            if (!e) return false; e.scrollIntoView({{block:'center'}}); e.focus();
                            if (e.isContentEditable) {{
                              const r = document.createRange(); r.selectNodeContents(e); r.collapse(false);
                              const s = getSelection(); s.removeAllRanges(); s.addRange(r);
                            }}
                            return document.activeElement === e; }})()""")
                if not ok:
                    history.append(f"tried to type into '{label}' but could not focus it")
                    print("    could not focus that field"); time.sleep(1); continue
                c.send_command("Input.insertText", {"text": txt["choice"]})
                time.sleep(0.6)
                # G4: confirm the text landed, so the history cannot claim a
                # success that did not happen.
                got = ev(c, f"""
                  (() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]');
                            return e ? (e.value || e.innerText || '') : ''; }})()""") or ""
                if txt["choice"] in got:
                    history.append(f"typed '{txt['choice']}' into field '{label}' — confirmed present")
                    print(f"    verified field now holds: {got[:60]!r}")
                else:
                    history.append(f"typing '{txt['choice']}' into '{label}' FAILED, field holds {got[:40]!r}")
                    print(f"    WARNING text did not land, field holds {got[:60]!r}")
            elif act["choice"] == "press_tab":
                for t in ("keyDown", "keyUp"):
                    c.send_command("Input.dispatchKeyEvent", {
                        "type": t, "key": "Tab", "code": "Tab",
                        "windowsVirtualKeyCode": 9, "nativeVirtualKeyCode": 9})
                history.append("pressed Tab to commit the field")
            elif act["choice"] == "press_enter":
                for t in ("keyDown", "keyUp"):
                    c.send_command("Input.dispatchKeyEvent", {
                        "type": t, "key": "Enter", "code": "Enter",
                        "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13})
                history.append("pressed Enter")
            elif act["choice"] == "scroll_down":
                ev(c, "scrollBy(0, innerHeight * 0.8)")
                history.append("scrolled down")
            else:
                idx = act["choice"].rsplit("_", 1)[1]
                ev(c, f"document.querySelector('[data-jev-idx=\"{idx}\"]').click()")
                history.append(f"clicked '{label}'")
            time.sleep(2.5)

            # G3: a step that changed nothing is a loop forming. Say so in the
            # history so the next choice is made knowing it.
            after_url = ev(c, "location.href")
            after_n = ev(c, "document.querySelectorAll('[data-jev-idx]').length")
            if (after_url, after_n) == before and not act["choice"].startswith("type_into_"):
                history[-1] += " (page did not change)"
            history[:] = history[-8:]
        print("\nstep budget exhausted")
    finally:
        c.close()


if __name__ == "__main__":
    main()
