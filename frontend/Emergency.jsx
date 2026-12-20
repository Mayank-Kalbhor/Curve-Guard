import React,{useEffect,useState} from 'react'
import {CallHistory} from './Voice'
import {Download,MapPin} from 'lucide-react'

import './sos.css'

const states={PENDING_VERIFICATION:'Needs review',UNRESOLVED:'On hold',SOS_READY:'Ready for SOS',SIMULATED_DISPATCH:'SOS simulated',ACKNOWLEDGED:'Acknowledged',RESPONDING:'Responding',RESOLVED:'Resolved',REJECTED:'Dismissed'}
const guidance={
 PENDING_VERIFICATION:'Check the evidence before confirming.',
 UNRESOLVED:'Review this alert when more information is available.',
 SOS_READY:'Choose who should receive the simulated SOS.',
 SIMULATED_DISPATCH:'Acknowledge the simulated alert.',
 ACKNOWLEDGED:'Mark the response as underway or resolve the incident.',
 RESPONDING:'Resolve when the exercise is complete.',
 RESOLVED:'Incident resolved.',REJECTED:'Alert dismissed.'
}
const title=r=>r.source==='sensor'?'Sensor alert':r.source==='simulation'?'Simulated road collision':r.simulated?'Blind corner exercise':'Recorded video alert'
const services=['medical','police','fire-rescue','maintenance']
const actions={
 PENDING_VERIFICATION:['verify','defer','reject'],UNRESOLVED:['verify','reject'],
 SOS_READY:['sos','resolve'],SIMULATED_DISPATCH:['acknowledge'],ACKNOWLEDGED:['respond','resolve'],RESPONDING:['resolve']
}
const label=s=>s.replaceAll('_',' ').replaceAll('-',' ')
const date=s=>new Date(s).toLocaleString()
const titles={verify:'Verify incident',defer:'Review later',reject:'Dismiss',sos:'Simulate SOS',acknowledge:'Acknowledge',respond:'Mark responding',resolve:'Resolve'}
async function send(path,body){
 const response=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Curve-Demo':'local-operator'},body:JSON.stringify(body)})
 const data=await response.json()
 if(!response.ok)throw Error(data.detail?.[0]?.msg||data.detail)
 return data
}

export default function Emergency({api,initial}){
 const [model,setModel]=useState(null),[source,pick]=useState('synthetic'),[file,upload]=useState(null)
 const [job,setJob]=useState(null),[error,fail]=useState(''),[busy,wait]=useState(false)
 const [records,save]=useState([]),[id,select]=useState(initial||''),[categories,choose]=useState([])
 const [setup,toggle]=useState(false),[acting,setActing]=useState(false),[loading,loadingSet]=useState(true)
 const [status,show]=useState(null),[method,mode]=useState('detector')
 const real=!['synthetic','sensor'].includes(source)
 const active=records.filter(x=>actions[x.status])
 const chosen=records.find(x=>x.id===id)
 const tab=status||(chosen&&!actions[chosen.status]?'Closed':'Active')
 const visible=tab==='Active'?active:records.filter(x=>!actions[x.status])
 const r=visible.find(x=>x.id===id)||visible[0]
 const url='/api/incidents/'+r?.id
 const list=React.useRef(null)
 useEffect(()=>{
  const row=list.current?.querySelector('[aria-pressed=true]')
  if(!row)return
  const box=list.current.getBoundingClientRect(),item=row.getBoundingClientRect()
  if(item.top<box.top||item.bottom>box.bottom)list.current.scrollTop+=item.top-box.top
 },[r?.id,records.length])
 const latest=React.useRef(0)
 async function refresh(){
  const request=++latest.current
  try{
   const data=await api('incidents')
   if(request===latest.current)save(data)
  }catch(e){fail(e.message)}finally{loadingSet(false)}
 }
 useEffect(()=>{
   api('accidents/model-status').then(setModel).catch(e=>fail(e.message))
   refresh()
   const timer=setInterval(refresh,4000)
   return ()=>clearInterval(timer)
 },[])
 useEffect(()=>{choose(r?.recommended||[])},[r?.id])
 async function run(){
   wait(true);fail('');setJob(null)
   try{
     let key=source
     if(source==='upload'){
       const form=new FormData();form.append('file',file)
       key=(await api('videos/upload',form)).source
     }
     let j=await send('accidents/analyze',{source:key,threshold:0.5,method:real?method:"detector"})
     setJob(j)
     while(['running','queued'].includes(j.state)){
       await new Promise(resolve=>setTimeout(resolve,350))
       j=await api('accidents/jobs/'+j.id)
       setJob(j)
     }
     await refresh()
     if(j.incidents.length){select(j.incidents[0]);show(null);toggle(false)}
   }catch(e){fail(e.message)}finally{wait(false)}
 }
 async function act(action){
   setActing(true);fail('')
   try{
     await send('incidents/'+r.id+'/'+action,{operator:'local-demo',categories})
     select(r.id);show(null)
     await refresh()
   }catch(e){fail(e.message)}finally{setActing(false)}
 }
 return <div className="sos">
 <div className="row"><div><h1>Emergency SOS</h1><p>Review alerts and track the simulated response.</p></div>
 <button aria-expanded={setup} onClick={()=>toggle(!setup)}>{setup?'Close setup':'Create test incident'}</button></div>
 {setup&&<section className="mt-4"><h2>Test incident</h2>
 <div className="flex flex-wrap items-center gap-3 my-3">
 <select aria-label="Analysis input" value={source} disabled={busy} onChange={e=>{pick(e.target.value);setJob(null)}}>
 <option value="synthetic">Blind corner collision</option><option value="sensor">Missing sensor exit</option>
 {import.meta.env.VITE_RENDER_DEMO!=='true'&&<>{model?.sample&&<option value="egm">Recorded CCTV · EGM</option>}<option value="camera01">Camera 01</option><option value="camera02">Camera 02</option><option value="upload">Upload video</option></>}</select>
 {source==='upload'&&<input type="file" disabled={busy} accept=".mp4,.mov,.avi,.webm" onChange={e=>upload(e.target.files[0])}/>}
 {real&&<select aria-label="Review method" disabled={busy} value={method} onChange={e=>mode(e.target.value)}>
 <option value="detector">Accident detector</option><option value="motion">Motion review</option></select>}
 <button className="primary" disabled={busy||(real&&method==='detector'&&!model?.available)||(source==='upload'&&!file)} onClick={run}>{real?'Analyze video':'Run scenario'}</button>
 {busy&&job&&<button onClick={()=>send('accidents/jobs/'+job.id+'/cancel',{}).catch(e=>fail(e.message))}>Cancel</button>}
 </div><p>For manual review only. No calls are placed from this page.</p>
 {real&&method==='detector'&&model&&!model.available&&<p>{model.message}</p>}
 </section>}
 {busy&&<p role="status">Preparing incident… {job?.progress??0}%</p>}
 {!busy&&job&&!job.incidents.length&&<p role="status">{job.error|| (job.state==='cancelled'?'Analysis cancelled.':'No incident found in this run.')}</p>}
 {error&&<p role="alert" className="text-red-800 my-3">{error}</p>}
 <div className="sos-layout">
 <section className="sos-queue"><div className="row"><h2>Incident queue</h2><small>{active.length} open</small></div>
 <div className="flex gap-2 my-4">{['Active','Closed'].map(k=><button key={k} aria-current={k===tab} onClick={()=>{select('');show(k)}}>{k}</button>)}</div>
 {!visible.length&&<p>{loading?'Loading incidents…':tab==='Active'?'No active incidents.':'No closed incidents.'}</p>}
 <div className="sos-list" ref={list}>{visible.map(x=><button key={x.id} aria-pressed={x.id===r?.id} onClick={()=>{select(x.id);show(null)}}>
 <span>{title(x)}</span><small>{date(x.created)}</small><span className="sos-state">{states[x.status]||label(x.status)}</span>
 </button>)}</div></section>
 {!r?<section><h2>{loading?'Loading…':tab==='Active'?'No action needed':'No history yet'}</h2><p>Alerts from Collision Prevention and AI Video Analysis appear here.</p></section>:
 <section className="sos-focus" key={r.id}>
 <div className="row"><h2>{title(r)}</h2><b className="sos-state">{states[r.status]||label(r.status)}</b></div>
 <p className="my-2">{r.simulated?'Simulation':'Recorded footage'} · {date(r.created)}</p>
 <div className="flex items-center gap-2 mb-4"><MapPin size={17}/>{r.location?.road_name||'Location unavailable'} {r.location?.navigation&&<a className="underline" target="_blank" rel="noreferrer" href={r.location.navigation}>Open map</a>}</div>
 <div className="sos-next" aria-live="polite">
 <b>{r.source==='sensor'&&r.status==='PENDING_VERIFICATION'?'Confirm only after an independent check.':guidance[r.status]}</b>
 {r.source==='sensor'&&<p>Sensor report only. A missed exit does not confirm a crash.</p>}
 {r.verification==='MODEL_TRIGGERED_UNVERIFIED'&&<p>AI alert · No human verification</p>}
 {r.notification&&<p>Simulated only · {r.notification.categories.join(', ')}</p>}
 {r.status==='SOS_READY'&&<div className="my-3"><p>Simulated response options</p><div className="flex flex-wrap gap-3">{services.map(s=><label key={s}><input type="checkbox" checked={categories.includes(s)} onChange={()=>choose(categories.includes(s)?categories.filter(c=>c!==s):[...categories,s])}/> {label(s)}</label>)}</div></div>}
 {actions[r.status]&&<div className="flex gap-2 flex-wrap mt-4">{actions[r.status].map((action,i)=><button className={i===0?'primary':''} key={action} disabled={acting||busy||action==='sos'&&!categories.length} onClick={()=>act(action)}>{titles[action]}</button>)}</div>}
 </div>
 <CallHistory key={r.id} api={api} incident={r.id}/>
 {!!r.evidence.length&&<details><summary>View evidence</summary>
 {r.evidence.includes('annotated.jpg')&&<img className="rounded-lg my-3 w-full" alt="Incident evidence" src={url+'/evidence/annotated.jpg'}/>}
 {r.evidence.includes('surrounding.mp4')&&<video preload="none" controls src={url+'/evidence/surrounding.mp4'}/>}</details>}
 <details><summary>Response history</summary>
 {r.timeline.map((x,i)=><p key={i}>{date(x.at)} · {states[x.state]||label(x.state)}</p>)}
 <a className="flex items-center gap-2 font-semibold mt-3" href={url+'/report?download=true'}><Download size={16}/>Download report</a></details>
 </section>}
 </div></div>
}
