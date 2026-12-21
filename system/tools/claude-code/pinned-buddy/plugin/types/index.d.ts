export type Pin = {
  mascot: string
  color?: string
  name?: string
  version?: string
  subline?: string
  link?: string
}

declare module 'claude-code' {
  interface PluginState {
    'pinned-buddy': { pin: Shaped<Pin | null>; playId: number; stripOn: boolean }
  }
}
