export const wsUrl = (path) =>
  `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}${path}`

export function beep(ctx) {
  const o = ctx.createOscillator()
  const g = ctx.createGain()
  o.connect(g)
  g.connect(ctx.destination)
  o.frequency.value = 880
  g.gain.setValueAtTime(0.18, ctx.currentTime)
  g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5)
  o.start()
  o.stop(ctx.currentTime + 0.5)
}
