#!/usr/bin/env python3
"""Work out how to make 1Password fill a login form, once, so playbooks stop
guessing.

    probe-1password.py <url> <email-css> <password-css>

Opens the page in Erik's work profile, focuses the field, and tries each way
of accepting 1Password's inline suggestion in turn, checking after each
whether the password field actually filled:

  A  ArrowDown then Enter      what the FedEx playbooks use
  B  click under the field     a grid of offsets, since the suggestion row is
                               drawn by the extension in its own iframe and
                               has no position in the page's DOM

It prints the method that worked and the exact offset, which is what the
playbook step needs. It never submits the form, so a wrong guess costs
nothing.
"""
import importlib.util, json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("jev_agent", os.path.join(HERE, "jev_agent.py"))
ja = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ja)
_jspec = importlib.util.spec_from_file_location("jev_run", os.path.join(HERE, "jev_run.py"))
jr = importlib.util.module_from_spec(_jspec); _jspec.loader.exec_module(jr)

PORT = 9334
ACCOUNT = "erik@mymagichealer.com"


def gw():
    return subprocess.run(["ip", "route", "show", "default"],
                          capture_output=True, text=True).stdout.split()[2]


def val_len(c, css):
    n = ja.ev(c, f"(() => {{ const e = document.querySelector({json.dumps(css)}); return e ? e.value.length : -1; }})()")
    return n if isinstance(n, int) else -1


def click_at(c, x, y):
    for ty in ("mousePressed", "mouseReleased"):
        c.send_command("Input.dispatchMouseEvent", {"type": ty, "x": x, "y": y,
                                                    "button": "left", "clickCount": 1})
        time.sleep(0.05)


def focus_field(c, email_css):
    raw = ja.ev(c, f"""(() => {{ const e = document.querySelector({json.dumps(email_css)}); if (!e) return null;
        e.scrollIntoView({{block: 'center'}}); const r = e.getBoundingClientRect();
        return JSON.stringify({{x: r.x, y: r.y, w: r.width, h: r.height}}); }})()""")
    if not raw:
        return None
    b = json.loads(raw)
    click_at(c, b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    time.sleep(1.8)
    return b


def clear(c, email_css, pw_css):
    ja.ev(c, f"""(() => {{ const set = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
        for (const s of [{json.dumps(email_css)}, {json.dumps(pw_css)}]) {{ const e = document.querySelector(s);
          if (e) {{ set.call(e, ''); e.dispatchEvent(new Event('input', {{bubbles: true}})); }} }}
        document.activeElement && document.activeElement.blur(); return true; }})()""")
    time.sleep(0.6)


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    url, email_css, pw_css = sys.argv[1], sys.argv[2], sys.argv[3]
    g = gw()
    tab = jr.open_tab_in_account(g, PORT, ACCOUNT, url)
    c = ja.CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
    c.send_command("Runtime.enable"); c.send_command("Page.bringToFront")

    for _ in range(60):
        if ja.ev(c, f"!!document.querySelector({json.dumps(email_css)})"):
            break
        time.sleep(1)
    else:
        print("the login field never appeared, is this the right url?"); c.close(); return 1
    print(f"login page up: {ja.ev(c, 'document.title')}")

    # A: the keyboard route
    clear(c, email_css, pw_css)
    b = focus_field(c, email_css)
    if not b:
        print("could not focus the field"); c.close(); return 1
    print(f"field box: x={b['x']:.0f} y={b['y']:.0f} w={b['w']:.0f} h={b['h']:.0f}")
    print(f"1Password menu present: {bool(ja.ev(c, '!!document.querySelector(\"com-1password-menu\")'))}")
    for key, code in (("ArrowDown", 40), ("Enter", 13)):
        for ty in ("rawKeyDown", "keyUp"):
            c.send_command("Input.dispatchKeyEvent", {"type": ty, "key": key, "code": key,
                                                      "windowsVirtualKeyCode": code})
            time.sleep(0.05)
        time.sleep(0.8)
    time.sleep(1.5)
    if val_len(c, pw_css) > 0:
        print("\nWORKS: method A, ArrowDown then Enter (same as the FedEx playbooks)")
        c.close(); return 0
    print("method A did not fill")

    # B: click the suggestion row, which is drawn under the field
    for dy in (10, 24, 38, 52, 66, 80):
        for dx in (60, 140, 220):
            clear(c, email_css, pw_css)
            b = focus_field(c, email_css)
            if not b:
                continue
            x, y = b["x"] + dx, b["y"] + b["h"] + dy
            click_at(c, x, y)
            time.sleep(2.0)
            n = val_len(c, pw_css)
            print(f"  offset dx={dx:<4} dy={dy:<4} -> password chars {n}")
            if n > 0:
                print(f"\nWORKS: method B, click at the field's left edge + {dx} px, its bottom + {dy} px")
                c.close(); return 0

    print("\nneither method filled the form. 1Password may be locked, or the entry "
          "needs picking by hand once.")
    c.close(); return 1


if __name__ == "__main__":
    sys.exit(main())
