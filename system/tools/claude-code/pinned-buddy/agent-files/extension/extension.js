// Agent Files: a sidebar tree of only the paths one named agent created or edited.
// The index and the filter are files the WSL `agent-files` command writes to
// %USERPROFILE%\.claude\agent-files; this view watches both and redraws on change.
// It also follows the active terminal tab: a tab is a tmux session, and the index
// names each agent's sessions, so a switch is an in-memory lookup, no process or file.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFile } = require('child_process');
const { SessionsView, FilesWatch, openChat } = require('./sessions');

const DIR = path.join(os.homedir(), '.claude', 'agent-files');
// pinned-buddy colors, contributed as theme colors in package.json.
const COLOR_IDS = {
  '#7A7F3A': 'agentFiles.olive',
  '#C8B06A': 'agentFiles.straw',
  '#B04A5A': 'agentFiles.cherry',
  '#9A88A8': 'agentFiles.heather',
  '#6E86A0': 'agentFiles.steel',
  '#C08A8A': 'agentFiles.rose',
  '#7FA08A': 'agentFiles.sage',
  '#7E4A6E': 'agentFiles.plum',
  '#C98E3A': 'agentFiles.amber',
};
// The view's items are file: URIs with this query: the terminal takes a dropped item only
// as a file: URI, the colors stay in this view (the Explorer's URIs have no query), and
// Git, which decorates the plain file: URI, does not color over them.
const STATE = 'agent-files=';

const INDEX = path.join(DIR, 'index.json');
const FILTER = path.join(DIR, 'filter.json');
// The tmux session of the terminal tab that last got focus, written by the tmux hook in
// agent-files/tmux.conf.
const ACTIVE = path.join(DIR, 'active');
// How long a tab switch waits for that hook before it falls back to the tab's name.
const FOCUS_WAIT_MS = 400;
// A flash request (`agent-files flash`): how long the paths stay marked.
const HOLD_MS = 2 * 60 * 1000;

function readJson(file, fallback) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    return fallback;
  }
}

// Builds a tree from Windows paths, folding single-child folder chains into one
// row ("claude code\pinned-buddy") the way the Explorer's compact folders do.
function buildTree(paths) {
  const root = { children: new Map() };
  for (const { path: p, isDir, opens } of paths) {
    const unc = p.startsWith('\\\\');
    const parts = p.replace(/^\\\\/, '').split('\\').filter(Boolean);
    let node = root;
    let full = unc ? '\\\\' : '';
    parts.forEach((part, i) => {
      full = i === 0 ? full + part + (unc ? '' : '\\') : path.win32.join(full, part);
      if (!node.children.has(part)) node.children.set(part, { label: part, full, children: new Map() });
      node = node.children.get(part);
    });
    node.target = isDir ? 'dir' : 'file';
    // A symlink in WSL opens its real location, which Windows can reach.
    if (opens) node.opens = opens;
  }
  const fold = node => {
    for (const [key, child] of node.children) {
      let c = child;
      while (!c.target && c.children.size === 1) {
        const only = [...c.children.values()][0];
        only.label = c.label.replace(/\\$/, '') + '\\' + only.label;
        // The folded folders' paths find this row (a flash request for one of them).
        only.aliases = [...(c.aliases || []), c.full];
        c = only;
      }
      node.children.set(key, c);
      fold(c);
    }
  };
  fold(root);
  return root;
}

class AgentFiles {
  constructor() {
    this.changed = new vscode.EventEmitter();
    this.onDidChangeTreeData = this.changed.event;
    this.decorated = new vscode.EventEmitter();
    this.onDidChangeFileDecorations = this.decorated.event;
    this.agent = undefined;
    // The name of the active terminal tab when no indexed agent runs in it (a chat not named
    // yet, or a plain shell): the view shows that tab, empty.
    this.emptyTab = undefined;
    // Folders a flash opened, closed when its marks end; path -> times closed.
    this.opened = new Set();
    this.closed = new Map();
    // Paths marked until removed (`agent-files mark`, marks.json): shown in every agent's list.
    this.kept = new Set();
    this.asked = new Set();
    this.load();
  }

  // filter.json changed (an agent ran `agent-files filter`): it wins until the next tab switch.
  loadFilter() {
    this.agent = readJson(FILTER, {}).agent || null;
    this.emptyTab = undefined;
    this.render();
  }

  load() {
    this.index = readJson(INDEX, { agents: {} });
    if (this.agent === undefined) this.agent = readJson(FILTER, {}).agent || null;
    // The empty tab's chat may have been named or written its first file since.
    if (this.emptyTab) {
      const found = this.agentOf(this.chat, this.emptyTab);
      if (found) this.show(found, undefined);
    }
    this.render();
  }

  // The agent of a chat id, else the one indexed under a tmux session name.
  agentOf(chat, session) {
    const agents = Object.entries(this.index.agents);
    const found = (chat && agents.find(([, a]) => (a.sessions || []).includes(chat))) || agents.find(([, a]) => (a.tmux || []).includes(session));
    return found ? found[0] : null;
  }

  // The agent whose chat runs in this terminal tab, if any.
  agentOfTab(terminal) {
    if (!terminal) return null;
    const found = Object.entries(this.index.agents).find(([, a]) => (a.tmux || []).includes(terminal.name));
    return found ? found[0] : null;
  }

  // Shows `agent`'s files, or with `emptyTab` that tab with none.
  show(agent, emptyTab) {
    if (agent === (this.emptyTab ? null : this.agent) && emptyTab === this.emptyTab) return;
    if (agent) this.agent = agent;
    this.emptyTab = emptyTab;
    this.render();
  }

  // The tmux hook named the focused tab's session: that wins over the tab's name.
  followSession() {
    let session = '', chat = '';
    try {
      [session, chat = ''] = fs.readFileSync(ACTIVE, 'utf8').trim().split(' ');
    } catch {
      return;
    }
    this.focusedAt = Date.now();
    clearTimeout(this.wait);
    this.nameTab(session);
    this.chat = chat;
    // By the chat's id first: it never changes, while a restart, rename or restore renames the tab.
    const found = this.agentOf(chat, session);
    // A pinned chat not in the index yet (named a moment ago): one index run finds it; load()
    // then shows its agent.
    if (!found && chat && !this.asked.has(chat)) {
      this.asked.add(chat);
      runAgentFiles('index --quiet');
    }
    this.show(found, found ? undefined : session);
  }

  // Names the clicked tab after its tmux session again: after a window reload VS Code shows a
  // restored tab as "wsl" until tmux sends its title. Only in the focused window, and never
  // over a name that is another agent's session (the click may have come from another window).
  nameTab(session) {
    const terminal = vscode.window.activeTerminal;
    if (!terminal || !session || terminal.name === session || !vscode.window.state.focused) return;
    const taken = Object.values(this.index.agents).some(a => (a.tmux || []).includes(terminal.name));
    if (taken) return;
    vscode.commands.executeCommand('workbench.action.terminal.renameWithArg', { name: session }).then(
      () => (this.terminalName = session),
      () => {},
    );
  }

  // A tab switch: its name finds the agent at once. A name that matches none (a restored
  // tab named "wsl", a chat not named yet, a plain shell) waits for the tmux hook first.
  followTab(terminal) {
    if (!terminal) return;
    this.terminalName = terminal.name;
    const agent = this.agentOfTab(terminal);
    clearTimeout(this.wait);
    if (agent) return this.show(agent, undefined);
    const switched = Date.now();
    this.wait = setTimeout(() => {
      if (!(this.focusedAt >= switched)) this.show(null, terminal.name);
    }, FOCUS_WAIT_MS);
  }

  markEditors() {
    if (!this.marks || !this.index) return;
    const agents = Object.entries(this.index.agents).map(([name, a]) => [
      name,
      COLOR_IDS[(a.color || '').toUpperCase()] || 'agentFiles.olive',
    ]);
    this.marks.info = this.index.agents;
    this.marks.mark(vscode.window.visibleTextEditors, agents);
  }

  // Explorer mode (The user, 2026-11-03): the title button switches this view to the workspace's
  // files, like VS Code's Explorer, so the Explorer needs no activity bar icon of its own.
  toggleExplorer() {
    this.explorer = !this.explorer;
    vscode.commands.executeCommand('setContext', 'agentFiles.explorer', this.explorer);
    this.render();
  }

  render() {
    if (this.explorer) {
      this.roots = (vscode.workspace.workspaceFolders || []).map(f => ({ label: f.name, full: f.uri.fsPath, fsDir: true, root: true }));
      if (this.view) {
        this.view.title = 'Explorer';
        this.view.message = this.roots.length ? undefined : 'No folder is open in this window.';
      }
      return this.changed.fire();
    }
    const agents = Object.entries(this.index.agents);
    const shown = this.emptyTab ? [] : this.agent ? agents.filter(([name]) => name === this.agent) : agents;
    this.agents = agents.map(([name]) => name);
    // Path (lowercase) -> its row, and each row's parent: what reveal needs to open the folders above it.
    this.nodes = new Map();
    const single = this.agent && shown.length === 1;
    this.roots = shown.map(([name, a]) => {
      const root = { label: name, agent: true, owner: name, children: buildTree(a.paths).children };
      const tag = (node, parent) => {
        node.owner = name;
        node.parent = parent;
        for (const p of [node.full, ...(node.aliases || [])]) if (!this.nodes.has(p.toLowerCase())) this.nodes.set(p.toLowerCase(), node);
        for (const child of node.children.values()) tag(child, node);
      };
      for (const child of root.children.values()) tag(child, single ? undefined : root);
      return root;
    });
    // Path (lowercase) -> the color id of the agent that created or edited it.
    this.touched = new Map();
    for (const [, a] of shown) {
      const color = COLOR_IDS[(a.color || '').toUpperCase()] || 'agentFiles.olive';
      for (const p of a.paths) this.touched.set(p.path.replace(/\\$/, '').toLowerCase(), color);
    }
    this.decorated.fire(undefined);
    this.markEditors();
    if (this.view) {
      // Shown after the panel's name: "Agent Files: Oliver".
      this.view.title = this.emptyTab || this.agent || 'All agents';
      this.view.message = this.emptyTab ? 'No files from this tab yet.'
        : this.roots.length ? undefined : 'No named agent has files yet. Pin a chat with /pinned-buddy and name it.';
    }
    this.changed.fire();
  }

  getTreeItem(node) {
    if (this.explorer) {
      const uri = vscode.Uri.file(node.full);
      const item = new vscode.TreeItem(uri, node.fsFile ? vscode.TreeItemCollapsibleState.None
        : node.root ? vscode.TreeItemCollapsibleState.Expanded : vscode.TreeItemCollapsibleState.Collapsed);
      item.id = `explorer|${node.full}`;
      item.label = node.label;
      item.tooltip = node.full;
      item.contextValue = node.fsFile ? 'file' : 'folder';
      if (node.fsFile) item.command = { command: 'agentFiles.open', title: 'Open', arguments: [uri, this.agent] };
      return item;   // a plain file uri: the file icon theme and git colors apply, as in the Explorer
    }
    const isFile = node.target === 'file' || node.fsFile;
    // The agent's own folders start open; a folder found inside one of them (whose
    // files the person rarely needs) starts closed. The id is stable per agent and
    // path, so VS Code keeps what the person opened or closed across redraws and reloads.
    // A folder a flash opened is closed again under a new id: VS Code has no call to close one row.
    const closed = node.full && this.closed.get(node.full.toLowerCase());
    const item = new vscode.TreeItem(
      node.label,
      isFile
        ? vscode.TreeItemCollapsibleState.None
        : node.fsDir || closed
          ? vscode.TreeItemCollapsibleState.Collapsed
          : vscode.TreeItemCollapsibleState.Expanded,
    );
    item.id = `${this.agent || '*'}|${node.agent ? node.label : node.full}${closed ? '#' + closed : ''}`;
    if (node.agent) {
      item.iconPath = new vscode.ThemeIcon('person');
      return item;
    }
    const uri = vscode.Uri.file(node.full);
    // Created or edited: the agent's color. Only inside one of its folders: grey.
    // A folder on the way there (not created by the agent) stays undecorated.
    const state = this.touched.get(node.full.toLowerCase()) ? 'touched' : node.fsFile || node.fsDir ? 'untouched' : 'path';
    item.resourceUri = uri.with({ query: STATE + state });
    item.tooltip = node.opens ? `${node.full}\n→ ${node.opens}` : node.full;
    item.contextValue = isFile ? 'file' : 'folder';
    if (isFile) item.command = { command: 'agentFiles.open', title: 'Open', arguments: [node.opens ? vscode.Uri.file(node.opens) : uri, node.owner] };
    return item;
  }

  provideFileDecoration(uri) {
    if (uri.scheme !== 'file' || !uri.query.startsWith(STATE)) return undefined;
    if (this.kept.has(uri.with({ query: '' }).fsPath.toLowerCase())) {
      return new vscode.FileDecoration('◆', 'Marked until removed (agent-files mark off)', new vscode.ThemeColor('agentFiles.flash'));
    }
    if (this.flashOn && this.flashing.has(uri.with({ query: '' }).fsPath.toLowerCase())) {
      return new vscode.FileDecoration('◆', 'Flagged by its agent', new vscode.ThemeColor('agentFiles.flash'));
    }
    const state = uri.query.slice(STATE.length);
    if (state === 'touched') {
      const full = uri.with({ query: '' }).fsPath;
      const color = this.touched.get(full.toLowerCase());
      return color ? new vscode.FileDecoration(undefined, undefined, new vscode.ThemeColor(color)) : undefined;
    }
    if (state === 'untouched') return new vscode.FileDecoration(undefined, undefined, new vscode.ThemeColor('agentFiles.untouched'));
    return undefined;
  }

  getChildren(node) {
    if (this.explorer && !node) return this.roots;
    if (!node) {
      // With one agent filtered, its files are the top level.
      return this.agent && this.roots.length === 1 ? sortNodes(this.roots[0].children) : this.roots;
    }
    // A folder the agent created shows everything in it now; any other folder
    // shows only the agent's paths beneath it.
    if (node.target !== 'dir' && !node.fsDir) return node.children ? sortNodes(node.children) : [];
    {
      try {
        return fs
          .readdirSync(node.full, { withFileTypes: true })
          .filter(d => !this.explorer || !excluded(d.name))
          .map(d => ({ label: d.name, full: path.win32.join(node.full, d.name), fsFile: !d.isDirectory(), fsDir: d.isDirectory(), owner: node.owner, parent: node }))
          .sort(byFolderThenName);
      } catch {
        return [];
      }
    }
    return [];
  }

  getParent(node) {
    return node.parent;
  }

  // The row of a path: an indexed one, or one inside a folder the agent created, which the view
  // lists from disk (built here from the nearest indexed folder down, ids as getChildren makes them).
  rowOf(full) {
    const found = this.nodes.get(full.toLowerCase());
    if (found) return found;
    let up = full;
    const below = [];
    while (!this.nodes.has(up.toLowerCase())) {
      const parent = path.win32.dirname(up);
      if (parent === up) return undefined;
      below.unshift(path.win32.basename(up));
      up = parent;
    }
    let node = this.nodes.get(up.toLowerCase());
    if (node.target !== 'dir') return undefined;
    for (const name of below) {
      const child = path.win32.join(node.full, name);
      let dir;
      try {
        dir = fs.statSync(child).isDirectory();
      } catch {
        return undefined;
      }
      node = { label: name, full: child, fsFile: !dir, fsDir: dir, owner: node.owner, parent: node, children: new Map() };
    }
    return node;
  }

  // marks.json: {paths}. The marks stay until the file changes; every row with such a path
  // carries the mark, in whichever agent's list it shows, once (a set of paths).
  loadMarks() {
    const paths = readJson(path.join(DIR, 'marks.json'), {}).paths;
    this.kept = new Set((Array.isArray(paths) ? paths : []).map(p => String(p).toLowerCase()));
    this.decorated.fire(undefined);
  }

  // flash.json: {paths, agent, tmux, at}. Shows that agent, opens the folders above each path and
  // marks them for HOLD_MS, then closes the folders it opened; a new request replaces the marks.
  // No paths: all of the agent's files. Only the window holding the chat's tab (or, with none,
  // the focused window) answers.
  async flash(req) {
    this.load();
    if (req.agent && req.agent in this.index.agents && (this.emptyTab || (this.agent && this.agent !== req.agent))) this.show(req.agent, undefined);
    const agent = req.agent && this.index.agents[req.agent];
    const paths = req.paths.length ? req.paths : agent ? agent.paths.map(p => p.path.replace(/\\$/, '')) : [];
    const rows = paths.map(p => this.rowOf(p)).filter(Boolean);
    this.revealing = true;
    for (const row of rows) await this.view.reveal(row, { select: false, focus: false }).then(undefined, () => {});
    // The expand events of the reveal arrive after it resolves.
    setTimeout(() => (this.revealing = false), 1000);
    this.flashing = new Set(rows.map(r => r.full.toLowerCase()));
    const uris = rows.flatMap(r => ['touched', 'untouched', 'path'].map(state => vscode.Uri.file(r.full).with({ query: STATE + state })));
    const old = this.flashUris || [];
    clearTimeout(this.hold);
    this.flashOn = true;
    this.flashUris = uris;
    this.decorated.fire([...old, ...uris]);
    this.hold = setTimeout(() => {
      this.flashOn = false;
      this.decorated.fire(uris);
      for (const full of this.opened) this.closed.set(full, (this.closed.get(full) || 0) + 1);
      this.opened.clear();
      this.changed.fire();
    }, HOLD_MS);
  }
}

// A claim on a line: { at, text }. `at` is when the agent wrote it, `text` is false for a
// tool's mark (whole file, a word). A line has one writer: the text it is part of beats a
// mark, of two texts the one written first (a later edit or rewrite that holds the same line
// only kept it), of two marks the last (that run wrote the file as it is now).
function beats(a, b) {
  if (!b) return true;
  if (a.text !== b.text) return a.text;
  return a.text ? a.at < b.at : a.at > b.at;
}

// Lines of a file one agent wrote, found by the texts it wrote (times[n]: when it wrote
// texts[n]) -> Map line -> claim. A text still there as written claims its lines. Of a text
// that is not, a line of 8+ characters that occurs once in the file is the agent's, and so
// are the lines around it for as long as file and text go on line for line. A line that
// occurs more than once (`continue`) says nothing by itself.
function writtenLines(content, texts, times = []) {
  const text = content.replace(/\r\n/g, '\n');
  const raw = text.split('\n');
  const lines = raw.map(l => l.trim());
  const starts = [];
  let offset = 0;
  for (const l of raw) { starts.push(offset); offset += l.length + 1; }
  const lineOf = (at) => {
    let lo = 0, hi = starts.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (starts[mid] <= at) lo = mid; else hi = mid - 1;
    }
    return lo;
  };
  const out = new Map();
  const claim = (l, c) => { if (lines[l] && beats(c, out.get(l))) out.set(l, c); };
  const full = [];          // the non-blank lines
  const where = new Map();  // a line's text -> its place in `full`, -1 when it occurs more than once
  lines.forEach((l, i) => { if (l) { where.set(l, where.has(l) ? -1 : full.length); full.push(i); } });
  texts.forEach((written, n) => {
    const at = times[n] || 0;
    // Marks for files a tool wrote for the agent: \u0001* the whole file, \u0001word
    // the lines containing the word.
    if (written === '\u0001*') {
      for (let l = 0; l < lines.length; l++) claim(l, { at, text: false });
      return;
    }
    if (written.startsWith('\u0001')) {
      const word = written.slice(1);
      for (let l = 0; l < lines.length; l++) if (raw[l].includes(word)) claim(l, { at, text: false });
      return;
    }
    const c = { at, text: true };
    const found = text.indexOf(written);
    if (found >= 0) {
      // Newlines at the ends of the written text belong to the lines around it.
      const lead = written.length - written.replace(/^\n+/, '').length;
      const trail = written.length - written.replace(/\n+$/, '').length;
      const last = lineOf(Math.max(found + lead, found + written.length - trail));
      for (let l = lineOf(found + lead); l <= last; l++) claim(l, c);
      return;
    }
    const w = written.split('\n').map(l => l.trim()).filter(Boolean);
    let end = -1, shift = 0;  // the last run: up to which line of the text, and where it lies in the file
    w.forEach((line, j) => {
      const i = line.length >= 8 ? where.get(line) : undefined;
      if (!(i >= 0) || (j <= end && i - j === shift)) return;
      claim(full[i], c);
      for (let k = -1; j + k >= 0 && w[j + k] === lines[full[i + k]]; k--) claim(full[i + k], c);
      let k = 1;
      for (; j + k < w.length && w[j + k] === lines[full[i + k]]; k++) claim(full[i + k], c);
      end = j + k - 1;
      shift = i - j;
    });
  });
  return out;
}

// Who wrote each line of a file. agents: [name, texts, times] -> Map line -> name.
function lineOwners(content, agents) {
  const owner = new Map();
  for (const [name, texts, times] of agents) {
    for (const [l, c] of writtenLines(content, texts, times)) if (beats(c, owner.get(l))) owner.set(l, { ...c, name });
  }
  const out = new Map([...owner].map(([l, c]) => [l, c.name]));
  // A short line no text could claim (a brace, `try {`) goes with the lines around it when
  // the nearest line above and below have the same writer.
  const lines = content.split('\n').map(l => l.trim());
  const near = (l, step) => {
    for (let i = l + step; i >= 0 && i < lines.length; i += step) if (lines[i]) return owner.has(i) ? owner.get(i).name : undefined;
  };
  lines.forEach((line, l) => {
    if (!line || line.length >= 8 || owner.has(l)) return;
    const up = near(l, -1);
    if (up !== undefined && up === near(l, 1)) out.set(l, up);
  });
  return out;
}

// An agent's mascot as a small image (data: URI), from the pixels the Agent Sessions view
// draws (sessions/mascots.json, "<mascot> <color>": rows of colors), or '' when there are none.
let mascotPixels = { mtime: -1, all: {} };
function mascotImage(agent) {
  const file = path.join(DIR, 'sessions', 'mascots.json');
  let mtime = 0;
  try { mtime = fs.statSync(file).mtimeMs; } catch {}
  if (mtime !== mascotPixels.mtime) mascotPixels = { mtime, all: readJson(file, {}) };
  const px = mascotPixels.all[`${agent.mascot} ${agent.color}`];
  if (!agent.mascot || !Array.isArray(px) || !px.length) return '';
  // A pixel is 1 wide and 2 tall, as in the terminal's half-block art.
  const rects = px.flatMap((row, y) => row.map((c, x) => c ? `<rect x="${x}" y="${y * 2}" width="1.05" height="2.05" fill="${c}"/>` : '')).join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${px[0].length} ${px.length * 2}" shape-rendering="crispEdges">${rects}</svg>`;
  return `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`;
}

// The hover of a marked line: the agent's mascot and name, a link that opens the agent's chat
// where it is dropped (agentFiles.openChat).
const hovers = new Map();
function hover(agent, info = {}) {
  const pic = mascotImage(info);
  const key = `${agent} ${pic.length}`;
  if (!hovers.has(key)) {
    const link = `command:agentFiles.openChat?${encodeURIComponent(JSON.stringify([agent]))}`;
    const img = pic ? `![](${pic}|width=18,height=12) ` : '';
    const md = new vscode.MarkdownString(`[${img}Written by ${agent.replace(/[\\[\]()*_`]/g, '\\$&')}](${link} "Drag onto an editor group to open this chat there")`);
    md.isTrusted = { enabledCommands: ['agentFiles.openChat'] };
    hovers.set(key, md);
  }
  return hovers.get(key);
}

class LineMarks {
  constructor() {
    this.types = new Map(); // color id -> decoration type
    this.cache = new Map(); // agent -> { mtime, byPath }
  }

  typeFor(color) {
    if (!this.types.has(color)) {
      const c = new vscode.ThemeColor(color);
      this.types.set(color, vscode.window.createTextEditorDecorationType({
        isWholeLine: true,
        backgroundColor: new vscode.ThemeColor(`${color}.line`),
        overviewRulerColor: c,
        overviewRulerLane: vscode.OverviewRulerLane.Left,
      }));
    }
    return this.types.get(color);
  }

  // -> Map path -> [texts, times]: what the agent wrote in each file, and when.
  textsOf(agent) {
    const file = path.join(DIR, `texts-${agent}.json`);
    const timesFile = path.join(DIR, `times-${agent}.json`);
    let mtime = 0;
    try {
      mtime = fs.statSync(file).mtimeMs;
    } catch {
      return new Map();
    }
    let timed = 0;
    try {
      timed = fs.statSync(timesFile).mtimeMs;
    } catch {}
    const hit = this.cache.get(agent);
    if (hit && hit.mtime === mtime && hit.timed === timed) return hit.byPath;
    const times = readJson(timesFile, {});
    const byPath = new Map(Object.entries(readJson(file, {})).map(([p, t]) => [p.toLowerCase(), [t, Array.isArray(times[p]) ? times[p] : []]]));
    this.cache.set(agent, { mtime, timed, byPath });
    return byPath;
  }

  // Every agent's lines, each in its own color, whichever chat tab is active.
  // agents: [name, color id] pairs.
  mark(editors, agents) {
    const colors = new Map(agents);
    for (const editor of editors) {
      const byColor = new Map();
      if (editor.document.uri.scheme === 'file') {
        const key = editor.document.uri.fsPath.toLowerCase();
        const wrote = [];
        for (const [agent] of agents) {
          const found = this.textsOf(agent).get(key);
          if (found) wrote.push([agent, ...found]);
        }
        const owners = wrote.length ? lineOwners(editor.document.getText(), wrote) : new Map();
        for (const [l, agent] of owners) {
          if (l >= editor.document.lineCount) continue;
          const color = colors.get(agent);
          if (!byColor.has(color)) byColor.set(color, []);
          byColor.get(color).push({ range: editor.document.lineAt(l).range, hoverMessage: hover(agent, this.info && this.info[agent]) });
        }
      }
      for (const color of byColor.keys()) this.typeFor(color);
      for (const [color, type] of this.types) editor.setDecorations(type, byColor.get(color) || []);
    }
  }
}

// files.exclude patterns of the form **/name (the defaults: .git, .DS_Store, ...), as the Explorer hides them.
function excluded(name) {
  const ex = vscode.workspace.getConfiguration('files').get('exclude') || {};
  return Object.entries(ex).some(([glob, on]) => on === true && (glob === `**/${name}` || glob === name));
}

function isFolder(n) {
  return !(n.target === 'file' || n.fsFile);
}
function byFolderThenName(a, b) {
  return isFolder(a) === isFolder(b) ? a.label.localeCompare(b.label) : isFolder(a) ? -1 : 1;
}
function sortNodes(map) {
  return [...map.values()].sort(byFolderThenName);
}

function runAgentFiles(args) {
  return new Promise(resolve =>
    // By full path in a plain shell: a login shell (bash -l) would add about a second.
    execFile('wsl.exe', ['-e', 'sh', '-c', `"$HOME/.local/bin/agent-files" ${args}`], { windowsHide: true }, () => resolve()),
  );
}

// Terminals restored by a window reload forget that tmux asked them to report focus (tmux
// asks only when a client attaches), so the focus hook in agent-files/tmux.conf would never
// fire: ask each attached client's terminal again.
function reportFocus() {
  execFile('wsl.exe', ['-e', 'sh', '-c', `for t in $(tmux list-clients -F '#{client_tty}' 2>/dev/null); do printf '\\033[?1004h' > "$t"; done`],
    { windowsHide: true }, () => {});
}

// The path as the agents' WSL shell sees it: C:\x -> /mnt/c/x, \\wsl.localhost\<distro>\x -> /x.
function wslPath(full) {
  const unc = full.match(/^\\\\wsl(?:\.localhost|\$)\\[^\\]+(\\.*)?$/i);
  if (unc) return (unc[1] || '\\').replace(/\\/g, '/');
  const drive = full.match(/^([A-Za-z]):\\(.*)$/);
  return drive ? `/mnt/${drive[1].toLowerCase()}/${drive[2].replace(/\\/g, '/')}` : full;
}

// Dragging items out of the view (Shift+drop onto a terminal in the editor area) pastes
// their paths: the WSL path as text for a chat, the file link for an editor.
const dragAndDrop = {
  dragMimeTypes: ['text/uri-list', 'text/plain'],
  dropMimeTypes: [],
  handleDrag(nodes, data) {
    const files = nodes.filter(n => !n.agent && n.full);
    if (!files.length) return;
    data.set('text/uri-list', new vscode.DataTransferItem(files.map(n => vscode.Uri.file(n.full).toString()).join('\r\n')));
    data.set('text/plain', new vscode.DataTransferItem(
      files.map(n => wslPath(n.full)).map(p => (/\s/.test(p) ? `"${p}"` : p)).join(' ')));
  },
};

// The editor group holding a terminal tab with one of these names (the active tab first).
function groupOf(names) {
  const holds = (g, name) => g.tabs.some(t => t.input instanceof vscode.TabInputTerminal && t.label === name);
  const groups = vscode.window.tabGroups.all;
  return names.map(n => groups.find(g => g.activeTab && g.activeTab.label === n && holds(g, n)) || groups.find(g => holds(g, n)))
    .find(Boolean);
}

// open.json, written by a pinned-buddy message button: {path, tmux, at}. The window holding
// that chat's tab opens the file next to it; with no such tab, the focused window does.
let lastOpen = 0;
function openRequested() {
  const req = readJson(path.join(DIR, 'open.json'), {});
  if (!req.path || !req.at || req.at <= lastOpen) return;
  lastOpen = req.at;
  const group = groupOf([req.tmux].filter(Boolean));
  if (!group && !vscode.window.state.focused) return;
  // Agent Editor's file panel first (a card over the editor, docked under that agent's pin note); an editor
  // without it, or a file it cannot read, opens in a tab as before.
  vscode.commands.executeCommand('agentEditor.filePanel.open', req.path, req.tmux).then((ok) => ok, () => false).then((ok) => {
    if (!ok) vscode.commands.executeCommand('vscode.open', vscode.Uri.file(req.path), group ? { viewColumn: group.viewColumn } : {});
  });
}

let lastFlash = 0;
function flashRequested(tree) {
  const req = readJson(path.join(DIR, 'flash.json'), {});
  if (!Array.isArray(req.paths) || !req.at || req.at <= lastFlash) return;
  lastFlash = req.at;
  if (!groupOf([req.tmux].filter(Boolean)) && !vscode.window.state.focused) return;
  if (tree.explorer) tree.toggleExplorer();   // a flash shows an agent's files
  tree.flash(req);
}

// .html files open rendered. A <base> tag makes the page's relative links load from its folder,
// and the tab redraws when the file is saved. "Reopen Editor With..." shows the text.
const htmlPreview = {
  openCustomDocument: uri => ({ uri, dispose() {} }),
  resolveCustomEditor(doc, panel) {
    const dir = vscode.Uri.file(path.dirname(doc.uri.fsPath));
    panel.webview.options = { enableScripts: true, localResourceRoots: [dir] };
    const draw = () => fs.readFile(doc.uri.fsPath, 'utf8', (err, html) => {
      if (!err) panel.webview.html = `<base href="${panel.webview.asWebviewUri(dir)}/">` + html;
    });
    let timer;
    const redraw = () => { clearTimeout(timer); timer = setTimeout(draw, 150); };
    const file = doc.uri.fsPath;
    try {
      const watcher = fs.watch(file, redraw);
      panel.onDidDispose(() => watcher.close());
    } catch {
      // fs.watch throws EISDIR on a \\wsl.localhost file (2026-11-03: every WSL .html failed to open),
      // so those are polled once a second instead.
      fs.watchFile(file, { interval: 1000 }, redraw);
      panel.onDidDispose(() => fs.unwatchFile(file, redraw));
    }
    draw();
  },
};

function activate(context) {
  fs.mkdirSync(DIR, { recursive: true });
  const tree = new AgentFiles();
  tree.view = vscode.window.createTreeView('agentFiles', { treeDataProvider: tree, dragAndDropController: dragAndDrop, canSelectMany: true });
  tree.view.onDidExpandElement(e => tree.revealing && e.element.full && tree.opened.add(e.element.full.toLowerCase()));
  tree.marks = new LineMarks();
  tree.markEditors();
  context.subscriptions.push(vscode.window.registerFileDecorationProvider(tree),
    vscode.window.registerCustomEditorProvider('agentFiles.html', htmlPreview, { webviewOptions: { retainContextWhenHidden: true } }));
  tree.load();
  const sessions = new SessionsView(DIR);
  // Deleted agent files on the Windows side, reported by Windows (see FilesWatch).
  const files = new FilesWatch(DIR, () => runAgentFiles('index'));
  files.load();
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider('agentFilesSessions.view', sessions),
    sessions.watch(),
    files,
    vscode.commands.registerCommand('agentFilesSessions.refresh', () => runAgentFiles('index').then(() => sessions.send())),
    vscode.commands.registerCommand('agentFilesSessions.calendar', () => sessions.toggleCalendar()),
    vscode.commands.registerCommand('agentFilesSessions.agentAt', (sx, sy) => sessions.agentAt(sx, sy)),
  );

  let timer;
  // Explorer mode redraws on file changes in the workspace (an OS file event, no polling).
  const fsw = vscode.workspace.createFileSystemWatcher('**/*');
  let fsTimer;
  const fsChanged = () => { if (!tree.explorer) return; clearTimeout(fsTimer); fsTimer = setTimeout(() => tree.changed.fire(), 300); };
  context.subscriptions.push(fsw, fsw.onDidCreate(fsChanged), fsw.onDidDelete(fsChanged),
    vscode.workspace.onDidChangeWorkspaceFolders(() => tree.explorer && tree.render()),
    vscode.commands.registerCommand('agentFiles.toggleExplorer', () => tree.toggleExplorer()),
    vscode.commands.registerCommand('agentFiles.showAgents', () => tree.toggleExplorer()));
  vscode.commands.executeCommand('setContext', 'agentFiles.explorer', false);

  // Only the index and the filter redraw the view.
  const watcher = fs.watch(DIR, (_, file) => {
    if (file && /^(texts|times)-.*\.json$/.test(file)) return tree.markEditors();
    if (file === 'active') return tree.followSession();
    if (file === 'open.json') return openRequested();
    if (file === 'flash.json') return flashRequested(tree);
    if (file === 'marks.json') return tree.loadMarks();
    if (file === 'index.json') files.load();
    if (file !== 'index.json' && file !== 'filter.json') return;
    clearTimeout(timer);
    timer = setTimeout(() => (file === 'filter.json' ? tree.loadFilter() : tree.load()), 150);
  });
  tree.followTab(vscode.window.activeTerminal);
  // A request written before this window loaded is not opened again.
  lastOpen = readJson(path.join(DIR, 'open.json'), {}).at || 0;
  lastFlash = readJson(path.join(DIR, 'flash.json'), {}).at || 0;
  tree.loadMarks();
  reportFocus();
  // After a reload VS Code restores the terminal tabs after this runs.
  setTimeout(() => {
    tree.followTab(vscode.window.activeTerminal);
    reportFocus();
  }, 3000);

  context.subscriptions.push(
    vscode.window.onDidChangeActiveTerminal(terminal => tree.followTab(terminal)),
    vscode.window.onDidChangeVisibleTextEditors(() => tree.markEditors()),
    vscode.workspace.onDidSaveTextDocument(() => tree.markEditors()),
    tree.view,
    { dispose: () => watcher.close() },
    vscode.commands.registerCommand('agentFiles.refresh', () => runAgentFiles('index')),
    // The "Written by <agent>" hover is a link to this command. A drag onto an editor group
    // (agent-drop.js in the workbench focuses that group, then clicks the link) opens the chat
    // there; agent-drop.js ignores a plain click.
    vscode.commands.registerCommand('agentFiles.openChat', agent => setTimeout(async () => {
      const found = tree.index && tree.index.agents[agent];
      if (!found) return;
      const column = vscode.window.tabGroups.activeTabGroup.viewColumn;
      // Fast path, no WSL call: the agent runs in a tab of this window (its tmux session's name).
      const terminal = vscode.window.terminals.find(t => (found.tmux || []).includes(t.name));
      if (terminal) {
        terminal.show(false);
        await new Promise(r => setTimeout(r, 100));
        if (vscode.window.tabGroups.activeTabGroup.viewColumn !== column) {
          await vscode.commands.executeCommand('moveActiveEditor', { to: 'position', by: 'group', value: column });
        }
        return;
      }
      // The tmux session of a chat without a transcript here is named like the agent, without its version.
      openChat(found.sessions || [], agent.replace(/ v\d[\w.]*( \[.*\])?$/, '').replace(/[^\w .-]/g, ''), column);
    }, 120)),
    // Opens a file in the file window over the editor (Agent Editor's file panel, docked under the agent's pin note
    // when its tab is open); where that cannot show the file, in the editor group that holds its agent's terminal tab,
    // so it lands next to that agent's chat, or anywhere else when the agent has no tab open.
    // A tab VS Code restored under another name ("wsl") is found as the terminal tab last
    // clicked, when the view shows that tab's agent.
    vscode.commands.registerCommand('agentFiles.open', (uri, owner) => {
      const sessions = (tree.index.agents[owner] && tree.index.agents[owner].tmux) || [];
      const names = owner === tree.agent && tree.terminalName ? [...sessions, tree.terminalName] : sessions;
      const group = groupOf(names);
      const inEditor = () => vscode.commands.executeCommand('vscode.open', uri, group ? { viewColumn: group.viewColumn } : {});
      return vscode.commands.executeCommand('agentEditor.filePanel.open', uri.fsPath, names[0])
        .then((ok) => ok || inEditor(), inEditor);
    }),
    // Windows Explorer: a file's folder with the file selected, or the folder itself.
    vscode.commands.registerCommand('agentFiles.revealFile', node =>
      node && node.full && vscode.commands.executeCommand('revealFileInOS', vscode.Uri.file(node.full))),
    vscode.commands.registerCommand('agentFiles.openFolder', node =>
      node && node.full && vscode.env.openExternal(vscode.Uri.file(node.full))),
  );
}

module.exports = { activate, deactivate() {}, htmlPreview, lineOwners };   // htmlPreview, lineOwners: for test-extension.js
