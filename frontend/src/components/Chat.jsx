import { useEffect, useRef } from 'react'

export default function Chat({ messages }) {
  const end = useRef(null)
  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }) }, [messages])
  return (
    <div className="chat">
      {messages.length === 0 && <div className="empty">Conversation will appear here</div>}
      {messages.map((m) => (
        <div key={m.id} className={`msg ${m.role} ${m.final ? '' : 'live'} ${m.cut ? 'cut' : ''}`}>
          <span className="who">{m.role === 'patient' ? 'You' : 'Vani'}</span>
          {m.text}
        </div>
      ))}
      <div ref={end} />
    </div>
  )
}
