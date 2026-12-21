"""The task page, in Erik's MMH design system: html-file's build.py inlines its base.css, components.css and page.js,
and this page adds assets/mmh.css and assets/bench.js. Sections: the project, benchmarks, features, how it is built,
files, optimizations. Checks and send-backs stay in BENCH.json behind the gate; Erik asked not to see them on the page."""
import base64, html as H, json, math, mimetypes, os, re, subprocess, sys, tempfile

from bench import SKILL, fmt, m_now, m_progress, m_state, now, plural

E = H.escape


def K(s):
    """Escape, then **key words** become a highlight, so Erik can skim only the marked words."""
    return re.sub(r"\*\*(.+?)\*\*", r'<mark class="k">\1</mark>', E(s or ""))


class Images:
    """Each picture embedded once (data URI), so the page works offline as one file."""

    def __init__(self, d):
        self.d, self.ids = d, {}

    def ref(self, im):
        p = os.path.join(self.d, im["path"])
        if p not in self.ids and os.path.isfile(p):
            raw = open(p, "rb").read()
            self.ids[p] = (f"i{len(self.ids)}", f"data:{mimetypes.guess_type(p)[0] or 'image/png'};base64,{base64.b64encode(raw).decode()}")
        return self.ids.get(p, (None,))[0]

    def attrs(self, im, cls="pic"):
        iid = self.ref(im)
        if not iid:  # attributes only, so it fits wherever the caller puts it
            return f'class="pic gone" title="picture missing: {E(im["path"])}"'
        return (f'class="{cls}" role="button" tabindex="0" data-img="{iid}" data-cap="{E(im.get("caption", ""))}" data-w="{im.get("w") or ""}" '
                f'data-h="{im.get("h") or ""}" data-marks="{E(json.dumps(im.get("marks") or [], ensure_ascii=False))}"')

    def script(self):
        return f"<script>var IMG={json.dumps({k: v for k, v in self.ids.values()})};</script>"


def verdict(m):
    """Mark, word and the gap in words: color is never the only signal; percentages use points."""
    st, v, t, u = m_state(m), m_now(m), m["target"], m["unit"]
    low = m["better"] == "lower"
    if st == "none":
        return "op", "○", "not measured", "measure the baseline first"
    if st == "ok":
        room = abs(t - v)
        return "ok", "✓", "met", f"{fmt(room)} pts under target" if u == "%" else f"{fmt(room)} {u} {'under' if low else 'over'} target"
    if st == "waived":
        return "no", "–", "waived", m["waived"]
    if u == "%" or t <= 0 or v <= 0:  # a ratio only means something between two positive numbers
        return "bad", "✕", f"{fmt(abs(v - t))} {'pts' if u == '%' else u} {'over' if low else 'under'}", f"{fmt(abs(v - t))} {'pts' if u == '%' else u} to go"
    return "bad", "✕", f"{(v / t if low else t / v):.1f}× {'over' if low else 'under'}", f"{fmt(abs(v - t))} {u} to go"


def bench_block(m):
    """Bullet bar (value, target tick, overshoot in red, log scale) and trend (every measurement, dashed target)."""
    vals, t, u = [x["value"] for x in m["measures"]], m["target"], E(m["unit"])
    st, mk, word, gap = verdict(m)
    low = m["better"] == "lower"
    W = 340
    pts = [x for x in vals + [t] if x > 0] or [1]
    lo, hi = min(pts) / 3, max(pts) * 1.4
    X = lambda v: W * math.log(max(v, lo) / lo) / math.log(hi / lo)
    good = bar = base = ""
    if vals:
        v = vals[-1]
        good = f'<rect class="gz" x="{0 if low else X(t):.1f}" y="2" width="{X(t) if low else W - X(t):.1f}" height="22"/>'
        if st == "ok" or not low:
            bar = f'<rect class="vb {st}" x="0" y="9" width="{X(v):.1f}" height="8"/>'
        else:
            bar = (f'<rect class="vb" x="0" y="9" width="{X(t):.1f}" height="8"/>'
                   f'<rect class="vb bad" x="{X(t):.1f}" y="9" width="{max(0, X(v) - X(t)):.1f}" height="8"/>')
        if len(vals) > 1:
            base = f'<rect class="bl" x="{X(vals[0]) - 1:.1f}" y="5" width="2" height="16"/>'
    bullet = (f'<svg viewBox="0 0 {W} 26" width="{W}" height="26">{good}<rect class="tr" x="0" y="2" width="{W}" height="22"/>'
              f'{bar}{base}<rect class="tk" x="{X(t) - 1:.1f}" y="0" width="2" height="26"/></svg>')
    if len(vals) > 1:
        TW, TH = 220, 46
        top = max(vals + [t]) * 1.15 or 1
        Y = lambda v: TH - 5 - (TH - 12) * max(0, v) / top
        xs = [8 + (TW - 16) * k / (len(vals) - 1) for k in range(len(vals))]
        trend = (f'<svg class="tn" viewBox="0 0 {TW} {TH}" width="{TW}" height="{TH}"><line class="tl" x1="0" x2="{TW}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/>'
                 f'<text class="tt" x="2" y="{Y(t) - 3:.1f}">target {fmt(t)}</text>'
                 f'<polyline class="sl" points="{" ".join(f"{a:.1f},{Y(b):.1f}" for a, b in zip(xs, vals))}"/>'
                 + "".join(f'<rect class="dt" x="{a - 2:.1f}" y="{Y(b) - 2:.1f}" width="4" height="4"/>' for a, b in zip(xs[:-1], vals[:-1]))
                 + f'<rect class="end {st}" x="{xs[-1] - 4:.1f}" y="{Y(vals[-1]) - 4:.1f}" width="8" height="8"/></svg>')
    else:
        trend = f'<div class="tn none">{"one measurement, so no trend yet" if vals else "no measurement yet"}</div>'
    badges = f'<span class="badge {st}">{mk} {E(word)}</span>'
    if len(vals) > 1 and vals[0]:
        d = (vals[-1] - vals[0]) / abs(vals[0]) * 100  # abs: from -10 to -5 is up, not down
        better = d < 0 if low else d > 0
        badges += f'<span class="badge {"ok" if better else "bad"}">{"+" if d > 0 else "−"}{abs(d):.0f}% vs baseline · {"better" if better else "worse"}</span>'
    steps = "".join(f'<li><b>{fmt(x["value"])}</b> {E(x.get("note", ""))}</li>' for x in m["measures"][-5:] if len(vals) > 1 or x.get("note"))
    return (f'<div class="bmb" id="{m["id"]}"><div class="h"><span class="c">{m["id"]}</span><b>{K(m["name"])}</b>'
            f'<span class="d" title="{E(m["how"])}">{E(m.get("desc") or "")}</span></div>'
            f'<div class="g"><div class="val {st}">{fmt(m_now(m))}<span class="u">{u}</span></div>'
            f'<div class="viz">{bullet}<div class="ax"><span>target <b>{fmt(t)} {u}</b> · {m["better"]} is better</span>'
            f'<span>baseline {fmt(vals[0]) + " " + u if vals else "—"}</span></div></div>'
            f'<div class="vd">{badges}<div class="gap {st}">{E(gap)}</div></div></div>'
            f'<div class="g2">{trend}<div class="meta">{plural(len(vals), "measurement")}'
            f'{"<br><span class=lg>logged " + m["measures"][-1]["at"][:10] + "</span>" if vals else ""}</div><ul class="hist">{steps}</ul></div></div>')


def feature_status(f, checks):
    """From the feature's own checks when it names them, so it can never say 'works' while a check fails."""
    st = [checks[c.upper()]["status"] for c in f.get("checks", []) if c.upper() in checks]
    if not st:
        return f.get("status", "works")
    return "works" if all(s in ("pass", "na", "user") for s in st) else "broken" if "fail" in st else "partial"


def files_html(sysd, ops):
    """Every file behind the system, grouped by place: what it does, when, where it lives; who writes it on hover."""
    TY = {"code": ("code", "code"), "command": ("tool", "command"), "data": ("conf", "data"), "settings": ("conf", "settings"), "log": ("conf", "log")}
    names = {n["id"]: n["name"] for n in sysd["nodes"]}
    onode = {}
    for o in ops:
        onode.setdefault(o["node"], []).append(o["id"])
    home, labels, groups = os.path.expanduser("~"), sysd.get("folders") or {}, {}
    short = lambda p: "~" + p[len(home):] if p.startswith(home) else p
    for f in sysd["files"]:
        groups.setdefault(labels.get(os.path.dirname(f["path"])) or short(os.path.dirname(f["path"])) + "/", []).append(f)
    rows = []
    for place, fs in groups.items():
        items = "".join(
            f'<div class="f" data-tip-title="who and when" data-tip="{E(f.get("who", ""))}. {E(f.get("when", ""))}.">'
            f'<span class="n">{E(os.path.basename(f["path"]))}<i>{E(f.get("size", ""))}</i><small class="dir">{E(short(os.path.dirname(f["path"])))}/</small></span>'
            f'<span><span class="ty {TY.get(f.get("type"), ("conf", ""))[0]}">{TY.get(f.get("type"), ("", f.get("type", "")))[1]}</span></span>'
            f'<span class="p"><span class="rc">{E(names.get(f.get("node"), ""))}{" · " + " ".join(onode[f["node"]]) if f.get("node") in onode else ""}</span>'
            f'{E(f.get("what", ""))}<br><small class="wh">{E(f.get("when", ""))}</small></span></div>' for f in fs)
        rows.append(f'<div class="grp"><div class="gh"><b>{E(place[:1].upper() + place[1:])}</b><span>{plural(len(fs), "file")}</span></div><div>{items}</div></div>')
    return len(groups), "".join(rows)


def page(b, d, out, s, why):
    html_skill = os.path.expanduser(os.environ.get("HTML_FILE_SKILL", "~/agent-editor/tools/skills/html-file"))
    build = os.path.join(html_skill, "scripts", "build.py")
    if not os.path.exists(build):
        sys.exit(f"html-file skill not found at {html_skill} (set HTML_FILE_SKILL)")
    pg, ms, imgs = b["page"], b["metrics"], Images(d)
    checks = {c["id"]: c for c in b["checks"]}
    fs = [{**f, "status": feature_status(f, checks)} for f in pg.get("features", [])]
    sysd = pg.get("system")
    ops = sorted(sysd.get("opportunities", []), key=lambda o: {"low": 0, "medium": 1, "high": 2}.get(o.get("effort"), 1)) if sysd else []
    works = sum(f["status"] == "works" for f in fs)
    met = sum(m_state(m) == "ok" for m in ms)
    secs = [("where", "the project")] + [(k, t) for k, t, on in (("bench", "benchmarks", ms), ("features", "features", fs),
             ("system", "how it is built", sysd), ("files", "files", sysd and sysd.get("files")), ("opt", "optimizations", ops)) if on]
    num = {k: i + 1 for i, (k, _) in enumerate(secs)}
    lab = lambda k: f'<div class="label"><span class="step">{num[k]}</span>{dict(secs)[k]}</div>'
    shown = max(0, s)
    gate_tip = "All checks verified, nothing open." if not why else "Not ready to call done: " + "; ".join(why)
    body = [f'''<div class="wrap">
  <div class="hdr"><span class="hdr-title">MMH · {E(pg.get("name") or "Benchmarks")}</span><span class="rule"></span>
    <span class="pill{" ok" if not why else ""}" data-tip-title="delivery gate" data-tip="{E(gate_tip)}">{"gate pass" if not why else f"gate · {len(why)} open"}</span>
    <span class="pill">score {shown}/100</span><span class="pill">updated {now()[:16].replace("T", " ")}</span><button class="btn" id="theme">dark</button></div>
  <nav class="toc">{"".join(f'<a href="#{k}"><span class="n2">{i + 1}</span>{t}</a>' for i, (k, t) in enumerate(secs))}</nav>''']
    steps = "".join(f'<li><span class="sn">{i + 1}</span>{K(x)}</li>' for i, x in enumerate(pg.get("steps", [])))
    hero = pg.get("hero")
    fig = (f'<div class="hero"><div {imgs.attrs(hero, "figi pic")}></div><div class="cap">{E(hero.get("caption", ""))} · click for full size</div></div>'
           if isinstance(hero, dict) else "")
    blk = lambda k, v: f'<div class="blk"><span class="kl">{k}</span>{v}</div>'
    intro = ((blk("the problem", f"<p>{K(pg['problem'])}</p>") if pg.get("problem") else "") + (blk("what it does", f"<p>{K(pg['does'])}</p>") if pg.get("does") else "")
             + (blk("how you use it", f'<ol class="steps">{steps}</ol>') if steps else ""))
    body.append(f'<section id="where">{lab("where")}<h2 class="lead">{K(pg.get("summary") or b["task"])}</h2>'
                + (f'<div class="intro"><div class="it">{intro}</div>{fig}</div>' if intro or fig else "") + "</section>")
    if ms:
        body.append(f'<section id="bench">{lab("bench")}<h2>{met} of {len(ms)} benchmarks at target.</h2><div class="bmx">{"".join(bench_block(m) for m in ms)}</div>'
                    '<div class="bmk">bar: log scale · cyan zone = target reached · red = how far over · grey tick = baseline · trend: every measurement, dashed line = target</div></section>')
    if fs:
        FT = {"works": ("ok", "works"), "partial": ("op", "partly"), "planned": ("no", "planned"), "broken": ("bad", "broken")}
        rows = "".join(f'<div><span class="c">{f["id"]}</span><div><b>{K(f["name"])}</b><p>{K(f.get("desc", ""))}'
                       + (f' <span {imgs.attrs(f["image"])}>{"see screenshot" if imgs.ref(f["image"]) else "screenshot missing"}</span>' if isinstance(f.get("image"), dict) else "")
                       + f'</p></div><span class="tag {FT[f["status"]][0]}">{FT[f["status"]][1]}</span></div>' for f in fs)
        open_ = [f["id"] for f in fs if f["status"] != "works"]
        body.append(f'<section id="features">{lab("features")}<h2>{works} of {len(fs)} features work{"; " + ", ".join(open_) + " still open" if open_ else ""}.</h2>'
                    f'<div class="frows">{rows}</div></section>')
    if sysd:
        kinds = [("v", "screen", "what you see"), ("g", "timer", "runs by itself on a clock"), ("c", "data", "a file on disk"), ("", "code", "code or a command")]
        body.append(f'''<section id="system">{lab("system")}<h2>{len(sysd["nodes"])} parts on {len(sysd["layers"])} layers. The violet O-numbers mark where it can be optimized.</h2>
    <div class="sysbar"><button class="btn on" data-view="2d">2d map</button><button class="btn" data-view="3d">3d view</button>
      <span class="turn" hidden><button class="btn" data-turn="left">◀ turn</button><button class="btn" data-turn="right">turn ▶</button>
      <button class="btn" data-turn="up">▲ tilt</button><button class="btn" data-turn="down">▼ tilt</button><button class="btn" data-turn="reset">reset</button></span>
      <span class="hint">hover a part for details · click it for its optimization · 3d: drag to turn</span></div>
    <div class="diagram"><div id="sysview" class="sysview"></div></div>
    <div class="key syskey">{"".join(f'<span><span class="sw {c}"></span><b>{w}</b> {t}</span>' for c, w, t in kinds)}</div>
    <script>var SYS={json.dumps(sysd, ensure_ascii=False).replace("</", "<\\/")};</script></section>''')
        if sysd.get("files"):
            n, rows = files_html(sysd, ops)
            body.append(f'<section id="files">{lab("files")}<h2>{len(sysd["files"])} files in {n} places make up the system. Hover a file to see who writes and reads it.</h2>'
                        f'<div class="ftree">{rows}</div></section>')
        if ops:
            names = {n["id"]: n["name"] for n in sysd["nodes"]}
            orows = "".join(
                f'<div id="{E(o["id"])}"><span class="n2">{E(o["id"])}</span><div><b>{K(o["title"])}</b>'
                f'<span class="tag {dict(low="ok", medium="op").get(o.get("effort"), "bad")}">{E(o.get("effort", ""))} effort</span>'
                f'<span class="tag">{"measured" if o.get("measured") else "estimate"}</span>'
                f'<p><span class="k">now</span>{E(names.get(o["node"], o["node"]))}: {E(o["now"])}</p>'
                f'<p class="gain"><span class="k">gain</span>{E(o["gain"])}</p></div></div>' for o in ops)
            body.append(f'<section id="opt">{lab("opt")}<h2>{len(ops)} places to optimize, cheapest first. {sum(1 for o in ops if o.get("measured"))} are measured, the rest are estimates.</h2>'
                        f'<div class="ops">{orows}</div></section>')
    body.append(f'<footer><span>task-benchmark · {plural(len(b["checks"]), "check")} and {plural(len(b["rounds"]), "send-back")} behind the gate</span>'
                f'<span>updated {now()[:10]}</span></footer></div>{imgs.script()}'
                f'<script>{open(os.path.join(SKILL, "assets", "bench.js"), encoding="utf-8").read()}</script>')
    with tempfile.TemporaryDirectory(prefix="bench-") as src:
        open(os.path.join(src, "body.html"), "w", encoding="utf-8").write("\n".join(body))
        open(os.path.join(src, "page.css"), "w", encoding="utf-8").write(open(os.path.join(SKILL, "assets", "mmh.css"), encoding="utf-8").read())
        subprocess.run([sys.executable, build, src, out, E(f"{pg.get('name') or 'Benchmarks'} · {b['task']}")], check=True, stdout=subprocess.DEVNULL)
