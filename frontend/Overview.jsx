import React,{useEffect,useState} from 'react'
import {ArrowRight,Play,RefreshCw,RadioTower} from 'lucide-react'

const money=n=>'₹'+n.toLocaleString('en-IN')
const next={
 PENDING_VERIFICATION:['verify','Verify synthetic incident'],UNRESOLVED:['verify','Verify synthetic incident'],
 SOS_READY:['sos','Generate simulated SOS'],SIMULATED_DISPATCH:['acknowledge','Acknowledge SOS'],
 ACKNOWLEDGED:['respond','Simulate response'],RESPONDING:['resolve','Resolve incident']
}
const label=s=>s.replaceAll('_',' ')
export default function Overview({api,open}){
 const [d,set]=useState(null),[r,show]=useState(null),[busy,wait]=useState(false),[error,fail]=useState('')
 useEffect(()=>{
  let active=true
  async function refresh(){
   try{
    const data=await api('overview')
    if(active){set(data);show(old=>data.guide||(old?.status==='RESOLVED'?old:null));fail('')}
   }catch(e){if(active)fail(e.message)}
  }
  refresh()
  const timer=setInterval(refresh,15000)
  return ()=>{active=false;clearInterval(timer)}
 },[])
 async function advance(action){
  wait(true);fail('')
  try{
   const result=action?await api('incidents/'+r.id+'/'+action,{operator:'demo-operator',categories:['medical','police']}):await api('guided',{})
   show(result);set(await api('overview'))
  }catch(e){fail(e.message)}finally{wait(false)}
 }
 if(!d)return <section role="status">{error||'Reading the local incident ledger and device registry…'}</section>
 const {report:t,plan:p,devices,warnings:w}=d
 const total=Object.values(devices).reduce((a,b)=>a+b,0)
 const metrics=[
 ['Registered locations',d.locations+d.road_sites,d.locations+' monitoring · '+d.road_sites+' road records',5],
 ['Devices online',(devices.ONLINE||0)+' / '+total,d.simulated+' simulated · '+(devices.OFFLINE||0)+' offline',6],
 ['Incident cautions',(w.synthetic||0)+(w.recorded||0),(w.synthetic||0)+' synthetic · '+(w.recorded||0)+' recorded',4],
 ['Pending review',d.pending,'Awaiting an operator',4]]
 const step=next[r?.status]
 return <div className="control">
 <div className="row"><div><h1>CurveGuard AI · Control centre</h1><p>Blind-corner warnings, incident review and roadside planning</p></div>
 <span className="pill"><RadioTower/>Local prototype · No physical feed</span></div>
 {error&&<p role="alert" className="text-red-800">{error} · Last known state shown</p>}
 <section className="metrics">{metrics.map(([k,n,note,id])=><button key={k} onClick={()=>open(id)}><span>{k}</span><strong>{n}</strong><small>{note}</small></button>)}</section>
 <div className="overviewGrid"><div>
 <section className="guide"><div className="row"><h2>Blind-corner response</h2><span className="pill">Synthetic exercise</span></div>
 <p>Follow two vehicles from approach detection to operator review. SOS stays on this computer.</p>
 <ol>{['A · Camera and B · Radar','Arrival prediction and warning lights','Scripted impact and evidence','Operator review and simulated response'].map((v,i)=><li key={v}><b>{i+1}</b>{v}</li>)}</ol>
 {r&&<div className="trace" aria-live="polite">
 <strong>{label(r.status)}</strong> · {label(r.verification)}
 <p>{r.location.road_name} · {r.related_risk} risk</p>
 {r.vehicles.map(o=><div key={o.approach}>{o.approach} · {o.source} · {o.speed_kmh} km/h · ETA {o.eta} s · {label(r.metadata.lights[o.approach].light)}</div>)}
 <p>At {r.event_time_seconds} s both entered at {r.metadata.entry.map(o=>o.speed_kmh).join(' / ')} km/h. Scripted accident candidate, no visual confirmation.</p>
 {r.notification&&<p>SOS · {r.notification.delivery} · {r.notification.categories.join(', ')}</p>}
 <details><summary>Evidence and audit trail</summary>{r.timeline.map((x,i)=><p key={i}>{label(x.state)} · {x.operator}</p>)}<a href={'/api/incidents/'+r.id+'/report?download=true'}>Download incident record</a></details>
 </div>}
 <button className="primary mt-4" disabled={busy} onClick={()=>advance(step?.[0])}>{busy?<RefreshCw/>:<Play/>}{busy?'Processing…':step?.[1]||'Start guided demo'}</button>
 </section>
 <section><h2>System architecture</h2><p>React operator console → FastAPI engines → SQLite ledger</p>
 <p>Recorded video → YOLO26n and ByteTrack → calibrated motion estimates. RT-DETR and motion cues support incident review.</p>
 <p>Simulated sensors → conflict prediction → amber signals. The two RoundaboutHD recordings are independent.</p></section>
 </div><div>
 <section><h2>Jabalpur screening</h2>{t?<><strong className="figure">{t.candidates} candidates</strong><p>{t.ways} road sections · {t.junctions} junctions inventoried separately</p><p>Offline OpenStreetMap snapshot · Field checks required</p></>:<p>Screening report unavailable</p>}
 <button onClick={()=>open(5)}>Inspect map <ArrowRight/></button>
 <hr/><h2>Latest saved plan</h2><p>{p?money(p.spent)+' of '+money(p.budget)+' · '+p.funded+'/'+p.total+' sites funded':'No local plans saved'}</p><small>Illustrative costs · Plan may cover another region</small></section>
 <section><h2>Model files and evaluation</h2>{Object.entries(d.models).map(([k,v])=><div className="row my-2" key={k}>{k}<b>{v?'Present':'Missing'}</b></div>)}
 <p>{t?t.passed+' of '+t.executed+' checks passed in the stored run':'No release test summary'}</p>
 <p>Recorded accident tests include false alarms and a missed crash.</p><button onClick={()=>open(8)}>View reports <ArrowRight/></button></section>
 </div></div></div>
}
