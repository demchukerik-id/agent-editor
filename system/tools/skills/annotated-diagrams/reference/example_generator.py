# Annotated panel diagram.
# Leaders may cross the frame and empty panel background; they must never
# cross INK (text, glyphs, dots, buttons). Each dot terminates its leader.
W, H = 1600, 700
GAP = 20
P, SEGS, INK, CLIMBS = [], [], [], []
def add(s): P.append(s)
def ink(x0,y0,x1,y1): INK.append((x0,y0,x1,y1))

BG="#0e0e0e"; PANEL="#151515"; HDR="#1b1b1b"; FIELD="#101010"
LINE="#333333"; SOFT="#242424"
TXT="#e8e8e8"; DIM="#9c9c9c"; DIM2="#787878"; FAINT="#4a4a4a"
BRIGHT="#ffffff"; LEAD="#4a4a4a"; ACC="#6a6a6a"
CW = 6.9                                   # advance width at 11.5px mono

PX0, PY0, PW = 600, 110, 400
PX1 = PX0 + PW; IX0, IX1 = PX0 + 12, PX1 - 12
AY0 = PY0 + 94                      # roomy gap under the section label
ROWY = [AY0+11, AY0+40, AY0+69]; CTXR = IX1 - 10

add(f'<rect x="-3000" y="-3000" width="9000" height="9000" fill="{BG}"/>')
add(f'<rect x="{PX0}" y="{PY0}" width="{PW}" height="36" fill="{HDR}" stroke="{LINE}"/>')
add(f'<path d="M{PX0+3} {PY0+10} L{PX0+3} {PY0+3} L{PX0+10} {PY0+3}" fill="none" stroke="{ACC}"/>')
add(f'<path d="M{PX1-3} {PY0+10} L{PX1-3} {PY0+3} L{PX1-10} {PY0+3}" fill="none" stroke="{ACC}"/>')
add(f'<text x="{PX0+14}" y="{PY0+23}" font-size="11" fill="#d8d8d8" letter-spacing="1.6">BRIDGE//OPS</text>')
ink(PX0+12, PY0+11, PX0+116, PY0+27)
add(f'<line x1="{PX0+118}" y1="{PY0+18}" x2="{PX0+272}" y2="{PY0+18}" stroke="{LINE}" stroke-dasharray="4 3"/>')
BTN = {}
for lab, bx, bw in [("LGT", PX0+282, 32), ("DASH", PX0+320, 38)]:
    add(f'<rect x="{bx}" y="{PY0+10}" width="{bw}" height="17" fill="none" stroke="{LINE}"/>')
    add(f'<text x="{bx+bw/2}" y="{PY0+22}" font-size="9.5" fill="{DIM}" letter-spacing="0.7" text-anchor="middle">{lab}</text>')
    ink(bx, PY0+10, bx+bw, PY0+27); BTN[lab] = (bx+bw/2, PY0+10)
add(f'<rect x="{PX0+366}" y="{PY0+10}" width="26" height="17" fill="rgba(255,255,255,0.10)" stroke="{ACC}"/>')
add(f'<text x="{PX0+379}" y="{PY0+22}" font-size="9.5" fill="#d8d8d8" text-anchor="middle">OK</text>')
ink(PX0+366, PY0+10, PX0+392, PY0+27)

def section(y, label, count=None):
    add(f'<rect x="{IX0+1}" y="{y-6}" width="5" height="5" fill="{ACC}" transform="rotate(45 {IX0+3.5} {y-3.5})"/>')
    add(f'<text x="{IX0+16}" y="{y}" font-size="9.5" fill="{DIM2}" letter-spacing="1.8">{label}</text>')
    add(f'<line x1="{IX0+22+len(label)*7.4}" y1="{y-3}" x2="{IX1-(16 if count is not None else 0)}" y2="{y-3}" stroke="{SOFT}"/>')
    ink(IX0-2, y-9, IX0+20+len(label)*7.4, y+3)
    if count is not None:
        add(f'<text x="{IX1}" y="{y}" font-size="10" fill="{DIM2}" text-anchor="end">{count}</text>')
        ink(IX1-12, y-9, IX1+2, y+3)
    return y - 3.5

section(PY0 + 77, "BROWSER AGENTS", 4)
add(f'<rect x="{IX0}" y="{AY0}" width="{IX1-IX0}" height="88" fill="{PANEL}" stroke="{LINE}"/>')
ROWS = [("Claude 1","#fcad70",True,"14%"),("Claude 2","#81c995",True,"61%"),("ROO gg","#f28b82",False,"&#8212;")]
NAME_END = {}
for i,(name,fill,expanded,ctx) in enumerate(ROWS):
    y = ROWY[i]; op = "1" if expanded else "0.38"
    add(f'<circle cx="{IX0+14}" cy="{y}" r="4" fill="{fill}" opacity="{op}"/>')
    if expanded: add(f'<circle cx="{IX0+14}" cy="{y}" r="5.2" fill="none" stroke="{BRIGHT}" stroke-opacity="0.28"/>')
    ink(IX0+7, y-7, IX0+21, y+7)
    add(f'<text x="{IX0+30}" y="{y+4}" font-size="11.5" fill="#6fb6c2">&#x29c9;</text>')
    ink(IX0+29, y-7, IX0+43, y+7)
    add(f'<text x="{IX0+50}" y="{y+4}" font-size="11.5" fill="{TXT}" font-style="italic">{name}</text>')
    NAME_END[i] = IX0+50+len(name)*CW
    ink(IX0+48, y-7, NAME_END[i]+2, y+7)
    add(f'<text x="{CTXR}" y="{y+4}" font-size="10.5" fill="{FAINT if "8212" in ctx else DIM}" text-anchor="end">{ctx}</text>')
    ink(CTXR-30, y-7, CTXR+2, y+7)
    if i < 2: add(f'<line x1="{IX0}" y1="{y+14.5}" x2="{IX1}" y2="{y+14.5}" stroke="{SOFT}"/>')

SY = AY0 + 106
SEC_SK = section(SY, "SKILLS", 0)
add(f'<rect x="{IX0}" y="{SY+10}" width="{IX1-IX0}" height="32" fill="{PANEL}" stroke="{LINE}"/>')
add(f'<text x="{IX0+10}" y="{SY+30}" font-size="10" fill="{FAINT}" font-style="italic">no skills found (drop .md files in ~/.claude/skills/)</text>')
ink(IX0+8, SY+18, IX1-8, SY+36)

BY = SY + 74
SEC_BT = section(BY, "BEARER TOKEN")
add(f'<rect x="{IX0}" y="{BY+10}" width="{IX1-IX0}" height="76" fill="{PANEL}" stroke="{LINE}"/>')
add(f'<rect x="{IX0+10}" y="{BY+20}" width="{IX1-IX0-20}" height="26" fill="{FIELD}" stroke="{LINE}"/>')
add(f'<text x="{IX0+18}" y="{BY+37}" font-size="10" fill="#d8d8d8">GOLEM-4j971phIgnbDU6rCg8SQ1os6JLxM_lLSNvxxgo0-ORg</text>')
ink(IX0+10, BY+20, IX1-10, BY+46)
SX, SYY, SW = IX0+10, BY+54, IX1-IX0-20
add(f'<rect x="{SX}" y="{SYY}" width="{SW}" height="24" fill="rgba(255,255,255,0.06)" stroke="{ACC}"/>')
add(f'<text x="{SX+SW/2}" y="{SYY+16}" font-size="10" fill="{BRIGHT}" letter-spacing="1" text-anchor="middle">SAVE</text>')
ink(SX, SYY, SX+SW, SYY+24)
PY1 = BY + 98
add(f'<rect x="{PX0}" y="{PY0}" width="{PW}" height="{PY1-PY0}" fill="none" stroke="{LINE}"/>')

LH, LEFT_X, RIGHT_X, STUB_L, STUB_R = 16, 470, 1130, 482, 1118
def block(x, y, title, subs, anchor):
    add(f'<text x="{x}" y="{y}" font-size="12.5" fill="{TXT}" letter-spacing="1.1" text-anchor="{anchor}">{title}</text>')
    for i, s in enumerate(subs):
        add(f'<text x="{x}" y="{y+LH*(i+1)+3}" font-size="11.5" fill="{DIM}" text-anchor="{anchor}">{s}</text>')
def marker(x, y):
    add(f'<circle cx="{x}" cy="{y}" r="3.6" fill="{BG}" stroke="{BRIGHT}" stroke-width="1.3"/>')
    add(f'<circle cx="{x}" cy="{y}" r="1" fill="{BRIGHT}"/>')
def stub(x, y):
    add(f'<line x1="{x}" y1="{y-6}" x2="{x}" y2="{y+6}" stroke="{BRIGHT}" stroke-opacity="0.55"/>')
def route(pts, ly, title, subs, anchor, label_x):
    d = f"M{pts[0][0]} {pts[0][1]}"
    for (x,y) in pts[1:]:
        d += f" H{x}" if y == pts[pts.index((x,y))-1][1] else f" V{y}"
    add(f'<path d="{d}" fill="none" stroke="{LEAD}" stroke-width="1.2"/>')
    for a,b in zip(pts, pts[1:]):
        if a != b: SEGS.append((a[0],a[1],b[0],b[1]))
    stub(pts[-1][0], pts[-1][1]); marker(pts[0][0], pts[0][1])
    block(label_x, ly, title, subs, anchor)

# AGENT NAME and COPY TAB ID both point at the Claude 1 row. Each dot is
# COLUMN-ALIGNED with its target — the copy-glyph centre, and the midpoint of
# the name — and hangs GAP above it on a VERTICAL leader, so it visibly points
# down at the thing it names. The leader then climbs over the BROWSER AGENTS
# label and runs out through the clear band above it.
BAND_TOP = PY0 + 36                     # header bottom
BAND_BOT = PY0 + 77 - 9                 # top of the section-label ink
ROW_INK_TOP = ROWY[0] - 7               # top of the glyph / name ink
DOT_Y = (BAND_BOT + 12 + ROW_INK_TOP) / 2   # centred in the channel under the label

GLYPH_CX = IX0 + 36                     # centre of the copy glyph column
NAME_MID = (IX0 + 50 + NAME_END[0]) / 2 # midpoint of "Claude 1"

ct_dot = (GLYPH_CX, DOT_Y)
route([ct_dot, (ct_dot[0], BAND_TOP + 11), (502, BAND_TOP + 11), (502, 326), (STUB_L, 326)],
      330, "COPY TAB ID", ["Click &#x29c9; to copy this agent's tab id."], "end", LEFT_X)
CLIMBS.append((ct_dot[0], BAND_TOP + 11, ct_dot[0], DOT_Y))

an_dot = (NAME_MID, DOT_Y)
route([an_dot, (an_dot[0], BAND_TOP + 4), (490, BAND_TOP + 4), (490, 206), (STUB_L, 206)],
      210, "AGENT NAME", ["The chat's tab-group title."], "end", LEFT_X)
CLIMBS.append((an_dot[0], BAND_TOP + 4, an_dot[0], DOT_Y))

route([(IX0-GAP, SEC_SK), (514, SEC_SK), (514, 426), (STUB_L, 426)],
      430, "SKILLS DRAWER",
      ["Skill files the bridge can hand to an", "agent. Drag a chip onto a row to send it."], "end", LEFT_X)
route([(IX0-GAP, SEC_BT), (526, SEC_BT), (526, 536), (STUB_L, 536)],
      540, "BEARER TOKEN DRAWER",
      ["A password that connects your terminal", "to the browser. Both sides must use the",
       "same one, or nothing gets through."], "end", LEFT_X)

for lab, up, ly, title, subs in [("LGT", PY0-34, 200, "LGT / DRK", ["Flips light &#8596; dark."]),
                                 ("DASH", PY0-22, 290, "DASH", ["Opens the full localhost dashboard."])]:
    bx, btop = BTN[lab]; lane = 1104 if lab=="LGT" else 1088
    route([(bx, btop-GAP), (bx, up), (lane, up), (lane, ly-4), (STUB_R, ly-4)],
          ly, title, subs, "start", RIGHT_X)
route([(IX1+GAP, ROWY[0]), (1072, ROWY[0]), (1072, 416), (STUB_R, 416)],
      420, "CONTEXT USED",
      ["The context window of the browser chat", "panel &#8212; how full this conversation is."], "start", RIGHT_X)

def crosses(a,b):
    if (a[1]==a[3])==(b[1]==b[3]): return False
    h,v = (a,b) if a[1]==a[3] else (b,a)
    lo,hi = sorted((h[0],h[2])); vlo,vhi = sorted((v[1],v[3]))
    return lo < v[0] < hi and vlo < h[1] < vhi
hits = [(i,j) for i in range(len(SEGS)) for j in range(i+1,len(SEGS)) if crosses(SEGS[i],SEGS[j])]
def on_ink(x,y): return any(x0<=x<=x1 and y0<=y<=y1 for (x0,y0,x1,y1) in INK)
bad=[]
def is_climb(s):
    return any(abs(s[0]-c[0])<0.01 and abs(s[2]-c[2])<0.01 and
               min(c[1],c[3])-0.01 <= min(s[1],s[3]) and max(s[1],s[3]) <= max(c[1],c[3])+0.01
               for c in CLIMBS)
for s in SEGS:
    if is_climb(s):        # the requested route: straight over the label text
        continue
    n=int(max(abs(s[2]-s[0]),abs(s[3]-s[1]))) or 1
    if any(on_ink(s[0]+(s[2]-s[0])*t/n, s[1]+(s[3]-s[1])*t/n) for t in range(n+1)): bad.append(s)
print(f"segments {len(SEGS)} | crossings {len(hits)} | over ink {len(bad)} {bad if bad else ''}")
print(f"band over the label: {BAND_TOP}..{BAND_BOT} ({BAND_BOT-BAND_TOP}px); runs at {BAND_TOP+4} and {BAND_TOP+11}")
print(f"gap under the section label: {BAND_BOT+12}..{AY0} = {AY0-BAND_BOT-12}px")
print(f"COPY TAB ID dot x={ct_dot[0]:.0f} (glyph column) y={DOT_Y} -> {GAP}px above the glyph, {DOT_Y-3.6-(BAND_BOT+12):.1f}px clear of the label")
print(f"AGENT NAME  dot x={an_dot[0]:.0f} (name midpoint) y={DOT_Y} -> {GAP}px above the name")

svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" '
       f'viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet" style="background:#0e0e0e" '
       "font-family=\"Consolas, 'DejaVu Sans Mono', monospace\">\n"
       + "\n".join("  " + s for s in P) + "\n</svg>\n")
open("/mnt/c/cc/bridge-panel-annotated.svg","w",encoding="utf-8").write(svg)
print("written", len(svg), "bytes")
