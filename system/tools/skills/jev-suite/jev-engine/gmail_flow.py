#!/usr/bin/env python3
"""
Gmail flow in the chrome-debug Chrome:
  1. compose and send one email
  2. open the Nth message in Trash

Typing and positional indexing are plain CDP — Jev returns a typed choice, not
text, and "the 10th row" is arithmetic, not a judgment. Jev is used for the one
real judgment: did the send actually go through.
"""
from __future__ import annotations

import argparse, importlib.util, json, os, sys, time, urllib.request

spec = importlib.util.spec_from_file_location("jb", "jev_browse.py")
jb = importlib.util.module_from_spec(spec); spec.loader.exec_module(jb)

GMAIL = "https://mail.google.com/mail/u/0/"


def ev(c, expr, await_promise=False):
    r = c.send_command("Runtime.evaluate",
                       {"expression": expr, "returnByValue": True,
                        "awaitPromise": await_promise})
    return r["result"]["result"].get("value")


def click_sel(c, sel: str) -> bool:
    return bool(ev(c, f"""
      (() => {{ const e = document.querySelector({sel!r});
                if (!e) return false; e.click(); return true; }})()"""))


def focus_sel(c, sel: str) -> bool:
    """Gmail keeps focus in the To field when you .click() another input, so
    focus explicitly and confirm activeElement really moved before typing."""
    return bool(ev(c, f"""
      (() => {{ const e = document.querySelector({sel!r});
                if (!e) return false;
                e.scrollIntoView({{block: 'center'}});
                e.focus();
                if (e.isContentEditable) {{
                  const r = document.createRange(); r.selectNodeContents(e); r.collapse(false);
                  const s = getSelection(); s.removeAllRanges(); s.addRange(r);
                }}
                return document.activeElement === e; }})()"""))


def wait_sel(c, sel: str, secs: float = 20) -> bool:
    end = time.time() + secs
    while time.time() < end:
        if ev(c, f"!!document.querySelector({sel!r})"):
            return True
        time.sleep(0.4)
    return False


def jev_noul(question: str, state: str) -> float:
    key = os.environ["TYPESAFE_API_KEY"]
    body = {"model": "jev-1.13.0", "state": state,
            "questions": {"q": {"type": "noul", "instructions": question}}}
    req = urllib.request.Request(
        "https://api.typesafe.ai/v1/systemone", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read())["answers"]["q"]["noul"]


def send_email(c, to: str, subject: str, body: str) -> None:
    print(f"compose -> to={to} subject={subject!r}")
    # This Workspace UI has no gh="cm", so match the button by its text.
    opened = ev(c, """
      (() => { const b = [...document.querySelectorAll('div[role="button"], button')]
                 .find(e => /^compose$/i.test((e.innerText||'').trim()) ||
                            /^compose$/i.test(e.getAttribute('aria-label')||''));
               if (!b) return false; b.click(); return true; })()""")
    if not opened:
        sys.exit("Compose button not found")
    if not wait_sel(c, 'input[name="subjectbox"]'):
        sys.exit("compose window never opened")
    time.sleep(1.0)

    for sel, text in (('input[aria-label="To recipients"], textarea[name="to"]', to),
                      ('input[name="subjectbox"]', subject),
                      ('div[aria-label="Message Body"]', body)):
        if not focus_sel(c, sel):
            sys.exit(f"could not focus field: {sel}")
        time.sleep(0.4)
        c.send_command("Input.insertText", {"text": text})
        time.sleep(0.4)

    filled = ev(c, """JSON.stringify({
        to: (document.querySelector('input[aria-label="To recipients"], textarea[name="to"]')||{}).value || '',
        subject: (document.querySelector('input[name="subjectbox"]')||{}).value || '',
        body: (document.querySelector('div[aria-label="Message Body"]')||{}).innerText || ''})""")
    print("composed:", filled)
    f = json.loads(filled)
    if to.split("@")[0][:6] not in f["to"] or subject not in f["subject"]:
        sys.exit("fields did not fill correctly; not sending")

    for t in ("keyDown", "keyUp"):                      # Ctrl+Enter sends
        c.send_command("Input.dispatchKeyEvent", {
            "type": t, "key": "Enter", "code": "Enter", "modifiers": 2,
            "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13})
    time.sleep(4)

    banner = ev(c, """(() => { const e = document.querySelector('.bAq, .vh, [role="alert"]');
                               return e ? e.innerText.slice(0,120) : ''; })()""") or ""
    print(f"status banner: {banner!r}")
    p = jev_noul("The email was sent successfully", f"Gmail status area after pressing send: {banner!r}")
    print(f"jev says sent: {p:.3f}")


def open_trash_nth(c, n: int) -> None:
    # Gmail is a SPA: a hash change never moves readyState off "complete", so
    # wait_for_load returns instantly and the old view's rows are still mounted.
    # Poll for the trash-only retention notice instead.
    c.send_command("Page.navigate", {"url": GMAIL + "#trash"})
    end = time.time() + 30
    while time.time() < end:
        time.sleep(1)
        in_trash = ev(c, """
          (() => location.hash.startsWith('#trash') &&
                 /Trash more than 30 days|in Trash will be deleted/i
                   .test(document.body.innerText))()""")
        if in_trash and ev(c, "document.querySelectorAll('tr.zA').length") > 0:
            break
    else:
        sys.exit("trash view never rendered")
    time.sleep(1.5)
    rows = json.loads(ev(c, """
      JSON.stringify([...document.querySelectorAll('tr.zA')].slice(0,12).map((r,i) => ({
        i: i+1,
        from: (r.querySelector('.yX .yP, .yX .zF')||{}).innerText || '',
        subject: (r.querySelector('.bog')||{}).innerText || '',
        date: (r.querySelector('.xW span')||{}).innerText || ''})))"""))
    for r in rows:
        mark = " <-- opening" if r["i"] == n else ""
        print(f"  {r['i']:2}. {r['from'][:24]:24} | {r['subject'][:48]:48} | {r['date']}{mark}")
    if len(rows) < n:
        sys.exit(f"trash has only {len(rows)} rows")
    ev(c, f"document.querySelectorAll('tr.zA')[{n-1}].querySelector('.bog').click()")
    time.sleep(3); jb.wait_for_load(c)
    print("\nopened:", ev(c, "document.title"))
    print("url:", ev(c, "location.href"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--to", required=True)
    ap.add_argument("--subject", required=True)
    ap.add_argument("--body", required=True)
    ap.add_argument("--trash-nth", type=int, default=10)
    ap.add_argument("--act", action="store_true")
    ap.add_argument("--skip-send", action="store_true",
                    help="go straight to the trash step")
    args = ap.parse_args()
    if not os.environ.get("TYPESAFE_API_KEY"):
        sys.exit("source ~/.config/api-keys/load.sh typesafe")

    host = jb.default_cdp_host()
    tab = jb.open_tab(host, 9334, GMAIL)
    c = jb.CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
    try:
        c.send_command("Page.enable"); c.send_command("Runtime.enable")
        jb.wait_for_load(c); time.sleep(3)
        acct = ev(c, "document.title")
        print(f"signed in as: {acct}")
        if not args.act:
            print("(dry run: pass --act to send)")
            return
        if not args.skip_send:
            send_email(c, args.to, args.subject, args.body)
        open_trash_nth(c, args.trash_nth)
    finally:
        c.close()


if __name__ == "__main__":
    main()
