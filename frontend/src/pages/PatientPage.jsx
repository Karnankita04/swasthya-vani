import { useVoiceSession } from '../hooks/useVoiceSession'
import Orb from '../components/Orb'
import Chat from '../components/Chat'
import LatencyCard from '../components/LatencyCard'
import WhatsAppCard from '../components/WhatsAppCard'

const DEV = new URLSearchParams(location.search).has('dev') // ?dev=1 shows latency + token metrics

export default function PatientPage() {
  const v = useVoiceSession()
  const inCall = v.status.phase === 'live' || v.status.phase === 'connecting'

  return (
    <div className="patient-app">
      <header>
        <div className="logo">S</div>
        <h1>SwasthyaVani AI <small>Patient voice desk</small></h1>
        <div className="status">
          <span className={`dot ${v.status.phase === 'live' ? 'on' : ''}`} />
          {v.status.text}
        </div>
      </header>

      <main>
        <section className="card">
          {v.banner && (
            <div className={`banner ${v.banner.kind}`}>
              <b>{v.banner.kind === 'esc' ? 'Connecting to a triage nurse. ' : v.banner.kind === 'unavailable' ? 'Nurse unavailable. ' : 'Nurse on the line. '}</b>{v.banner.text}
            </div>
          )}
          <div className="stage">
            <Orb orbRef={v.orbRef} speaker={inCall ? v.speaker : 'idle'} human={v.human} muted={v.muted} />
            <button
              className={`callBtn ${inCall ? 'end' : ''}`}
              disabled={v.status.phase === 'connecting'}
              onClick={inCall ? v.stop : v.start}
            >
              {inCall ? 'End call' : 'Start call'}
            </button>
            {v.status.phase === 'live' && (
              <button className={`muteBtn ${v.muted ? 'on' : ''}`} onClick={v.toggleMute}>
                {v.muted ? 'Unmute mic' : 'Mute mic'}
              </button>
            )}
            <div className="hint">
              Use headphones in a quiet room for the first try. You can interrupt Vani any time. Hindi, English or Hinglish.
            </div>
          </div>
          <Chat messages={v.messages} />
        </section>

        <aside>
          {DEV && <LatencyCard latencies={v.latencies} usage={v.usage} />}
          <WhatsAppCard msg={v.whatsapp} />
        </aside>
      </main>
    </div>
  )
}
