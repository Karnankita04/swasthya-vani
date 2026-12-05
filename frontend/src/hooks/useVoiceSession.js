import { useCallback, useEffect, useRef, useState } from 'react'
import captureUrl from '../audio/capture.worklet.js?url'
import playerUrl from '../audio/player.worklet.js?url'
import { wsUrl } from '../lib/ws'

const RATE_IN = 16000
const RATE_OUT = 24000

/** Owns the whole patient call: mic capture, playback, WebSocket and all UI state derived from server events. */
export function useVoiceSession() {
  const [status, setStatus] = useState({ phase: 'idle', text: 'Not connected' }) // idle | connecting | live | ended
  const [messages, setMessages] = useState([])
  const [latencies, setLatencies] = useState([])
  const [usage, setUsage] = useState({ in: 0, out: 0 })
  const [tools, setTools] = useState([])
  const [whatsapp, setWhatsapp] = useState(null)
  const [banner, setBanner] = useState(null) // {kind: 'esc' | 'joined', text}
  const [speaker, setSpeaker] = useState('idle') // idle | patient | vani | waiting
  const [human, setHuman] = useState(false) // true once a nurse has taken the call
  const [muted, setMuted] = useState(false)
  const mutedRef = useRef(false)
  const orbRef = useRef(null)

  const r = useRef({}) // ws, contexts, nodes: mutable, not render state
  const live = useRef({ patient: null, model: null })
  const seq = useRef(0)
  const micLevel = useRef(0)
  const active = useRef(false)
  const stopRef = useRef(() => {})

  const onEvent = useCallback((ev) => {
    switch (ev.type) {
      case 'session':
        setStatus({ phase: 'live', text: `Live - ${ev.region} - ${ev.voice}` })
        break
      case 'transcript': {
        let id = live.current[ev.role]
        const isNew = !id
        if (isNew) id = live.current[ev.role] = ++seq.current
        setMessages((ms) =>
          isNew
            ? [...ms, { id, role: ev.role, text: ev.text, final: ev.final }]
            : ms.map((m) => (m.id === id ? { ...m, text: ev.text, final: ev.final } : m)))
        if (ev.final) live.current[ev.role] = null
        break
      }
      case 'interrupted': {
        r.current.player?.port.postMessage('clear')
        const id = live.current.model
        if (id) setMessages((ms) => ms.map((m) => (m.id === id ? { ...m, final: true, cut: true } : m)))
        live.current.model = null
        break
      }
      case 'latency': setLatencies((l) => [...l, ev.ms]); break
      case 'usage': setUsage({ in: ev.in, out: ev.out }); break
      case 'tool': setTools((t) => [{ ...ev, id: ++seq.current }, ...t]); break
      case 'whatsapp': setWhatsapp(ev); break
      case 'escalation':
        setBanner({ kind: 'esc', text: `Connecting you to a triage nurse (${ev.case.case_id}, ${ev.case.severity}). Vani cannot give medical advice. Please stay on the line.` })
        break
      case 'nurse_unavailable':
        setBanner({ kind: 'unavailable', text: 'No nurse is available right now. Your details are saved with the clinic. If it feels urgent, please call 112.' })
        break
      case 'nurse_joined':
        r.current.player?.port.postMessage('clear')
        setHuman(true)
        setBanner({ kind: 'joined', text: 'A triage nurse is now on the line and has your details. You do not need to repeat yourself.' })
        break
      case 'call_ended':
        setStatus({ phase: 'ended', text: 'Call ended by nurse' })
        stopRef.current()
        break
      case 'error': setStatus({ phase: 'ended', text: 'Error' }); alert(ev.text); break
      default: break
    }
  }, [])

  const stop = useCallback(() => {
    active.current = false
    const c = r.current
    try { c.ws?.close() } catch { /* already closed */ }
    c.stream?.getTracks().forEach((t) => t.stop())
    c.capCtx?.close().catch(() => {})
    c.playCtx?.close().catch(() => {})
    r.current = {}
    setSpeaker('idle')
    setHuman(false)
    mutedRef.current = false
    setMuted(false)
    setStatus((s) => (s.phase === 'idle' || s.phase === 'ended' ? s : { phase: 'ended', text: 'Call ended' }))
  }, [])
  stopRef.current = stop

  const start = useCallback(async () => {
    setStatus({ phase: 'connecting', text: 'Connecting...' })
    setMessages([]); setLatencies([]); setTools([]); setWhatsapp(null); setBanner(null); setUsage({ in: 0, out: 0 })
    live.current = { patient: null, model: null }
    mutedRef.current = false
    setMuted(false)

    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
    } catch {
      setStatus({ phase: 'idle', text: 'Microphone blocked' })
      alert('Please allow microphone access.')
      return
    }

    const capCtx = new AudioContext({ sampleRate: RATE_IN })
    const playCtx = new AudioContext({ sampleRate: RATE_OUT })
    await capCtx.audioWorklet.addModule(captureUrl)
    await playCtx.audioWorklet.addModule(playerUrl)

    const player = new AudioWorkletNode(playCtx, 'player')
    const analyser = playCtx.createAnalyser()
    analyser.fftSize = 256
    player.connect(analyser)
    analyser.connect(playCtx.destination)

    const ws = new WebSocket(wsUrl('/ws'))
    ws.binaryType = 'arraybuffer'

    const cap = new AudioWorkletNode(capCtx, 'capture')
    capCtx.createMediaStreamSource(stream).connect(cap)
    cap.port.onmessage = (e) => {
      if (mutedRef.current) {   // muted: keep the stream steady with silence instead of real audio
        micLevel.current = 0
        if (ws.readyState === 1) ws.send(new ArrayBuffer(e.data.byteLength))
        return
      }
      if (ws.readyState === 1) ws.send(e.data)
      const a = new Int16Array(e.data)
      let s = 0
      for (let i = 0; i < a.length; i += 4) s += a[i] * a[i]
      micLevel.current = Math.min(1, Math.sqrt(s / (a.length / 4)) / 6000)
    }

    ws.onmessage = (e) => {
      if (typeof e.data === 'string') return onEvent(JSON.parse(e.data))
      if (playCtx.state === 'suspended') playCtx.resume()
      const i16 = new Int16Array(e.data)
      const f32 = new Float32Array(i16.length)
      for (let i = 0; i < i16.length; i++) f32[i] = i16[i] / 32768
      player.port.postMessage(f32, [f32.buffer])
    }
    ws.onopen = () => { active.current = true; setStatus({ phase: 'live', text: 'Listening' }) }
    ws.onerror = () => setStatus({ phase: 'ended', text: 'Connection error' })
    ws.onclose = () => { if (active.current) stop() }

    r.current = { ws, stream, capCtx, playCtx, player, analyser }
  }, [onEvent, stop])

  // Orb animation: write CSS vars straight to the DOM (60 fps) and only set React state when the phase changes.
  useEffect(() => {
    if (status.phase !== 'live') return undefined
    let raf
    let last = ''
    const buf = new Uint8Array(128)
    const tick = () => {
      const { analyser } = r.current
      let out = 0
      if (analyser) {
        analyser.getByteTimeDomainData(buf)
        let s = 0
        for (const v of buf) s += (v - 128) ** 2
        out = Math.min(1, Math.sqrt(s / buf.length) / 40)
      }
      const vani = out > 0.04
      const lvl = vani ? out : micLevel.current
      const el = orbRef.current
      if (el) {
        el.style.setProperty('--s', 1 + lvl * 0.25)
        el.style.setProperty('--glow', `${lvl * 34}px`)
      }
      const phase = vani ? 'vani' : micLevel.current > 0.08 ? 'patient' : 'waiting'
      if (phase !== last) { last = phase; setSpeaker(phase) }
      raf = requestAnimationFrame(tick)
    }
    tick()
    return () => cancelAnimationFrame(raf)
  }, [status.phase])

  const toggleMute = useCallback(() => {
    mutedRef.current = !mutedRef.current
    setMuted(mutedRef.current)
  }, [])

  useEffect(() => stop, [stop]) // hang up if the component unmounts

  return { status, messages, latencies, usage, tools, whatsapp, banner, speaker, human, muted, toggleMute, orbRef, start, stop }
}
