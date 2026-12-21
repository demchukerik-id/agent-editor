# Builds body.src.html (v2 explorer design) from tree.py.
exec(open('tree.py').read())
FOLD = '<svg class="ic" viewBox="0 0 16 16"><path d="M1.5 3.5h5l1.5 1.5h6.5v8h-13z"/></svg>'
FILE = '<svg class="ic" viewBox="0 0 16 16"><path d="M3.5 1.5h6l3 3v10h-9z M9.5 1.5v3h3"/></svg>'
def count(node):
    return sum(count(c) if len(c) == 3 else 1 for c in node[2])
HL = {'agent-layer/', 'installer/'}
HLCOLOR = {'agent-tabs/': '#4f6d8a', 'agent-sessions/': '#4f6d8a', 'agents-grid/': '#4f6d8a', 'voice-library/': '#4f6d8a', 'file-popup/': '#4f6d8a', 'colony/': '#4f6d8a', 'voice-and-sound/': '#4f6d8a', 'dictation/': '#4f6d8a', 'recording/': '#4f6d8a', 'tern/': '#8a5a9a', 'browser/': '#8a5a9a', 'look/': '#2f8f8f', 'mascots/': '#2f8f8f', 'black-hole/': '#2f8f8f', 'WSL · C:\\Program Files\\WSL\\': '#3d7fb8', 'Ubuntu · AppData\\Local\\wsl\\{id}\\': '#c0583a', 'tmux · inside Ubuntu': '#5a6b7d', 'Claude Code · ~/ home folder': '#b5477c', 'Codex · ~/ home folder': '#3f8a6e'}
HLTAG = {'agent-tabs/': 'agent terminal tabs', 'agent-sessions/': 'Agent Sessions panel', 'agents-grid/': 'Agents tab · mascot cards', 'voice-library/': 'voice picker page', 'file-popup/': 'file pop-up window', 'colony/': 'colony view', 'voice-and-sound/': 'voice and sound', 'dictation/': 'dictation', 'recording/': 'screen recording', 'tern/': 'our browser · Tern', 'browser/': 'browser page', 'look/': 'animations', 'mascots/': 'mascots', 'black-hole/': 'black hole', 'WSL · C:\\Program Files\\WSL\\': 'WSL', 'Ubuntu · AppData\\Local\\wsl\\{id}\\': 'Ubuntu', 'tmux · inside Ubuntu': 'tmux', 'Claude Code · ~/ home folder': 'Claude Code', 'Codex · ~/ home folder': 'Codex'}
HL |= {'.local/share/claude/versions/', 'projects/', '.claude/'}
HLNOTE = {'.claude/': 'main Claude folder', '.local/share/claude/versions/': 'the program · 3 copies · 1.2 GB', 'projects/': 'your chats · grows the most', 'agent-layer/': 'Claude and Codex: their tools', 'installer/': 'downloads Claude and Codex'}

# Hover cards on badges: what the part is, where it is on screen (outlined screenshots in cards/).
CARDS = {
  'agent-sessions/': ("Agent Sessions panel",
     "The side panel with one row per agent: its mascot, name and a bar for how full its chat memory (context) is. On top: groups, and the day's sessions, time worked and tokens.",
     [("cards/agent-sessions.png", "the panel, outlined · your editor 2026-12-04")]),
  'browser/': ("Browser page",
     "A page inside the editor that shows our own browser, Tern. Open it with the top icon in the left bar.",
     [("cards/browser-button.png", "the icon that opens it · your editor"),
      ("cards/browser-page.png", "the browser page · screenshot from Nov 15, before our own look")]),
  'tern/': ("Our browser · Tern",
     "Our own build of Chromium with our look. It runs inside the browser page, and agents drive a second copy of it.",
     [("cards/browser-page.png", "Tern inside the browser page · Nov 15, before our own look")]),
  'voice-library/': ("Voice picker page",
     "A page listing the ElevenLabs voices. Play one to hear it and pick which voice an agent speaks with. Open it from the gear menu, bottom left: Voice Library.",
     [("cards/voice-library-menu.png", "gear menu → Voice Library · test copy of the editor"),
      ("cards/voice-library.png", "the Voice Library page · test copy of the editor")]),
  'file-popup/': ("File pop-up window",
     "Ctrl+click a file path in an agent's terminal and the file opens in a small floating window inside the editor, instead of a full tab. No picture yet: it only appears on that click.",
     []),
  'colony/': ("Colony view",
     "Schedules agents to run at set times and shows their next runs, work and results in one tab. Open it with the triangle-of-dots icon in the left bar.",
     [("cards/colony.png", "the icon and the Colony tab, empty in the test copy · nothing scheduled")]),
  'dictation/': ("Dictation",
     "Talk and the text is typed for you. While it listens, this small pixel pill shows on screen; start and stop play a short sound.",
     [("cards/dictation-pill.png", "the dictation pill · your screenshot 2026-12-04")]),
  'recording/': ("Screen recording",
     "The REC button in the top bar records your window and cursor, so you can show an agent a problem. The mascot in it is the agent that gets the recording.",
     [("cards/recording.png", "the REC button, outlined · your editor")]),
  'mascots/': ("Mascots",
     "Each agent's pixel character. You see it in the Agent Sessions rows, at the top of each agent's terminal and on its tab.",
     [("cards/mascots.png", "mascots outlined in the panel and the terminals · your editor")]),
  'black-hole/': ("Black hole",
     "The animated background of the Agent Canvas, drawn live by the graphics card. Open the canvas with the button in the top bar (Ctrl+Alt+Space).",
     [("cards/black-hole.png", "the canvas button and the black hole · test copy of the editor")]),
  'agent-tabs/': ("Agent terminal tabs",
     "Each agent opens as its own terminal tab, named after the agent (Lynx, Rook, Finch, Marsh). This part opens the tab when an agent starts, puts it in its column, and brings all tabs back after a restart.",
     [("cards/agent-tabs.png", "the tabs, outlined · captured from your editor 2026-12-04")]),
  'agents-grid/': ("Agents tab · mascot cards",
     "A page with one card per agent, showing its mascot. Space view sizes each card by how much disk that agent's work uses; Grid view shows them in rows. Open it with the people button (second icon) next to SESSIONS in the Agent Sessions panel.",
     [("cards/agents-grid-button.png", "the button that opens it · your editor"),
      ("cards/agents-grid.png", "the Agents page, Space view · screenshot from when it was built (Nov 6)")]),
}
def name(n):
    new = n.startswith('+'); n = n.lstrip('+')
    return n, (' <span class="nw" data-tip="Does not exist yet. Would be written when the repository is set up.">new</span>' if new else '')
def file(f, depth):
    n, tag = name(f[0])
    hl = ' hl' if f[0] in HL else ''
    return f'<div class="fr{hl}" style="--dep:{depth}"><span class="nm">{FILE}{n}{tag}</span><span class="d">{f[1]}</span></div>'
def badge(key, note):
    cls = 'hlnote' + (' gold' if key == '.claude/' else '')
    if key not in CARDS:
        return f'<span class="{cls}">{note}</span>'
    title, text, imgs = CARDS[key]
    pics = ''.join(f'<img class="zoomable" src="{src}" alt="" data-cap="{cap}"><em>{cap}</em>' for src, cap in imgs)
    return (f'<span class="{cls} has-card">{note} <i>?</i><span class="card"><b>{title}</b>'
            f'<span class="ct">{text}</span>{pics}<em class="hint">click a picture to open it · wheel zooms, drag moves</em></span></span>')

def folder(node, depth):
    n, tag = name(node[0]); kids = node[2]
    cnt = ''
    desc = node[1]
    render = lambda ks: ''.join(folder(c, depth + 1) if len(c) == 3 else file(c, depth + 1) for c in ks)
    inner = render(kids)
    if node[0].startswith('Claude Code ·'):   # two views of the same place: this PC vs a fresh install
        HLNOTE['.local/share/claude/versions/'] = 'the program · 1 copy · 426 MB'
        fresh = render(TREE_CC_FRESH)
        HLNOTE['.local/share/claude/versions/'] = 'the program · 3 copies · 1.2 GB'
        inner = (f'<div class="cc-v cc-mine">{inner}</div><div class="cc-v cc-fresh">{fresh}'
                 f'<div class="fr cc-later" style="--dep:{depth + 1}"><span class="nm">the rest appears as you use it: login, chats, history, plugins</span></div></div>')
        desc = 'spread over the home folder · not in the repo'
        cnt = ('<span class="cc-sw"><button class="on" data-cc="mine">your PC</button>'
               '<button data-cc="fresh">fresh install</button></span>')
    cls = 'dr root' if depth == 0 else ('dr top' if depth == 1 else 'dr')
    if node[0] in HL or node[0] in HLCOLOR: cls += ' hl'
    hc = f' style="--hc:{HLCOLOR[node[0]]}"' if node[0] in HLCOLOR else ''
    note = HLNOTE.get(node[0]) or HLTAG.get(node[0])
    return (f'<details class="{cls}"{hc}{(' id="f-' + n.strip('/') + '"') if node[0] in HL else ''} open><summary style="--dep:{depth}">{badge(node[0], note) if note else ''}<span class="nm">{FOLD}{n}{tag}</span><span class="d">{desc}</span>{cnt}</summary>'
            f'<div class="kids">{inner}</div></details>')
tree = folder(TREE, 0)
body = open('body.src.html').read()
start = body.index('<section id="tree">'); end = body.index('</section>', start) + len('</section>')
sec = ('<section id="tree">\n    <div class="bar3"><span>folders and the files inside them · click a folder to fold it</span>'
       '<span class="r"><span class="nw">new</span> = does not exist yet</span>'
       '<button class="btn" data-all="#tree details" data-open="1">open all</button>'
       '<button class="btn" data-all="#tree details" data-open="0">close all</button></div>\n'
       f'    <div class="ex">{tree}</div>\n  </section>')
open('body.src.html', 'w').write(body[:start] + sec + body[end:])

