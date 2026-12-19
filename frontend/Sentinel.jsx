import React,{useState,useEffect,useRef} from 'react'
import {Cctv,Radio,ScanLine,Cpu,TrafficCone,Plus,RefreshCw,ChevronDown,Play,RotateCcw,CheckCircle2,AlertTriangle,WifiOff,Layers,History} from 'lucide-react'
import './sentinel.css'

const stamp=t=>t?new Date(t*1000).toLocaleString():'—'
const types={camera:['Camera',Cctv],radar:['Speed radar',Radio],ir:['IR sensor',ScanLine],controller:['Warning lights',TrafficCone],edge:['Edge computer',Cpu]}
const labels={ONLINE:'Online',OFFLINE:'Offline',DEGRADED:'Degraded',OBSTRUCTED:'Blocked',SUSPECTED_TAMPER:'Check tampering',MAINTENANCE_REQUIRED:'Needs service',UNKNOWN:'No data',THEFT_CONFIRMED:'Theft confirmed'}
const groups=['All devices','Online','Offline','Needs attention']
const group=d=>d.status==='ONLINE'?1:d.status==='OFFLINE'?2:3
const pretty=s=>s[0].toUpperCase()+s.slice(1)
const yes=v=>v==null?'Unknown':v?'Yes':'No'
const initial={id:'',location:'',kind:'camera',timeout:60}
function reason(d){
 switch(d.status){
 case 'ONLINE':return 'Receiving usable updates.'
 case 'UNKNOWN':return d.last?'Waiting for connectivity information.':'Waiting for the first heartbeat.'
 case 'OFFLINE':return d.power===false?'Power loss reported.':d.connected===false?'Device disconnected.':'Heartbeat timed out. Check power and connectivity.'
 case 'OBSTRUCTED':return 'Check the lens for dirt or an obstruction.'
 case 'MAINTENANCE_REQUIRED':return d.frozen?'Video appears frozen. Check the feed.':'Check camera position and calibration.'
 case 'SUSPECTED_TAMPER':return 'Tamper switch triggered. Inspect the device before reporting theft.'
 case 'DEGRADED':return d.kind==='controller'?'No acknowledgment from the lights.':d.reliable?'Measurement expired or missing.':'Measurement reliability is unconfirmed.'
 default:return labels[d.status]
 }
}
function Log({events}){
 return <div className="device-log">{!events.length&&<p>No recent changes.</p>}{events.map(e=><div key={e.id}><b>{e.device}</b><span>{labels[e.previous]||'New'} → {labels[e.status]}{e.recovered?' · Recovered':''}</span><small>{stamp(e.timestamp)}</small></div>)}</div>
}
function Device({d,events}){
 const [kind,Icon]=types[d.kind]
 return <details className="device-line">
 <summary><span className="device-icon"><Icon size={19}/></span>
 <span>{kind} <small>{d.simulated?'Demo':'Submitted'}</small><small className="block">{d.id} · {d.location}</small></span>
 <span className={'health tone'+group(d)}>{labels[d.status]}</span><ChevronDown size={16}/></summary>
 <div className="device-info"><b>{reason(d)}</b>
 <dl>{Object.entries({'Last heartbeat':stamp(d.last),'Timeout':d.timeout+' s','Power on':yes(d.power),'Reliable reading':yes(d.reliable),'Last recovery':stamp(d.recovered_at),'Connected at last update':yes(d.connected)}).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
 <Log events={events.filter(e=>e.device===d.id).slice(0,3)}/></div>
 </details>
}
function Result({last}){
 if(!last)return <p className="mt-4">Run a test to see which device takes over and whether the lights respond.</p>
 const backup=last.fallback==='radar backup',missing=last.fallback==='monitoring unavailable'
 const confirmed=last.delivery==='simulated acknowledgment'
 return <div className="scenario-result" aria-live="polite">
 <small>Last simulation · {last.fallback}</small>
 <h2>{pretty(last.scenario)}</h2><p>{stamp(last.time)}</p>
 <div className="test-path">{['camera','radar','controller'].map(k=>{
 const device=last.devices.find(d=>d.kind===k)
 if(!device)return null
 const [title,Icon]=types[k]
 return <div key={k}><Icon size={22}/>{title}<span className={'tone'+group(device)}>{labels[device.status]}</span></div>
 })}</div>
 <b>{missing?'No usable vehicle readings':backup?'Radar took over':last.fallback==='camera only'?'Camera continued without radar':'Camera was the primary source'}</b>
 <p>{missing?'Collision risk could not be assessed.': 'Simulated collision risk · '+last.risk} {confirmed?'The simulated controller acknowledged the request.':'Warning delivery was not confirmed.'}</p>
 <details><summary>Warning requests</summary>{Object.entries(last.requested).map(([side,v])=><p key={side}>Approach {side} · {v.light.replaceAll('_',' ')} · {v.message}</p>)}</details>
 </div>
}
export default function Sentinel({api}){
 const [data,set]=useState(null),[scenario,pick]=useState('camera disconnected'),[err,fail]=useState('')
 const [reg,edit]=useState(initial),[filter,choose]=useState(0),[adding,show]=useState(false)
 const [busy,wait]=useState(false),[updated,stampUpdate]=useState(null),[notice,tell]=useState('')
 const pending=useRef(false),sequence=useRef(0)
 async function refresh(path,body){
  if(pending.current&&!path)return
  pending.current=true
  const request=++sequence.current
  if(path)wait(true)
  try{
   if(path)await api('infrastructure/'+path,body)
   const status=await api('infrastructure/status')
   if(request!==sequence.current)return
   set(status);stampUpdate(new Date().toLocaleTimeString());fail('')
   if(path){
    choose(0)
    tell(path==='register'?body.id+' registered. Waiting for its first heartbeat.':'')
    if(path==='register'){show(false);edit(initial)}
   }
  }catch(e){if(request===sequence.current)fail(e.message)}finally{if(request===sequence.current){pending.current=false;wait(false)}}
 }
 useEffect(()=>{refresh();const timer=setInterval(()=>refresh(),15000);return ()=>clearInterval(timer)},[])
 if(!data)return <section>{err||'Loading devices…'}{err&&<button onClick={()=>refresh()}>Retry</button>}</section>
 const devices=data.devices.filter(d=>!filter||group(d)===filter)
 return <div className="monitor">
 <div className="row"><div><h1>Infrastructure monitoring</h1><p>Updated {updated} · Refreshes every 15 seconds</p></div>
 <div className="flex gap-2"><button aria-label="Refresh device health" onClick={()=>refresh()}><RefreshCw/></button><button className="primary" onClick={()=>show(!adding)}><Plus/>{adding?'Close form':'Add device'}</button></div></div>
 {err&&<p role="alert" className="text-red-800">{err}</p>}
 {notice&&<p role="status">{notice}</p>}
 {adding&&<section className="atlas"><h2>Register a demo device</h2>
 <form onSubmit={e=>{e.preventDefault();refresh('register',reg)}}>
 {['id','location','timeout'].map((k,i)=><label key={k}>{['Device ID','Location ID','Timeout (seconds)'][i]}
 <input required type={i===2?'number':'text'} min={1} max={86400} maxLength={80} value={reg[k]} onChange={e=>edit({...reg,[k]:i===2?+e.target.value:e.target.value})}/></label>)}
 <label>Device type<select className="block w-full" value={reg.kind} onChange={e=>edit({...reg,kind:e.target.value})}>{Object.entries(types).map(([k,[name]])=><option key={k} value={k}>{name}</option>)}</select></label>
 <button disabled={busy}>Register</button></form><p>Registration creates a record. A heartbeat is needed to bring it online.</p></section>}
 <div className="health-filters">{groups.map((label,i)=>{
 const Icon=[Layers,CheckCircle2,WifiOff,AlertTriangle][i]
 return <button className={'tone'+i} key={label} aria-pressed={filter===i} onClick={()=>choose(i)}>
 <Icon/><span>{label}</span><strong>{i?data.devices.filter(d=>group(d)===i).length:data.devices.length}</strong></button>
 })}</div>
 <div className="monitor-grid">
 <section><h2>Device health</h2><p>Select a device to see its status, last heartbeat and recent changes.</p>
 {!devices.length&&<p className="py-6">No devices in this group.</p>}
 {devices.map(d=><Device key={d.id} d={d} events={data.events}/>)}</section>
 <aside><section><h2>Test a device failure</h2><p>Simulate a fault at the demo bend. No physical devices are affected.</p>
 <select className="w-full my-3" aria-label="Device scenario" disabled={busy} value={scenario} onChange={e=>pick(e.target.value)}>{data.scenarios.map(s=><option key={s} value={s}>{pretty(s)}</option>)}</select>
 <div className="flex gap-2 flex-wrap"><button className="primary" disabled={busy} onClick={()=>refresh('simulate',{scenario})}><Play/>Run device simulation</button>
 <button disabled={busy} onClick={()=>{pick('device recovery');refresh('simulate',{scenario:'device recovery'})}}><RotateCcw/>Restore demo</button></div>
 {busy?<p role="status" className="mt-4">Updating device health…</p>:<Result last={data.last}/>}
 <p className="mt-3">Restore demo resets the five test devices for 5 minutes. Other registrations stay unchanged.</p></section>
 <section><details><summary className="log-title"><History size={18}/>Maintenance history <ChevronDown size={16}/></summary>
 <p>Up to 100 recent changes across all devices.</p><Log events={data.events}/></details>
 <p>{data.maintenance.filter(m=>m.open).length} open maintenance records</p></section></aside>
 </div></div>
}
