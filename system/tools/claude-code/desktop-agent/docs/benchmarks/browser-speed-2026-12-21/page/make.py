#!/usr/bin/env python3
"""Reads the result files in the parent folder and builds index.html. Run again when a file arrives: python3 make.py
A missing or half-written file shows as "measuring"."""
import json, os, re, subprocess, sys
from statistics import median
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.dirname(HERE); HOME = os.path.expanduser("~")
CLOCK = 1.085      # measured 2026-12-21: 65.12 s on Windows while the clock used for these runs counted 60.05 s
SKY_FORM = 99      # docs/benchmarks/skydive-targets-2026-12-20.md

def load(name):
    try: d = json.load(open(f"{DATA}/{name}.json", encoding="utf-8"))
    except (OSError, ValueError): return None
    return d or None
num = lambda x: f"{x:.0f}" if x >= 20 else f"{x:.1f}"
sec = lambda x: num(x) + " s"
ms = lambda x: f"{x/1000:.1f} s" if x >= 10000 else f"{x:,.0f} ms"
runs_word = lambda n: "1 run" if n == 1 else f"middle of {n} runs"
def runs(d, task): return [r for r in d or [] if r["task"] == task and not r.get("interrupted")]

def tools(r):
    """Seconds in which at least one tool call was running (overlapping calls count once), up to the end of the task."""
    end = r["done_s"] or r["whole_s"]; total = at = 0
    for a, b in sorted((s["start"], min(s["start"] + s.get("ms", 0) / 1000, end)) for s in r["steps"]):
        a = max(a, at)
        if b > a: total += b - a; at = b
    return total
def middle(rs, key):
    """The middle run, or the two middle runs, so the parts of a bar add up to its number."""
    rs = sorted(rs, key=key); n = len(rs); return rs[(n - 1) // 2:n // 2 + 1]
avg = lambda xs: sum(xs) / len(xs)

def row(name, small, value, scale, parts=(), dots=(), cls=""):
    """parts: (class, amount) drawn one after the other; value None = measuring."""
    pc = lambda x: f"{100 * x / scale:.2f}%"
    if value is None: return f'<div class="r"><div class="n">{name}<small>{small}</small></div><div class="t"><i class="m"></i></div><div class="v m">measuring</div></div>'
    x, bar = 0, ""
    for c, a in parts: bar += f'<i class="{c}" style="left:{pc(x)};width:{pc(a)}"></i>'; x += a
    return f'<div class="r"><div class="n">{name}<small>{small}</small></div><div class="t">{bar}{"".join(f"<u style=left:{pc(d)}></u>" for d in dots)}</div><div class="v">{value}</div></div>'

E1, D1, D2, E2 = load("before-editor"), load("before-desktop"), load("after-desktop"), load("after-editor")
O1, O2, READ = load("open-before"), load("open-after"), load("read")

# --- form
def form(d):
    good = [r for r in runs(d, "form") if r["ok"] and r["done_s"]]
    if not good: return None
    mid = middle(good, lambda r: r["done_s"]); t = avg([tools(r) for r in mid]); v = avg([r["done_s"] for r in mid])
    return {"v": v, "tool": t, "think": v - t, "dots": [r["done_s"] for r in good], "n": len(good), "of": len(runs(d, "form"))}
FE, FD1, FD2 = form(E2) or form(E1), form(D1), form(D2)
top = max([SKY_FORM] + [x for f in (FE, FD1, FD2) if f for x in f["dots"]]) * 1.02
def frow(name, f):
    if not f: return row(name, "3 runs planned", None, top)
    return row(name, f"{runs_word(f['n'])}, {f['n']} of {f['of']} correct", sec(f["v"]), top, [("a", f["think"]), ("b", f["tool"])], f["dots"])
form_rows = row("Skydive", "reported, another form", f"{SKY_FORM} s", top, [("sky", SKY_FORM)]) + frow("Sonnet, desktop tool, before", FD1) + frow("Sonnet, desktop tool, after", FD2) + frow("Sonnet, editor's own browser", FE)
starts = [r["startup_s"] for d in (D1, D2, E1, E2) for r in runs(d, "form")]

# --- open the browser
def opened(d):
    good = [r for r in d or [] if r["ok"] and r["open_s"]]
    if not good: return None
    mid = middle(good, lambda r: r["open_s"]); v = avg([r["open_s"] for r in mid]); s = avg([min(r["startup_s"], r["open_s"]) for r in mid])
    return {"v": v, "start": s, "dots": [r["open_s"] for r in good], "n": len(good), "of": len(d)}
P1, P2 = opened(O1), opened(O2); otop = max([x for p in (P1, P2) if p for x in p["dots"]] or [1]) * 1.05
def orow(name, p):
    if not p: return row(name, "3 runs planned", None, otop)
    return row(name, f"{runs_word(p['n'])}, {p['n']} of {p['of']} worked", sec(p["v"]), otop, [("a", p["start"]), ("b", p["v"] - p["start"])], p["dots"])

# --- reading a window: fixed measured values, only the last "after" comes from a file
after3 = (READ or {}).get("editor_with_browser_ms")
def pair(name, a, b, about=""):
    return '<div class="g">' + row(name, "before", about + ms(a), a, [("a", a)]) + row("", "after", None if b is None else ms(b), a, [("b", b or 0)]) + "</div>"
reads = pair("Editor window", 614, 22) + pair("YouTube page", 2577, 87) + pair("Editor with a browser in it", 11000, after3, "about ").replace("11.0 s", "11 s")

# --- other tasks
def cell(d, task, note=""):
    rs = runs(d, task)
    if not rs: return '<td><b class="m">measuring</b></td>'
    good = [r for r in rs if r["ok"]]; head = f'<b class="{"" if len(good) == len(rs) else "bad"}">{len(good)} of {len(rs)} worked</b>'
    if task == "shop":
        ts = [r["done_s"] for r in (good or rs) if r["done_s"]]; txt = f"{sec(median(ts))}, {runs_word(len(ts))}" if ts else ""
    else:
        # the button was on the page before the agent's first step: no waiting was tested, so its time does not count
        early = [r for r in good if r["done_s"] - r["react_ms"] / 1000 / CLOCK < r["steps"][0]["start"]]
        ts = [r["react_ms"] / 1000 for r in good if r not in early]; txt = f"clicked {sec(median(ts))} after it appeared, {runs_word(len(ts))}" if ts else ""
        if early: note = f"In {len(early)} runs the button was already there at the start." + (" " + note if note else "")
    return f"<td>{head}{txt}{'<br>' + note if note else ''}</td>"
ED = E2 or E1
table = f"""<table><tr><th>Task</th><th>Desktop tool, before</th><th>Desktop tool, after</th><th>Editor's own browser</th></tr>
<tr><td>Click a button when it appears</td>{cell(D1, "react", "It failed with Chrome hidden behind the editor.")}{cell(D2, "react")}{cell(ED, "react")}</tr>
<tr><td>Shop: put 2 of the cheapest blue mug in the cart</td>{cell(D1, "shop")}{cell(D2, "shop")}{cell(ED, "shop", "" if E2 else "Quantity 12 instead of 2, and it still reported success.")}</tr></table>"""

# --- headline
best = FD2 or FD1
part = lambda f, where: f"<b>{sec(f['v'])}</b> {where}" if f else f"measuring {where}"
head = f"29-field form: {part(best, 'on the desktop')}, {part(FE, 'in the editor')}. <i>Skydive: {SKY_FORM} s.</i>"
rr = runs(D2, "react") or runs(D1, "react"); hit = sum(r["ok"] for r in rr)
weak = f"<b>Reacting needs work:</b> on the desktop, {hit} of {len(rr)} runs clicked a button that appeared." if rr and hit < len(rr) else ""

def mascot():
    s = open(f"{HOME}/agent-editor/tools/claude-code/pinned-buddy/plugin/hooks/sprites.ts").read(); b = s[s.index("\n  morel: {"):][:1500]
    rows = re.findall(r"'([^']*)'", b[b.index("rows: ["):b.index("],", b.index("rows: ["))]); em = re.search(r"eyes: (\[\[.*?\]\]),", b)
    C = {"b": "#8fae8b", "d": "#64835f", "l": "#bcd3b6", "k": "#1b2b24", "w": "#d9c7a0"}
    r = "".join(f'<rect x="{x}" y="{y*2}" width="1.05" height="2.05" fill="{C[c]}"/>' for y, line in enumerate(rows) for x, c in enumerate(line) if c in C)
    r += "".join(f'<rect x="{e[0]}" y="{e[1]*2}" width="1" height="2" fill="#1b2b24"/>' for e in (json.loads(em[1]) if em else []))
    return f'<svg viewBox="0 0 {max(map(len, rows))} {len(rows)*2}">{r}</svg>'

body = f"""<div class="wrap">
<div class="made">{mascot()}<span>Made by <b>Kestrel v2.0</b> · 2026-12-21</span></div>
<div class="hdr"><span class="hdr-title">Agent speed · Sonnet 5.5 and Skydive</span><span class="rule"></span><button class="btn" id="theme">dark</button></div>
<div class="top"><h1>{head}</h1><p>{weak}</p></div>

<section data-explain="Seconds from the instruction until the page recorded the form as saved."><h2>Fill in a form with 29 fields</h2>
<div class="box">{form_rows}<div class="k"><span><i class="a"></i>thinking</span><span><i class="b"></i>using tools</span><span><u></u>one run</span></div></div>
<p class="say"><b>Skydive's {SKY_FORM} s is not our measurement.</b> One outside test reported it (Fast Company, via The Outpost), on another form.<br>
In the editor's browser Sonnet fills the fields by command, without mouse or keyboard. {f"Starting the agent, about {median(starts):.0f} s, is not counted." if starts else ""}<br>
The clock behind our seconds runs about {(CLOCK - 1) * 100:.0f}% slow on this PC, so real times are that much longer.</p></section>

<section data-explain="Seconds from starting the agent until the browser was visible."><h2>Open the browser in Agent Editor</h2>
<div class="box">{orow("Before", P1)}{orow("After", P2)}<div class="r"><div class="n">Skydive</div><div class="n"><small>no published time</small></div></div><div class="k"><span><i class="a"></i>starting the agent</span><span><i class="b"></i>finding and opening the browser</span><span><u></u>one run</span></div></div></section>

<section data-explain="How long the desktop tool needs to list what is in a window. The agent does this before it can click."><h2>Reading a window</h2>
<div class="box">{reads}<div class="k">Each pair has its own scale.</div></div></section>

<section><h2>Other tasks</h2>{table}</section>

<section><h2>What OpenAI published about Skydive</h2>
<div class="f"><div><b>about 2 min</b>per task on OSWorld 2.1, a public test set. It was 11 min.</div><div><b>17x faster</b>response than OpenAI's older version, normal mode</div><div><b>26x faster</b>response than OpenAI's older version, fastest mode</div></div>
<p class="say">These are other tasks than ours. OpenAI published no response time in milliseconds.</p></section>
</div>"""
open(f"{HERE}/body.html", "w", encoding="utf-8").write(body)
subprocess.run([sys.executable, f"{HOME}/.claude/skills/html-file/scripts/build.py", HERE, f"{HERE}/index.html", "Agent speed: Sonnet 5.5 and Skydive"], check=True)
wait = [n for n, v in (("after-desktop.json", D2), ("open-before.json", O1), ("open-after.json", O2), ("read.json", after3)) if not v]
print("measuring:", ", ".join(wait) or "nothing")
