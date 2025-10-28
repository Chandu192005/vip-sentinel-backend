import React from 'react'
import { createRoot } from 'react-dom/client'

function App(){
  const [alerts, setAlerts] = React.useState([])
  const [category, setCategory] = React.useState('')
  async function fetchAlerts(){
    const qs = category ? `?category=${encodeURIComponent(category)}` : ''
    const res = await fetch(`http://localhost:8000/alerts${qs}`)
    const data = await res.json()
    setAlerts(data)
  }
  React.useEffect(()=>{ fetchAlerts(); const id=setInterval(fetchAlerts, 3000); return ()=>clearInterval(id) }, [category])
  return (
    <div style={{fontFamily: 'Inter, system-ui, sans-serif', padding: 20}}>
      <h1>VIP Monitor – Alerts</h1>
      <div style={{display:'flex', gap:10, marginBottom: 10}}>
        <select value={category} onChange={e=>setCategory(e.target.value)}>
          <option value="">All</option>
          <option value="threat">Threat</option>
          <option value="impersonation">Impersonation</option>
          <option value="misinfo">Misinformation</option>
        </select>
        <button onClick={fetchAlerts}>Refresh</button>
      </div>
      <div style={{display:'grid', gridTemplateColumns:'repeat(auto-fill,minmax(320px,1fr))', gap:12}}>
        {alerts.map(a => (
          <div key={a.id} style={{border:'1px solid #ddd', borderRadius:12, padding:12, boxShadow:'0 2px 6px rgba(0,0,0,0.05)'}}>
            <div style={{fontSize:12, opacity:0.7}}>{new Date(a.created_at).toLocaleString()} • {a.platform}</div>
            <div style={{margin:'6px 0'}}><strong>{a.category.toUpperCase()}</strong> • Risk {a.risk_score.toFixed(2)}</div>
            <div style={{fontSize:13, marginBottom:6}}>VIPs: {a.vip_targets.join(', ') || '—'}</div>
            <details>
              <summary>Rationale</summary>
              <ul>
                {a.rationale.map((r,i)=>(<li key={i}>{r}</li>))}
              </ul>
            </details>
          </div>
        ))}
      </div>
    </div>
  )
}

createRoot(document.getElementById('root')).render(<App />)
