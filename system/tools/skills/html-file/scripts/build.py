#!/usr/bin/env python3
"""Build one self-contained page in Erik's MMH design system.
   build.py SRC_DIR OUT.html "Title"
SRC_DIR holds body.html (everything inside <body>, starting with <div class="wrap">) and an optional page.css.
The skill's assets/base.css, assets/components.css and assets/page.js are inlined, so the page needs no network
and can be pushed to Apps Script as one Index.html.
<!--md:/abs/path/SKILL.md--> in body.html is replaced by that Markdown file rendered as HTML (front matter
dropped), so a page can show a skill's full text read from the file at build time."""
import html as H, os, re, sys

def md(path):
    """Small Markdown renderer: headings, paragraphs, bullet and numbered lists, `code`, **bold**, fenced code."""
    text = open(os.path.expanduser(path), encoding="utf-8").read()
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    inline = lambda s: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", re.sub(r"`([^`]+)`", r"<code>\1</code>", H.escape(s)))
    out, para, lst, fence = [], [], None, None
    def flush():
        nonlocal para, lst
        if para: out.append("<p>" + inline(" ".join(para)) + "</p>"); para = []
        if lst: out.append(f"<{lst[0]}>" + "".join(f"<li>{inline(i)}</li>" for i in lst[1]) + f"</{lst[0]}>"); lst = None
    for line in text.splitlines():
        if line.startswith("```"):
            if fence is None: flush(); fence = []
            else: out.append("<pre>" + H.escape("\n".join(fence)) + "</pre>"); fence = None
            continue
        if fence is not None: fence.append(line); continue
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells): continue
            if para or lst: flush()
            if not out or not out[-1].startswith("<table"): out.append("<table></table>"); tag = "th"
            else: tag = "td"
            out[-1] = out[-1][:-8] + "<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in cells) + "</tr></table>"
            continue
        m = re.match(r"(#{1,4})\s+(.*)", line)
        b = re.match(r"\s*[-*]\s+(.*)", line); n = re.match(r"\s*\d+\.\s+(.*)", line)
        if m: flush(); lvl = min(len(m.group(1)) + 2, 6); out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
        elif b or n:
            kind = "ul" if b else "ol"
            if para: flush()
            if lst and lst[0] != kind: flush()
            lst = lst or (kind, []); lst[1].append((b or n).group(1))
        elif not line.strip(): flush()
        elif lst and line.startswith("  "): lst[1][-1] += " " + line.strip()
        else:
            if lst: flush()
            para.append(line.strip())
    flush()
    return "\n".join(out)

src, out, title = sys.argv[1], sys.argv[2], sys.argv[3]
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
r = lambda *p: open(os.path.join(*p), encoding="utf-8").read()
page_css = r(src, "page.css") if os.path.exists(os.path.join(src, "page.css")) else ""
body = re.sub(r"<!--md:(.+?)-->", lambda m: md(m.group(1).strip()), r(src, "body.html"))
html = ('<!doctype html>\n<html lang="en" data-theme="light">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{title}</title>\n<style>{r(A, "base.css")}\n{r(A, "components.css")}\n{page_css}</style>\n</head>\n<body>\n'
        f'{r(A, "icons.svg")}\n{body}\n<div id="tip"></div>\n{r(A, "page.js")}\n</body>\n</html>\n')
open(out, "w", encoding="utf-8").write(html)
print(f"{out} {len(html)} bytes")
