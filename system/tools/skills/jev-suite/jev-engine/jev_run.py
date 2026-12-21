#!/usr/bin/env python3
"""
Run a recorded playbook with Jev as the matcher and verifier.

The plan comes from a Claude-in-Chrome trace compiled into playbooks/<name>.json.
Jev never plans and never invents text. Per step it answers three typed questions:

  1. which visible element is the playbook's target   (choice, confidence-gated)
  2. did the step's expected result happen            (noul)
  3. is something unexpected on screen                (noul)

A low answer to any of them stops the run and prints why.

  source ~/.config/api-keys/load.sh typesafe
  python3 jev_run.py gmail-send --param to=erik@mymagichealer.com \
      --param subject=test --param body=test

Actions Jev picks the target for: click, type. Actions the script does itself
(no visible label to match, or no judgment involved), verified by Jev after:
  upload      set a hidden <input type=file> from a path on the Chrome host
              {"action":"upload","selector":"form input[type=\"file\"][accept=\"image/*\"]","file":"{ref}"}
  wait_until  poll until the last assistant turn shows an image, or a timeout
              {"action":"wait_until","condition":"assistant_image","timeout":420}
  save_image  fetch the last assistant image's bytes and write them to a file
              {"action":"save_image","out":"{out}"}
A playbook may set "scope": "<css selector>" so element collection never
leaves that subtree (keeps a chat sidebar's history titles off the wire).
"""
from __future__ import annotations

import argparse, importlib.util, json, os, re, subprocess, sys, time, urllib.parse, urllib.request

sys.stdout.reconfigure(line_buffering=True)  # progress must reach a piped log as it happens

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("jev_agent", os.path.join(HERE, "jev_agent.py"))
ja = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ja)
CDPClient, ev, wait_load = ja.CDPClient, ja.ev, ja.wait_load

MODEL = "jev-1.13.0"
BASELINE_IMAGES = 0
POST_ACTION_SLEEP = 0.5   # seconds after an action with no DOM fact of its own, before Jev judges it
PARAMS: dict = {}   # --param values, for {name} placeholders inside js_file extractors
BROWSER: dict = {}  # {"gw": ..., "port": ...}, set by main so steps can reach other CDP targets
JEV_TIMES: list[float] = []   # seconds per Jev call, for the "how quick is Jev" question


def call_jev(body: dict) -> dict:
    t0 = time.time()
    try:
        return ja.call_jev(body)
    finally:
        JEV_TIMES.append(time.time() - t0)


# Rule for every Jev bot (Erik, 2026-09-30): whenever a run stops because a person has to
# log in (1Password locked, or a sign-in page showing), send the Windows popup with the
# "Open 1Password" button (jev-notify). A wrapper that retries and sends its own popup
# (fedex-weekly.py) sets JEV_NOTIFY_BY_CALLER=1 so the runner stays quiet.
LOGIN_JS = r"""(() => { const shown = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const pw = [...document.querySelectorAll('input[type=password]')].some(shown);
  return JSON.stringify({login: pw || /secure-login|log-?in|sign-?in|\/sso\//i.test(location.href), host: location.hostname}); })()"""
SITE_NAMES = (("fedex", "FedEx"), ("canadapost", "Canada Post"), ("katana", "Katana"), ("wasp", "WASP"),
              ("shopify", "Shopify"), ("shipstation", "ShipStation"))


def notify_if_login(c, pb, why):
    """Send the popup when the stop is a login problem. True if it was sent."""
    if os.environ.get("JEV_NOTIFY_BY_CALLER"):
        return False
    try:
        info = json.loads(ev(c, LOGIN_JS) or "{}")
    except Exception:
        info = {}
    one_pw = "1password" in str(why).lower()
    if not (one_pw or info.get("login")):
        return False
    host = info.get("host", "")
    site = next((n for k, n in SITE_NAMES if k in host.lower()), host.removeprefix("www.") or "the site")
    problem = "1Password is locked." if one_pw else f"{site} needs a sign-in."
    fix = "Click Open 1Password, unlock it," + (" then run it again." if one_pw else " then sign in in the Jev Chrome window.")
    try:
        r = subprocess.run([os.path.expanduser("~/.local/bin/jev-notify"), "--source", pb.get("name", "Jev"), "--problem", problem,
                            "--fix", fix, "--then", "The run stopped.", "--key", f"jev-login-{host or 'unknown'}",
                            "--every", "10", "--unlock-1password"], capture_output=True, text=True, timeout=60)
        if r.returncode:
            print(f"    notify   the popup FAILED (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-160:]}")
            return False
        print(f"    notify   Windows popup sent: {problem}")
        return True
    except Exception as e:
        print(f"    notify   could not send the popup: {e}")
        return False


LOGIN_WAIT = float(os.environ.get("JEV_LOGIN_WAIT", "900"))   # seconds the run waits for Erik


def wait_for_person(c, why):
    """After the popup: wait for Erik to unlock 1Password or sign in, so the run carries on
    by itself. 1Password: the shared check `op-unlocked`. Sign-in page: until the page is
    no longer a login page. True once resolved, False if he did not within LOGIN_WAIT."""
    one_pw = "1password" in str(why).lower()
    print(f"    waiting  up to {LOGIN_WAIT / 60:.0f} min for {'1Password to be unlocked' if one_pw else 'the sign-in'}")
    end = time.time() + LOGIN_WAIT
    while time.time() < end:
        time.sleep(30 if one_pw else 5)
        if one_pw:
            r = subprocess.run([os.path.expanduser("~/.local/bin/op-unlocked"), "--account", BROWSER.get("account", "")],
                               capture_output=True, text=True, timeout=120)
            if r.returncode == 0:
                print("    waiting  1Password is unlocked, carrying on"); return True
        else:
            try:
                if not json.loads(ev(c, LOGIN_JS) or "{}").get("login"):
                    print("    waiting  signed in, carrying on"); return True
            except Exception:
                pass
    print("    waiting  gave up, nobody unlocked or signed in in time")
    return False


TARGET_MIN = 0.75      # below this Jev is not sure which element is the target
EXPECT_MIN = 0.60      # below this the step's expected result did not happen
UNEXPECTED_MAX = 0.70  # above this something is on screen the playbook did not plan for

# Toasts, alerts and the open dialog's text are UI chrome plus what we typed
# ourselves. They are what Jev needs to verify a step. Message rows stay
# excluded in private mode.
SNAPSHOT_JS = r"""
(() => {
  const alerts = [...document.querySelectorAll('[role="alert"], [role="status"], .bAq, .vh')]
    .map(e => (e.innerText || '').replace(/\s+/g, ' ').trim()).filter(Boolean).slice(0, 5);
  const dialogs = [...document.querySelectorAll('div[role="dialog"]')].filter(d => {
    const r = d.getBoundingClientRect(); return r.width > 80 && r.height > 80; });
  const dlg = dialogs.length ? dialogs[dialogs.length - 1] : null;
  return JSON.stringify({
    dialog_open: dialogs.length,
    dialog_text: dlg ? (dlg.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 600) : '',
    alerts: alerts,
    focused: (() => { const a = document.activeElement; if (!a) return '';
      return (a.getAttribute('aria-label') || a.getAttribute('name') || a.tagName).slice(0, 60); })(),
    // Chat UIs (ChatGPT): what the composer holds and what the assistant answered.
    composer_text: (() => { const e = document.querySelector('#prompt-textarea, [contenteditable="true"], textarea'); return e ? (e.innerText || e.value || '').trim().slice(0, 60) : ''; })(),
    stop_button_present: !!document.querySelector('button[aria-label*="Stop"], button[aria-label*="stop"]'),
    composer_attachments: (() => { const f = document.querySelector('form'); if (!f) return 0;
      return [...f.querySelectorAll('img')].filter(i => i.getBoundingClientRect().width > 20).length; })(),
    turn_roles: [...document.querySelectorAll('[data-message-author-role]')]
      .map(e => e.getAttribute('data-message-author-role')).slice(-6),
    // ChatGPT puts generated images outside the assistant-turn wrapper; the
    // alt text "Generated image: <title>" is the stable marker (2026-09-19).
    assistant_images: (() => {
      const gen = [...document.querySelectorAll('main img[alt^="Generated image"]')];
      const t = [...document.querySelectorAll('[data-message-author-role="assistant"]')];
      const pool = gen.length ? gen : (t.length ? [...t[t.length - 1].querySelectorAll('img')] : []);
      return pool.filter(i => i.naturalWidth >= 512)
        .map(i => ({w: i.naturalWidth, h: i.naturalHeight, alt: (i.alt || '').slice(0, 60)})); })(),
    last_assistant_text: (() => {
      const t = [...document.querySelectorAll('[data-message-author-role="assistant"]')];
      const src = t.length ? t[t.length - 1] : (document.querySelector('main') || document.body);
      return (src.innerText || '').replace(/\s+/g, ' ').trim().slice(-300); })(),
    expanded_controls: [...document.querySelectorAll('[aria-expanded="true"]')]
      .map(e => (e.getAttribute('aria-label') || e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40)).filter(Boolean).slice(0, 8),
    visible_links_in_nav: [...document.querySelectorAll('nav a[href], [id*="history"] a[href]')]
      .filter(a => { const r = a.getBoundingClientRect(); return r.width > 2 && r.height > 2; }).length,
    open_menu_text: [...document.querySelectorAll('[role="menu"]:not([data-state="closed"]), [role="listbox"]:not([data-state="closed"])')]
      .map(m => (m.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 160)),
    setting_pills: [...document.querySelectorAll('main button[aria-haspopup]')]
      .map(b => (b.innerText || b.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim()).filter(Boolean).slice(0, 8),
    generating: /generating|hang tight|creating image/i.test(
      ((document.querySelector('main') || document.body).innerText || '').slice(-2000)),
  });
})()
"""

# Fetch the newest assistant image as a data URL. fetch() keeps the original
# bytes; a canvas re-encode is the fallback when the CDN refuses the fetch.
SAVE_IMAGE_JS = r"""
(async () => {
  const gen = [...document.querySelectorAll('main img[alt^="Generated image"]')];
  const t = [...document.querySelectorAll('[data-message-author-role="assistant"]')];
  const pool = gen.length ? gen : (t.length ? [...t[t.length - 1].querySelectorAll('img')] : []);
  const img = pool.filter(i => i.naturalWidth >= 512).pop();
  if (!img) return 'ERR:no generated image on the page';
  const src = img.currentSrc || img.src;
  try {
    const r = await fetch(src, {credentials: 'include'});
    if (!r.ok) throw new Error('http ' + r.status);
    const b = await r.blob();
    return await new Promise(res => { const fr = new FileReader(); fr.onload = () => res('FETCH:' + fr.result); fr.readAsDataURL(b); });
  } catch (e) {
    try {
      const cv = document.createElement('canvas'); cv.width = img.naturalWidth; cv.height = img.naturalHeight;
      cv.getContext('2d').drawImage(img, 0, 0);
      return 'CANVAS:' + cv.toDataURL('image/png');
    } catch (e2) { return 'ERR:' + e + ' / ' + e2; }
  }
})()
"""


def settle(c, pb, scope=None, lists=None, quiet=False, hold=1.2, cap=12.0):
    """Wait until the number of actionable elements in the playbook's scope stops
    changing for `hold` seconds (cap `cap`). A fixed sleep after readyState is
    not enough on a fresh chatgpt.com tab: the composer's controls (effort pill,
    dictation, voice) hydrate after the document is 'complete'."""
    scope = scope if scope is not None else pb.get("scope")
    lists = lists if lists is not None else pb.get("include_lists", False)
    t0 = time.time(); last = -1; stable_since = time.time()
    while True:
        n = len(collect(c, pb.get("private", False), scope, lists)["elements"])
        now = time.time()
        if n != last:
            last = n; stable_since = now
        elif now - stable_since >= hold:
            break
        if now - t0 >= cap:
            break
        time.sleep(0.3)
    if not quiet:
        print(f"settled: {last} elements in scope after {time.time() - t0:.1f}s")


def collect(c, private: bool, scope: str | None = None, include_lists: bool = False):
    js = (ja.COLLECT_JS
          .replace("__PRIVATE__", "true" if private else "false")
          .replace("__MAX_TEXT__", "0" if private else str(ja.MAX_TEXT))
          .replace("__MAX_ELEMENTS__", str(ja.MAX_ELEMENTS)))
    # Tags from an earlier collection survive on elements outside the current
    # root (scope switched from main to a dialog, or a menu opened). Then
    # querySelector('[data-jev-idx="0"]') finds the stale one first and the
    # click lands on the wrong element. Clear every tag before re-tagging.
    js = js.replace("const PRIVATE = ",
                    "document.querySelectorAll('[data-jev-idx]').forEach(e => e.removeAttribute('data-jev-idx'));\n  const PRIVATE = ", 1)
    # A text box that already holds text would be labelled by that text, so the
    # playbook's target ("Chat with ChatGPT") never matches. Name typable
    # elements by their accessible label first, content last.
    js = js.replace("let label = (el.innerText || el.value || el.getAttribute('aria-label') ||",
                    "let label = (typable ? (el.getAttribute('aria-label') || (el.labels && el.labels[0] && el.labels[0].innerText) || el.getAttribute('placeholder') || el.getAttribute('name') || el.innerText || el.value || '') : (el.innerText || el.value || el.getAttribute('aria-label') ||", 1)
    js = js.replace("el.getAttribute('name') || '').replace(/\\s+/g, ' ').trim().slice(0, 110);",
                    "el.getAttribute('name') || '')).replace(/\\s+/g, ' ').trim().slice(0, 110);", 1)
    assert "typable ? (" in js and "|| ''))." in js, "label patch did not apply"
    if not include_lists:
        js = js.replace("""el.closest('tr.zA, [role="row"], [role="listitem"], article')""",
                        """el.closest('tr.zA, tbody tr, [role="row"], [role="listitem"], article')""", 1)
    if include_lists:
        # Private mode drops list rows (Gmail message rows). A chat sidebar's
        # history entries are list rows too, and here they are the targets.
        js = js.replace("""if (PRIVATE && el.closest('tr.zA, [role="row"], [role="listitem"], article')) continue;""", "")
    if scope:
        # Collect inside the scope only (a dialog still wins when one is open).
        # A popup menu (positioned, like a Radix dropdown) becomes the root; a
        # static navigation menu never does (FedEx's left bar is role=menu and
        # hid the invoices table from Jev, 2026-09-20).
        js = js.replace("const root = dialogs.length ? dialogs[dialogs.length - 1] : document;",
                        "const menu = [...document.querySelectorAll('[role=\"menu\"]:not([data-state=\"closed\"]), [role=\"listbox\"]:not([data-state=\"closed\"])')].find(m => { const r = m.getBoundingClientRect(); if (!(r.width > 2 && r.height > 2 && m.querySelector(sel))) return false; let e = m; for (let i = 0; i < 4 && e; i++, e = e.parentElement) { const pos = getComputedStyle(e).position; if (pos === 'fixed' || pos === 'absolute') return true; } return false; });\n"
                        f"  const scoped = [...document.querySelectorAll({scope!r})].find(e => {{ const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2; }});\n"
                        f"  const root = dialogs.length ? dialogs[dialogs.length - 1] : (menu || scoped || document);")
    # A page that is mid-navigation answers Runtime.evaluate with nothing, so
    # a collect during a redirect used to crash the run (Katana bounces to its
    # login host on open, 2026-09-20). Retry briefly, then report nothing on
    # the page rather than dying.
    raw = None
    for _ in range(10):
        raw = ev(c, js)
        if raw:
            break
        time.sleep(0.5)
    if not raw:
        return {"elements": [], "text": "", "snap": {"assistant_images": [], "generating": False, "alerts": []}}
    page = json.loads(raw)
    snap = ev(c, SNAPSHOT_JS)
    page["snap"] = json.loads(snap) if snap else {"assistant_images": [], "generating": False, "alerts": []}
    return page


def state_for(page, playbook, step_i, step, history):
    return {
        "playbook": playbook["name"],
        "step_number": step_i,
        "step": {k: v for k, v in step.items() if k != "text"},
        # Jev never sees the full text (it may be long or private), but it needs
        # something to compare the composer against after a type step.
        "typed_text_starts_with": (step.get("text") or "")[:60],
        "actions_already_taken": history or ["none yet"],
        "url": page["url"], "title": page["title"],
        "open_dialogs": page["snap"]["dialog_open"],
        "dialog_text": page["snap"]["dialog_text"],
        "alerts_or_toasts": page["snap"]["alerts"],
        "focused_element": page["snap"]["focused"],
        "composer_text": page["snap"]["composer_text"],
        "stop_button_present": page["snap"]["stop_button_present"],
        "composer_attachments": page["snap"]["composer_attachments"],
        "open_menu_text": page["snap"]["open_menu_text"],
        "expanded_controls": page["snap"]["expanded_controls"],
        "visible_links_in_nav": page["snap"]["visible_links_in_nav"],
        "composer_setting_pills": page["snap"]["setting_pills"],
        "conversation_turns": page["snap"]["turn_roles"],
        "generated_images_before_this_run": BASELINE_IMAGES,
        "generated_images_now": len(page["snap"]["assistant_images"]),
        "assistant_images": page["snap"]["assistant_images"],
        "assistant_is_generating": page["snap"]["generating"],
        "last_assistant_text": page["snap"]["last_assistant_text"],
        "elements": [f"[{e['idx']}] {e['tag']}: {e['label']}" for e in page["elements"]],
    }


def pick_target(page, playbook, step_i, step, history):
    els = page["elements"]
    criteria = {f"el_{e['idx']}": f"{e['tag']}: {e['label']}" for e in els}
    criteria["none_of_these"] = "no visible element is the one the step describes"
    ans = call_jev({
        "model": MODEL,
        "state": state_for(page, playbook, step_i, step, history),
        "questions": {"target": {
            "type": "choice",
            "instructions": (f"The playbook step needs the element labelled '{step['target']}'. "
                             f"Which visible element is it? Match on the label text."),
            "criteria": criteria}},
    })["answers"]["target"]
    top = sorted(ans["probabilities"].items(), key=lambda kv: -kv[1])[:3]
    detail = f"{ans['choice']} conf {ans['confidence']:.3f}  [" + \
             "  ".join(f"{k}={v:.2f}" for k, v in top) + "]"
    if ans["choice"] == "none_of_these" or ans["confidence"] < TARGET_MIN:
        return None, detail
    return int(ans["choice"].split("_")[1]), detail


def verify(page, playbook, step_i, step, history):
    ans = call_jev({
        "model": MODEL,
        "state": state_for(page, playbook, step_i, step, history),
        "questions": {
            "expected": {"type": "noul",
                         "instructions": f"After this step, the following is now true: {step['expect_after']}"},
            "unexpected": {"type": "noul",
                           "instructions": ("Something is on screen that this playbook step did not plan for: "
                                            "an error message, a permission or login prompt, a second copy of "
                                            "the dialog, or a page other than the one the step expects.")}},
    })["answers"]
    return ans["expected"]["noul"], ans["unexpected"]["noul"]


POPUP_JS = """(() => { const d = [...document.querySelectorAll('[role="dialog"], [aria-modal="true"], .modal.show, .fdx-c-modal, [class*="modal"][class*="open"], [class*="overlay"][class*="open"]')]
  .find(e => { const r = e.getBoundingClientRect(); return r.width > 80 && r.height > 80 && getComputedStyle(e).visibility !== 'hidden'; });
  if (!d) return null; d.setAttribute('data-jev-popup', '1'); return (d.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 160); })()"""


def dismiss_popup(c, pb, history):
    """A modal the playbook did not plan for (survey, session notice, cookie
    box): Jev picks the control that closes it, the runner clicks it and checks
    the modal is gone, Escape as the fallback. Only for playbooks with
    "popups": true. Returns a log line or None."""
    if not pb.get("popups"):
        return None
    text = ev(c, POPUP_JS)
    if not text:
        return None
    page = collect(c, pb.get("private", False), "[data-jev-popup]", False)
    labels = {f"el_{e['idx']}": e["label"] for e in page["elements"] if not e.get("typable")}
    picked = None; ans = {}
    if labels:
        ans = call_jev({"model": MODEL,
            "state": {"popup_text": text, "controls": labels, "note": "an unexpected popup appeared in the middle of a billing page task"},
            "questions": {"close": {"type": "choice",
                                    "instructions": "Pick the control that only closes this popup (Close, X, No thanks, Not now, Dismiss, Continue, OK). none_of_these if no listed control just closes it.",
                                    "criteria": {**labels, "none_of_these": "no control here just closes the popup"}}}})["answers"]["close"]
        if ans["choice"] != "none_of_these" and ans.get("confidence", 0) >= TARGET_MIN:
            picked = ans["choice"]
    if picked:
        idx = picked.split("_", 1)[1]
        ev(c, f"""(() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]'); if (e) e.click(); }})()""")
        how = f"Jev clicked {labels[picked]!r} ({ans['confidence']:.2f})"
    else:
        for t in ("keyDown", "keyUp"):
            c.send_command("Input.dispatchKeyEvent", {"type": t, "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
        how = "no closing control Jev trusted, pressed Escape"
    for _ in range(12):
        time.sleep(0.25)
        if not ev(c, POPUP_JS):
            history.append(f"popup {text[:60]!r} dismissed ({how})")
            return f"popup    {text[:60]!r}: {how}, gone"
    history.append(f"popup {text[:60]!r} still showing after {how}")
    return f"popup    {text[:60]!r}: {how}, STILL SHOWING"


def do_action(c, step, idx, text):
    if step["action"] == "click_js":
        # The runner picks the element (a row-scoped control Jev cannot tell
        # apart by label: every FedEx row has a button "extra options"), then
        # the same pointer sequence as a Jev click.
        found = ev(c, f"""(() => {{ const e = ({step['js']}); if (!e) return false;
              document.querySelectorAll('[data-jev-idx="js"]').forEach(x => x.removeAttribute('data-jev-idx'));
              document.querySelectorAll('[data-jev-last]').forEach(x => x.removeAttribute('data-jev-last')); e.setAttribute('data-jev-last', '1');
              e.setAttribute('data-jev-idx', 'js'); e.scrollIntoView({{block: 'nearest'}}); return true; }})()""")
        if not found:
            if step.get("optional"):
                print(f"    skipped  optional step, nothing matches {step['js'][:60]}")
                return None
            return f"click_js found no element for {step['js'][:80]}"
        if step.get("real"):
            def CLICK_REAL():
                # Find the element fresh every time, by the step's JS, never by
                # the mark: a virtual-scroll list recycles DOM nodes, so a marked
                # button can belong to another row after the list re-renders
                # (the kebab click landed 40 rows down on 2026-09-20). Read the
                # box only after the scroll settled and the point hits the element.
                # FedEx's site header is fixed (about 127 px since 2026-10-05):
                # 'nearest' leaves a row scrolled up at y=0 under it, the point
                # hits the header's menu link and the row menu never opens. When
                # the point is covered, move only the page (never the virtual
                # list) so the element sits mid-window.
                FIND = f"""(() => {{ const e = ({step['js']}); if (!e) return null;
                    e.scrollIntoView({{block: 'nearest'}}); let r = e.getBoundingClientRect(); let x = r.x + r.width/2, y = r.y + r.height/2;
                    let h = document.elementFromPoint(x, y);
                    if (!(h && (h === e || e.contains(h)))) {{ window.scrollBy(0, y - innerHeight / 2); r = e.getBoundingClientRect();
                        x = r.x + r.width/2; y = r.y + r.height/2; h = document.elementFromPoint(x, y); }}
                    return JSON.stringify({{x, y, ok: !!h && (h === e || e.contains(h))}}); }})()"""
                pt = None
                for _ in range(6):
                    raw = ev(c, FIND)
                    if not raw:
                        return
                    time.sleep(0.3)
                    raw2 = ev(c, FIND)
                    p1, p2 = json.loads(raw), json.loads(raw2 or raw)
                    if p2["ok"] and abs(p1["x"] - p2["x"]) < 2 and abs(p1["y"] - p2["y"]) < 2:
                        pt = p2; break
                if pt is None:
                    print("    warning  the element never settled under the pointer, clicking its last box")
                    pt = json.loads(ev(c, FIND) or raw2 or raw)
                for t in ("mousePressed", "mouseReleased"):
                    c.send_command("Input.dispatchMouseEvent", {"type": t, "x": pt["x"], "y": pt["y"], "button": "left", "clickCount": 1})
            CLICK = None
        else:
            # Find the element fresh by the step's JS on every click, never by
            # the mark: a virtual list recycles the marked node into another
            # row, so a re-click could hit another invoice (2026-09-21).
            CLICK = """(() => { const e = (""" + step['js'] + """); if (!e) return;
              const opts = {bubbles: true, cancelable: true, button: 0, pointerType: 'mouse', isPrimary: true};
              e.dispatchEvent(new PointerEvent('pointerdown', opts)); e.dispatchEvent(new MouseEvent('mousedown', opts));
              e.dispatchEvent(new PointerEvent('pointerup', opts)); e.dispatchEvent(new MouseEvent('mouseup', opts)); e.click(); })()"""
            if step.get("plain"):
                # Only element.click(). FedEx invoice links ignore a click that
                # follows synthetic pointer/mouse down/up events, while a bare
                # click() opens the invoice at once (2-748-85206, 2026-09-28).
                CLICK = """(() => { const e = (""" + step['js'] + """); if (e) e.click(); })()"""
        (CLICK_REAL() if CLICK is None else ev(c, CLICK))
        if step.get("done_if"):
            # Prove the click did its job by the DOM fact, re-click once if not:
            # FedEx's row menu failed to open on the second dispute of a batch
            # and Jev waved the step through at 0.60 (2026-09-20).
            def held(seconds):
                t0 = time.time()
                while time.time() - t0 < seconds:
                    if ev(c, f"!!({step['done_if']})"): return True
                    time.sleep(0.25)
                return False
            wait = float(step.get("done_wait", 3.0))
            if not held(wait):
                # A click that starts a navigation must never be repeated: FedEx
                # took over 3 s to open 2-747-51341 and the re-click, landing on
                # the still-visible list, opened 2-745-46771 (2026-09-21).
                if step.get("reclick", True) is False:
                    return f"click_js: {step['done_if'][:70]} never held within {wait:.0f} s (no re-click)"
                print(f"    re-click the DOM fact did not hold after {wait:.0f} s")
                (CLICK_REAL() if CLICK is None else ev(c, CLICK))
                if not held(wait):
                    return f"click_js: {step['done_if'][:70]} never held"
    elif step["action"] == "click" and step.get("real"):
        # A trusted pointer click at the element's centre, for widgets that
        # ignore synthetic events (1Password's inline menu only shows on a
        # real focus of the field).
        box = ev(c, f"""(() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]'); if (!e) return null;
                    e.scrollIntoView({{block:'center'}}); const r = e.getBoundingClientRect();
                    return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}}); }})()""")
        if not box:
            return "target element vanished before the click"
        pt = json.loads(box)
        for t in ("mousePressed", "mouseReleased"):
            c.send_command("Input.dispatchMouseEvent", {"type": t, "x": pt["x"], "y": pt["y"], "button": "left", "clickCount": 1})
    elif step["action"] == "click":
        # A bare click() is not enough for React apps that act on pointer
        # events: Radix menu triggers open on pointerdown, and ChatGPT's
        # fullscreen-viewer Close button ignored click() until the pointer
        # sequence preceded it (2026-09-19). Send the whole sequence.
        ev(c, f"""(() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]'); if (!e) return;
              document.querySelectorAll('[data-jev-last]').forEach(x => x.removeAttribute('data-jev-last')); e.setAttribute('data-jev-last', '1');
              const opts = {{bubbles: true, cancelable: true, button: 0, pointerType: 'mouse', isPrimary: true}};
              e.dispatchEvent(new PointerEvent('pointerdown', opts));
              if (e.getAttribute('aria-haspopup') && e.getAttribute('aria-expanded') === 'true') return;  // menu already opened
              e.dispatchEvent(new MouseEvent('mousedown', opts));
              e.dispatchEvent(new PointerEvent('pointerup', opts));
              e.dispatchEvent(new MouseEvent('mouseup', opts));
              e.click(); }})()""")
    elif step["action"] == "type":
        # Real pointer click at the element's centre. Gmail's compose fields
        # are custom widgets and 1Password's autofill overlay grabs focus on
        # email inputs: a JS focus() reports success, then loses the race.
        # A mouse click runs the page's own handlers the way a person does.
        box = ev(c, f"""
          (() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]');
                    if (!e) return null; e.scrollIntoView({{block:'center'}});
                    const r = e.getBoundingClientRect();
                    return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}}); }})()""")
        if not box:
            return "target element vanished before typing"
        pt = json.loads(box)
        for t in ("mousePressed", "mouseReleased"):
            c.send_command("Input.dispatchMouseEvent", {
                "type": t, "x": pt["x"], "y": pt["y"], "button": "left", "clickCount": 1})
        time.sleep(0.5)
        focused = ev(c, f"document.activeElement === document.querySelector('[data-jev-idx=\"{idx}\"]')")
        if not focused:
            ev(c, f"""(() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]');
                               if (!e) return; e.focus();
                               if (e.isContentEditable) {{
                                 const r = document.createRange(); r.selectNodeContents(e); r.collapse(false);
                                 const s = getSelection(); s.removeAllRanges(); s.addRange(r); }} }})()""")
            time.sleep(0.3)
        had = ev(c, f"""(() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]');
                                 return e ? (e.value || e.innerText || '').trim().length : 0; }})()""") or 0
        if had:
            # ChatGPT restores unsent drafts. Replace, do not append.
            ev(c, "document.execCommand('selectAll', false, null); document.execCommand('delete', false, null);")
            time.sleep(0.2)
        c.send_command("Input.insertText", {"text": text})
        time.sleep(0.6)
        # Read the field back. A miss here is a definite failure, not a 0.5
        # judgment call, so it stops the run with the reason.
        got = ev(c, f"""(() => {{ const e = document.querySelector('[data-jev-idx="{idx}"]');
                                 return e ? (e.value || e.innerText || '') : ''; }})()""") or ""
        if text not in got:
            who = ev(c, "(() => { const a = document.activeElement; if (!a) return '?';"
                        " return a.getAttribute('aria-label') || a.getAttribute('name') || a.tagName; })()")
            return f"text did not land: field holds {got[:40]!r}, focus is on {who!r}"
    elif step["action"] == "key":
        key = step["key"]
        code = {"Tab": 9, "Enter": 13, "Escape": 27, "ArrowLeft": 37, "ArrowUp": 38, "ArrowRight": 39, "ArrowDown": 40}[key]
        if step.get("focus"):
            FOCUS_JS = f"""(() => {{ const e = document.querySelector({step['focus']!r}); if (!e) return false; e.focus(); return document.activeElement === e; }})()"""
            def try_focus(seconds):
                t0 = time.time()
                while True:
                    if ev(c, FOCUS_JS): return True
                    if time.time() - t0 > seconds: return False
                    time.sleep(0.2)
            ok = try_focus(3.0)
            if not ok:
                # The menu the previous click opened may have closed again
                # (ChatGPT refocuses the composer late in a throttled, hidden
                # tab, and Radix dismisses on focus-outside). Open it once more.
                reopened = ev(c, """(() => { const e = document.querySelector('[data-jev-last][aria-haspopup]'); if (!e || e.getAttribute('aria-expanded') === 'true') return false;
                    e.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, cancelable: true, button: 0, pointerType: 'mouse', isPrimary: true})); return true; })()""")
                if reopened:
                    print("    reopened the menu the last click opened, it had closed again")
                    ok = try_focus(3.0)
            if not ok:
                return f"could not focus {step['focus']!r} before pressing {key}"
        for t in ("keyDown", "keyUp"):
            c.send_command("Input.dispatchKeyEvent", {
                "type": t, "key": key, "code": key,
                "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code})
    elif step["action"] == "upload":
        # The file lives on the Chrome host (Windows), so the path must be a
        # Windows path. Accept a WSL /mnt/c path and convert it.
        # Several files at once: separate them with "|" in the param.
        paths = []
        for path in step["file"].split("|"):
            path = path.strip()
            if path.startswith("/mnt/") and len(path) > 6:
                path = path[5].upper() + ":" + path[6:].replace("/", "\\")
            paths.append(path)
        c.send_command("DOM.enable")
        doc = c.send_command("DOM.getDocument", {"depth": 0})["result"]["root"]["nodeId"]
        node = c.send_command("DOM.querySelector", {"nodeId": doc, "selector": step["selector"]})["result"]["nodeId"]
        if not node:
            return f"file input {step['selector']!r} not found"
        c.send_command("DOM.setFileInputFiles", {"files": paths, "nodeId": node})
        for _ in range(10):   # thumbnails appear one by one; poll instead of a fixed sleep
            time.sleep(1.0)
            n = json.loads(ev(c, SNAPSHOT_JS))["composer_attachments"]
            if n >= len(paths):
                break
        if n < len(paths):
            return f"{n} of {len(paths)} attachment thumbnails appeared after setting {paths!r}"
    elif step["action"] == "scroll_load":
        # FedEx renders the shipment list in a CDK virtual scroll viewport: only
        # ~60 rows are in the DOM at once, rows leave the DOM as you scroll, and
        # the next chunk of 50 arrives a few seconds after the viewport reaches
        # its bottom (2026-09-20). So harvest 12-digit ids on every pass, wait
        # for chunks with a real budget, and keep scrolling after `until` holds
        # until the viewport is at its bottom and nothing new shows up.
        SCROLL = """(() => {
          const t = [...document.querySelectorAll(%s)].find(x => /(^|\\s)\\d{12}(\\s|$)/.test(x.innerText || '')) || document.querySelector(%s);
          if (!t) return JSON.stringify({error: 'no table'});
          let el = t; while (el && el !== document.body) { const st = getComputedStyle(el);
            if ((st.overflowY === 'auto' || st.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 10) break; el = el.parentElement; }
          const box = (el && el !== document.body) ? el : document.scrollingElement;
          window.__jevSeenIds = window.__jevSeenIds || {};
          window.__jevSeenCols = [...t.querySelectorAll('thead th')].map(th => (th.innerText||'').replace(/\\s+/g,' ').trim());
          [...t.querySelectorAll('tbody tr')].forEach(tr => { const cells = [...tr.querySelectorAll('td')].map(td => (td.innerText||'').replace(/\\s+/g,' ').trim());
            const v = cells.find(x => /^\\d{12}$/.test(x)); if (!v) return;
            const had = window.__jevSeenIds[v]; if (!Array.isArray(had) || had.length < cells.length) window.__jevSeenIds[v] = cells; });
          const before = box.scrollTop; const mode = %s;
          if (mode === 'down') box.scrollTop = box.scrollTop + %s;   // a virtual list renders ~15 rows past the fold: bigger steps skip rows
          else if (mode === 'nudge') { box.scrollTop = Math.max(0, box.scrollTop - 120); }
          else if (mode === 'top') { box.scrollTop = 0; }
          const atBottom = box.scrollTop + box.clientHeight >= box.scrollHeight - 4;
          const m = document.body.innerText.match(/Viewing\\s+(\\d+)\\s+OF\\s+(\\d+)/);
          return JSON.stringify({moved: box.scrollTop !== before, top: Math.round(box.scrollTop), at_bottom: atBottom, rows: t.querySelectorAll('tbody tr').length,
            seen: Object.keys(window.__jevSeenIds).length, loaded: m ? +m[1] : null, total: m ? +m[2] : null});
        })()"""
        tbl = json.dumps(step.get("table", "table"))
        SCROLL = SCROLL.replace("+ %s;", "+ " + json.dumps(float(step.get("step", 150))) + ";", 1)
        stall_budget = float(step.get("stall", 15))
        deadline = time.time() + float(step.get("timeout", 120))
        last_ls = None; last_top = None; last_progress = time.time(); nudged_at = 0.0
        # The page can still be reloading here: a reused tab already on the
        # invoice is reloaded by the runner, and the waits before this step can
        # hold on the old page (2-749-48660, 2026-10-02). Wait for the table.
        appear_by = time.time() + 20
        while True:
            probe = ev(c, SCROLL % (tbl, tbl, "'none'"))
            if probe and not json.loads(probe).get("error"):
                break
            if time.time() > appear_by:
                return "no table after 20 s"
            time.sleep(0.5)
        if not ev(c, f"!!({step['until']})"):
            # The list may sit where the last run left it (the bottom): a row
            # above the fold is never rendered by scrolling down (2026-09-20).
            ev(c, SCROLL % (tbl, tbl, "'top'")); time.sleep(0.4)
        while time.time() < deadline:
            st = json.loads(ev(c, SCROLL % (tbl, tbl, "'down'")))
            if st.get("error"):
                return st["error"]
            done = bool(ev(c, f"!!({step['until']})"))
            ls = (st["loaded"], st["seen"])
            if ls != last_ls or (not st["at_bottom"] and st["top"] != last_top):
                last_progress = time.time()
            last_ls, last_top = ls, st["top"]
            if done:
                # Stop the moment the condition holds (a row scrolled into the
                # DOM must stay there for the next step: the runner kept
                # scrolling past it on 2026-09-20).
                if step.get("sweep"):
                    # Rows that arrived while a chunk was still rendering were
                    # skipped (rows 114-145 of 156 on 2026-09-20), so sweep the
                    # finished list once more from the top, 150 px per pass.
                    ev(c, SCROLL % (tbl, tbl, "'top'")); time.sleep(0.4)
                    for _ in range(400):
                        sw = json.loads(ev(c, SCROLL % (tbl, tbl, "'down'")))
                        if not sw.get("moved"): break
                        time.sleep(0.2)
                st = json.loads(ev(c, SCROLL % (tbl, tbl, "'none'")))
                print(f"    loaded   {st.get('loaded')} of {st.get('total')}, {st.get('seen')} ids seen")
                return None
            idle = time.time() - last_progress
            if idle > stall_budget:
                return f"scrolling stalled at {st['loaded']} of {st['total']} rows, {st['seen']} ids seen, and the wait condition never held"
            if st["at_bottom"] and not done and idle > 3 and time.time() - nudged_at > 3:
                ev(c, SCROLL % (tbl, tbl, "'nudge'")); nudged_at = time.time()   # re-fire the viewport's scroll event
            time.sleep(0.35)
        return f"timed out after {step.get('timeout', 120)}s scrolling for {step['until'][:60]}"
    elif step["action"] == "scroll_to_row":
        # Bring one row of a CDK virtual list inside the visible part of its
        # container. FedEx's viewport assumes ~10 px rows while they render at
        # ~51 px, so the row moves ~5 px per px of scroll and is visible for
        # only ~70 px of the range: this measures and jumps, never steps
        # blindly (see scratchpad/patch_seek2.py for the numbers).
        MEASURE = """(() => {
          const box = %s; if (!box) return JSON.stringify({error: 'no scroll container'});
          const el = (%s);
          const b = box.getBoundingClientRect();
          const th = box.querySelector('thead'); const hh = th ? th.getBoundingClientRect().height : 0;
          const rows = [...box.querySelectorAll('tbody tr')];
          const sp = box.querySelector('.cdk-virtual-scroll-spacer');
          const ids = Object.keys(window.__jevSeenIds || {});
          const item = (sp && ids.length) ? sp.getBoundingClientRect().height / ids.length : 0;
          const o = {scrollTop: box.scrollTop, max: box.scrollHeight - box.clientHeight, top: b.top + hh + 8, bottom: b.bottom - 8,
            rowH: rows.length ? rows[0].getBoundingClientRect().height : 0, item: item, n: rows.length};
          if (el) { const r = el.getBoundingClientRect(); o.found = true; o.y = r.top; o.h = r.height;
            o.inside = r.top >= Math.min(o.top, b.top + hh - 1) && r.bottom <= o.bottom; o.offset = r.top - (o.top + 20); }
          return JSON.stringify(o);
        })()"""
        INDEX = """(() => { const ids = Object.keys(window.__jevSeenIds || {}); return ids.indexOf(%s); })()"""
        SET = """(() => { const box = %s; box.scrollTop = Math.max(0, Math.min(box.scrollHeight - box.clientHeight, %s)); return box.scrollTop; })()"""
        cont = step.get("container", "document.scrollingElement")
        row = step["row"]
        deadline = time.time() + float(step.get("timeout", 60))
        st = json.loads(ev(c, MEASURE % (cont, row)))
        if st.get("error"):
            return st["error"]
        if st.get("inside"):
            return None
        ratio = (st["rowH"] / st["item"]) if st.get("item") else 5.0   # px of row movement per px of scroll
        if step.get("id"):
            idx = ev(c, INDEX % json.dumps(PARAMS.get(step["id"], step["id"])))
            if isinstance(idx, (int, float)) and idx >= 0 and st.get("item"):
                ev(c, SET % (cont, (idx - 3) * st["item"]))
                time.sleep(0.45)
        tries = 0
        while time.time() < deadline and tries < 40:
            # A background tab does not redraw the virtual list, so the row
            # never appears however far it scrolls (2026-09-21: two of three
            # failures logged visibility=hidden after Erik opened another tab
            # in the same window). Bring the tab back first.
            if ev(c, "document.visibilityState") == "hidden":
                print("    tab went to the background, making it visible again", file=sys.stderr)
                unhide(c)
            st = json.loads(ev(c, MEASURE % (cont, row)))
            if st.get("inside"):
                return None
            tries += 1
            if st.get("found"):
                before = st["scrollTop"]
                target = before + st["offset"] / max(0.5, ratio)
                after = ev(c, SET % (cont, target))
                time.sleep(0.4)
                st2 = json.loads(ev(c, MEASURE % (cont, row)))
                if st2.get("inside"):
                    return None
                if st2.get("found") and isinstance(after, (int, float)) and abs(after - before) > 2:
                    moved = (st["y"] - st2["y"]) / (after - before)
                    if 0.5 < moved < 12:
                        ratio = moved
            else:
                # The row is outside the rendered window: walk by whole windows.
                span = max(40.0, st.get("item", 10) * max(8, st.get("n", 30) - 6))
                nxt = st["scrollTop"] + span
                if nxt > st["max"]:
                    nxt = 0.0
                ev(c, SET % (cont, nxt))
                time.sleep(0.4)
        # Fallback: a slow sweep from the top. The measured jump can land in
        # a dead spot: on 2-747-89255 row 15 moved 1 px per px until the list
        # re-rendered near scrollTop 200, sat inside the box from ~200 to ~340,
        # and was gone from the DOM at 383, where a 1.96 ratio jump landed
        # every time (2026-09-21, MMH-012). 30 px steps cannot skip a window
        # that is ~140 px wide, and this only runs after the fast path failed.
        print("    fast seek missed the row, sweeping the list from the top", file=sys.stderr)
        s_top = 0.0
        while time.time() < deadline + 240:
            if ev(c, "document.visibilityState") == "hidden":
                print("    tab went to the background, making it visible again", file=sys.stderr)
                unhide(c)
            ev(c, SET % (cont, s_top))
            time.sleep(0.25)
            st = json.loads(ev(c, MEASURE % (cont, row)))
            if st.get("inside"):
                return None
            # The window can be only ~25 px wide (row 16: inside at 240-255,
            # gone at 270), so accept the row once its centre, the point the
            # click hit-tests, is inside the box, and step 10 px while the
            # row is in the DOM, 40 px while it is not.
            if st.get("found"):
                centre = st["y"] + st.get("h", 0) / 2
                if st["top"] <= centre <= st["bottom"]:
                    return None
            if s_top >= st.get("max", 0):
                break
            # 2 px while the row is in the DOM: row 24 of 2-747-89255 had its
            # centre inside the box only at scrollTop 335 (a ~5 px window).
            s_top += 2 if st.get("found") else 40
        # Say where the row was when it gave up, so the next failure can be
        # diagnosed from the log alone (2026-09-21: rows 9, 11, 14 and 24 failed
        # now and then on MMH-012 with the tab visible and focused).
        vis = ev(c, "document.visibilityState")
        return (f"could not bring the row inside {cont[:60]} after {tries} moves; "
                f"visibility={vis} ratio={ratio:.2f} last={json.dumps(st)[:400]}")
    elif step["action"] == "secret_answer":
        # Answers a security question with a value kept in a local, git-ignored env file
        # (~/.config/api-keys/<secrets>.env). The question comes from the page (question_js),
        # "map" pairs a regex on the question with the variable that holds its answer.
        # The value is typed with a real click + Input.insertText and is never printed:
        # only the variable name and the length are shown.
        q = str(ev(c, f"({step['question_js']})") or "")
        want = next((m for m in step.get("map", []) if re.search(m["match"], q, re.I)), None)
        if not want:
            return f"secret_answer: no stored answer for the question {q[:80]!r}"
        env = {}
        try:
            for line in open(os.path.expanduser(f"~/.config/api-keys/{step['secrets']}.env")):
                m = re.match(r"\s*([A-Z0-9_]+)=(.*)$", line)
                if m:
                    env[m[1]] = m[2].strip().strip('"').strip("'")
        except OSError as e:
            return f"secret_answer: cannot read {step['secrets']}.env ({e.strerror})"
        if want.get("skip"):
            return (f"secret_answer: not answering {want['var']} ({q[:60]!r}): its stored answer is marked skip. "
                    f"Reload the sign-in page to be asked a different question")
        if os.environ.get("JEV_SECRET_DRY_RUN"):
            return f"secret_answer: dry run, the question is {q[:60]!r} and would use {want['var']}; nothing typed"
        val = env.get(want["var"], "")
        if not val:
            return f"secret_answer: {want['var']} is not set in {step['secrets']}.env"
        raw = ev(c, f"""(() => {{ const e = document.querySelector({json.dumps(step['field'])}); if (!e) return null;
            e.scrollIntoView({{block: 'center'}}); const r = e.getBoundingClientRect();
            return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}}); }})()""")
        if not raw:
            return f"secret_answer: no field matches {step['field']}"
        pt = json.loads(raw)
        for t in ("mousePressed", "mouseReleased"):
            c.send_command("Input.dispatchMouseEvent", {"type": t, "x": pt["x"], "y": pt["y"], "button": "left", "clickCount": 1})
            time.sleep(0.05)
        time.sleep(0.4)
        c.send_command("Input.insertText", {"text": val})
        n = ev(c, f"(document.querySelector({json.dumps(step['field'])}) || {{value: ''}}).value.length")
        if int(n or 0) != len(val):
            return f"secret_answer: the answer for {want['var']} did not land in the field"
        print(f"    secret   answered {want['var']} ({len(val)} characters, value not shown)")
    elif step["action"] == "op_fill":
        # 1Password's inline menu is an out-of-process iframe: invisible to the
        # page target, so page-coordinate clicks miss it and ArrowDown+Enter is
        # site-dependent. Attach to its own target and click the entry there.
        field, pw = step["field"], step.get("password")
        raw = ev(c, f"""(() => {{ const e = document.querySelector({json.dumps(field)}); if (!e) return null;
            e.scrollIntoView({{block: 'center'}}); const r = e.getBoundingClientRect();
            return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}}); }})()""")
        if not raw:
            return f"op_fill: no field matches {field}"
        pt = json.loads(raw)
        for t in ("mousePressed", "mouseReleased"):
            c.send_command("Input.dispatchMouseEvent", {"type": t, "x": pt["x"], "y": pt["y"],
                                                        "button": "left", "clickCount": 1})
            time.sleep(0.05)
        time.sleep(1.5)

        gw, port = BROWSER.get("gw"), BROWSER.get("port", 9334)
        frame = None
        for _ in range(12):
            try:
                tg = json.loads(urllib.request.urlopen(f"http://{gw}:{port}/json", timeout=10).read())
                frame = next((t for t in tg if t.get("type") == "iframe"
                              and "1password" in t.get("url", "").lower() + t.get("title", "").lower()
                              or t.get("type") == "iframe" and "aeblfdkhhhdcdjpifhhbdiojplfjncoa" in t.get("url", "")), None)
            except Exception:
                frame = None
            if frame:
                break
            time.sleep(0.5)
        if not frame:
            return "op_fill: 1Password's menu never opened. Is it locked, or is there no entry for this site?"

        want = step.get("entry")
        pick = (r"""(() => { const items = [...document.querySelectorAll('button, li, [role=option], div')]
              .filter(e => (e.innerText||'').trim() && e.getBoundingClientRect().height > 20)
              .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
            const e = %s; if (!e) return null; const r = e.getBoundingClientRect();
            return JSON.stringify({text: (e.innerText||'').replace(/\s+/g,' ').trim().slice(0,60),
              x: r.x + r.width/3, y: r.y + r.height/2}); })()"""
                % (f"items.find(i => (i.innerText||'').toLowerCase().includes({json.dumps(want.lower())}))" if want else "items[0]"))
        fc = CDPClient(frame["webSocketDebuggerUrl"]); fc.connect()
        try:
            fc.send_command("Runtime.enable")
            raw = None
            for _ in range(8):
                raw = ev(fc, pick)
                if raw:
                    break
                time.sleep(0.5)
            if not raw and want:
                first = pick.replace(f"items.find(i => (i.innerText||'').toLowerCase().includes({json.dumps(want.lower())}))", "items[0]")
                raw = ev(fc, first)
                if raw:
                    print(f"    note       no entry matched {want!r}, taking the first one")
            if not raw:
                return f"op_fill: no entry{' matching ' + want if want else ''} in 1Password's menu"
            it = json.loads(raw)
            print(f"    1Password  {it['text']}")
            for t in ("mousePressed", "mouseReleased"):
                fc.send_command("Input.dispatchMouseEvent", {"type": t, "x": it["x"], "y": it["y"],
                                                            "button": "left", "clickCount": 1})
                time.sleep(0.05)
        finally:
            fc.close()

        if pw:
            t0 = time.time()
            while time.time() - t0 < float(step.get("fill_wait", 15)):
                n = ev(c, f"(() => {{ const e = document.querySelector({json.dumps(pw)}); return e ? e.value.length : -1; }})()")
                if isinstance(n, int) and n > 0:
                    print(f"    filled     {n} characters into the password field")
                    break
                if isinstance(n, int) and n < 0:
                    print("    filled     the login form is gone, it submitted on its own")
                    break
                time.sleep(0.4)
            else:
                return "op_fill: 1Password did not fill the password"
        time.sleep(0.5)
    elif step["action"] == "goto":
        c.send_command("Page.navigate", {"url": step["url"]})
        time.sleep(0.5); wait_load(c)
    elif step["action"] == "extract":
        js = step.get("js") or open(os.path.join(HERE, "playbooks", step["js_file"])).read()
        if step.get("js_file"):
            for k, v in PARAMS.items():
                js = js.replace("{" + k + "}", v.replace("\\", "\\\\").replace("'", "\\'"))
        raw = ev(c, js, await_promise=True)
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            return f"extract returned something that is not JSON: {str(raw)[:120]!r}"
        if isinstance(data, dict) and data.get("error"):
            return f"extract: {data['error']}"
        out = step.get("out")
        if out:
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            with open(out, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        rows = data.get("rows") if isinstance(data, dict) else data
        step["_saved"] = f"{out or '(not written)'} ({len(rows) if isinstance(rows, list) else '?'} rows)"
        step["_preview"] = data
    elif step["action"] == "wait_until" and step.get("js"):
        deadline = time.time() + float(step.get("timeout", 60)); t0 = time.time()
        while time.time() < deadline:
            if ev(c, f"!!({step['js']})"):
                print(f"    held     after {time.time() - t0:.1f}s: {step['js'][:60]}")
                return None
            time.sleep(0.2)
        return f"timed out after {step.get('timeout', 60)}s waiting for {step['js'][:80]}"
    elif step["action"] == "wait_until":
        cond = step.get("condition", "assistant_image")
        deadline = time.time() + float(step.get("timeout", 300))
        while time.time() < deadline:
            snap = json.loads(ev(c, SNAPSHOT_JS))
            if cond == "assistant_image" and len(snap["assistant_images"]) > BASELINE_IMAGES and not snap["generating"]:
                return None
            # Recovery: the image may already be on the page when the run starts.
            if cond == "assistant_image_any" and snap["assistant_images"] and not snap["generating"]:
                return None
            txt = snap["last_assistant_text"].lower()
            if any(w in txt for w in ("can't help", "cannot help", "unable to", "content policy", "not able to")) and not snap["generating"]:
                return f"assistant refused: {snap['last_assistant_text'][-160]!r}"
            time.sleep(4)
        return f"timed out after {step.get('timeout', 300)}s waiting for {cond}"
    elif step["action"] == "save_image":
        out = step["out"]
        data = ev(c, SAVE_IMAGE_JS, await_promise=True) or "ERR:empty"
        if data.startswith("ERR:"):
            return data
        how, url = data.split(":", 1)
        import base64
        raw = base64.b64decode(url.split(",", 1)[1])
        if len(raw) < 10000:
            return f"image too small ({len(raw)} bytes) via {how}"
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "wb") as f:
            f.write(raw)
        step["_saved"] = f"{out} ({len(raw)} bytes via {how.lower()})"
    return None


def browser_ws(gw, port):
    return json.loads(urllib.request.urlopen(f"http://{gw}:{port}/json/version", timeout=10).read())["webSocketDebuggerUrl"]


def page_tab(gw, port, target_id, tries=20):
    for _ in range(tries):
        for t in json.loads(urllib.request.urlopen(f"http://{gw}:{port}/json", timeout=10).read()):
            if t.get("id") == target_id:
                return t
        time.sleep(0.25)
    raise RuntimeError(f"target {target_id} never showed up in /json")


def read_profile_path(c):
    import re
    for _ in range(40):   # the value renders a beat after the label
        txt = ev(c, "document.body ? document.body.innerText : ''") or ""
        m = re.search(r"Profile Path\s*([A-Za-z]:\\[^\n]+|/[^\n]+)", txt)
        if m:
            return m
        time.sleep(0.25)
    return None


def get_targets(gw, port):
    b = CDPClient(browser_ws(gw, port)); b.connect()
    try:
        return b.send_command("Target.getTargets")["result"]["targetInfos"]
    finally:
        b.close()


def new_tab_in_context(gw, port, ctx, url, targets, own_window=False):
    """Open url in the profile behind browser context ctx. Chrome honours
    Target.createTarget with a browserContextId only for its current default
    context, which flips with the window Erik last used (2026-09-20), so fall
    back to window.open from a page that already lives in that context
    (userGesture beats the popup blocker), then to reusing one of its New Tab
    pages. Browser-level sockets are opened per call: one held across the
    polling dropped mid-loop. Returns (tab, how) or (None, why)."""
    # own_window (playbook flag): open the run in a separate window created in
    # the background, so a long job never takes over the window Erik is working
    # in. Bringing the tab to the front then only switches tabs inside that
    # window (Erik, 2026-09-21, FedEx disputes only).
    extra = {"newWindow": True, "background": True} if own_window else {}
    b = CDPClient(browser_ws(gw, port)); b.connect()
    try:
        r = b.send_command("Target.createTarget", {"url": url, "browserContextId": ctx, **extra})
    finally:
        b.close()
    tid = r.get("result", {}).get("targetId")
    if tid:
        return page_tab(gw, port, tid), "createTarget"
    pages = [t for t in targets if t["type"] == "page" and t.get("browserContextId") == ctx
             and (t["url"].startswith("http") or t["url"].startswith("chrome://newtab"))]
    known = {t["targetId"] for t in get_targets(gw, port)}
    for src in sorted(pages, key=lambda t: 0 if t["url"].startswith("chrome://newtab") else 1):
        try:
            st = page_tab(gw, port, src["targetId"], tries=4)
            c = CDPClient(st["webSocketDebuggerUrl"]); c.connect()
            try:
                c.send_command("Runtime.enable")
                feat = ", '_blank', 'popup=1,width=1400,height=1000'" if own_window else ""
                opened = c.send_command("Runtime.evaluate", {"expression": f"!!window.open({json.dumps(url)}{feat})", "returnByValue": True, "userGesture": True})["result"]["result"].get("value")
            finally:
                c.close()
        except Exception:
            opened = False
        if opened:
            for _ in range(12):
                fresh = [t for t in get_targets(gw, port)
                         if t["type"] == "page" and t["targetId"] not in known and t.get("browserContextId") == ctx]
                if fresh:
                    return page_tab(gw, port, fresh[0]["targetId"]), f"window.open from {src['url'][:40]}"
                time.sleep(0.25)
    blank = next((t for t in pages if t["url"].startswith("chrome://newtab")), None)
    if blank and not own_window:
        t = page_tab(gw, port, blank["targetId"], tries=4)
        c = CDPClient(t["webSocketDebuggerUrl"]); c.connect()
        try:
            c.send_command("Page.navigate", {"url": url})
        finally:
            c.close()
        return page_tab(gw, port, blank["targetId"], tries=4), "reused a New Tab page"
    return None, "createTarget refused, window.open blocked and no New Tab page to reuse"


def profile_of_context(gw, port, ctx, targets=None):
    """(profile_dir, user_data_dir) of a browser context, read from a
    chrome://version tab opened in that context. None if nothing can be
    opened there."""
    if targets is None:
        b = CDPClient(browser_ws(gw, port)); b.connect()
        try:
            targets = b.send_command("Target.getTargets")["result"]["targetInfos"]
        finally:
            b.close()
    tab, how = new_tab_in_context(gw, port, ctx, "chrome://version/", targets)
    if not tab:
        return None
    c = CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
    try:
        c.send_command("Runtime.enable")
        m = read_profile_path(c)
    finally:
        c.close()
    if how == "reused a New Tab page":
        c = CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
        try:
            c.send_command("Page.navigate", {"url": "chrome://newtab/"})
        finally:
            c.close()
    else:
        urllib.request.urlopen(f"http://{gw}:{port}/json/close/{tab['id']}", timeout=5).read()
    if not m:
        return None
    path = m.group(1).strip().replace("\\", "/")   # a Windows path, split by hand
    if "/" not in path:
        return None
    return path.rsplit("/", 1)[1], path.rsplit("/", 1)[0]


def account_of_profile(user_data_dir, profile_dir):
    p = user_data_dir
    if len(p) > 2 and p[1] == ":":
        p = "/mnt/" + p[0].lower() + p[2:]
    try:
        d = json.load(open(os.path.join(p, "Local State"), encoding="utf-8"))
        return d["profile"]["info_cache"].get(profile_dir, {}).get("user_name", "")
    except Exception:
        return ""


CONTEXT_CACHE = os.path.expanduser("~/.cache/jev/contexts.json")


def contexts_with_accounts(gw, port):
    """{browserContextId: (profile_dir, account_email)} for every profile that
    has a page open in the chrome-debug Chrome. Probing a context costs 1 to
    10 s, so results are cached per browser session (keyed by the browser's
    websocket id, which changes when Chrome restarts)."""
    ws = browser_ws(gw, port)
    b = CDPClient(ws); b.connect()
    try:
        targets = b.send_command("Target.getTargets")["result"]["targetInfos"]
    finally:
        b.close()
    session = ws.rsplit("/", 1)[-1]
    cache = {}
    try:
        data = json.load(open(CONTEXT_CACHE))
        if data.get("session") == session:
            cache = data.get("contexts", {})
    except Exception:
        pass
    out = {}; changed = False
    for ctx in sorted({t["browserContextId"] for t in targets if t["type"] == "page" and t.get("browserContextId")}):
        if ctx in cache and cache[ctx][1]:
            out[ctx] = tuple(cache[ctx]); continue
        prof = profile_of_context(gw, port, ctx, targets)
        out[ctx] = (prof[0], account_of_profile(prof[1], prof[0])) if prof else (None, None)
        cache[ctx] = list(out[ctx]); changed = True
    if changed:
        os.makedirs(os.path.dirname(CONTEXT_CACHE), exist_ok=True)
        json.dump({"session": session, "contexts": cache}, open(CONTEXT_CACHE, "w"))
    return out, targets


# JEV_WINDOW_FILE gives a job its own jev window (same profile, same logins), so two jobs can run at
# once without navigating each other's tab: the Monday imports beside a dispute batch (2026-10-19).
JEV_WINDOW = os.path.expanduser(os.environ.get("JEV_WINDOW_FILE") or "~/.cache/jev/jev-window.json")
OWN_WINDOW = [False]   # set from the playbook in main()


def unhide(c):
    """Make a hidden run tab visible again.

    own_window runs: never Page.bringToFront. The bridge Chrome runs with
    CalculateNativeWinOcclusion disabled, so a covered window still renders;
    the only way the page goes hidden is a minimized window, and bringToFront
    restores that by activating it, popping it over Erik's work. Instead a
    Windows helper restores it with SW_SHOWNOACTIVATE and sends it to the
    back (2026-09-21, verified: page visible again, foreground unchanged).
    Other runs keep bringToFront."""
    if not OWN_WINDOW[0]:
        try: c.send_command("Page.bringToFront")
        except Exception: pass
        time.sleep(0.4)
        return
    title = (ev(c, "document.title") or "")[:40]
    if title:
        import subprocess
        ps1 = subprocess.run(["wslpath", "-w", os.path.join(HERE, "scripts", "win-unminimize-quiet.ps1")],
                             capture_output=True, text=True).stdout.strip()
        r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1,
                            "-TitlePrefix", title], capture_output=True, text=True, cwd="/mnt/c", timeout=20,
                           # powershell.exe reads stdin: inside the batch loop that was the
                           # candidates file, and it swallowed the other 41 IDs (2026-09-21)
                           stdin=subprocess.DEVNULL)
        print(f"    unhide     {(r.stdout or r.stderr).strip()[:80]}", file=sys.stderr)
    time.sleep(0.6)


def reuse_jev_tab(gw, port, ctx, url):
    """The tab of the jev window from an earlier own_window run, navigated to
    url, or None when it is gone (closed by Erik, Chrome restarted) or lives
    in another profile."""
    try:
        saved = json.load(open(JEV_WINDOW))
    except Exception:
        return None
    if saved.get("context") != ctx:
        return None
    targets = get_targets(gw, port)
    live = next((t for t in targets
                 if t.get("targetId") == saved.get("target") and t.get("type") == "page"), None)
    if not live:
        return None
    # The jev tab must be alone in its window. On 2026-09-30 the saved tab
    # sat in Erik's own window next to three of his tabs, so it was a
    # background tab (hidden, not minimized), FedEx never drew the row menu
    # and every dispute of the batch failed at the kebab click.
    b = CDPClient(browser_ws(gw, port)); b.connect()
    try:
        wid = b.send_command("Browser.getWindowForTarget", {"targetId": saved["target"]}, timeout=5)["result"]["windowId"]
        company = 0
        for t in targets:
            if t.get("type") != "page" or t.get("targetId") == saved["target"]:
                continue
            try:
                w = b.send_command("Browser.getWindowForTarget", {"targetId": t["targetId"]}, timeout=5)["result"]["windowId"]
            except Exception:
                continue
            if w == wid:
                company += 1
    except Exception:
        company = 0
    finally:
        b.close()
    if company:
        print(f"jev tab shares its window with {company} other tab(s): opening a fresh jev window", file=sys.stderr)
        return None
    tab = page_tab(gw, port, saved["target"], tries=4)
    c = CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
    try:
        c.send_command("Page.navigate", {"url": url})
    finally:
        c.close()
    return page_tab(gw, port, saved["target"], tries=4)


def open_tab_in_account(gw, port, account, url, own_window=False):
    """Open url in the Chrome profile signed in as `account`. Erik runs two
    profiles in the chrome-debug Chrome and /json/new lands in whichever window
    he last clicked, so the profile must be chosen on purpose (2026-09-19)."""
    ctxs, targets = contexts_with_accounts(gw, port)
    match = [ctx for ctx, (d, a) in ctxs.items() if a and a.lower() == account.lower()]
    if not match:
        found = ", ".join(f"{d or '?'}={a or '?'}" for d, a in ctxs.values())
        sys.exit(f"no open window for the Chrome profile {account!r} in the chrome-debug Chrome (found: {found}). Open that profile's window first.")
    tab, how = None, ""
    if own_window:
        # Reuse the jev window from an earlier run: Chrome raises a NEW window
        # for ~0.3 s even with background:true (measured 2026-09-21), so the
        # window is created once and every later run navigates its tab.
        tab = reuse_jev_tab(gw, port, match[0], url)
        if tab:
            how = "reused the jev window"
    if not tab:
        tab, how = new_tab_in_context(gw, port, match[0], url, targets, own_window)
        if own_window and tab:
            how += ", own window"
            try:
                os.makedirs(os.path.dirname(JEV_WINDOW), exist_ok=True)
                json.dump({"target": tab["id"], "context": match[0]}, open(JEV_WINDOW, "w"))
            except Exception:
                pass
    if not tab:
        sys.exit(f"could not open a tab in the {account} profile: {how}")
    print(f"profile: {ctxs[match[0]][0]} ({account}), tab via {how}")
    return tab


def check_tab_account(gw, port, tab_id, account):
    ctxs, targets = contexts_with_accounts(gw, port)
    ctx = next((t.get("browserContextId") for t in targets if t["targetId"] == tab_id), None)
    d, a = ctxs.get(ctx, (None, None))
    print(f"profile: {d} ({a})")
    if not a or a.lower() != account.lower():
        sys.exit(f"tab {tab_id} is in profile {d} ({a}), not {account}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("playbook")
    ap.add_argument("--param", action="append", default=[], help="name=value")
    ap.add_argument("--cdp-port", type=int, default=9334)
    ap.add_argument("--attach", default=None,
                    help="URL substring of an already open tab to run in, instead of opening start_url")
    ap.add_argument("--account", default=None,
                    help="email of the Chrome profile the run must use (e.g. erik@mymagichealer.com); a new tab opens in that profile, an attached tab is checked against it")
    args = ap.parse_args()
    if not os.environ.get("TYPESAFE_API_KEY"):
        # Fall back to the central key store so the command line needs no `source`.
        keyfile = os.path.expanduser("~/.config/api-keys/typesafe.env")
        if os.path.exists(keyfile):
            for line in open(keyfile):
                if line.startswith("TYPESAFE_API_KEY="):
                    os.environ["TYPESAFE_API_KEY"] = line.split("=", 1)[1].strip()
        if not os.environ.get("TYPESAFE_API_KEY"):
            sys.exit("no TYPESAFE_API_KEY in env or ~/.config/api-keys/typesafe.env")

    pb = json.load(open(os.path.join(HERE, "playbooks", f"{args.playbook}.json")))
    params = dict(p.split("=", 1) for p in args.param)
    PARAMS.update(params)
    for pk, pv in params.items():
        pb["start_url"] = pb["start_url"].replace("{" + pk + "}", pv)
    missing = [p for p in pb["params"] if p not in params]
    if missing:
        sys.exit(f"missing --param for: {missing}")

    import subprocess
    gw = subprocess.run(["ip", "route", "show", "default"],
                        capture_output=True, text=True).stdout.split()[2]
    BROWSER.update({"gw": gw, "port": args.cdp_port, "account": args.account or "erik@mymagichealer.com"})
    if args.attach:
        targets = json.loads(urllib.request.urlopen(f"http://{gw}:{args.cdp_port}/json", timeout=10).read())
        tab = next((t for t in targets if t.get("type") == "page" and (args.attach == t.get("id") or args.attach in t.get("url", ""))), None)
        if not tab:
            sys.exit(f"no open tab whose URL contains {args.attach!r}")
        print(f"attached to tab {tab['id']}  {tab['url']}")
        if args.account:
            check_tab_account(gw, args.cdp_port, tab["id"], args.account)
    elif args.account:
        tab = open_tab_in_account(gw, args.cdp_port, args.account, pb["start_url"], pb.get("own_window", False))
    else:
        tab = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"http://{gw}:{args.cdp_port}/json/new?{urllib.parse.quote(pb['start_url'], safe='')}",
            method="PUT"), timeout=10).read())
    OWN_WINDOW[0] = bool(pb.get("own_window"))
    shown = {k: (v[:50] + "..." if len(v) > 50 else v) for k, v in params.items()}
    print(f"playbook {pb['name']}  tab {tab['id']}  params {shown}\n")

    c = CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
    history = []
    page = None
    try:
        c.send_command("Page.enable"); c.send_command("Runtime.enable")
        wait_load(c)
        if ev(c, "document.visibilityState") != "visible":
            # A background tab is throttled and never finishes menu exit
            # animations, and Jev scored a half-rendered page 0.58 (2026-09-20).
            unhide(c)
        print("tab is", ev(c, "document.visibilityState"), "(a hidden tab is throttled and never finishes menu exit animations)")
        if pb.get("ready_when"):
            # A DOM fact the playbook needs before step 1 (the effort pill
            # hydrates 2 to 4 s after the composer on a fresh chatgpt.com tab).
            t0 = time.time()
            while time.time() - t0 < 12 and not ev(c, f"!!({pb['ready_when']})"):
                time.sleep(0.25)
            print(f"ready_when {'held' if ev(c, "!!(" + pb["ready_when"] + ")") else 'NOT held after 12s'} after {time.time() - t0:.1f}s")
        settle(c, pb)
        global BASELINE_IMAGES
        # The snapshot comes back empty while the page is still loading or navigating; that
        # crashed the Monday FedEx import twice (2026-10-12). Retry for 10 s, then assume none.
        snap = None
        for _ in range(20):
            snap = ev(c, SNAPSHOT_JS)
            if snap:
                break
            time.sleep(0.5)
        BASELINE_IMAGES = len(json.loads(snap)["assistant_images"]) if snap else 0
        print(f"generated images already on the page: {BASELINE_IMAGES}\n")

        t_run = time.time()
        for i, step in enumerate(pb["steps"], 1):
            t_step = time.time()
            text = step.get("text", "").format(**params)
            for k in ("file", "out", "target", "key", "expect_after"):
                if k in step:
                    step[k] = step[k].format(**params)
            for k in ("url", "js", "until", "done_if", "skip_if", "row", "container", "field", "password", "entry", "question_js"):   # JS is full of braces, str.format would choke
                if k in step and not step.get("_subst_" + k):
                    for pk, pv in params.items():
                        step[k] = step[k].replace("{" + pk + "}", pv)
                    step["_subst_" + k] = True
            label = step.get("target") or step.get("key") or step.get("condition") or step.get("url") or step.get("out") or step.get("file") or step.get("field") or (step.get("until") or step.get("row") or step.get("js") or "")[:50]
            print(f"--- step {i}/{len(pb['steps'])}  {step['action']} {label!r}" + (f"  text={text[:60]!r}" if text else ""))

            skipped = False
            note = dismiss_popup(c, pb, history)
            if note:
                print("    " + note)
            if step.get("skip_if") and ev(c, f"!!({step['skip_if']})"):
                print(f"    skipped  skip_if held: {step['skip_if'][:70]}")
                history.append(f"step {i}: {step['action']} '{label}' -> skipped, precondition already met")
                print(f"    time     {time.time() - t_step:.1f}s")
                continue
            for attempt in range(1 + step.get("retry", 0)):
                scope = step.get("scope", pb.get("scope"))
                lists = step.get("include_lists", pb.get("include_lists", False))
                page = collect(c, pb.get("private", False), scope, lists)
                if attempt > 0:
                    # The world may have moved on since the borderline verify
                    # (Send: the button is gone because the prompt went out).
                    expected, unexpected = verify(page, pb, i, step, history)
                    print(f"    re-check expected {expected:.3f}   unexpected {unexpected:.3f}")
                    if expected >= EXPECT_MIN and unexpected <= UNEXPECTED_MAX:
                        break
                idx = None
                if step["action"] in ("click", "type"):
                    idx, detail = pick_target(page, pb, i, step, history)
                    print(f"    target   {detail}")
                    if idx is None and step.get("optional"):
                        # The thing this step acts on is not on screen (an editor
                        # that is not open, a sidebar already expanded): skip it.
                        print(f"    skipped  optional step, '{step['target']}' not on screen")
                        skipped = True
                        break
                    if idx is None and attempt == 0 and not step.get("no_recollect"):
                        # The target may simply not have rendered yet (ChatGPT's
                        # effort pill appears a beat after the composer on a fresh
                        # tab; stab3 run 3 saw two form elements instead of five).
                        # Wait for the page to stop changing and look once more.
                        n0 = len(page["elements"])
                        settle(c, pb, scope, lists, quiet=True)
                        page = collect(c, pb.get("private", False), scope, lists)
                        print(f"    re-look  {n0} -> {len(page['elements'])} elements after settle")
                        if not page["elements"]:
                            print("    empty    " + ev(c, "JSON.stringify({vis: document.visibilityState, scope_found: !!document.querySelector(" + repr(scope or "body") + "), menus: [...document.querySelectorAll('[role=\"menu\"], [role=\"listbox\"]')].map(m => { const r = m.getBoundingClientRect(); return (m.getAttribute('aria-label')||m.id||m.tagName) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height); }), dialogs: document.querySelectorAll('div[role=\"dialog\"]').length, url: location.pathname})"))
                        idx, detail = pick_target(page, pb, i, step, history)
                        print(f"    target   {detail}")
                    if idx is None:
                        print(f"\nSTOP at step {i}: Jev could not identify '{step['target']}' confidently.")
                        notify_if_login(c, pb, "")
                        return 2
                err = do_action(c, step, idx, text)
                if err and notify_if_login(c, pb, err) and wait_for_person(c, err):
                    err = do_action(c, step, idx, text)   # same step again, now that Erik has logged in
                if err:
                    print(f"\nSTOP at step {i}: {err}"); return 2

                if step.get("_saved"):
                    print(f"    saved    {step['_saved']}")
                # done_if: a DOM fact that settles the step on its own. Used where
                # Jev's judgment of the state is stably borderline (ChatGPT after
                # Send scores 0.54-0.65 whatever the wording) and the DOM is not
                # ambiguous at all (composer empty, Stop button showing). Polled
                # every 0.2 s up to done_wait (8 s) instead of one look after a
                # fixed 2 s sleep: that sleep was 28 of the 32 s per FedEx dispute
                # (2026-09-20). If it never holds, Jev judges the state as before.
                if step.get("done_if"):
                    t0 = time.time(); held = False
                    while time.time() - t0 < float(step.get("done_wait", 8)):
                        if ev(c, f"!!({step['done_if']})"):
                            held = True; break
                        time.sleep(0.2)
                    if held:
                        print(f"    done_if  held after {time.time() - t0:.1f}s: {step['done_if'][:60]}")
                        break
                    print(f"    done_if  not held after {time.time() - t0:.1f}s, asking Jev")
                elif step["action"] in ("click", "click_js", "key", "goto"):
                    time.sleep(POST_ACTION_SLEEP)   # a beat for the page before Jev looks
                if (step["action"] == "wait_until" and step.get("js")) or step["action"] in ("scroll_load", "scroll_to_row", "op_fill", "secret_answer"):
                    # The runner already saw the DOM fact hold. Jev cannot
                    # confirm it when the fact lives in table rows that private
                    # mode hides from it (FedEx invoices, 2026-09-20: 0.51).
                    print("    done     DOM fact held, settled by the runner")
                    break
                if step["action"] == "extract":
                    pv = step.get("_preview")
                    rows = pv.get("rows") if isinstance(pv, dict) else pv
                    if isinstance(rows, list):
                        for r in rows[:12]:
                            print("    row      " + (" | ".join(str(v) for v in r.values()) if isinstance(r, dict) else str(r))[:150])
                    print("    done     extracted by the runner, nothing sent to Jev")
                    break
                if step["action"] == "type":
                    # do_action already read the field back and would have
                    # stopped the run if the text had not landed. Jev's score
                    # for this state ranged 0.53 to 0.79 over nine runs, four
                    # of them under the gate, so it does not decide here.
                    print("    done     text read back from the field")
                    break
                page = collect(c, pb.get("private", False), scope, lists)
                expected, unexpected = verify(page, pb, i, step, history)
                print(f"    expected {expected:.3f}   unexpected {unexpected:.3f}")
                if expected >= EXPECT_MIN and unexpected <= UNEXPECTED_MAX:
                    break
                if attempt < step.get("retry", 0):
                    print("    retrying this step once")
                    continue
                why = (f"expected result not seen ({expected:.2f})" if expected < EXPECT_MIN
                       else f"unexpected screen state ({unexpected:.2f})")
                print(f"\nSTOP at step {i}: {why}. Alerts: {page['snap']['alerts']}")
                notify_if_login(c, pb, why)
                return 2
            if skipped:
                history.append(f"step {i}: {step['action']} '{label}' -> skipped, not applicable")
                print(f"    time     {time.time() - t_step:.1f}s")
                continue
            history.append(f"step {i}: {step['action']} '{label}' -> ok")
            print(f"    time     {time.time() - t_step:.1f}s")

        print(f"\nDONE: all {len(pb['steps'])} steps verified. Final alerts: {page['snap']['alerts']}")
        print(f"wall {time.time() - t_run:.1f}s   jev calls {len(JEV_TIMES)}   jev total {sum(JEV_TIMES):.1f}s   "
              f"jev avg {1000 * sum(JEV_TIMES) / max(1, len(JEV_TIMES)):.0f}ms")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
