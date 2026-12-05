// Mic -> 16 kHz mono PCM16 in 20 ms chunks (320 samples). Resamples if the context isn't already 16 kHz.
// Defaults: 16 kHz, 320 samples = 20 ms (patient -> Gemini). The nurse tab asks for 24 kHz / 480 (nurse -> patient speaker).
class Capture extends AudioWorkletProcessor {
  constructor(options) {
    super()
    const o = (options && options.processorOptions) || {}
    this.chunk = o.chunk || 320
    this.buf = new Int16Array(this.chunk)
    this.n = 0
    this.pos = 0
    this.ratio = sampleRate / (o.targetRate || 16000)
  }

  process(inputs) {
    const ch = inputs[0][0]
    if (!ch) return true
    while (this.pos < ch.length) {
      const i = Math.floor(this.pos)
      const f = this.pos - i
      const v = this.ratio === 1 ? ch[i] : ch[i] + (ch[Math.min(i + 1, ch.length - 1)] - ch[i]) * f
      this.buf[this.n++] = Math.max(-1, Math.min(1, v)) * 32767
      if (this.n === this.chunk) {
        this.port.postMessage(this.buf.buffer, [this.buf.buffer])
        this.buf = new Int16Array(this.chunk)
        this.n = 0
      }
      this.pos += this.ratio
    }
    this.pos -= ch.length
    return true
  }
}
registerProcessor('capture', Capture)
