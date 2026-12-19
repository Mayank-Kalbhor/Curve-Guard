import React,{useEffect,useState} from 'react'
import {ArrowRight,RadioTower} from 'lucide-react'

const money=n=>'₹'+n.toLocaleString('en-IN')
const stops=[
 ['Blind corner','Explore a warning scenario with cameras or roadside sensors.','Run simulation',1,390,180],
 ['Camera feed','Review recorded footage for possible collisions.','Analyze video',2,627,119],
 ['Incident response','Check alerts and follow a simulated response.','Review SOS',3,862,63]
]
function RoutePreview({open}){
 const [index,pick]=useState(0)
 const [name,description,action,page]=stops[index]
 return <section className="route-preview">
 <div className="street-grid" aria-hidden="true"/>
 <div className="route-line">
 <svg viewBox="0 0 1000 260" preserveAspectRatio="none" aria-hidden="true">
 <defs><path fill="none" id="bend" d="M255 280 Q320 180 390 180 C490 180 450 119 525 119 H627 C710 119 680 28 767 45 L862 63 L1030 95"/>
 </defs><use href="#bend" stroke="white" strokeWidth="22"/>
 <use href="#bend" stroke="currentColor" strokeWidth="5" className="trace"/>
 </svg>
 {stops.map(([label,,,,x,y],i)=><button key={label} aria-label={label} aria-pressed={index===i} title={label} style={{left:x/10+'%',top:y/2.6+'%'}} onClick={()=>pick(i)}>{i+1}</button>)}
 <small>Illustrative route</small>
 </div>
 <div className="route-copy"><div className="flex gap-2">{['Prevention','Video','SOS'].map((t,i)=><button key={t} aria-pressed={index===i} onClick={()=>pick(i)}>{t}</button>)}</div>
 <div key={index}><h2>{name}</h2><p>{description}</p>
 <button className="primary" onClick={()=>open(page)}>{action}<ArrowRight/></button></div></div>
 </section>
}
export default function Overview({api,open}){
 const [d,set]=useState(null),[error,fail]=useState('')
 useEffect(()=>{
  let active=true
  async function refresh(){
   try{
    const data=await api('overview')
    if(active){set(data);fail('')}
   }catch(e){if(active)fail(e.message)}
  }
  refresh()
  const timer=setInterval(refresh,15000)
  return ()=>{active=false;clearInterval(timer)}
 },[])
 if(!d)return <section role="status">{error||'Reading the local incident ledger and device registry…'}</section>
 const {report:t,plan:p,devices,warnings:w}=d
 const total=Object.values(devices).reduce((a,b)=>a+b,0)
 const metrics=[
 ['Registered locations',d.locations+d.road_sites,d.locations+' monitoring · '+d.road_sites+' road records',4],
 ['Devices online',(devices.ONLINE||0)+' / '+total,d.simulated+' simulated · '+(devices.OFFLINE||0)+' offline',5],
 ['Incident cautions',(w.synthetic||0)+(w.recorded||0),(w.synthetic||0)+' synthetic · '+(w.recorded||0)+' recorded',3],
 ['Pending review',d.pending,'Awaiting an operator',3]]

 return <div className="control">
 <div className="row"><div><h1>Control centre</h1><p>Blind-corner warnings, incident review and roadside planning</p></div>
 <span className="pill"><RadioTower/>Local prototype · No physical feed</span></div>
 {error&&<p role="alert" className="text-red-800">{error} · Last known state shown</p>}
 <RoutePreview open={open}/>
 <section className="metrics">{metrics.map(([k,n,note,id])=><button key={k} onClick={()=>open(id)}><span>{k} <ArrowRight/></span><strong>{n}</strong><small>{note}</small></button>)}</section>
 <div className="overviewGrid"><div>
 <section><h2>Jabalpur screening</h2>{t?<><strong className="figure">{t.candidates} candidates</strong><p>{t.ways} road sections · {t.junctions} junctions inventoried separately</p><p>Offline OpenStreetMap snapshot · Field checks required</p></>:<p>Screening report unavailable</p>}
 <button onClick={()=>open(4)}>Inspect map <ArrowRight/></button>
 <hr/><h2>Latest saved plan</h2><p>{p?money(p.spent)+' of '+money(p.budget)+' · '+p.funded+'/'+p.total+' sites funded':'No local plans saved'}</p><small>Illustrative costs · Plan may cover another region</small></section>
 </div><div><section><h2>Model files and evaluation</h2>{Object.entries(d.models).map(([k,v])=><div className="row my-2" key={k}>{k}<b>{v?'Present':'Missing'}</b></div>)}
 <p>{t?t.passed+' of '+t.executed+' checks passed in the stored run':'No release test summary'}</p>
 <p>Recorded accident tests include false alarms and a missed crash.</p><button onClick={()=>open(6)}>View reports <ArrowRight/></button></section>
 </div></div></div>
}
