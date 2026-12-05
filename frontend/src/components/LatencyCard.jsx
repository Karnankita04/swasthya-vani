export default function LatencyCard({ latencies, usage }) {
  const last = latencies.at(-1)
  const avg = latencies.length ? Math.round(latencies.reduce((a, b) => a + b, 0) / latencies.length) : null
  const tone = last == null ? '' : last < 1000 ? 'g' : last < 1600 ? 'y' : 'r'
  return (
    <div className="card">
      <h2>Response latency</h2>
      <div className={`lat ${tone}`}><b>{last ?? '-'}</b><span>ms to first audio</span></div>
      <div className="spark">
        {latencies.slice(-14).map((v, i) => <i key={i} style={{ height: `${Math.min(100, v / 30)}%` }} />)}
      </div>
      <div className="grid">
        <div>Average<b>{avg ?? '-'}</b></div>
        <div>Turns<b>{latencies.length}</b></div>
        <div>Tokens in<b>{usage.in}</b></div>
        <div>Tokens out<b>{usage.out}</b></div>
      </div>
    </div>
  )
}
