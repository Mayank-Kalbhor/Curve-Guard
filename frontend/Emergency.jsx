import React,{useEffect,useState} from 'react'
import {Siren,Download,ShieldCheck} from 'lucide-react'

const services=['medical','police','fire-rescue','maintenance']
const actions={
 PENDING_VERIFICATION:['verify','defer','reject'],UNRESOLVED:['verify','reject'],
 SOS_READY:['sos','resolve'],SIMULATED_DISPATCH:['acknowledge'],ACKNOWLEDGED:['respond','resolve'],RESPONDING:['resolve']
}
const label=s=>s.replaceAll('_',' ').replaceAll('-',' ')
const date=s=>new Date(s).toLocaleString()
const titles={verify:'Verify incident',defer:'Keep unresolved',reject:'Reject',sos:'Simulate SOS',acknowledge:'Acknowledge',respond:'Mark responding',resolve:'Resolve'}
async function send(path,body){
 const response=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Curve-Demo':'local-operator'},body:JSON.stringify(body)})
 const data=await response.json()
 if(!response.ok)throw Error(data.detail?.[0]?.msg||data.detail)
 return data
}

export default function Emergency({api}){
 const [model,setModel]=useState(null),[source,pick]=useState('synthetic'),[file,upload]=useState(null)
 const [job,setJob]=useState(null),[error,fail]=useState(''),[busy,wait]=useState(false)
 const [records,save]=useState([]),[id,select]=useState(''),[categories,choose]=useState([])
 const [type,filter]=useState(''),[status,show]=useState(''),[day,setDay]=useState('')
 const [method,mode]=useState("detector")
 const [threshold,score]=useState(.5)
 const r=records.find(x=>x.id===id)
 const url='/api/incidents/'+id
 const real=!['synthetic','sensor'].includes(source)
 const visible=records.filter(x=>(!type||type===x.source)&&(!status||x.status===status)&&(!day||x.created.startsWith(day)))
 async function refresh(){
  try{save(await api('incidents'))}catch(e){fail(e.message)}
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
     let j=await send('accidents/analyze',{source:key,threshold,method:real?method:"detector"})
     setJob(j)
     while(['running','queued'].includes(j.state)){
       await new Promise(resolve=>setTimeout(resolve,350))
       j=await api('accidents/jobs/'+j.id)
       setJob(j)
     }
     await refresh()
     if(j.incidents.length){select(j.incidents[0]);filter('');show('');setDay('')}
   }catch(e){fail(e.message)}finally{wait(false)}
 }
 async function act(action){
   fail('')
   try{
     await send('incidents/'+id+'/'+action,{operator:'local-demo',categories})
     await refresh()
   }catch(e){fail(e.message)}
 }
 return <div>
 <div className="row"><div><h1>Emergency SOS</h1><p>Local operator demonstration · No emergency services are contacted.</p></div>
 <span className="pill"><Siren/> Simulated dispatch only</span></div>
 <section className="my-5">
 <div className="row"><h2>Accident analysis</h2><p>{model?.message||'Checking local accident model…'}</p></div>
 <div className="flex flex-wrap items-center gap-3 my-4">
 <select aria-label="Analysis input" value={source} disabled={busy} onChange={e=>{pick(e.target.value);setJob(null)}}>
 <option value="synthetic">Synthetic · Blind corner impact</option>
 <option value="sensor">Sensor only · Missing exit</option>
 {model?.sample&&<option value="egm">Recorded crash | EGM CCTV</option>}<option value="camera01">Recorded camera 01</option><option value="camera02">Recorded camera 02</option>
 <option value="upload">Upload video</option></select>
 {source==='upload'&&<input type="file" accept=".mp4,.mov,.avi,.webm" onChange={e=>upload(e.target.files[0])}/>}
 {real&&<select aria-label="Review method" disabled={busy} value={method} onChange={e=>{mode(e.target.value);setJob(null)}}>
 <option value="detector">Accident detector</option><option value="motion">Motion review</option></select>}
 {source!=='sensor'&&(!real||method==='detector')&&<label>Threshold <input type="number" min=".01" max="1" step=".05" value={threshold} onChange={e=>score(+e.target.value)}/></label>}
 <button className="primary" disabled={busy||(real&&method==='detector'&&!model?.available)||(source==='upload'&&!file)} onClick={run}>{real?'Analyze video':'Run scenario'}</button>
 {busy&&job&&<button onClick={()=>send('accidents/jobs/'+job.id+'/cancel',{}).catch(e=>fail(e.message))}>Cancel</button>}
 </div>
 {source==='synthetic'&&<p>Two approaching vehicles · HIGH risk · Both lights flash · Scripted impact at 4.5 s · Operator review</p>}
 {source==='sensor'&&<p>IR simulation · An overdue exit may reflect traffic or sensor failure. No visual confirmation.</p>}
 {real&&<p>Recorded analysis only. {method==='motion'?'Motion cues require review. Uncalibrated footage uses image movement only.':'The detector flagged ordinary traffic during testing. Review the footage even when scores are high. No alert does not rule out a crash.'}</p>}
 {job?.frames>0&&<p>{job.frames} frames processed | {job.elapsed_s?.toFixed(1)} s | {job.method}</p>}
 {job&&<><progress className="w-full mt-3" value={job.progress} max="100"/><p>{job.state} · {job.progress}% · {job.incidents.length} incident(s) {job.error}</p>
 {job.timeline.length>0&&<details><summary>{job.synthetic?'Scripted':'Detection'} timeline · {job.timeline.length} samples</summary>
 <div className="max-h-48 overflow-auto">{job.timeline.map(t=><p key={t.seconds}>{t.seconds.toFixed(2)} s · {label(t.state)} · {t.boxes.map(b=>b.score==null?'Motion cue':b.score.toFixed(2)).join(', ')}</p>)}</div></details>}</>}
 </section>
 {error&&<section role="alert" className="alert">{error}</section>}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
 {Object.entries({'Active':records.filter(x=>actions[x.status]).length,'Pending':records.filter(x=>x.status==='PENDING_VERIFICATION').length,
 'Verified':records.filter(x=>x.verification==='OPERATOR_CONFIRMED').length,'Simulated SOS':records.filter(x=>x.notification).length,
 'Resolved':records.filter(x=>x.status==='RESOLVED').length}).map(([k,v])=><section key={k}><p>{k}</p><b className="text-2xl">{v}</b></section>)}
 </div>
 <div className="grid lg:grid-cols-[1fr_1.65fr] gap-5 items-start">
 <section><h2>Incident queue</h2>
 <div className="flex flex-wrap gap-2 my-4">
 <select aria-label="Source filter" value={type} onChange={e=>filter(e.target.value)}><option value="">All sources</option><option value="camera">Camera</option><option value="sensor">Sensor</option></select>
 <select aria-label="Status filter" value={status} onChange={e=>show(e.target.value)}><option value="">All states</option>{[...new Set(records.map(x=>x.status))].map(s=><option key={s} value={s}>{label(s)}</option>)}</select>
 <input type="date" aria-label="UTC date" value={day} onChange={e=>setDay(e.target.value)}/></div>
 {!visible.length&&<p>No matching reports.</p>}
 <div className="max-h-[580px] overflow-auto">{visible.map(x=><button key={x.id} className="w-full my-2 block! text-left" aria-current={x.id===id} onClick={()=>select(x.id)}>
 {x.simulated?'Demo · ':''}{x.device_id} · {x.id.slice(0,7)}<br/>{label(x.status)}<br/>{date(x.created)}</button>)}</div>
 </section>
 {!r?<section><h2>Incident review</h2><p>Run a scenario or choose an incident to inspect its evidence and response history.</p></section>:
 <section className="break-words">
 <div className="row"><h2>{label(r.category)}</h2><b>{label(r.status)}</b></div>
 <p>{r.id} · {date(r.created)}</p><p>{r.simulated?'Synthetic':'Recorded'} · {r.source} · {r.device_id} · Source time {r.event_time_seconds.toFixed(2)} s</p>
 <p>{r.location?.road_name||'Location unavailable'} · {r.location?.navigation?<a className="underline" target="_blank" rel="noreferrer" href={r.location.navigation}>Open route</a>:'GPS unavailable'}</p>
 <div className={'my-4 rounded-lg p-3 '+(r.warning==='SYSTEM_CAUTION'?'alert':'bg-slate-100')}><b>{label(r.warning)}</b> · {label(r.verification)}</div>
 <p>Previous risk · {r.related_risk||'Unavailable'} | Model confidence · {r.model_confidence??'Unavailable'}</p>
 <p>{r.supporting_evidence.join(' · ')}</p>
 {r.source==='sensor'&&<p>Sensor report only. Verify locally before taking action.</p>}
 {!r.evidence.length&&<p>No footage attached.</p>}
 {r.evidence.includes('annotated.jpg')&&<img className="rounded-lg my-3 w-full" alt="Incident evidence" src={url+'/evidence/annotated.jpg'}/>}
 {r.evidence.includes('surrounding.mp4')&&<video controls src={url+'/evidence/surrounding.mp4'}/>}
 <details><summary>Vehicle observations and detection timeline</summary><pre className="text-xs overflow-auto max-h-56">{JSON.stringify({vehicles:r.vehicles,detections:r.detections},null,2)}</pre></details>
 {r.status==='SOS_READY'&&<div className="my-4"><b>Simulated response options</b><div className="row mt-2">{services.map(s=><label key={s}><input type="checkbox" checked={categories.includes(s)} onChange={()=>choose(categories.includes(s)?categories.filter(c=>c!==s):[...categories,s])}/> {label(s)}</label>)}</div></div>}
 <div className="my-4 flex gap-2 flex-wrap">{actions[r.status]?.map(action=><button key={action} disabled={action==='sos'&&!categories.length} onClick={()=>act(action)}>{titles[action]}</button>)}</div>
 {r.notification&&<p>Simulated only · {r.notification.categories.join(', ')}</p>}
 <h2 className="flex items-center gap-2"><ShieldCheck size={18}/>Response history</h2>
 {r.timeline.map((x,i)=><p key={i}>{date(x.at)} · {label(x.state)} · {x.operator}</p>)}
 <div className="row mt-4"><a className="flex items-center gap-2 font-semibold" href={url+'/report?download=true'}><Download size={16}/>Download report</a><a href={url+'/report'} download="incident.json">JSON</a></div>
 </section>}
 </div></div>
}
