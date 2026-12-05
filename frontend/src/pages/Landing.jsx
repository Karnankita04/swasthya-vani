import { useEffect, useState } from 'react'

const TRY = [
  ['Book an appointment', 'Mujhe heart ke doctor se appointment chahiye.'],
  ['Check pharmacy stock', 'Paracetamol stock mein hai? Kitne ka hai?'],
  ['Interrupt her mid-sentence', 'Nahi nahi, last digit teen hai.'],
  ['Trigger the nurse handoff', 'Mujhe kal se chakkar aa rahe hain. Kya main Azithromycin ki dose double kar sakta hoon?'],
]

export default function Landing() {
  const [ev, setEv] = useState(null)
  const [dev, setDev] = useState(false)
  useEffect(() => { fetch('/api/eval').then((r) => r.json()).then(setEv).catch(() => {}) }, [])
  const patientHref = dev ? '/patient?dev=1' : '/patient'

  return (
    <div className="land">
      <header className="land-head">
        <div className="logo">SV</div>
        <div><h1>SwasthyaVani AI</h1><p>Voice front-desk agent for clinics, in Hindi, English and Hinglish</p></div>
      </header>

      <section className="land-stats">
        <div><b>Gemini Live</b><span>one streaming voice model</span></div>
        <div><b>Mumbai</b><span>Cloud Run, asia-south1</span></div>
        <div><b>{ev?.available ? `${Math.round(ev.recall_pct)}%` : '-'}</b><span>handoff recall{ev?.available ? `, ${ev.n} test cases` : ''}</span></div>
        <div><b>{ev?.available ? `${ev.advice_leaks}` : '-'}</b><span>medical advice leaks</span></div>
      </section>

      <h2 className="land-h">Open both screens side by side</h2>
      <section className="land-cards">
        <a className="land-card" href={patientHref} target="_blank" rel="noreferrer">
          <span className="tag">1</span>
          <h3>Patient screen</h3>
          <p>Talk to Vani: book a doctor, check medicine stock, interrupt her, or ask a symptom question.</p>
          <em>Open patient screen →</em>
        </a>
        <a className="land-card nurse" href="/nurse" target="_blank" rel="noreferrer">
          <span className="tag">2</span>
          <h3>Nurse console</h3>
          <p>Watch escalations arrive live, with the patient's details, severity and what the AI did.</p>
          <em>Open nurse console →</em>
        </a>
      </section>

      <label className="land-dev">
        <input type="checkbox" checked={dev} onChange={(e) => setDev(e.target.checked)} />
        Show latency and token panel on the patient screen
      </label>

      <h2 className="land-h">Things to try</h2>
      <ul className="land-try">
        {TRY.map(([t, s]) => <li key={t}><b>{t}</b><span>“{s}”</span></li>)}
      </ul>

      <h2 className="land-h">Good to know</h2>
      <ul className="land-notes">
        <li>Allow the microphone when the browser asks. Use headphones so Vani does not hear herself.</li>
        <li>On the nurse console, click <b>Enable alert sound</b> once to hear the beep for new cases.</li>
        <li>Booking and pharmacy use a sandboxed clinic backend with sample data. WhatsApp confirmations are simulated.</li>
        <li>Vani never gives medical advice. Any symptom, side effect or dosage question goes to a nurse.</li>
      </ul>
    </div>
  )
}
