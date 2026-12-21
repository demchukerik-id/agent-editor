#!/usr/bin/env python3
"""Build lessons.html (MMH guide design, style.css) and the rules block in SKILL.md from cases.json. Run after adding a case."""
import html, json, os

D = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(D, "cases.json"), encoding="utf-8"))
css = open(os.path.join(D, "style.css"), encoding="utf-8").read()
e = lambda s: html.escape(s, quote=False)
RULES = {r["id"]: r["rule"] for r in data["rules"]}


def marked(text, marks):
    out = e(text)
    for m in marks:
        t = e(m["text"])
        if t not in out:
            print(f"WARNING mark not found in the draft, fix its text: {m['text'][:60]!r}")
        out = out.replace(t, f'<mark>{t}<sup>{m["fix"]}</sup></mark>', 1)
    return out


def label(n, name, meta="", copy=False):
    right = '<button class="cp">copy</button>' if copy else (f'<span class="meta">{e(meta)}</span>' if meta else "")
    return f'<div class="label"><span class="step">{n}</span>{name}{right}</div>'


def case(i, c):
    fixes = "".join(
        f'<li><span class="n">{k}</span><q>{e(x["said"])}</q><span class="r" title="{e(RULES[x["rule"]])}">{x["rule"]}</span></li>'
        for k, x in enumerate(c["corrections"], 1))
    return f'''
  <section id="{c["id"]}">
    <div class="label">case {i}<span class="meta">{e(c["date"])} · {e(c["to"])}</span></div>
    <h2>{e(c["topic"])}</h2>
    <div class="block">{label(1, "the complete request", copy=True)}
      <div class="copy"><pre>{e(c["request"])}</pre></div></div>
    <div class="block">{label(2, "first draft")}
      <p class="key"><span><i>struck</i> = changed</span><span>number = correction</span></p>
      <div class="copy"><pre>{marked(c["first_draft"], c["marks"])}</pre></div></div>
    <div class="block">{label(3, "corrections, in order", "rule")}
      <ol class="fixes">{fixes}</ol></div>
    <div class="block">{label(4, "final message", copy=True)}
      <div class="copy final"><pre>{e(c["final"])}</pre></div></div>
  </section>'''


cases = data["cases"]
rules = "".join(f'<div><b>{r["id"]}</b><span>{e(r["rule"])}</span></div>' for r in data["rules"])
toc = '<a href="#rules">rules</a>' + "".join(f'<a href="#{c["id"]}">case {i} · {e(c["date"])}</a>' for i, c in enumerate(cases, 1))
updated = max(c["date"] for c in cases)
page = f'''<!doctype html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Message Corrections</title>
<style>
{css}</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <span class="hdr-title">MMH · message corrections</span>
    <span class="rule"></span>
    <span class="pill ok">{len(data["rules"])} rules</span>
    <span class="pill">{len(cases)} case{"s" if len(cases) != 1 else ""}</span>
    <button class="btn" id="theme">dark</button>
  </div>

  <header class="hero">
    <h1>How Erik wants his messages written</h1>
    <p>Rules taken from his corrections. <b>Apply them before every draft</b>, then match the final message of each case.</p>
  </header>

  <nav class="toc">{toc}</nav>

  <section id="rules">
    <div class="label">rules</div>
    <div class="rules">{rules}</div>
  </section>
{"".join(case(i, c) for i, c in enumerate(cases, 1))}

  <footer class="foot2"><span>MMH IT · message-corrections skill · ~/agent-editor/tools/skills/message-corrections</span><span>updated {updated}</span></footer>
</div>
<script>
  // Theme toggle, light by default (MMH guides).
  const root = document.documentElement, btn = document.getElementById("theme");
  const apply = (t) => {{ if (t === "light") root.setAttribute("data-theme", "light"); else root.removeAttribute("data-theme");
                         btn.textContent = t === "light" ? "dark" : "light"; }};
  let theme = "light"; apply(theme);
  btn.onclick = () => {{ theme = theme === "light" ? "dark" : "light"; apply(theme); }};
  // Copy buttons.
  document.querySelectorAll(".label .cp").forEach((b) => b.addEventListener("click", () => {{
    navigator.clipboard.writeText(b.closest(".block").querySelector("pre").innerText).then(() => {{ b.textContent = "copied"; setTimeout(() => b.textContent = "copy", 1200); }});
  }}));
</script>
</body>
</html>
'''
open(os.path.join(D, "lessons.html"), "w", encoding="utf-8").write(page)

# The rules also go into SKILL.md, between the markers, so an agent has them as soon as the skill loads.
sk = os.path.join(D, "SKILL.md"); md = open(sk, encoding="utf-8").read()
A, B = "<!-- rules:start -->", "<!-- rules:end -->"
block = A + "\n" + "\n".join(f"- **{r['id']}** {r['rule']}" for r in data["rules"]) + "\n" + B
open(sk, "w", encoding="utf-8").write(md[:md.index(A)] + block + md[md.index(B) + len(B):])
print(f"lessons.html: {len(cases)} case(s), {len(data['rules'])} rules")
