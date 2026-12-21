import type { Register } from 'claude-code'

// Draws the spoken line agent-voice reads aloud (the last "VOICE: ..." line of a reply) in a thin outline
// of the agent's pinned-buddy mascot color, the text in a darker (light themes) or lighter (dark themes)
// shade of the same color, pushed until it reads clearly on that background.
//
// Background: "box_theme" in ~/.config/agent-voice/voices.json ("light" | "dark" | "auto"). "auto" follows the
// Claude Code theme setting, which is wrong when the terminal's own colors differ (Agent Editor's light
// theme under Claude's "dark" theme), hence the override.
const VOICE = /^[ \t]*[*_]*VOICE:[*_]*[ \t]*(.+)$/m
const BACKGROUND = { light: '#f4efe6', dark: '#1e1e1e' }
const MIN_CONTRAST = 7.5          // text vs background (WCAG AAA is 7; thin terminal text needs the margin)

function rgb(hex: string): number[] {
  const n = parseInt(hex.replace('#', ''), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function hex(c: number[]): string {
  return '#' + c.map(v => Math.round(v).toString(16).padStart(2, '0')).join('')
}

function luminance(color: string): number {
  const [r, g, b] = rgb(color).map(v => {
    const s = v / 255
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(a: string, b: string): number {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p)
  return (x + 0.05) / (y + 0.05)
}

// The mascot color moved toward black (light background) or white (dark) until it reaches `target` contrast.
function readable(color: string, bg: string, target: number): string {
  const towards = luminance(bg) > 0.5 ? 0 : 255
  const base = rgb(color)
  for (let t = 0; t <= 1; t += 0.05) {
    const c = hex(base.map(v => v + (towards - v) * t))
    if (contrast(c, bg) >= target) return c
  }
  return towards ? '#ffffff' : '#000000'
}

// A short message that only asks to hear the last line again ("repeat", "can you repeat it?"): agent-voice decides
// and replays the stored clip; the message is dropped (no model turn) and the box emptied. Claude Code still draws
// one "Prompt dropped by a hook: <reason>" row, which no plugin hook can redraw, so the reason is kept short.
const REPEAT_NOTE = '↻ replayed the last line'

export const register: Register = on => {
  let color: string | undefined
  let theme: 'light' | 'dark' | undefined

  on('prompt.submit', async ($, e, next) => {
    if (e.command || e.isMeta || e.text.split(/\s+/).length > 7) return next(e)
    const home = await $.env.get('HOME')
    const r = await $.process.run([`${home}/.local/bin/agent-voice`, 'repeat-if', await $.session.id(), e.text])
    if (r.exitCode !== 0) return next(e)
    // The engine puts a dropped prompt back in the box; empty it once that has happened.
    void $.clock.sleep(150).then(() => $.prompt.fill({ text: '', mode: 'replace' })).catch(() => undefined)
    return { drop: REPEAT_NOTE }
  })

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    const text = e.props.text
    const matches = [...text.matchAll(new RegExp(VOICE.source, 'gm'))]
    if (!matches.length || e.props.isSummary) return next(e)
    const last = matches[matches.length - 1]
    const spoken = last[1].trim()
    const rest = (text.slice(0, last.index) + text.slice(last.index! + last[0].length)).replace(/\n{3,}/g, '\n\n').trimEnd()
    // "VOICE: -" means nothing to speak: no box, only the rest of the reply, or nothing at all (the user, 2026-12-21).
    if (/^[-–—\s]*$/.test(spoken)) {
      if (!rest) return $.ui.resolve(e).Box({})
      return next({ ...e, props: { ...e.props, text: rest } })
    }

    const home = await $.env.get('HOME')
    if (color === undefined) {
      try {
        const pin = JSON.parse(String(await $.fs.read(`${home}/.local/state/pinned-buddy/${await $.session.id()}.json`)))
        if (typeof pin.color === 'string') color = pin.color
      } catch {
        // not pinned yet: grey until it is
      }
    }
    if (theme === undefined) {
      let pick = 'auto'
      try {
        pick = JSON.parse(String(await $.fs.read(`${home}/.config/agent-voice/voices.json`))).box_theme ?? 'auto'
      } catch {
        // no agent-voice config: auto
      }
      if (pick === 'auto') {
        const row = (await $.config.list()).find(r => r.key === 'theme')
        pick = String(row?.value ?? 'dark').includes('light') ? 'light' : 'dark'
      }
      theme = pick === 'light' ? 'light' : 'dark'
    }

    const bg = BACKGROUND[theme]
    const mascot = color ?? '#808080'
    const ink = readable(mascot, bg, MIN_CONTRAST)
    const line = readable(mascot, bg, 2.2)      // the outline only needs to be visible, not read
    const { Box, Text } = $.ui.resolve(e)
    const body = rest ? await next({ ...e, props: { ...e.props, text: rest } }) : null
    return (
      <Box flexDirection="column">
        {body}
        <Box borderStyle="single" borderColor={line} paddingX={1} marginTop={rest ? 1 : 0}>
          <Text color={ink}>{spoken}</Text>
        </Box>
      </Box>
    )
  })
}
