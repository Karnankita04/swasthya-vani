import { useCallback, useEffect, useRef, useState } from 'react'
import captureUrl from '../audio/capture.worklet.js?url'
import playerUrl from '../audio/player.worklet.js?url'
import { beep, wsUrl } from '../lib/ws'

/**
 * Live feed of triage hand-offs + the nurse's side of the call.
 * Audio: patient mic arrives as 16 kHz PCM16 (played on a 16 kHz context);
 * nurse mic is captured at 24 kHz and sent as PCM16, which is what the patient's player expects.
 */
export function useNurseFeed() {
  const [cases, setCases] = useState([]) // newest first
  const [connected, setConnected] = useState(false)
  const [soundOn, setSoundOn] = useState(false)
  const [muted, setMuted] = useState(false)
  const [error, setError] = useState(null)
  const ws = useRef(null)
  const alertAudio = useRef(null)
  const soundRef = useRef(false)
  const mutedRef = useRef(false)
  const pending = useRef(null) // case this tab asked to take
  const call = useRef({})      // live-call audio graph

  const patch = useCallback((id, fields) =>
    setCases((cs) => cs.map((c) => (c.case_id === id ? { ...c, ...fields } : c))), [])

  const teardown = useCallback(() => {
    const c = call.current
    c.stream?.getTracks().forEach((t) => t.stop())
    c.capCtx?.close().catch(() => {})
    c.playCtx?.close().catch(() => {})
    call.current = {}
    pending.current = null
    mutedRef.current = false
    setMuted(false)
  }, [])

  useEffect(() => {
    let closed = false
    let timer
    const connect = () => {
      const s = new WebSocket(wsUrl('/nurse/ws'))
      s.binaryType = 'arraybuffer'
      ws.current = s
      s.onopen = () => setConnected(true)
      s.onclose = () => {
        setConnected(false)
        if (!closed) timer = setTimeout(connect, 1500)
      }
      s.onmessage = (e) => {
        if (typeof e.data !== 'string') {   // patient audio
          const p = call.current.player
          if (!p) return
          const i16 = new Int16Array(e.data)
          const f32 = new Float32Array(i16.length)
          for (let i = 0; i < i16.length; i++) f32[i] = i16[i] / 32768
          p.port.postMessage(f32, [f32.buffer])
          return
        }
        const m = JSON.parse(e.data)
        if (m.type === 'history') {
          setCases((cs) => {
            const fresh = new Map(m.cases.map((c) => [c.case_id, c]))
            const updated = cs.map((c) => {   // reconnect: refresh live/taken flags, but never touch the call I'm on
              const h = fresh.get(c.case_id)
              return h && !c.live ? { ...c, stale: !h.active, taken: h.taken || c.taken } : c
            })
            const have = new Set(cs.map((c) => c.case_id))
            const added = [...m.cases].reverse().filter((c) => !have.has(c.case_id))
              .map((c) => ({ ...c, stale: !c.active, isNew: c.active }))
            return [...updated, ...added].sort((x, y) => (y.ts || '').localeCompare(x.ts || ''))
          })
        } else if (m.type === 'escalation') {
          setCases((cs) => [{ ...m.case, isNew: true }, ...cs.filter((c) => c.case_id !== m.case.case_id)])
          if (soundRef.current) beep(alertAudio.current)
        } else if (m.type === 'nurse_joined') {
          patch(m.case_id, { taken: true, live: pending.current === m.case_id })
        } else if (m.type === 'call_ended' || m.type === 'patient_left') {
          if (call.current.caseId === m.case_id || pending.current === m.case_id) teardown()
          patch(m.case_id, { live: false, ended: true, patientLeft: m.type === 'patient_left' })
        } else if (m.type === 'takeover_failed') {
          teardown()
          setError(m.text)
          patch(m.case_id, { stale: true })
        }
      }
    }
    connect()
    const wake = () => {   // phones kill background sockets: reconnect the moment the tab comes back
      if (document.visibilityState === 'visible' && ws.current?.readyState !== 1 && ws.current?.readyState !== 0) {
        clearTimeout(timer)
        connect()
      }
    }
    document.addEventListener('visibilitychange', wake)
    return () => { closed = true; clearTimeout(timer); document.removeEventListener('visibilitychange', wake); ws.current?.close(); teardown() }
  }, [patch, teardown])

  const enableSound = useCallback(() => {
    alertAudio.current = new AudioContext()
    soundRef.current = true
    setSoundOn(true)
    beep(alertAudio.current)
  }, [])

  const takeOver = useCallback(async (caseId) => {
    if (pending.current) return setError('Finish your current call first.')
    setError(null)
    pending.current = caseId
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
      const capCtx = new AudioContext({ sampleRate: 24000 })
      const playCtx = new AudioContext({ sampleRate: 16000 })
      await capCtx.audioWorklet.addModule(captureUrl)
      await playCtx.audioWorklet.addModule(playerUrl)
      const player = new AudioWorkletNode(playCtx, 'player')
      player.connect(playCtx.destination)
      const cap = new AudioWorkletNode(capCtx, 'capture', { processorOptions: { targetRate: 24000, chunk: 480 } })
      capCtx.createMediaStreamSource(stream).connect(cap)
      cap.port.onmessage = (e) => {
        if (!mutedRef.current && ws.current?.readyState === 1) ws.current.send(e.data)
      }
      call.current = { stream, capCtx, playCtx, player, caseId }
      ws.current.send(JSON.stringify({ action: 'takeover', case_id: caseId }))
    } catch {
      pending.current = null
      setError('Microphone access is needed to take the call.')
    }
  }, [])

  const endCall = useCallback((caseId) => {
    ws.current?.send(JSON.stringify({ action: 'end', case_id: caseId }))
    teardown()
    patch(caseId, { live: false, ended: true })
  }, [patch, teardown])

  const toggleMute = useCallback(() => {
    mutedRef.current = !mutedRef.current
    setMuted(mutedRef.current)
  }, [])

  return { cases, connected, soundOn, muted, error, enableSound, takeOver, endCall, toggleMute }
}
