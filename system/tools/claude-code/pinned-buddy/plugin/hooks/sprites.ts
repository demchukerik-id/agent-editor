// Pixel canvas in quarter-block pixels: one terminal cell holds 2x2 of them,
// as Clawd is drawn. 22 wide, 6 tall, so the mascot is 11 columns by 3 rows.
// Each sprite is centered; its eyes and extras are in sprite coordinates.
export const W = 22
export const H = 6
// The tmux strip's canvas: one row taller, every mascot's first lit pixel row on its second row, so each
// has the same one-pixel gap above it (Erik, 2026-11-25).
export const STRIP_H = 8
export const TICK_MS = 80

type Eyes = 'open' | 'closed' | 'left' | 'right' | 'none'
export type Frame = {
  dx?: number
  dy?: number
  eyes?: Eyes
  rows?: Record<number, string>
  extra?: [number, number, string][]
  hold?: number
}
// Sprite letters: b body, d darker body, l lighter body, k ink, w stem tan (fixed, any color).
export type Mascot = {
  color: string
  rows: string[]
  eyes: [number, number][]
  anims: Record<string, Frame[]>
}

export const COLORS: Record<string, string> = {
  olive: '#7A7F3A',
  straw: '#C8B06A',
  cherry: '#B04A5A',
  heather: '#9A88A8',
  steel: '#6E86A0',
  rose: '#C08A8A',
  sage: '#7FA08A',
  plum: '#7E4A6E',
  amber: '#C98E3A',
}

const BLACK = 'rgb(0,0,0)'
const GREY = 'rgb(160,160,160)'

export const MASCOTS: Record<string, Mascot> = {
  morel: {
    color: 'olive',
    rows: [
      '....dd....',
      '...dbbd...',
      '..bbdbbb..',
      '.dbbbbbbd.',
      'ddbbbbbbdd',
      '...bbbb...',
    ],
    eyes: [[3, 3], [6, 3]],
    anims: {
      grumble: [
        { eyes: 'left', hold: 3 },
        { eyes: 'right', hold: 3 },
        { eyes: 'closed', hold: 2 },
        { eyes: 'closed', dy: 1, hold: 3 },
        { eyes: 'open', hold: 2 },
      ],
      crumb: [
        { eyes: 'right', extra: [[10, 3, 'd']], hold: 2 },
        { eyes: 'right', extra: [[10, 4, 'd']] },
        { eyes: 'right', extra: [[10, 5, 'd']], hold: 3 },
        { eyes: 'closed', hold: 2 },
        { eyes: 'open' },
      ],
      doze: [
        { eyes: 'closed', hold: 3 },
        { eyes: 'closed', dy: 1, extra: [[11, 2, 'z']], hold: 3 },
        { eyes: 'closed', dy: 1, extra: [[12, 1, 'z'], [13, 0, 'z']], hold: 3 },
        { eyes: 'closed', dy: 1, extra: [[13, 0, 'z']], hold: 3 },
        { eyes: 'open', dy: 0, hold: 2 },
        { eyes: 'left' },
        { eyes: 'open' },
      ],
    },
  },
  inkcap: {
    color: 'steel',
    rows: [
      '.....bbbb.....',
      '...bbbbbbbb...',
      '.bbbbbbbbbbbb.',
      'bbbbbbbbbbbbbb',
      'k.k.k.ll.k.k.k',
      '......ll......',
    ],
    eyes: [[5, 2], [8, 2]],
    anims: {
      drip: [
        { eyes: 'right', hold: 2 },
        { eyes: 'right', rows: { 4: 'k.k.k.ll.k.k..' }, extra: [[13, 5, 'k']], hold: 2 },
        { eyes: 'closed', rows: { 4: 'k.k.k.ll.k.k..' }, extra: [[12, 5, 'k'], [14, 5, 'k']], hold: 2 },
        { eyes: 'open', rows: { 4: 'k.k.k.ll.k.k..' }, hold: 2 },
        { eyes: 'open' },
      ],
      melt: [
        { eyes: 'closed', dy: 1, extra: [[-1, 5, 'k'], [14, 5, 'k']], hold: 2 },
        { eyes: 'closed', dy: 2, extra: [[-2, 5, 'k'], [-1, 5, 'k'], [14, 5, 'k'], [15, 5, 'k']], hold: 4 },
        { eyes: 'open', dy: 2, extra: [[-2, 5, 'k'], [-1, 5, 'k'], [14, 5, 'k'], [15, 5, 'k']], hold: 2 },
        { eyes: 'open', dy: 1, extra: [[-1, 5, 'k'], [14, 5, 'k']], hold: 2 },
        { eyes: 'open' },
      ],
      shiver: [
        { dx: -1, eyes: 'closed' },
        { dx: 1, eyes: 'closed' },
        { dx: -1, eyes: 'closed' },
        { dx: 1, eyes: 'closed' },
        { dx: 0, eyes: 'open', hold: 2 },
        { eyes: 'left' },
        { eyes: 'right' },
        { eyes: 'open' },
      ],
      spill: [
        { eyes: 'right', extra: [[5, 5, 'k'], [8, 5, 'k']], hold: 2 },
        { eyes: 'closed', extra: [[3, 5, 'k'], [4, 5, 'k'], [5, 5, 'k'], [8, 5, 'k'], [9, 5, 'k'], [10, 5, 'k']], hold: 2 },
        { eyes: 'left', extra: [[3, 5, 'k'], [4, 5, 'k'], [5, 5, 'k'], [8, 5, 'k'], [9, 5, 'k'], [10, 5, 'k']], hold: 3 },
        { eyes: 'open', extra: [[4, 5, 'k'], [9, 5, 'k']], hold: 2 },
        { eyes: 'open' },
      ],
    },
  },
  puff: {
    color: 'heather',
    rows: [
      '....bbbbbb....',
      '.bbbbbbbbdbbb.',
      'bbbbbbbbbbbbbb',
      'bbbbbbbbbbbbbb',
      '.bbbbbbbbbbbb.',
      '....bbbbbb....',
    ],
    eyes: [[5, 3], [8, 3]],
    anims: {
      sneeze: [
        { eyes: 'closed', hold: 2 },
        { eyes: 'closed', dy: 1, hold: 2 },
        { eyes: 'closed', extra: [[-2, 2, 'd'], [15, 2, 'd'], [-3, 3, 'd'], [16, 3, 'd']], hold: 2 },
        { eyes: 'open', extra: [[-3, 1, 'd'], [16, 1, 'd'], [-2, 0, 'd'], [15, 0, 'd']], hold: 2 },
        { eyes: 'open', extra: [[-4, 0, 'd'], [17, 0, 'd']], hold: 2 },
        { eyes: 'open' },
      ],
      bounce: [
        { dy: 1, eyes: 'closed' },
        { dy: 0, eyes: 'open' },
        { dy: 1, eyes: 'closed' },
        { dy: 0, eyes: 'open' },
        { dy: 1, eyes: 'closed' },
        { dy: 0, eyes: 'open', hold: 2 },
      ],
      roll: [
        { dx: -1, eyes: 'left' },
        { dx: -3, eyes: 'left', hold: 2 },
        { dx: -1, eyes: 'open' },
        { dx: 0, eyes: 'right' },
        { dx: 1, eyes: 'right' },
        { dx: 3, eyes: 'right', hold: 2 },
        { dx: 1, eyes: 'open' },
        { dx: 0, eyes: 'open' },
      ],
    },
  },
  chanty: {
    color: 'straw',
    rows: [
      '.bbb...bbb...bbb.',
      'bbbbbbbbbbbbbbbbb',
      '...bbbbbbbbbbb...',
      '.....bbbbbbb.....',
      '.......bbb.......',
      '........b........',
    ],
    eyes: [[7, 2], [9, 2]],
    anims: {
      wave: [
        { rows: { 0: '..b...bbbbb...b..' } },
        { rows: { 0: '.bbb...bbb...bbb.' } },
        { rows: { 0: '..b...bbbbb...b..' } },
        { rows: { 0: '.bbb...bbb...bbb.' } },
        { rows: { 0: '..b...bbbbb...b..' }, eyes: 'closed' },
        { eyes: 'open', hold: 2 },
      ],
      spin: [
        { eyes: 'left', hold: 2 },
        {
          eyes: 'none',
          rows: {
            0: '.....bb.b.bb.....',
            1: '....bbbbbbbbb....',
            2: '.....bbbbbbb.....',
            3: '......bbbbb......',
          },
          hold: 2,
        },
        { eyes: 'right', hold: 2 },
        { eyes: 'open' },
      ],
      nod: [
        { dy: 1, eyes: 'closed', extra: [[-2, 0, 'b'], [18, 0, 'b']], hold: 2 },
        { dy: 0, eyes: 'open' },
        { dy: 1, eyes: 'closed', extra: [[-3, 1, 'b'], [19, 1, 'b']], hold: 2 },
        { dy: 0, eyes: 'open', hold: 2 },
      ],
    },
  },
  enoki: {
    color: 'steel',
    // A cluster: the tall middle cap has the face, smaller caps sit lower on
    // thin stems that lean in and meet at the base.
    rows: [
      '......bbbbbb......',
      '.bbb..bbbbbb..bbb.',
      '..w.....ww.....w..',
      '...wbb..ww..bbw...',
      '....w.w.ww.w.w....',
      '.....wwwwwwww.....',
    ],
    eyes: [[7, 1], [10, 1]],
    anims: {
      sway: [
        { dx: -2, eyes: 'left' },
        { dx: 0, eyes: 'open' },
        { dx: 2, eyes: 'right' },
        { dx: 0, eyes: 'open' },
        { dx: -2, eyes: 'left' },
        { dx: 0, eyes: 'open', hold: 2 },
      ],
      spores: [
        { eyes: 'closed', hold: 2 },
        { eyes: 'open', extra: [[2, 0, 'w'], [15, 0, 'w']], hold: 2 },
        { eyes: 'open', extra: [[1, 0, 'w'], [16, 0, 'w'], [4, 0, 'w']], hold: 2 },
        { eyes: 'right', extra: [[0, 0, 'w'], [17, 0, 'w']], hold: 2 },
        { eyes: 'open' },
      ],
      reach: [
        { rows: { 0: '.bbb..bbbbbb..bbb.', 1: '..w...bbbbbb...w..' }, eyes: 'closed', hold: 2 },
        { rows: { 0: '.bbb..bbbbbb..bbb.', 1: '..w...bbbbbb...w..' }, eyes: 'open', hold: 2 },
        { eyes: 'open', hold: 2 },
      ],
      wave: [
        { rows: { 0: '.bbb..bbbbbb......', 1: '..w...bbbbbb..bbb.' }, eyes: 'left', hold: 2 },
        { eyes: 'open' },
        { rows: { 0: '......bbbbbb..bbb.', 1: '.bbb..bbbbbb...w..' }, eyes: 'right', hold: 2 },
        { eyes: 'open' },
        { rows: { 0: '.bbb..bbbbbb......', 1: '..w...bbbbbb..bbb.' }, eyes: 'left' },
        { eyes: 'open', hold: 2 },
      ],
    },
  },
  deathcap: {
    color: 'olive',
    rows: [
      '...bbbbbb...',
      '.bbbbbbbbbb.',
      'bbbbbbbbbbbb',
      '....wwww....',
      '..wwwwwwww..',
      '...wwwwww...',
    ],
    eyes: [[4, 1], [7, 1]],
    anims: {
      wobble: [
        { dx: -1, eyes: 'closed' },
        { dx: 1, eyes: 'closed' },
        { dx: -1, eyes: 'closed' },
        { dx: 0, eyes: 'open', hold: 2 },
      ],
      hide: [
        { dy: 1, eyes: 'closed', hold: 2 },
        { dy: 2, eyes: 'closed', hold: 3 },
        { dy: 1, eyes: 'open', hold: 2 },
        { dy: 0, eyes: 'left' },
        { dy: 0, eyes: 'open' },
      ],
      look: [
        { eyes: 'left', hold: 3 },
        { eyes: 'right', hold: 3 },
        { eyes: 'closed' },
        { eyes: 'open', hold: 2 },
      ],
    },
  },
  parasol: {
    color: 'straw',
    rows: [
      '..bbbdbbbbbdbb..',
      'bbbbbbbbbbbbbbbb',
      '.....wwwwww.....',
      '....wwwwwwww....',
      '......wwww......',
      '......wwww......',
    ],
    eyes: [[6, 2], [9, 2]],
    anims: {
      twirl: [
        { rows: { 0: '..bdbbbbbdbbbb..' } },
        { rows: { 0: '..bbbbbdbbbbdb..' }, eyes: 'right' },
        { rows: { 0: '..bbdbbbbbdbbb..' } },
        { rows: { 0: '..bbbbdbbbbbdb..' }, eyes: 'left' },
        { eyes: 'open', hold: 2 },
      ],
      duck: [
        { dy: 1, eyes: 'closed', hold: 2 },
        { dy: 2, eyes: 'closed', hold: 2 },
        { dy: 1, eyes: 'open' },
        { dy: 0, eyes: 'open', hold: 2 },
      ],
      tip: [
        { rows: { 0: '....bbbdbbbbdbb.', 1: '..bbbbbbbbbbbbbb' }, eyes: 'right', hold: 3 },
        { eyes: 'open' },
        { rows: { 0: '.bbdbbbbdbbb....', 1: 'bbbbbbbbbbbbbb..' }, eyes: 'left', hold: 3 },
        { eyes: 'open', hold: 2 },
      ],
    },
  },
  chicken: {
    color: 'straw',
    // Three lens-shaped shelves (light top, darker underside tapering in), stacked
    // with a slight wobble. The thin back shelf keeps it low and wide.
    rows: [
      '....................',
      '......bbbbbbbbbbbb..',
      '..bbbbbbbbbbbbbbbbbb',
      '..ddddbbbbbbbbdddd..',
      'bbbbbbbbbbbbbbbbbb..',
      '..dddddddddddddd....',
    ],
    eyes: [[8, 2], [11, 2]],
    anims: {
      stack: [
        { rows: { 1: '....bbbbbbbbbbbb....' } },
        { rows: { 1: '..bbbbbbbbbbbb......' }, eyes: 'closed' },
        { rows: { 1: '....bbbbbbbbbbbb....' } },
        { eyes: 'open', hold: 2 },
      ],
      blink: [
        { eyes: 'closed' },
        { eyes: 'open', hold: 2 },
        { eyes: 'closed' },
        { eyes: 'open', hold: 2 },
      ],
      grow: [
        { dy: 2, eyes: 'closed', hold: 2 },
        { dy: 1, eyes: 'closed' },
        { dy: 0, eyes: 'open', hold: 2 },
        { eyes: 'left' },
        { eyes: 'open' },
      ],
      spores: [
        { extra: [[9, 0, 'z']] },
        { eyes: 'closed', extra: [[8, 0, 'z'], [13, 0, 'z']] },
        { eyes: 'closed', extra: [[7, 0, 'z'], [12, 0, 'z'], [15, 0, 'z']] },
        { eyes: 'right', extra: [[16, 0, 'z']], hold: 2 },
        { eyes: 'open', hold: 2 },
      ],
    },
  },
  // A cherry tree. Its detailed picture (plugin/art/sakura.json) is what the tmux strip draws
  // where the terminal shows graphics; these rows are the tree everywhere else.
  sakura: {
    color: 'cherry',
    rows: [
      '...llbbbb...',
      '.llbbbbbbbd.',
      'lbbbbbbbbbdd',
      '.bbdbbbbddd.',
      '.....kk.....',
      '....kkkk....',
    ],
    eyes: [[4, 2], [7, 2]],
    anims: {
      breeze: [
        { dx: 1, eyes: 'right', hold: 2 },
        { dx: 0 },
        { dx: -1, eyes: 'left', hold: 2 },
        { dx: 0, eyes: 'closed', hold: 2 },
        { eyes: 'open' },
      ],
      petal: [
        { eyes: 'right', extra: [[13, 2, 'l']], hold: 2 },
        { eyes: 'right', extra: [[14, 3, 'l']], hold: 2 },
        { eyes: 'right', extra: [[13, 4, 'l']], hold: 2 },
        { eyes: 'closed', extra: [[14, 5, 'l']], hold: 2 },
        { eyes: 'open' },
      ],
    },
  },
}
export const DEFAULT_MASCOT = 'morel'
// A random or default pin is always a mushroom. The cherry tree is only set by name.
export const RANDOM_MASCOTS = Object.keys(MASCOTS).filter(m => m !== 'sakura')

// '#RRGGBB' mixed toward black (amount < 0) or white (amount > 0).
function shade(hex: string, amount: number): string {
  const n = parseInt(hex.slice(1), 16)
  const mix = (c: number) =>
    Math.round(amount < 0 ? c * (1 + amount) : c + (255 - c) * amount)
  return `rgb(${mix((n >> 16) & 255)},${mix((n >> 8) & 255)},${mix(n & 255)})`
}

export function colorOf(mascot: Mascot, color: string | undefined): string {
  return COLORS[color ?? ''] ?? COLORS[mascot.color] ?? '#7A7F3A'
}

export function paint(mascot: Mascot, frame: Frame, color: string, height = H): (string | null)[][] {
  const palette: Record<string, string> = {
    b: shade(color, 0),
    d: shade(color, -0.35),
    l: shade(color, 0.45),
    // Ink is near-black, not the eyes' black, so it never takes an eye's place in a cell.
    k: shade(color, -0.8),
    w: 'rgb(203,187,166)',
    z: GREY,
  }
  const grid: (string | null)[][] = Array.from({ length: height }, () =>
    Array<string | null>(W).fill(null),
  )
  const set = (x: number, y: number, c: string | undefined) => {
    const row = grid[y]
    if (row && x >= 0 && x < W && c) row[x] = c
  }
  // Centered on an even column so the sprite's pixels line up with cell edges.
  const left = Math.floor((W - (mascot.rows[0]?.length ?? 0)) / 4) * 2
  const dx = left + (frame.dx ?? 0)
  // On a taller canvas the sprite moves down so its first lit row is pixel row 1 (see STRIP_H).
  const lit = mascot.rows.findIndex(row => /[^.]/.test(row))
  const oy = height > H ? 1 - Math.max(0, lit) : 0
  const dy = oy + (frame.dy ?? 0)

  mascot.rows.forEach((base, y) => {
    const row = frame.rows?.[y] ?? base
    ;[...row].forEach((ch, x) => {
      if (ch !== '.') set(x + dx, y + dy, palette[ch])
    })
  })

  const eyes = frame.eyes ?? 'open'
  if (eyes !== 'none') {
    const shift = eyes === 'left' ? -1 : eyes === 'right' ? 1 : 0
    // One pixel each; closed is a two-pixel dash pointing outward.
    mascot.eyes.forEach(([x, y], i) => {
      set(x + dx + shift, y + dy, BLACK)
      if (eyes === 'closed') set(x + dx + (i === 0 ? -1 : 1), y + dy, BLACK)
    })
  }

  for (const [x, y, key] of frame.extra ?? []) {
    set(x + left, y + oy, palette[key] ?? BLACK)
  }

  return grid
}

type Cell = { glyph: string; color?: string; bg?: string }

// Quadrant glyph by mask: top-left 1, top-right 2, bottom-left 4, bottom-right 8.
const QUADS = ' ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█'

// One cell from its four pixels: a cell shows one color on another or on the
// terminal background, so the eyes win, then the most common body color.
function cellOf(pixels: (string | null)[]): Cell {
  const counts = new Map<string, number>()
  for (const p of pixels) if (p) counts.set(p, (counts.get(p) ?? 0) + 1)
  if (counts.size === 0) return { glyph: ' ' }

  const body = [...counts.entries()]
    .filter(([c]) => c !== BLACK)
    .sort((a, b) => b[1] - a[1])[0]?.[0]
  const hasEye = counts.has(BLACK)
  const fg = hasEye ? BLACK : (body ?? BLACK)
  const others = [...counts.keys()].filter(c => c !== fg)
  const isFull = pixels.every(p => p !== null)
  // A second color shows as the background only where the cell is full or holds an eye.
  const bg = hasEye ? body : isFull && others.length === 1 ? others[0] : undefined
  const mask = pixels.reduce(
    (m, p, i) => (p === fg || (p !== null && bg === undefined) ? m | (1 << i) : m),
    0,
  )

  return { glyph: QUADS[mask] ?? ' ', color: fg, bg }
}

// Each terminal row folds a 2x2 block of pixels into one cell, then merges
// neighbouring cells of the same style into one run.
export function toRuns(grid: (string | null)[][]): Cell[][] {
  const lines: Cell[][] = []
  for (let y = 0; y < grid.length; y += 2) {
    const runs: Cell[] = []
    for (let x = 0; x < W; x += 2) {
      const cell = cellOf([
        grid[y]?.[x] ?? null,
        grid[y]?.[x + 1] ?? null,
        grid[y + 1]?.[x] ?? null,
        grid[y + 1]?.[x + 1] ?? null,
      ])
      const last = runs[runs.length - 1]
      if (last && last.color === cell.color && last.bg === cell.bg) {
        last.glyph += cell.glyph
      } else {
        runs.push(cell)
      }
    }
    lines.push(runs)
  }

  return lines
}

// 'rgb(r,g,b)' as the r;g;b of a 24-bit color escape.
const rgbOf = (c: string) => c.slice(4, -1).replace(/,/g, ';')

// One frame as finished terminal lines (color escapes around the glyphs), what
// the tmux strip prints as is.
export function frameLines(mascot: Mascot, frame: Frame, color: string, height = H): string[] {
  return toRuns(paint(mascot, frame, color, height)).map(
    runs =>
      runs
        .map(run => {
          const fg = run.color ? `\x1b[38;2;${rgbOf(run.color)}m` : ''
          const bg = run.bg ? `\x1b[48;2;${rgbOf(run.bg)}m` : ''
          return `\x1b[0m${fg}${bg}${run.glyph}`
        })
        .join('') + '\x1b[0m',
  )
}
