#!/usr/bin/env python3
"""
Drive a real Chrome page with Jev (TypeSafe System One) as the decision maker.

Jev is text-only: it never sees a screenshot. Each step we hand it the page
title, the visible text, and a numbered list of clickable elements, then ask
one `choice` question ("which element next") and one `noul` ("are we done").

Dry run by default. Pass --act to actually click.

  export TYPESAFE_API_KEY=...
  python3 jev_browse.py --url https://news.ycombinator.com \
      --goal "open the top story's comments" --steps 3
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(
    os.environ.get("BRIDGE_REPO",
                   os.path.expanduser("~/agent-editor/tools/bridge")),
    "daemon"))
from cdp import CDPClient, list_targets  # noqa: E402

API_URL = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.13.0"
MAX_TEXT = 6000
MAX_ELEMENTS = 40

# Collect visible, interactive elements and tag each with a stable index.
COLLECT_JS_TMPL = r"""
(() => {
  const NAV_ONLY = __NAV_ONLY__;
  const sel = 'a[href], button, input, select, textarea, [role="button"], [role="link"], [onclick]';
  const out = [];
  let i = 0;
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    if (NAV_ONLY && el.closest('tr, [role="row"], [role="listitem"], article')) continue;
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none') continue;
    const label = (el.innerText || el.value || el.getAttribute('aria-label') ||
                   el.getAttribute('placeholder') || el.getAttribute('title') || '')
                  .replace(/\s+/g, ' ').trim().slice(0, 120);
    if (!label) continue;
    el.setAttribute('data-jev-idx', String(i));
    out.push({
      idx: i,
      tag: el.tagName.toLowerCase(),
      label: label,
      href: (el.getAttribute('href') || '').slice(0, 160),
      in_viewport: r.top >= 0 && r.top < innerHeight,
    });
    i++;
  }
  return JSON.stringify({
    url: location.href,
    title: document.title,
    text: (document.body.innerText || '').replace(/\n{3,}/g, '\n\n').slice(0, __MAX_TEXT__),
    elements: out.slice(0, __MAX_ELEMENTS__),
  });
})()
"""


def default_cdp_host() -> str:
    """WSL reaches Windows Chrome through the default-route gateway."""
    try:
        route = subprocess.run(["ip", "route", "show", "default"],
                               capture_output=True, text=True, timeout=5).stdout
        return route.split()[2]
    except Exception:
        return "127.0.0.1"


def open_tab(host: str, port: int, url: str) -> dict:
    req = urllib.request.Request(
        f"http://{host}:{port}/json/new?{urllib.parse.quote(url, safe='')}", method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode())
    except Exception:
        # Older Chrome builds still accept GET on /json/new.
        with urllib.request.urlopen(
                f"http://{host}:{port}/json/new?{urllib.parse.quote(url, safe='')}",
                timeout=10) as r:
            return json.loads(r.read().decode())


def wait_for_load(client, timeout: float = 15.0) -> None:
    """Poll readyState; a fresh tab reports 'loading' for the first second or two."""
    import time
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client.send_command("Runtime.evaluate",
                                {"expression": "document.readyState", "returnByValue": True})
        if r["result"]["result"].get("value") == "complete":
            time.sleep(0.4)
            return
        time.sleep(0.3)


def ask_jev(api_key: str, state: dict, elements: list[dict], goal: str) -> dict:
    criteria = {
        f"click_{e['idx']}": f"{e['tag']}: {e['label']}" + (f" -> {e['href']}" if e["href"] else "")
        for e in elements
    }
    criteria["scroll_down"] = "Nothing useful is visible yet; scroll to reveal more of the page"
    criteria["done"] = "The goal is already satisfied by the current page"

    body = {
        "model": MODEL,
        "state": state,
        "questions": {
            "next_action": {
                "type": "choice",
                "instructions": f"The user's goal is: {goal}. Pick the single best next action.",
                "criteria": criteria,
            },
            "goal_complete": {
                "type": "noul",
                "instructions": f"The current page already satisfies this goal: {goal}",
            },
        },
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        sys.exit(f"Jev HTTP {e.code}: {e.read().decode()[:400]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--goal", required=True)
    ap.add_argument("--steps", type=int, default=3)
    ap.add_argument("--act", action="store_true", help="actually click (default: dry run)")
    ap.add_argument("--nav-only", action="store_true",
                    help="send only navigation chrome: no page text, no list rows")
    ap.add_argument("--cdp-host", default=None)
    ap.add_argument("--cdp-port", type=int, default=9334)
    args = ap.parse_args()

    api_key = os.environ.get("TYPESAFE_API_KEY")
    if not api_key:
        sys.exit("Set TYPESAFE_API_KEY first.")
    host = args.cdp_host or default_cdp_host()

    tab = open_tab(host, args.cdp_port, args.url)
    ws_url = tab["webSocketDebuggerUrl"]
    print(f"tab {tab['id']} -> {args.url}")

    client = CDPClient(ws_url)
    client.connect()
    try:
        client.send_command("Page.enable")
        client.send_command("Runtime.enable")

        for step in range(1, args.steps + 1):
            wait_for_load(client)
            res = client.send_command(
                "Runtime.evaluate",
                {"expression": collect_js(args.nav_only), "returnByValue": True,
                 "awaitPromise": False},
            )
            page = json.loads(res["result"]["result"]["value"])
            elements = page["elements"]
            if not elements:
                print("no interactive elements found; stopping")
                return

            state = {
                "goal": args.goal,
                "url": page["url"],
                "title": page["title"],
                "page_text": page["text"],
                "clickable_elements": [
                    f"[{e['idx']}] {e['tag']}: {e['label']}" for e in elements
                ],
            }
            out = ask_jev(api_key, state, elements, args.goal)
            action = out["answers"]["next_action"]
            complete = out["answers"]["goal_complete"]

            top = sorted(action["probabilities"].items(), key=lambda kv: -kv[1])[:3]
            print(f"\n--- step {step} | {page['title'][:60]} ---")
            print(f"  goal_complete: {complete['noul']:.3f}")
            print(f"  next_action:   {action['choice']}  (confidence {action['confidence']:.3f})")
            for name, p in top:
                label = next((e["label"] for e in elements
                              if f"click_{e['idx']}" == name), name)
                print(f"    {p:.3f}  {name}  {label[:70]}")

            if complete["noul"] > 0.8 or action["choice"] == "done":
                print("\ngoal reached")
                return
            if not args.act:
                print("\n(dry run: pass --act to execute)")
                return

            if action["choice"] == "scroll_down":
                client.send_command("Runtime.evaluate",
                                    {"expression": "scrollBy(0, innerHeight * 0.8)"})
            else:
                idx = action["choice"].split("_", 1)[1]
                client.send_command("Runtime.evaluate", {
                    "expression": f"document.querySelector('[data-jev-idx=\"{idx}\"]').click()"
                })
            client.send_command("Runtime.evaluate", {
                "expression": "new Promise(r => setTimeout(r, 2500))",
                "awaitPromise": True,
            })
    finally:
        client.close()


if __name__ == "__main__":
    main()


def collect_js(nav_only: bool) -> str:
    """nav_only drops page text and every list/table row, so only navigation
    chrome (sidebar links, toolbar buttons) is sent to TypeSafe."""
    return (COLLECT_JS_TMPL
            .replace("__NAV_ONLY__", "true" if nav_only else "false")
            .replace("__MAX_TEXT__", "0" if nav_only else str(MAX_TEXT))
            .replace("__MAX_ELEMENTS__", str(MAX_ELEMENTS)))
