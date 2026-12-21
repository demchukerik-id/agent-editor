#!/usr/bin/env python3
"""speed page: the speed metrics as one HTML page in the html-file design. Usage: speed-page.py <events.jsonl> <out.html>"""
import glob, html, json, os, statistics, subprocess, sys, tempfile, time
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from importlib.machinery import SourceFileLoader
speed = SourceFileLoader("speed", os.path.join(os.path.dirname(os.path.realpath(__file__)), "speed")).load_module()

log, out = sys.argv[1], sys.argv[2]
os.environ["SPEED_LOG"] = log
s = speed.summary(speed.events())
runs = [e for e in speed.events() if e["ev"] == "run"][-60:]
LEDGER = os.path.expanduser("~/agent-editor/tools/skills/task-benchmark/references/ledger")
led = []
for p in sorted(glob.glob(os.path.join(LEDGER, "*.json"))):
    try:
        d = json.load(open(p))
    except ValueError:
        continue
    if not d.get("retro"):
        led.append(d.get("global", {}))
s1 = round(100 * sum(1 for g in led if g.get("S1_first_try")) / len(led)) if led else None
s3 = round(statistics.median(g["S3_erik_minutes"] for g in led if g.get("S3_erik_minutes") is not None), 1) \
    if any(g.get("S3_erik_minutes") is not None for g in led) else None
E = html.escape
dash = lambda v, unit="": "–" if v is None else f"{v}{unit}"

nums = [("ask → OK", dash(s["lead_min_median"], " min"), "median minutes from your ask to your OK, finished requests"),
        ("bugs after install", str(s["bugs_after_install"]), "problems found after an install; target 0"),
        ("one round", dash(s["round_s_median"], " s"), "median time of one build/test loop run"),
        ("rounds / request", dash(s["rounds_per_feature_median"]), "median loop runs until a request is accepted"),
        ("waiting", dash(s["waiting_pct_median"], "%"), "median share of a request's time spent in the loop"),
        ("first try", dash(s1, "%"), f"tasks accepted with no send-back (task-benchmark, {len(led)} tasks)"),
        ("your minutes", dash(s3, " min"), f"your minutes per task (task-benchmark, {len(led)} tasks)")]
strip = "".join(f'<div data-tip="{E(t)}"><b>{E(v)}</b><span>{E(k)}</span></div>' for k, v, t in nums)

mx = max([r["total"] for r in runs] or [1])
bars = []
for i, r in enumerate(runs):
    h = 120 * r["total"] / mx; x = 40 + i * 15
    tip = f'{datetime.fromtimestamp(r["ts"]):%m-%d %H:%M} · {r["project"]} · {r["total"]:.0f} s · {r["result"]}' + \
          ("" if r.get("src", True) else " · no code build")
    bars.append(f'<g data-tip-title="{E(tip)}" data-tip="{E(", ".join(f"{k} {v:.0f} s" for k, v in r.get("steps", {}).items()))}">'
                f'<rect x="{x}" y="{140 - h:.1f}" width="11" height="{h:.1f}" fill="var(--{"cyan" if r["result"] == "pass" else "red"})"/></g>')
chart = (f'<div class="tl"><svg viewBox="0 0 {max(60 * 15 + 50, 300)} 160" xmlns="http://www.w3.org/2000/svg">'
         f'<line class="gr" x1="36" y1="140" x2="{40 + 60 * 15}" y2="140"/><text class="tk" x="0" y="24">{mx:.0f} s</text>'
         f'<text class="tk" x="0" y="140">0</text>{"".join(bars) or "<text class=tk x=40 y=80>no runs yet</text>"}</svg>'
         '<div class="ck in"><span><i style="background:var(--cyan)"></i>passed every check</span><span><i style="background:var(--red)"></i>a check failed</span></div></div>')

rows = "".join(
    f'<div class="r"><span>{E(m["feature"])}</span><span>{E(m["project"])}</span><span>{"open" if m["open"] else "done"}</span>'
    f'<span>{m["lead_min"]} min</span><span>{m["rounds"]}</span><span>{dash(m["round_s"], " s")}</span>'
    f'<span>{dash(m["waiting_pct"], "%")}</span><span>{m["bugs_after_install"]}</span></div>'
    for m in reversed(s["features"][-40:])) or '<div class="r"><span>no requests recorded yet</span></div>'
bugs = "".join(f'<li>{datetime.fromtimestamp(e["ts"]):%m-%d %H:%M} · {E(speed.label(e["project"]))} · {E(e["what"])}</li>'
               for e in speed.events() if e["ev"] == "bug") or "<li>none</li>"

body = f'''<div class="wrap">
  <div class="hdr"><span class="hdr-title">Request speed</span><span class="rule"></span><span class="pill ok">{len(speed.events())} events · {datetime.now():%Y-%m-%d %H:%M}</span><button class="btn" id="theme">dark</button></div>
  <nav class="toc"><a href="#n"><span class="n2">1</span>the numbers</a><a href="#r"><span class="n2">2</span>every round</a><a href="#f"><span class="n2">3</span>requests</a><a href="#b"><span class="n2">4</span>bugs after install</a></nav>
  <section id="n"><div class="label"><span class="step">1</span>the numbers</div><h2 class="cap">Medians, all projects</h2><div class="nums sp">{strip}</div></section>
  <section id="r"><div class="label"><span class="step">2</span>every round</div><h2 class="cap">Seconds per loop run, last 60</h2>{chart}</section>
  <section id="f"><div class="label"><span class="step">3</span>requests</div><h2 class="cap">Newest first</h2>
    <div class="ft"><div class="r h"><span>request</span><span>project</span><span>state</span><span>ask → OK</span><span>rounds</span><span>round</span><span>waiting</span><span>bugs</span></div>{rows}</div></section>
  <section id="b"><div class="label"><span class="step">4</span>bugs after install</div><h2 class="cap">Target: none</h2><ul class="bl">{bugs}</ul></section>
</div>'''
css = '''.nums.sp { display: grid; grid-template-columns: repeat(7, 1fr); border: 1px solid var(--line-soft); background: var(--bg-panel); }
.nums.sp div { padding: 8px 10px; border-right: 1px solid var(--line-soft); cursor: help; } .nums.sp div:last-child { border-right: none; }
.nums.sp b { display: block; font-size: 16px; color: var(--hi); font-variant-numeric: tabular-nums; }
.nums.sp span { font-size: 9px; text-transform: uppercase; letter-spacing: .06em; color: var(--txt-faint); }
.tl { border: 1px solid var(--line-soft); background: var(--bg-panel); padding: 8px; } .tl svg { width: 100%; display: block; font-family: var(--mono); }
.tl .tk { font-size: 9px; fill: var(--txt-faint); } .tl .gr { stroke: var(--line-soft); }
.ck.in { display: flex; gap: 12px; font-size: 10px; color: var(--txt-faint); padding-top: 4px; } .ck.in i { display: inline-block; width: 9px; height: 9px; margin-right: 4px; }
.ft { border: 1px solid var(--line-soft); font-size: 12px; } .ft .r { display: grid; grid-template-columns: 2fr 1fr 60px 110px 60px 70px 70px 50px; gap: 8px; padding: 5px 10px; border-bottom: 1px solid var(--line-soft); }
.ft .r.h { background: var(--bg-panel); font-size: 10px; text-transform: uppercase; letter-spacing: .06em; color: var(--txt-faint); }
.bl { font-size: 12px; color: var(--txt-dim); }
@media (max-width: 720px) { .nums.sp { grid-template-columns: repeat(2, 1fr); } .ft .r { grid-template-columns: 1fr 1fr; } }'''
d = tempfile.mkdtemp()
open(os.path.join(d, "body.html"), "w").write(body); open(os.path.join(d, "page.css"), "w").write(css)
subprocess.run([sys.executable, os.path.expanduser("~/agent-editor/tools/skills/html-file/scripts/build.py"), d, out, "Request speed"],
               check=True, stdout=subprocess.DEVNULL)
print(out)
