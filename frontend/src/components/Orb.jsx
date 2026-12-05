const LABEL = { idle: 'Ready', waiting: 'Your turn', patient: 'Listening', vani: 'Vani speaking' }

export default function Orb({ orbRef, speaker, human, muted }) {
  const label = muted && speaker !== 'vani' ? 'Mic muted' : human && speaker === 'vani' ? 'Nurse speaking' : human && speaker === 'waiting' ? 'Nurse on the line' : LABEL[speaker]
  return (
    <div ref={orbRef} className={`orb ${speaker === 'vani' ? 'vani' : ''} ${speaker === 'idle' ? 'idle' : ''}`}>
      <span>{label}</span>
    </div>
  )
}
