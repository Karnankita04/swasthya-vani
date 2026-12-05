import { useEffect, useState } from 'react'
import { useNurseFeed } from '../hooks/useNurseFeed'

const COLOR = { emergency: '#ef4444', high: '#f97316', moderate: '#f59e0b', low: '#22c55e' }

function CaseCard({ c, onTake, onEnd, onMute, muted }) {
  return (
    <section className={`case ${c.isNew ? 'new' : ''}`} style={{ '--c': COLOR[c.severity] || COLOR.moderate }}>
      <div className="top">
        <span className="sev">{c.severity.toUpperCase()}</span>
        <span className="cid">{c.case_id}</span>
        <span className="time">{(c.ts || '').replace('T', ' ')}</span>
      </div>
      <div className="who">
        {c.patient_name || 'Name not captured'}
        <span>{c.phone_number ? `+91 ${c.phone_number}` : 'phone not captured'}</span>
      </div>
      <div className="concern">{c.patient_query}</div>
      <div className="summary">{c.summary}</div>
      <div className="row">
        {c.escalation_latency_ms && <span>Voice latency <b>{c.escalation_latency_ms} ms</b></span>}
        <span>AI medical advice given <b>None</b></span>
      </div>
      {c.ai_actions_taken?.length > 0 && (
        <div className="chips">
          {c.ai_actions_taken.map((a, i) => <span key={i} className="chip">{a.length > 70 ? `${a.slice(0, 70)}...` : a}</span>)}
        </div>
      )}
      <details open={!!c.isNew}>
        <summary>Conversation so far</summary>
        <div className="tx">
          {(c.recent_transcript?.length ? c.recent_transcript : [{ role: 'patient', text: '(no transcript captured)' }]).map((t, i) => (
            <div key={i} className={t.role === 'model' ? 'm' : 'p'}>
              <small>{t.role === 'model' ? 'Vani' : 'Patient'}</small>{t.text}
            </div>
          ))}
        </div>
      </details>
      <div className="actions">
        {c.live ? (
          <>
            <span className="livedot">Live with patient</span>
            <button className="mute" onClick={onMute}>{muted ? 'Unmute mic' : 'Mute mic'}</button>
            <button className="endbtn" onClick={() => onEnd(c.case_id)}>End call</button>
            <span className="note">Vani is silent. Use headphones.</span>
          </>
        ) : c.ended ? (
          <span className="note">{c.patientLeft ? 'Patient disconnected.' : 'Call completed.'}</span>
        ) : c.taken ? (
          <span className="note">Taken by another nurse.</span>
        ) : c.stale ? (
          <span className="note">Earlier case: the patient is no longer on the line. {c.phone_number ? <>Call back: <a href={`tel:+91${c.phone_number}`}>+91 {c.phone_number}</a></> : 'No number on file.'}</span>
        ) : (
          <>
            <button className="take" onClick={() => onTake(c.case_id)}>Take over call</button>
            <span className="note">Your mic opens, Vani goes silent, and you speak to the patient directly.</span>
          </>
        )}
      </div>
    </section>
  )
}

export default function NursePage() {
  const { cases, connected, soundOn, muted, error, enableSound, takeOver, endCall, toggleMute } = useNurseFeed()
  const open = cases.filter((c) => !c.taken && !c.ended && !c.stale).length
  const [ev, setEv] = useState(null)
  useEffect(() => { fetch('/api/eval').then((r) => r.json()).then(setEv).catch(() => {}) }, [])

  return (
    <div className="nurse-app">
      <header>
        <div className="logo">S</div>
        <h1>Nurse Triage Console <small>SwasthyaVani AI hand-offs</small></h1>
        <div className="right">
          {ev?.available && (
            <span className="pill" title={`${ev.n} test utterances. Recall = symptom/dosage queries that correctly escalated.`}>
              Handoff recall <b>{ev.recall_pct}%</b> - false alarms <b>{ev.false_alarm_pct}%</b>
            </span>
          )}
          <span className="pill">Open cases <b>{open}</b></span>
          <span><span className={`dot ${connected ? 'on' : ''}`} />{connected ? 'Live' : 'Reconnecting...'}</span>
          <button className="sound" onClick={enableSound} disabled={soundOn}>{soundOn ? 'Alert sound on' : 'Enable alert sound'}</button>
        </div>
      </header>
      <main>
        {error && <div className="errbar">{error}</div>}
        {cases.length === 0 && (
          <div className="empty big">
            No hand-offs yet.<br />
            When a patient raises a symptom, pain, side-effect or dosage question,<br />
            the AI stops and the case appears here with full context.
          </div>
        )}
        {cases.map((c) => <CaseCard key={c.case_id} c={c} onTake={takeOver} onEnd={endCall} onMute={toggleMute} muted={muted} />)}
      </main>
    </div>
  )
}
