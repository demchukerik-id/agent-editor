#!/usr/bin/env python3
"""Open a fresh ChatGPT chat in the chrome-debug Chrome and send one prompt."""
from __future__ import annotations

import argparse, importlib.util, json, sys, time

spec = importlib.util.spec_from_file_location("jb", "jev_browse.py")
jb = importlib.util.module_from_spec(spec); spec.loader.exec_module(jb)

COMPOSER = '#prompt-textarea, div[contenteditable="true"], textarea[data-id]'


def evaluate(c, expr, await_promise=False):
    r = c.send_command("Runtime.evaluate",
                       {"expression": expr, "returnByValue": True,
                        "awaitPromise": await_promise})
    return r["result"]["result"].get("value")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--wait", type=int, default=45, help="seconds to wait for a reply")
    args = ap.parse_args()

    host = jb.default_cdp_host()
    tab = jb.open_tab(host, 9334, "https://chatgpt.com/?model=auto")
    print(f"tab {tab['id']} -> new chat")
    c = jb.CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
    try:
        c.send_command("Page.enable"); c.send_command("Runtime.enable")
        jb.wait_for_load(c)

        # The composer mounts after hydration, so poll for it.
        for _ in range(40):
            if evaluate(c, f"!!document.querySelector('{COMPOSER}')"):
                break
            time.sleep(0.5)
        else:
            sys.exit("composer never appeared; is ChatGPT logged in in this profile?")

        box = evaluate(c, f"""
          (() => {{
            const el = document.querySelector('{COMPOSER}');
            el.scrollIntoView();
            const r = el.getBoundingClientRect();
            return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}});
          }})()
        """)
        pt = json.loads(box)

        for ev in ("mousePressed", "mouseReleased"):
            c.send_command("Input.dispatchMouseEvent", {
                "type": ev, "x": pt["x"], "y": pt["y"],
                "button": "left", "clickCount": 1})
        time.sleep(0.4)

        # insertText goes through the real input pipeline, so React sees it.
        c.send_command("Input.insertText", {"text": args.prompt})
        time.sleep(0.6)
        typed = evaluate(c, f"document.querySelector('{COMPOSER}').innerText || "
                            f"document.querySelector('{COMPOSER}').value || ''")
        print(f"composer now holds: {typed!r}")
        if args.prompt not in (typed or ""):
            sys.exit("text did not land in the composer; not sending")

        for ev in ("keyDown", "keyUp"):
            c.send_command("Input.dispatchKeyEvent", {
                "type": ev, "key": "Enter", "code": "Enter",
                "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13})
        print("sent")

        deadline = time.time() + args.wait
        last = ""
        while time.time() < deadline:
            time.sleep(3)
            imgs = evaluate(c, """
              JSON.stringify([...document.querySelectorAll('main img')]
                .map(i => i.src).filter(s => s && !s.startsWith('data:')).slice(-3))
            """)
            state = evaluate(c, "document.body.innerText.slice(-400)") or ""
            if imgs and json.loads(imgs):
                print("image src:", json.loads(imgs)[-1][:120])
                break
            if state != last:
                last = state
        print(f"\nfinal url: {evaluate(c, 'location.href')}")
        print("tail of page:\n" + (evaluate(c, "document.body.innerText.slice(-300)") or ""))
    finally:
        c.close()


if __name__ == "__main__":
    main()
