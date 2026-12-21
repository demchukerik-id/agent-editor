"""Build blackhole-bg.js: inject the glyph stream of blackhole.py into src/blackhole-bg.src.js.

The stream is blackhole.py's own source with comments and docstrings removed, each token colored
like the original code_wall() (0 text, 1 keyword, 2 string, 3 number, 4 function name).
Usage: python3 -I tools/build.py [path/to/blackhole.py]
"""
import io, json, re, sys, tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/c/Users/demch/Downloads/blackhole.py")
KW = {"def", "return", "import", "from", "for", "in", "if", "else", "elif", "while", "class",
      "and", "or", "not", "None", "True", "False", "lambda", "with", "as"}
TOKEN = re.compile(r'("[^"]*"|\'[^\']*\')|(\b\d+\.?\d*\b)|([A-Za-z_]\w*)|(.)')


def clean_source(src):
    lines = src.splitlines()
    cut, drop, prev = {}, set(), tokenize.INDENT
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            cut[tok.start[0] - 1] = tok.start[1]
        elif tok.type == tokenize.STRING and prev in (tokenize.INDENT, tokenize.NEWLINE, tokenize.NL, tokenize.DEDENT):
            drop.update(range(tok.start[0] - 1, tok.end[0]))
        if tok.type not in (tokenize.COMMENT, tokenize.NL):
            prev = tok.type
    out = []
    for i, line in enumerate(lines):
        if i in drop:
            continue
        if i in cut:
            line = line[:cut[i]].rstrip()
            if not line.strip():
                continue
        out.append(line)
    return out


chars, cols = [], []
for line in clean_source(SRC.read_text(encoding="utf8")):
    prev = ""
    for m in TOKEN.finditer(line.strip()):
        tok = m.group(0)
        c = 2 if m.group(1) else 3 if m.group(2) else 1 if (m.group(3) and tok in KW) else 4 if (m.group(3) and prev == "def") else 0
        for ch in tok:
            chars.append(ch if 32 <= ord(ch) < 127 else " ")
            cols.append(str(c))
        if m.group(3):
            prev = tok
    chars += "  "
    cols += "00"

body = (ROOT / "src/blackhole-bg.src.js").read_text(encoding="utf8")
data = f"const STREAM = {json.dumps(''.join(chars))};\nconst STREAM_C = {json.dumps(''.join(cols))};"
out = body.replace("/*@@STREAM@@*/", data)
assert out != body, "marker missing"
(ROOT / "blackhole-bg.js").write_text(out, encoding="utf8")
print(f"blackhole-bg.js: stream {len(chars)} chars, {len(out)} bytes")
