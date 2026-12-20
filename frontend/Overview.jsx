import React,{useEffect,useState} from 'react'
import {ArrowRight,MapPinned,Server,Siren,TriangleAlert} from 'lucide-react'
export default function Overview({api,open,inspect}){
 const [d,set]=useState(null),[error,fail]=useState('')
 useEffect(()=>{
  let active=true
  async function refresh(){
   try{
    const [summary,records]=await Promise.all([api('overview'),api('incidents')])
    const data={...summary,queue:records.filter(x=>['PENDING_VERIFICATION','UNRESOLVED'].includes(x.status)).slice(0,3),updated:new Date().toLocaleTimeString('en-IN')}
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
 [Siren,'Pending review',d.pending,3],
 [TriangleAlert,'Incident cautions',(w.synthetic||0)+(w.recorded||0),3],
 [Server,'Devices online',(devices.ONLINE||0)+' / '+total,5],
 [MapPinned,'Registered locations',d.locations+d.road_sites,4]]
 return <div className="operations">
 <section className="banner">
 <div><span lang="hi">सड़क सुरक्षा, जीवन रक्षा</span>
 <h1>Road safety overview</h1>
 <p>Updated at {d.updated}</p>
 <button className="primary" onClick={()=>open(3)}>Review incidents <ArrowRight/></button></div>
 <img src="/bend.png" alt=""/></section>
 {error&&<p role="alert">Refresh failed. Showing the last available records.</p>}
 <div className="totals">{metrics.map(([Icon,label,value,i])=><button key={label} onClick={()=>open(i)}><Icon/><span>{label}<strong>{value}</strong></span><ArrowRight/></button>)}</div>
 <div className="desk"><section><div className="row"><h2>Awaiting review</h2><button onClick={()=>open(3)}>All incidents <ArrowRight/></button></div>
 {!d.queue.length&&<p>No incidents awaiting review.</p>}
 {d.queue.map(x=><button className="work" key={x.id} onClick={()=>inspect(x.id)}>
 <span>{x.location?.road_name||'Location unavailable'}<small>{x.source==='sensor'?'Sensor alert':x.simulated?'Simulation':'Recorded footage'} · {new Date(x.created).toLocaleString('en-IN')}</small></span>
 <span>{x.status==='UNRESOLVED'?'On hold':'Review'}</span><ArrowRight/></button>)}</section>
 <section><h2>Road operations</h2>
 {[[5,'Check equipment',(devices.OFFLINE||0)+' offline out of '+total+' devices'],[4,'Inspect road hazards',t?t.candidates+' candidates in Jabalpur':'Open the risk map'],[4,'Deployment plan',p?p.funded+' of '+p.total+' sites funded':'No saved plan']].map(([i,title,note])=><button className="work" key={title} onClick={()=>open(i,title==='Deployment plan')}><span>{title}<small>{note}</small></span><ArrowRight/></button>)}</section></div>
 </div>
}
