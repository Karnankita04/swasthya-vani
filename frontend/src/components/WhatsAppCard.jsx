export default function WhatsAppCard({ msg }) {
  return (
    <div className="card">
      <h2>Your phone</h2>
      {msg ? (
        <div className="wa-bubble pop">
          <div className="wa-top"><span>WhatsApp - SwasthyaVani</span><span>+91 {msg.to}</span></div>
          <div>{msg.text}</div>
          <span className="token">{msg.token}</span>
        </div>
      ) : (
        <div className="empty">Your appointment confirmation will arrive here as a WhatsApp message.</div>
      )}
    </div>
  )
}
