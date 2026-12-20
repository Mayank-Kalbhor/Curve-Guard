import React,{useEffect,useRef,useState} from 'react'
import Voice,{CallHistory} from './Voice'
import {Video,Siren} from 'lucide-react'

export default function CCTV({api,inspect,visible}){
 const [model,setModel]=useState(null),[source,pick]=useState('egm'),[file,upload]=useState(null)
 const [job,update]=useState(null),[busy,wait]=useState(false),[error,fail]=useState('')
 const [seconds,duration]=useState(9),[time,clock]=useState(0),[cams,list]=useState([])
 const [armed,arm]=useState(null),[calling,mark]=useState(false)
 const player=useRef(null)
 const [elapsed,tick]=useState(0)
 const storageKey='curveguard.cctv.active'
 const mounted=useRef(false)
 useEffect(()=>{
  mounted.current=true
  const saved=sessionStorage.getItem(storageKey)
  if(saved){
   const {id,input,limit,start}=JSON.parse(saved)
   pick(input);duration(limit);wait(true)
   follow(id,start).catch(()=>fail('Could not reconnect to the previous analysis. Check the server before starting another run.')).finally(()=>wait(false))
  }
  return ()=>{mounted.current=false}
 },[])
 async function follow(id,start){
  const count=()=>tick(Math.floor((Date.now()-start)/1000))
  count()
  const timer=setInterval(count,1000)
  try{
   while(mounted.current){
    const current=await api('accidents/jobs/'+id)
    if(!mounted.current)return
    update(current)
    if(!['running','queued'].includes(current.state)){
     sessionStorage.removeItem(storageKey)
     if(current.error)fail(current.error)
     return
    }
    await new Promise(resolve=>setTimeout(resolve,650))
   }
  }finally{clearInterval(timer)}
 }
 useEffect(()=>{
  api('accidents/model-status').then(setModel).catch(e=>fail(e.message))
  api('videos').then(list).catch(e=>fail(e.message))
 },[])
 useEffect(()=>{if(!visible){player.current?.pause();arm(null)}},[visible])
 function clear(){update(null);clock(0);fail('')}
 async function run(){
  clear();wait(true);mark(!!armed);arm(null)
  try{
   let key=source
   if(source==='upload'){
    const form=new FormData();form.append('file',file)
    key=(await api('videos/upload',form)).source
   }
   let data=await api('accidents/analyze',{source:key,limit_seconds:seconds,auto_demo:true,voice_revision:armed})
   const start=Date.now()
   sessionStorage.setItem(storageKey,JSON.stringify({id:data.id,input:source,limit:seconds,start}))
   update(data)
   await follow(data.id,start)
  }catch(e){fail(e.message)}finally{wait(false);mark(false)}
 }
 const done=job?.state==='complete'
 const preview=source==='egm'&&model?.sample&&!done
 useEffect(()=>{
  const video=player.current
  if(!video||!visible)return
  if(preview&&busy)video.currentTime=0
  if(done||(preview&&busy))video.play().catch(()=>{})
 },[done,preview,busy])
 const sample=job?.samples?.[Math.min(job.samples.length-1,Math.floor(time*job.fps+.001))]
 const jump=t=>{if(player.current){player.current.pause();player.current.currentTime=t+.25/job.fps;clock(t)}}
 const hits=job?.timeline||[]
 const trigger=job?.events?.[0]
 return <div className="space-y-4">
 <Voice api={api} armed={armed} arm={arm} busy={busy} calling={calling}/>
 <section><div className="row"><h2>Recorded CCTV</h2><span className="pill"><Siren/>{armed||calling?'Automatic test calls':'Automatic SOS · Local simulation'}</span></div>
 <div className="row my-4">
 <select aria-label="CCTV source" disabled={busy} value={source} onChange={e=>{arm(null);pick(e.target.value);clear()}}>
 <option value="egm">EGM intersection · Accident sample</option>
 {cams.map(c=><option key={c} value={c}>RoundaboutHD · {c}</option>)}
 <option value="upload">Upload CCTV video</option></select>
 {source==='upload'&&<input aria-label="CCTV file" type="file" disabled={busy} accept=".mp4,.avi,.mov,.webm" onChange={e=>{arm(null);upload(e.target.files[0]);clear()}}/>}
 <label>First <input type="number" disabled={busy} min="1" max="30" value={seconds} onChange={e=>{duration(+e.target.value);clear()}}/> seconds</label>
 <button className="primary" onClick={run} disabled={busy||!model?.available||!model.sample&&source==='egm'||seconds<1||seconds>30||source==='upload'&&!file}><Video/>{busy?'Analysing…':armed?'Analyse and call test phones':'Analyse CCTV'}</button>
 {busy&&job&&<button disabled={job.cancel} onClick={()=>api('accidents/jobs/'+job.id+'/cancel',{}).catch(e=>fail(e.message))}>Cancel</button>}
 </div>
 <p>{model?.message||'Checking model files…'}</p>
 {model&&!model.sample&&source==='egm'&&<p>EGM recording unavailable. Choose another recording or upload a video up to 250 MiB.</p>}
 <p className="mt-2">Three accident detections at 50% or higher over at least 0.5 s trigger a mock medical and police notification during analysis. Gaps over 1 s restart the count. Phone calls require separate opt-in above.</p>
 {error&&<p role="alert" className="text-red-800">{error}</p>}</section>
 {job?.voice_status&&<section role="status">{job.voice_status}<CallHistory api={api} incident={trigger?.id}/></section>}
 {preview&&<section>
 <div className="row"><h2>Original CCTV footage</h2><small>{busy?'Preview loops until the AI replay is ready':'Preview without detection boxes'}</small></div>
 <video ref={player} controls muted playsInline preload="auto" loop={busy} aria-label="Original CCTV" src="/egm-preview.mp4"
 onTimeUpdate={e=>{const v=e.currentTarget;if(busy&&v.currentTime>=seconds&&!v.paused)v.currentTime=0}}
 onError={()=>fail('Sample preview unavailable. You can still run detection.')}/>
 </section>}
 {job&&<div className="grid lg:grid-cols-[2fr_1fr] gap-4 items-start">
 <section className="min-w-0"><div className="row"><h2>{done?'Annotated playback':busy&&!job.frames?job.state==='queued'?'Waiting for detector':job.device?'Reading first frame':'Loading detector':busy?'Analysing CCTV':job.state}</h2>
 <span className="tabular-nums">{busy&&elapsed+' s elapsed'} {(!busy||job.frames>0)&&((busy?' · ':'')+(job.frames||0)+' frames · '+job.progress+'%')}</span></div>
 {busy&&<><progress aria-label="CCTV analysis" className="w-full my-3" style={{accentColor:'var(--accent)'}} value={job.frames?job.progress:undefined} max="100"/>
 <p>{job.cancel?'Cancellation requested. Waiting for the current step to finish.':job.frames?'Processing footage and saving evidence…':elapsed>=60?'Still waiting for the first frame. The server is responding. You can leave this tab and return without restarting.':'Initial setup can take over a minute. Frame progress appears once processing starts.'}</p></>}
 {done&&<>
 <video ref={player} controls muted playsInline preload="auto" aria-label="Annotated CCTV" src={'/api/accidents/jobs/'+job.id+'/playback'} onTimeUpdate={e=>clock(e.target.currentTime)} onError={()=>fail('Playback unavailable. Run the analysis again.')}/>
 <div className="row tabular-nums"><b>{time.toFixed(2)} s · {sample?.state.replaceAll('_',' ')}</b><span>Raw model score {sample?.score==null?'—':(100*sample.score).toFixed(1)+'%'}</span></div>
 <div className="relative h-3 rounded my-4 bg-slate-200 overflow-hidden">{hits.map(h=><span key={h.seconds} className="absolute h-full w-1 bg-amber-500" style={{left:h.seconds*job.fps/job.frames*100+'%'}}/>)}<i className="absolute w-0.5 h-full bg-slate-900" style={{left:Math.min(99.5,time*job.fps/job.frames*100)+'%'}}/></div>
 <p>Amber marks show frames with accident boxes. Select a frame below to pause on it.</p>
 <div className="flex gap-2 overflow-auto py-2">{hits.map(h=><button className="shrink-0" key={h.seconds} onClick={()=>jump(h.seconds)}>{h.seconds.toFixed(2)} s · {Math.round(100*Math.max(...h.boxes.map(b=>b.score)))}%</button>)}</div>
 </>}</section>
 <aside className="space-y-4"><section aria-live="polite" className={trigger?'alert':''}><h2>{trigger?'Simulated SOS recorded':done?'No SOS triggered':'Monitoring for candidates'}</h2>
 {job.events.map(e=><div key={e.id} className="my-3"><b>{e.seconds.toFixed(2)} s · {(100*e.score).toFixed(1)}% score</b><p>{e.delivery} · {e.id.slice(0,7)}</p>
 {done&&<button className="my-2" onClick={()=>jump(e.seconds)}>Show trigger frame</button>}
 <button className="primary" onClick={()=>inspect(e.id)}>Open Emergency SOS</button></div>)}
 {trigger&&!job.voice_status&&<p>Playback and repeat runs of the same sample reuse the saved event.</p>}</section>
 <section><h2>{job.model||'Detector'}</h2><p>{job.frames?[(job.device||'').toUpperCase(),hits.length+' positive frames'].filter(Boolean).join(' · '):'No frames processed yet'}</p>
 {job.inference_s>0&&<p>{(job.frames/job.inference_s).toFixed(1)} inference FPS</p>}</section></aside></div>}
 <p>Recorded footage only. Scores measure model output. False alarms and missed collisions have occurred. A mock SOS does not verify a crash or injuries.</p>
 </div>
}
