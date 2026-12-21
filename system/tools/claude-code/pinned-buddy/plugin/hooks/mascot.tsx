import type { ClientModule } from 'claude-code'

import { DEFAULT_MASCOT, MASCOTS, TICK_MS, colorOf, paint, toRuns } from './sprites'
import type { Frame } from './sprites'

type Props = { mascot: string; color?: string; playId: number }
type State = {
  seen: number
  anim: string | null
  step: number
  ticks: number
  last: string
  stop?: () => void
}

// Draws the mascot and plays its animations on its own clock: a click
// (pointer down) or a new playId from the hooks module starts one, and the
// timer runs only while an animation plays.
const Mascot: ClientModule<Props, State> = (props, surface) => {
  const { Box, Text } = surface.elements
  const name = props.mascot in MASCOTS ? props.mascot : DEFAULT_MASCOT
  const mascot = MASCOTS[name]!
  const state: State = surface.state ?? { seen: props.playId, anim: null, step: 0, ticks: 0, last: '' }

  const tick = () => {
    const s = surface.state
    if (!s || s.anim === null) return
    const frames = mascot.anims[s.anim] ?? []
    const hold = frames[s.step]?.hold ?? 1
    if (s.ticks + 1 < hold) {
      surface.setState({ ...s, ticks: s.ticks + 1 })
    } else if (s.step + 1 < frames.length) {
      surface.setState({ ...s, step: s.step + 1, ticks: 0 })
    } else {
      s.stop?.()
      surface.setState({ ...s, anim: null, step: 0, ticks: 0, stop: undefined })
    }
  }

  const start = (from: State, seen: number) => {
    from.stop?.()
    const names = Object.keys(mascot.anims).filter(n => n !== from.last)
    const anim = names[Math.floor(Math.random() * names.length)] ?? null
    const stop = surface.every(TICK_MS, tick)
    surface.setState({ seen, anim, step: 0, ticks: 0, last: anim ?? '', stop })
  }

  surface.onPointer(event => {
    if (event.type === 'down' && event.button === 'left') {
      const s = surface.state ?? state
      start(s, s.seen)
    }
  })

  if (surface.state === undefined) {
    surface.setState(state)
  } else if (props.playId !== state.seen) {
    start(state, props.playId)
  }

  const frame: Frame = state.anim ? (mascot.anims[state.anim]?.[state.step] ?? {}) : {}

  return (
    <Box flexDirection="column">
      {toRuns(paint(mascot, frame, colorOf(mascot, props.color))).map(runs => (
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
}

export default Mascot
