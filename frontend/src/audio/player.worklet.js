// Plays queued Float32 chunks (24 kHz). Post 'clear' to flush instantly on barge-in.
class Player extends AudioWorkletProcessor {
  constructor() {
    super()
    this.q = []
    this.off = 0
    this.port.onmessage = (e) => {
      if (e.data === 'clear') { this.q = []; this.off = 0 } else this.q.push(e.data)
    }
  }

  process(_, outputs) {
    const out = outputs[0][0]
    let i = 0
    while (i < out.length && this.q.length) {
      const c = this.q[0]
      const n = Math.min(c.length - this.off, out.length - i)
      out.set(c.subarray(this.off, this.off + n), i)
      i += n
      this.off += n
      if (this.off >= c.length) { this.q.shift(); this.off = 0 }
    }
    return true
  }
}
registerProcessor('player', Player)
