import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Pin } from '../types'
import { NAMES } from './names'
import { COLORS, DEFAULT_MASCOT, H, MASCOTS, RANDOM_MASCOTS, STRIP_H, W, colorOf, frameLines, paint, toRuns } from './sprites'

const pin = atom({ plugin: 'pinned-buddy', key: 'pin' } as const, null, {
  shape: 'pin-3',
})
// Bumped to ask the mascot to play an animation.
const playId = atom({ plugin: 'pinned-buddy', key: 'playId' } as const, 0)
// True while a tmux strip above the chat shows the pin; the band then steps aside.
const stripOn = atom({ plugin: 'pinned-buddy', key: 'stripOn' } as const, false)

const TOOL = 'mcp__pinned-buddy__pin'
const FIELDS = ['name', 'version', 'subline', 'link'] as const

// One file per chat holds its pin: ~/.local/state/pinned-buddy/<session id>.json. It is what a
// resumed chat restores, what agent-files reads, and, while the chat is open in tmux, what
// strip/strip.py draws (the mascot frames are dropped when the chat ends).
// panes/<pane id> holds the session id of the chat that last ended in that pane: /clear
// ends the chat and goes on under a new session id with no session.start, so that chat
// takes the pin over at its first reply; a chat that does start in the pane drops it.
type Env = { pane: string; dir: string }
type Saved = Pin & { tmux?: string }
let env: Env | undefined
// The session this process last showed. Picking a chat in /resume (or `claude /resume`)
// switches session inside a running Claude, with no session.start: the first draw after a
// switch restores that chat's pin, strip and tab name (one file read per switch).
let shownSession: string | undefined

async function followSession($: EngineInterface) {
  const id = await $.session.id()
  if (id === shownSession) return
  const switched = shownSession !== undefined
  shownSession = id
  if (!switched) return
  await claimPane($, id)
  const record = await readRecord($, id)
  const { tmux: _, ...saved } = record ?? { mascot: '' }
  const next = record ? (saved as Pin) : null
  await syncStrip($, next, await read($, playId))
  await update($, pin, () => next)
  if (next) void refreshAgentFiles($)
}

// The chat running in a pane claims it: its pin gets the pane (fresh write time) and every other pin naming the pane
// drops it, so readers that take the newest pin per pane show this chat (after a restart or resume, 2026-12-13).
// Only an interactive chat: a -p run started from a chat's shell has that chat's $TMUX_PANE.
async function claimPane($: EngineInterface, id: string) {
  const { pane } = await getEnv($)
  // Awaited: it rewrites this chat's pin file, and run beside syncStrip it could write back the copy without the
  // mascot frames after syncStrip wrote them; the strip then had nothing to draw (Dune, 2026-12-20).
  if (pane) await $.process.run(['python3', '-I', `${$.plugin.root}/bin/pinned-buddy-claim`, id, pane])
}

// $TMUX_PANE and $HOME do not change while the process runs: read once.
async function getEnv($: EngineInterface): Promise<Env> {
  if (!env) {
    const [pane = '', home = ''] = (await $.process.run(['sh', '-c', 'printf "%s %s" "$TMUX_PANE" "$HOME"'])).stdout.split(' ')
    env = { pane, dir: `${home}/.local/state/pinned-buddy` }
  }
  return env
}

async function readRecord($: EngineInterface, id: string): Promise<Saved | null> {
  const { dir } = await getEnv($)
  try {
    const r = JSON.parse(await $.fs.read(`${dir}/${id}.json`))
    if (r.off) return null
    return { mascot: r.mascot, color: r.colorName, name: r.name || undefined, version: r.version || undefined,
             subline: r.subline || undefined, link: r.link || undefined, tmux: r.tmux }
  } catch {
    return null
  }
}

// The pin as saved; with `frames` (the chat is open in tmux) the mascot drawn for the strip.
type Note = { text: string; at: number }

// The messages in the chat's message box, open and closed, kept in its pin file:
// pinned-buddy-note and the strip (✕ closes one, ✉ reopens them) write them there too.
async function readNotes($: EngineInterface, id: string): Promise<{ notes: Note[]; closed: Note[] }> {
  const { dir } = await getEnv($)
  try {
    const record = JSON.parse(await $.fs.read(`${dir}/${id}.json`))
    const list = (v: unknown) => (Array.isArray(v) ? (v as Note[]) : [])
    return { notes: list(record.notes), closed: list(record.closed) }
  } catch {
    return { notes: [], closed: [] }
  }
}

async function writeRecord($: EngineInterface, id: string, current: Pin, tmux: string, frames?: number) {
  const { dir, pane } = await getEnv($)
  const mascot = MASCOTS[current.mascot] ?? MASCOTS[DEFAULT_MASCOT]!
  const color = colorOf(mascot, current.color)
  const drawn = frames === undefined ? {} : {
    cols: W / 2,
    idle: frameLines(mascot, {}, color, STRIP_H),
    anims: Object.fromEntries(
      Object.entries(mascot.anims).map(([name, list]) => [
        name,
        list.map(frame => ({ lines: frameLines(mascot, frame, color, STRIP_H), hold: frame.hold ?? 1 })),
      ]),
    ),
    playId: frames,
  }
  await $.fs.write(
    `${dir}/${id}.json`,
    JSON.stringify({
      tmux,
      name: current.name ?? '',
      version: current.version ?? '',
      subline: current.subline ?? '',
      link: current.link ?? '',
      mascot: current.mascot,
      colorName: current.color ?? '',
      color,
      pane,
      // Open messages and the closed ones ✉ can reopen, as the strip and pinned-buddy-note left them.
      ...(await readNotes($, id)),
      ...drawn,
    }),
  )
}

// Pins from pin-buddy, the old name, move here once: 0.1.3 kept them in
// ~/.local/state/pin-buddy, 0.1.0-0.1.2 in its plugin store file (with the tmux session in
// ~/.cache/pin-buddy).
async function migrate($: EngineInterface) {
  const { dir } = await getEnv($)
  const home = dir.slice(0, -'/.local/state/pinned-buddy'.length)
  const old = `${home}/.local/state/pin-buddy`
  if ((await $.fs.exists(old)) && !(await $.fs.exists(dir))) {
    await $.process.run(['mv', old, dir])
  }
  const store = `${home}/.claude/plugins/store/pin-buddy_pin-buddy-ee90910537a6.json`
  if (await $.fs.exists(store)) {
    let saved: Record<string, Pin> = {}
    try {
      saved = JSON.parse(await $.fs.read(store))
    } catch {}
    for (const [key, value] of Object.entries(saved)) {
      const id = key.startsWith('pin:') ? key.slice(4) : ''
      if (!id || !value || (await $.fs.exists(`${dir}/${id}.json`))) continue
      let tmux = ''
      try {
        tmux = JSON.parse(await $.fs.read(`${home}/.cache/pin-buddy/${id}.json`)).tmux ?? ''
      } catch {}
      await writeRecord($, id, value, tmux)
    }
    await $.process.run(['rm', '-rf', store, `${home}/.cache/pin-buddy`])
  }
}

// What the link row shows: no scheme or www., cut with an ellipsis. A click opens the full URL.
function shortLink(url: string, limit = 28): string {
  const text = url.replace(/^[a-z]+:\/\//i, '').replace(/^www\./, '')
  return text.length <= limit ? text : `${text.slice(0, limit - 1)}…`
}
const pick = <T,>(list: readonly T[]): T => list[Math.floor(Math.random() * list.length)]!

// A name from NAMES that no pin has had: the names in every saved pin, plus names-used, which keeps the ones given
// out after their pin is pruned. One process reads them all.
async function freshName($: EngineInterface, dir: string): Promise<string | undefined> {
  const list = `cat "$1/names-used" 2>/dev/null; grep -ho '"name": *"[^"]*"' "$1"/*.json 2>/dev/null | sed 's/.*"\\([^"]*\\)"$/\\1/'`
  const taken = new Set((await $.process.run(['sh', '-c', list, 'sh', dir])).stdout.split('\n').map(n => n.trim().toLowerCase()))
  const free = NAMES.filter(n => !taken.has(n.toLowerCase()))
  if (!free.length) return undefined
  const name = pick(free)
  await $.process.run(['sh', '-c', 'printf "%s\\n" "$2" >> "$1/names-used"', 'sh', dir, name])
  return name
}

const usage = [
  '/pinned-buddy            pin a random mascot and color to this chat (again: new random pick)',
  '/pinned-buddy [mascot] [color]   choose them yourself',
  '/pinned-buddy off        remove the pin',
  `Mascots: ${Object.keys(MASCOTS).join(', ')}. Colors: ${Object.keys(COLORS).join(', ')}.`,
  'Ask Claude to set the name, version, subline or link.',
].join('\n')

// The pin file is the truth: the mascot wheel in Agent Editor changes it from outside (pinned-buddy-pin), and the
// pin held here would write the old fields back at the next save. Every save writes the file first, so the file
// is never behind this copy. Read before each save; one file read.
async function adopt($: EngineInterface): Promise<Pin | null> {
  const current = await read($, pin)
  const disk = current && (await readRecord($, await $.session.id()))
  if (!current || !disk) return current
  const next: Pin = { ...current, mascot: disk.mascot || current.mascot, color: disk.color || current.color,
                      name: disk.name, version: disk.version, subline: disk.subline, link: disk.link }
  if ((['mascot', 'color', ...FIELDS] as const).every(f => next[f] === current[f])) return current
  await update($, pin, () => next)
  return next
}

async function savePin($: EngineInterface, next: Pin | null, index = true) {
  if (next) {
    await update($, playId, n => n + 1)
  } else {
    const { dir } = await getEnv($)
    await $.process.run(['rm', '-f', `${dir}/${await $.session.id()}.json`])
  }
  // The strip first, then the pin the band reads: in tmux the band never draws.
  await syncStrip($, next, await read($, playId))
  await update($, pin, () => next)
  if (index) void refreshAgentFiles($)
}

// Updates the agent-files index (reads only what chats logged since its last run), so
// the VS Code "Agent Files" view shows a named agent's new files. Absent tool: no-op.
async function refreshAgentFiles($: EngineInterface) {
  try {
    await $.process.run(['sh', '-c', 'command -v agent-files >/dev/null && agent-files index --quiet'])
  } catch {}
}

// Shows the pin in a tmux pane split above the chat's pane. This writes the pin
// with the mascot already drawn (idle and every animation frame) for
// strip/strip.py to print, and signals the strip to reread it; the strip ends
// itself when the chat's pane closes. A null pin closes it. Outside tmux this
// does nothing and the band above the prompt stays.
async function syncStrip($: EngineInterface, current: Pin | null, play: number) {
  const { pane: chat, dir } = await getEnv($)
  const id = await $.session.id()
  const file = `${dir}/${id}.json`
  if (chat === '') {
    if (current) await writeRecord($, id, current, '')
    await update($, stripOn, () => false)
    return
  }
  // @pin-buddy-for marks a strip opened under the old name.
  const listed = await $.process.run(['tmux', 'list-panes', '-t', chat, '-F', '#{pane_id} #{@pinned-buddy-for}#{@pin-buddy-for} #{pane_start_command}'])
  let existing = listed.stdout
    .split('\n')
    .map(line => line.split(' '))
    .find(([, owner]) => owner === chat)?.[0]
  // A strip started on another file (an older version, or the chat before a /clear) is
  // replaced: it rereads only the file it was started with.
  if (existing && current && !listed.stdout.split('\n').find(l => l.startsWith(`${existing} `))!.includes(file)) {
    await $.process.run(['tmux', 'kill-pane', '-t', existing])
    existing = undefined
  }

  if (current === null) {
    // A -p run started from a chat's shell has that chat's TMUX_PANE: the pane's strip and
    // @chat belong to the chat, not to this run, and stay (2026-11-13: each such run's end
    // closed the parent chat's strip).
    const owner = (await $.process.run(['tmux', 'display', '-p', '-t', chat, '#{@chat}'])).stdout.trim()
    const foreign = existing && !listed.stdout.split('\n').find(l => l.startsWith(`${existing} `))!.includes(file)
    if (foreign || (owner && owner !== id)) {
      await update($, stripOn, () => false)
      return
    }
    // The chat ended or was unpinned: its window no longer names it for agent-files.
    await $.process.run(['tmux', 'set', '-w', '-u', '-t', chat, '@chat'])
    if (existing) {
      await $.process.run(['tmux', 'kill-pane', '-t', existing])
      for (const option of ['pane-border-style', 'pane-active-border-style', 'pane-border-indicators', 'pane-border-status']) {
        await $.process.run(['tmux', 'set', '-w', '-u', '-t', chat, option])
      }
    }
    await update($, stripOn, () => false)
    return
  }

  // The tmux session is the VS Code tab's name: the agent-files sidebar follows the active tab by it.
  const tmuxSession = (await $.process.run(['tmux', 'display', '-p', '-t', chat, '#S'])).stdout.trim()
  await writeRecord($, id, current, tmuxSession, play)
  // The chat's id on its tmux window (both panes): the agent-files focus hook reports it, so the
  // sidebar finds this chat's agent by id, whatever the tab is named after a restart or restore.
  await $.process.run(['tmux', 'set', '-w', '-t', chat, '@chat', id])
  if (existing) {
    const pid = await $.process.run(['tmux', 'display', '-p', '-t', existing, '#{pane_pid}'])
    if (pid.stdout.trim() !== '') await $.process.run(['kill', '-USR1', pid.stdout.trim()])
  } else {
    const made = await $.process.run([
      'tmux', 'split-window', '-b', '-v', '-d', '-l', '4', '-t', chat, '-P', '-F', '#{pane_id}',
      'python3', `${$.plugin.root}/strip/strip.py`, file, chat,
    ])
    const strip = made.stdout.trim()
    if (made.exitCode !== 0 || strip === '') {
      await update($, stripOn, () => false)
      return
    }
    await $.process.run(['tmux', 'set', '-p', '-t', strip, '@pinned-buddy-for', chat])
    await $.process.run(['tmux', 'set', '-p', '-t', strip, '@name', 'pinned-buddy'])
    // The row tmux draws between the strip and the chat is drawn hidden (no line, no arrow).
    // pane-border-status off: a config with `pane-border-status top` adds a blank title row
    // above the strip; the strip is resized after, or it keeps that row.
    for (const [option, value] of [
      ['pane-border-style', 'hidden'],
      ['pane-active-border-style', 'hidden'],
      ['pane-border-indicators', 'off'],
      ['pane-border-status', 'off'],
    ]) {
      await $.process.run(['tmux', 'set', '-w', '-t', chat, option!, value!])
    }
    await $.process.run(['tmux', 'resize-pane', '-t', strip, '-y', '4'])
  }
  await update($, stripOn, () => true)
}

// The update notice ("Pinned-buddy updated to X. Run /reload-plugins…", id plugin-update) asks the user to
// reload. A reload with new code runs session.start again (a reload with unchanged code does not), and every
// reply ends with turn.complete: when this chat runs version X or newer, the notice turns done by itself, so the
// user does not have to say they reloaded (Erik, 2026-11-28). Cost per call: one read of the chat's pin file.
async function settleUpdateNote($: EngineInterface) {
  const id = await $.session.id()
  const { notes } = await readNotes($, id)
  const note = (notes as (Note & { id?: string; status?: string })[]).find(n => n.id === 'plugin-update' && n.status !== 'done')
  const want = note && /updated to (\d+\.\d+\.\d+)/.exec(note.text)?.[1]
  if (!want) return
  let running = ''
  try {
    running = JSON.parse(await $.fs.read(`${$.plugin.root}/.claude-plugin/plugin.json`)).version ?? ''
  } catch {
    return
  }
  const [a, b] = [running, want].map(v => v.split('.').map(Number))
  if (a!.length !== 3 || a!.some(Number.isNaN)) return
  const atLeast = a![0] !== b![0] ? a![0]! > b![0]! : a![1] !== b![1] ? a![1]! > b![1]! : a![2]! >= b![2]!
  if (!atLeast) return
  await $.process.run([`${$.plugin.root}/bin/pinned-buddy-note`, '--session', id, '--id', 'plugin-update',
                       '--status', 'done', `Pinned-buddy ${running} is running in this chat.`])
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'pinned-buddy',
      description: 'Pin a random mascot to this chat; ask Claude to name it',
    })
    await $.tool.register({
      name: 'pin',
      description:
        'Sets the pinned header shown at the top of this chat (pinned-buddy): `name` is the bold title, ' +
        '`version` is shown dim after it (e.g. "v1.1"), `subline` is the second row: a few plain words ' +
        'naming what this chat builds or works on, short enough to read at a glance (e.g. ' +
        '"pinned-buddy + agent-files builder"), `link` the third ' +
        '(a URL the user can click), `color` and `mascot` restyle the pin. `note` puts a short ' +
        'message in the box beside the pin, for something the user should see even if they missed ' +
        'it in the chat (a result, a warning, a question waiting); they close it with its ✕. A note ' +
        'can carry `note_status` (e.g. "fixing…", later "fixed" or "not fixed"; "waiting on you" when ' +
        'the user has to do something, changed to "done" once they say it is done or you have ' +
        'checked it yourself) and `note_buttons` ' +
        '([{label, open: URL or path} or {label, run: shell command}]); give it a `note_id` to update ' +
        'it later (status, buttons, text), which brings it back into the box. ' +
        'Pass only the fields to ' +
        'change; an empty string clears a text field. ' +
        'Creates the pin with a random mascot and color when the chat has none. Use it when the user ' +
        'asks to name this chat or session, give it a subline, version or link. When the user asks ' +
        'to highlight or show your files, run `agent-files flash [path...]` in the shell (no path: all ' +
        'of them): the Agent Files sidebar opens the folders above them and marks them for 2 minutes. ' +
        'For a reminder later, run `pinned-buddy-note --in 3m --id ID "text"` (90, 90s, 3m, 1h), not ' +
        '`sleep`: WSL\'s sleep runs about 8% slow. A gold ♛ before the name marks a project\'s main session; only ' +
        'on the user\'s word: `agent-project main <project> [--pane <pane|session>]` gives it, `agent-project end <project>` ' +
        'takes it away (ends that project).',
      inputSchema: {
        type: 'object',
        properties: {
          name: { type: 'string' },
          version: { type: 'string' },
          subline: { type: 'string' },
          link: { type: 'string' },
          color: { type: 'string', enum: Object.keys(COLORS) },
          mascot: { type: 'string', enum: Object.keys(MASCOTS) },
          note: { type: 'string' },
          note_id: { type: 'string' },
          note_status: { type: 'string' },
          note_buttons: {
            type: 'array',
            items: {
              type: 'object',
              properties: { label: { type: 'string' }, open: { type: 'string' }, run: { type: 'string' } },
              required: ['label'],
            },
          },
        },
      },
      isDeferred: false,
    })
    const { pane, dir } = await getEnv($)
    await migrate($)
    // Handovers of panes that closed, and of this one, are dropped.
    const handovers = (await $.fs.exists(`${dir}/panes`)) ? await $.fs.list(`${dir}/panes`) : []
    if (handovers.length) {
      const live = new Set((await $.process.run(['tmux', 'list-panes', '-a', '-F', '#{pane_id}'])).stdout.split('\n'))
      const stale = handovers.map(h => h.name).filter(p => p === pane || !live.has(p))
      if (stale.length) await $.process.run(['rm', '-f', ...stale.map(p => `${dir}/panes/${p}`)])
    }
    if (e.isInteractive) await claimPane($, await $.session.id())
    const record = await readRecord($, await $.session.id())
    if (record) {
      const { tmux: _, ...saved } = record
      await syncStrip($, saved, await read($, playId))
      await update($, pin, () => saved)
    } else if (e.isInteractive && !(await read($, pin)) && !(await $.fs.exists(`${dir}/${await $.session.id()}.json`))) {
      // Every chat a person starts gets a pin: a random mascot, color and a character name no pin has had, v1.0
      // (Erik, 2026-11-25 and 11-27). A -p run or the SDK gets none, nor a chat turned off (its file says off).
      // Not awaited: the chat starts without waiting on tmux. No index run: the chat has no files yet.
      void freshName($, dir).then(name => savePin($, { mascot: pick(RANDOM_MASCOTS), color: pick(Object.keys(COLORS)),
                                                       version: 'v1.0', ...(name ? { name } : {}) }, false))
      void $.process.run(['sh', `${$.plugin.root}/bin/pinned-buddy-prune`])
    }
    void settleUpdateNote($).catch(() => {})

    return next(e)
  })

  on('command.run', { command: 'pinned-buddy' }, async ($, e) => {
    const words = e.args.trim().toLowerCase().split(/\s+/).filter(Boolean)

    if (words[0] === 'help') {
      return { text: usage }
    }
    if (words[0] === 'off') {
      await savePin($, null)
      // Kept off: a resume or reload does not pin it again (readRecord reads no pin in it).
      await $.fs.write(`${(await getEnv($)).dir}/${await $.session.id()}.json`, '{"off":true}')

      return { text: 'Pin removed for this chat.' }
    }

    const current = await read($, pin)
    const mascot = words.find(w => w in MASCOTS) ?? pick(RANDOM_MASCOTS.filter(m => m !== current?.mascot))
    const color = words.find(w => w in COLORS) ?? pick(Object.keys(COLORS).filter(c => c !== current?.color))
    await savePin($, { ...current, mascot, color })

    return { text: `Pinned ${mascot} (${color}). Ask Claude to name it, or /pinned-buddy help.` }
  })

  on('tool.call', { tool: TOOL }, async ($, e) => {
    const input = e as unknown as Partial<Record<(typeof FIELDS)[number], unknown>>
    const current = (await adopt($)) ?? {
      mascot: pick(RANDOM_MASCOTS),
      color: pick(Object.keys(COLORS)),
    }
    const changed: Pin = { ...current }
    for (const field of FIELDS) {
      const value = input[field]
      if (typeof value === 'string') changed[field] = value.trim() || undefined
    }
    const style = e as unknown as { color?: unknown; mascot?: unknown }
    if (typeof style.color === 'string' && style.color in COLORS) changed.color = style.color
    if (typeof style.mascot === 'string' && style.mascot in MASCOTS) changed.mascot = style.mascot
    await savePin($, changed)
    // A note joins the messages waiting in the box, through the same command scripts use,
    // which also redraws the strip.
    const n = e as unknown as { note?: unknown; note_id?: unknown; note_status?: unknown; note_buttons?: unknown }
    const text = typeof n.note === 'string' ? n.note.trim() : ''
    if (text || typeof n.note_id === 'string') {
      const args = ['--session', await $.session.id()]
      if (typeof n.note_id === 'string') args.push('--id', n.note_id)
      if (typeof n.note_status === 'string') args.push('--status', n.note_status)
      for (const b of Array.isArray(n.note_buttons) ? (n.note_buttons as { label?: string; open?: string; run?: string }[]) : []) {
        if (b.label && b.run) args.push('--run', `${b.label}=${b.run}`)
        else if (b.label && b.open) args.push('--button', `${b.label}=${b.open}`)
      }
      await $.process.run([`${$.plugin.root}/bin/pinned-buddy-note`, ...args, ...(text ? [text] : [])])
    }

    const shown = FIELDS.filter(f => changed[f]).map(f => `${f}: ${changed[f]}`)
    return { result: `Pin updated (${changed.mascot}, ${changed.color}). ${shown.join('; ') || 'No text set.'}` }
  })

  on('turn.complete', async ($, e, next) => {
    let current = await adopt($)
    const { pane, dir } = await getEnv($)
    if (!current && pane && (await $.fs.exists(`${dir}/panes/${pane}`))) {
      const left = await readRecord($, (await $.fs.read(`${dir}/panes/${pane}`)).trim())
      await $.process.run(['rm', '-f', `${dir}/panes/${pane}`])
      if (left) {
        const { tmux: _, ...taken } = left
        current = taken
        await savePin($, current)
      }
    }
    if (current?.name) void refreshAgentFiles($)
    void settleUpdateNote($).catch(() => {})

    return next(e)
  })

  on('session.end', async ($, e, next) => {
    const current = await adopt($)
    if (current) {
      // The record keeps the pin without the mascot frames, which only the open strip reads.
      const { pane, dir } = await getEnv($)
      const id = await $.session.id()
      await writeRecord($, id, current, (await readRecord($, id))?.tmux ?? '')
      if (pane) await $.fs.write(`${dir}/panes/${pane}`, id)
    }
    await syncStrip($, null, 0)
    // The Agent Sessions view's open dot clears once this process is gone: an index run 3 s
    // later, detached so it outlives the chat, not at the next reply of some other chat.
    if (current) {
      try {
        await $.process.run(['sh', '-c', 'command -v agent-files >/dev/null && (setsid sh -c "sleep 3; agent-files index --quiet" >/dev/null 2>&1 &)'])
      } catch {}
    }

    return next(e)
  })

  // No Claude Code logo when a chat starts: the strip above names the agent with its own mascot (Erik, 2026-11-25).
  // An empty Box leaves no blank row; the engine still adds its one dim line when there is a warning to show.
  on('ui.render', { component: 'Welcome' }, ($, e) => $.ui.resolve(e).Box({}))

  // No "(shift+tab to cycle)" in the hint line under the prompt (Erik, 2026-11-25). The mode's label before it
  // ("⏵⏵ auto mode on ·") is the engine's own and no hook reaches it, so it stays, with its dot when nothing follows.
  on('ui.render', { component: 'PromptHint' }, ($, e, next) =>
    next({ ...e, props: { ...e.props, hint: e.props.hint.replace(/\(shift\+tab to cycle\)(?: · )?/, '') } }))

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    await followSession($)
    const current = await read($, pin)

    if (e.props.hasSurvey || current === null || e.props.maxRows < H / 2 || (await read($, stripOn))) {
      return next(e)
    }

    const elements = $.ui.resolve(e)
    const { Box, Text } = elements
    // The terminal and desktop draw a Client; other surfaces get a still mascot.
    const Client = 'Client' in elements ? elements.Client : undefined
    const name = current.mascot in MASCOTS ? current.mascot : DEFAULT_MASCOT
    const color = colorOf(MASCOTS[name]!, current.color)
    const mascotView = Client ? (
      <Client
        key="pinned-buddy-mascot"
        module="./mascot.tsx"
        props={{ mascot: name, playId: await read($, playId), ...(current.color ? { color: current.color } : {}) }}
        width={W / 2}
        height={H / 2}
      />
    ) : (
      <Box flexDirection="column">
        {toRuns(paint(MASCOTS[name]!, {}, color)).map(runs => (
          <Text>
            {runs.map(run => (
              <Text color={run.color} backgroundColor={run.bg}>
                {run.glyph}
              </Text>
            ))}
          </Text>
        ))}
      </Box>
    )

    return (
      <Box flexDirection="row">
        <Box width={W / 2 + 1}>{mascotView}</Box>
        {/* Laid out like the Claude Code header: bold name and dim version, subline, dim link. */}
        <Box flexDirection="column" marginLeft={1}>
          <Text wrap="truncate-end">
            <Text bold color={color}>
              {current.name ?? ''}
            </Text>
            {current.version ? <Text dimColor> {current.version}</Text> : ''}
          </Text>
          <Text wrap="truncate-end">{current.subline ?? ''}</Text>
          <Text dimColor wrap="truncate-end">
            {shortLink(current.link ?? '')}
          </Text>
        </Box>
      </Box>
    )
  })
}
