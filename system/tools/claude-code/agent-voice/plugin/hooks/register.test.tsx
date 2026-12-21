import { expect, test } from 'claude-code/testing'

const reply = (text: string) => ({
  plugin: 'voice-box',
  component: 'AssistantMessage',
  props: { text, isFirstOfReply: true },
}) as const

test('the VOICE line is drawn in a box of its own, the rest of the reply above it', async ($, on) => {
  // Stand-ins for the engine: no pin file, no agent-voice config, the Claude theme row.
  on('env.get', () => ({ value: '/home/test' }))
  on('session.id', () => ({ value: 'test-session' }))
  on('fs.read', () => { throw new Error('missing') })
  on('config.list', () => ({ value: [{ key: 'theme', value: 'light' }] }))
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>{'engine: ' + (e.props as { text: string }).text}</Text>
  })

  const ui = await $.ui.mount({ ...reply('Built it.\nVOICE: The build is done.'), surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /^engine: Built it\.$/ }))?.text).toBe('engine: Built it.')
  expect((await ui.find({ type: 'Text', text: /The build is done/ }))?.text).toBe('The build is done.')
  await ui.unmount()
})

test('a reply with no VOICE line is drawn by the engine unchanged', async ($, on) => {
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>{'engine: ' + (e.props as { text: string }).text}</Text>
  })
  const ui = await $.ui.mount({ ...reply('Plain reply.'), surface: 'terminal' })
  expect((await ui.find({ type: 'Text' }))?.text).toBe('engine: Plain reply.')
  await ui.unmount()
})

test('a VOICE line of only a dash draws no box: the rest of the reply alone', async ($, on) => {
  on('env.get', () => ({ value: '/home/test' }))
  on('session.id', () => ({ value: 'test-session' }))
  on('fs.read', () => { throw new Error('missing') })
  on('config.list', () => ({ value: [{ key: 'theme', value: 'light' }] }))
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>{'engine: ' + (e.props as { text: string }).text}</Text>
  })
  const ui = await $.ui.mount({ ...reply('Forwarded it.\nVOICE: -'), surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /^engine: Forwarded it\.$/ }))?.text).toBe('engine: Forwarded it.')
  expect(await ui.find({ type: 'Text', text: /^-$/ })).toBe(undefined)
  await ui.unmount()
})
