import React,{useState,useEffect} from 'react'
const stamp=t=>t?new Date(t*1000).toLocaleString():'Unknown'
export default function Sentinel({api}){
 const [data,set]=useState(null),[scenario,pick]=useState('camera disconnected'),[err,fail]=useState('')
 const [reg,edit]=useState({id:'',location:'',kind:'camera',timeout:60})
 async function refresh(path,body){
   try{
     if(path)await api('infrastructure/'+path,body)
     set(await api('infrastructure/status'));fail('')
   }catch(e){fail(e.message)}
 }
 useEffect(()=>{refresh();const t=setInterval(()=>refresh(),15000);return ()=>clearInterval(t)},[])
 if(!data)return err||'Loading device records…'
 const last=data.last
 return <div className="atlas">
 <h1>Infrastructure</h1><p>Sentinel · Local telemetry and simulated failover. No physical signal delivery is asserted.</p>
 <section className="row my-4"><select aria-label="Device scenario" value={scenario} onChange={e=>pick(e.target.value)}>{data.scenarios.map(s=><option key={s}>{s}</option>)}</select>
 <button className="primary" onClick={()=>refresh('simulate',{scenario})}>Run device simulation</button></section>
 {err&&<p>{err}</p>}
 {last&&<section className="alert mb-4"><div className="row"><h2>Last simulation · {last.fallback}</h2><b>Risk · {last.risk}</b></div>
 <p>{stamp(last.time)} · {last.scenario} · {last.delivery}</p>
 {Object.entries(last.requested).map(([k,v])=><p key={k}>Approach {k} requested {v.mode} · {v.message}</p>)}</section>}
 <section><h2>Device health</h2>
 <p>{data.devices.length} registered · {data.devices.filter(x=>x.status==='ONLINE').length} online · {data.devices.filter(x=>x.status==='OFFLINE').length} offline · {data.maintenance.filter(m=>m.open).length} open maintenance records</p>
 <div className="overflow-auto"><table><thead><tr>{['Device','Location','State','Last heartbeat','Power','Reliable','Recovery'].map(n=><th key={n}>{n}</th>)}</tr></thead><tbody>{data.devices.map(x=><tr key={x.id}><td>{x.id} {x.simulated?'· demo':'· submitted'}</td><td>{x.location}</td><td><b>{x.status}</b></td><td>{stamp(x.last)}</td><td>{String(x.power??'Unknown')}</td><td>{String(x.reliable??'Unknown')}</td><td>{stamp(x.recovered_at)}</td></tr>)}</tbody></table></div>
 <details className="mt-4"><summary>Register a demo device</summary>
 <div className="row my-3">{['id','location','timeout'].map(k=><label key={k}>{k} <input type={k==='timeout'?'number':'text'} value={reg[k]} onChange={e=>edit({...reg,[k]:k==='timeout'?+e.target.value:e.target.value})}/></label>)}<select aria-label="Device type" onChange={e=>edit({...reg,kind:e.target.value})}>{['camera','radar','ir','controller','edge'].map(k=><option key={k}>{k}</option>)}</select><button onClick={()=>refresh('register',reg)}>Register</button></div></details></section>
 <section className="my-4"><h2>Maintenance history</h2><p>Check the site before concluding tampering or theft. Disconnection alone cannot establish either.</p>
 <div className="max-h-72 overflow-auto">{data.events.map(x=><div className="row border-b border-slate-100 py-2" key={x.id}><small>{stamp(x.timestamp)}</small><b>{x.device}</b><span>{x.previous||'New'} → {x.status} {x.recovered?'· Recovered':''}</span></div>)}</div></section>
 </div>
}
