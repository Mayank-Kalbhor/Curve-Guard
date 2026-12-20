import React,{useState as state,useEffect as effect} from 'react'
import {createRoot} from 'react-dom/client'
import {MapPinned,Server,Shield,Siren,Radio,Activity,Video,ChartColumn,Info,Play,Pause,RotateCcw,TriangleAlert,Cctv,CarFront,ArrowRight} from 'lucide-react'
import {GeoRisk} from './Atlas'
import Sentinel from './Sentinel'
import Emergency from './Emergency'
import Voice,{CallHistory} from './Voice'
import CCTV from './CCTV'
import Reports from './Reports'
import Overview from './Overview'
import Road from './Road'
import './style.css'
import './theme.css'
import {Search,Menu,X} from 'lucide-react'

async function api(path,data){
 const r=await fetch('/api/'+path,data===undefined?{}:data instanceof FormData?{method:'POST',body:data}:{method:'POST',headers:{'Content-Type':'application/json','x-curve-demo':'local-operator'},body:JSON.stringify(data)})
 const json=await r.json()
 if(!r.ok)throw Error(json.detail?.[0]?.msg||json.detail||'Request failed')
 return json
}
const hosted=import.meta.env.VITE_RENDER_DEMO==='true'
const clean=s=>s.replaceAll('_',' ')
const tabs=['Overview','Collision Prevention','AI Video Analysis','Emergency SOS','GeoRisk and Planner','Infrastructure Monitoring','Evaluation and Reports']
function App(){
 const [page,set]=state(0),[incident,focus]=state(null)
 const [menu,toggle]=state(false),[query,search]=state(''),[size,resize]=state(100)
 const terms=['home dashboard','simulation warning radar sensors','camera accident cctv footage','incident review alerts response calls','map budget sites hazards','devices faults health','export tests metrics']
 const matches=tabs.map((t,i)=>i).filter(i=>(tabs[i]+' '+terms[i]).toLowerCase().includes(query.trim().toLowerCase()))
 const [planner,plan]=state(false)
 function go(i,planning=false){plan(planning);focus(null);set(i);toggle(false);search('')}
 effect(()=>{window.scrollTo(0,0)},[page])
 return <div className="console" style={{zoom:size/100}}><header>
 <div className="utility"><div className="wrap row"><span><span lang="hi">भारत में सड़क सुरक्षा</span> <span className="english"> / Road Safety in India</span></span>
 <div className="flex">{[90,100,110].map((v,i)=><button key={v} aria-label={'Page size '+v+'%'} aria-pressed={v===size} onClick={()=>resize(v)}>{['A−','A','A+'][i]}</button>)}</div></div></div>
 <div className="wrap mast">
 <div className="logo"><img src="/surakshit.jpeg" alt=""/></div>
 <div className="identity"><span lang="hi">सुरक्षित सड़कें, सुरक्षित भारत</span><strong>CurveGuard — Surakshit Bharat</strong><span>Road Safety Operations Portal</span></div>
 <form role="search" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))search('')}} onSubmit={e=>{e.preventDefault();if(matches.length)go(matches[0])}}>
 <Search size={19}/><input type="search" aria-label="Search portal" placeholder="Search portal" value={query} onChange={e=>search(e.target.value)} onKeyDown={e=>{if(e.key==='Escape')search('')}}/>
 {query.trim()&&<div className="matches">{matches.length?matches.map(i=><button type="button" key={i} onClick={()=>go(i)}>{tabs[i]}</button>):<p>No matching section</p>}</div>}</form>
 <button className="menu" aria-expanded={menu} onClick={()=>toggle(!menu)}>{menu?<X/>:<Menu/>} Menu</button></div>
 <div className="band"><nav className={'wrap '+(menu?'expanded':'')} aria-label="Workspace">{tabs.map((t,i)=><button aria-label={t} key={t} aria-current={page===i} onClick={()=>go(i)}>{['Home','Collision Prevention','AI Video Analysis','Emergency SOS','GeoRisk & Planner','Infrastructure Monitoring','Reports'][i]}</button>)}</nav></div>
 <div className="notice"><div className="wrap"><Info/> {hosted?'Private demo. Simulated equipment and saved metrics. Records are temporary. No phone calls.':'Demonstration portal. Simulated equipment and recorded footage only.'}</div></div>
 </header>
 <main className="wrap">{[<Overview api={api} open={go} inspect={key=>{focus(key);set(3)}}/>,<Demo inspect={key=>{focus(key);set(3)}}/>,<Analysis active={page===2} inspect={key=>{focus(key);set(3)}}/>,<Emergency api={api} initial={incident}/>,<GeoRisk api={api} initialPlan={planner}/>,<Sentinel api={api}/>,<Reports api={api}><About/></Reports>].map((p,i)=><div hidden={page!==i} key={i}>{(page===i||i===2)&&p}</div>)}</main></div>
}
const outcomes={11:'impact',12:'brake'}
function Demo({inspect}){
 const [receipt,report]=state(null),run=React.useRef(null)
 const [armed,arm]=state(null)
 function reset(){arm(null);play(false);seek(0);report(null);run.current=crypto.randomUUID()}
 const [list,save]=state([]),[id,choose]=state(11),[custom,edit]=state(null),[frames,load]=state([]),[i,seek]=state(0),[playing,play]=state(false),[rate,speed]=state(1),[error,fail]=state(''),[reduce,toggle]=state(matchMedia('(prefers-reduced-motion: reduce)').matches)
 const [sensor,setSensor]=state(false)
 const mode=sensor&&id===11?'sensor':outcomes[id]
 const scene=mode?list[0]:list[id]||custom
 effect(()=>{api('scenarios').then(l=>{save(l);edit({...l[0],name:'Custom',expected:''})}).catch(e=>fail(e.message))},[])
 effect(()=>{
 if(!scene)return
 let current=true
 reset();load([]);fail('')
 ;(mode?api('collision/'+mode+'?sensor='+sensor):api('simulate?sensor='+sensor,scene)).then(f=>{if(current)load(f)}).catch(e=>{if(current)fail(e.message)})
 return ()=>{current=false}
 },[scene,mode,sensor])
 const end=frames.length-1
 effect(()=>{
 if(!playing)return
 const timer=setInterval(()=>seek(x=>Math.min(x+1,end)),100/rate)
 return ()=>clearInterval(timer)
 },[playing,end,rate])
 effect(()=>{if(i>=end)play(false)},[i,end])
 const f=frames[i],w=f?.warning
 function record(){
   const key=run.current
   report({pending:true})
   const revision=mode==='impact'?armed:null
   arm(null)
   api('collision/'+mode+'/'+key,{voice_revision:revision}).then(r=>{if(key===run.current)report(r)})
    .catch(e=>{if(key===run.current)report({error:e.message})})
 }
 effect(()=>{
   if(playing&&f?.impact&&!receipt)record()
 },[playing,f,receipt])
 return <div className={reduce?'reduce':''}>
 <div className="row mb-5"><div><h1>Road simulation</h1><p>Synthetic scenario · {scene&&clean(scene.road)}</p></div>
 <div className="flex gap-3 items-center flex-wrap"><div className="flex gap-1" role="group" aria-label="Detection source">
 {[false,true].map(s=><button key={String(s)} aria-pressed={sensor===s} className={sensor===s?'primary':''} onClick={()=>{if(s!==sensor){reset();load([]);setSensor(s)}}}>{s?<Radio/>:<Cctv/>}{s?'Sensors':'Camera'}</button>)}</div>
 <select aria-label="Scenario" value={id} onChange={e=>choose(+e.target.value)}><option value="11">Collision despite warning</option><option value="12">Collision prevented</option>{list.map((s,j)=><option value={j} key={j}>{sensor?s.name.replace("Camera failure","Sensor failure"):s.name}</option>)}<option value={10}>Custom scenario</option></select></div></div>
 {id===10&&<section className="row mb-4"><select aria-label="Road" value={scene.road} onChange={e=>edit({...scene,road:e.target.value,...(e.target.value==='dead_end'?{single:true,tracks:scene.tracks.slice(0,1)}:{})})}>{['blind_corner','sharp_turn','dead_end'].map(s=><option key={s} value={s}>{clean(s)}</option>)}</select>
 <label><input type="checkbox" checked={scene.night} onChange={()=>edit({...scene,night:!scene.night})}/> Night</label>
 {scene.road!=='dead_end'&&<label><input type="checkbox" checked={!scene.single} onChange={()=>edit({...scene,single:!scene.single,tracks:scene.single?[...scene.tracks,list[0].tracks[1]]:scene.tracks.slice(0,1)})}/> Vehicle B</label>}
 {scene.tracks.map((v,k)=><div key={k}>{v.side} {['speed','distance'].map((field,j)=><label key={field}><input type="number" min="0" max={j?300:160} value={v[field]} onChange={e=>edit({...scene,tracks:scene.tracks.map(t=>v===t?{...v,[field]:+e.target.value}:t)})}/>{j?'m':'km/h'} </label>)}</div>)}</section>}
 {error||(!f?'Loading scenario…':<div className="grid lg:grid-cols-[2.15fr_1fr] gap-5">
 <div className="self-start space-y-3"><div className="panel"><Road scene={mode?{...scene,tracks:[{distance:150}]}:scene} frame={f}/>
 <div className="row px-5 py-3 border-b border-slate-200 text-xs text-slate-600"><span className="flex items-center gap-2">{f.sensor?<><Radio size={16}/>IR · 100 / 90 m · Speed radar</>:<><Cctv size={16}/>Camera · {f.camera} m</>} <span className="dot bg-amber-400 ml-3"/> Signal · {f.signal} m</span><label><input type="checkbox" checked={reduce} onChange={()=>toggle(!reduce)}/> Reduce flashing</label></div>
 <div className="p-5"><div className="flex items-center gap-4 mb-4 tabular-nums text-xs">{f.time.toFixed(1)}s<input className="flex-1 min-w-0" aria-label="Timeline" type="range" min="0" max={end} value={i} onChange={e=>{arm(null);play(false);seek(+e.target.value)}}/>{frames[end].time.toFixed(1)}s</div>
 <div className="row"><div className="flex gap-2"><button className="primary" onClick={()=>{if(i===end)reset();play(!playing)}}>{playing?<Pause/>:<Play fill="currentColor"/>}{playing?'Pause':armed?'Play with calls':'Play'}</button><button onClick={reset}><RotateCcw/>Reset</button></div>
 <select aria-label="Playback speed" value={rate} onChange={e=>speed(+e.target.value)}>{[.25,.5,1,1.5,2].map(r=><option value={r} key={r}>{r}×</option>)}</select></div></div></div>
 {mode==='impact'&&<Voice api={api} simulation armed={armed} arm={arm} busy={playing||!!receipt||i!==0} calling={false}/>}
 </div>
 <aside className="grid gap-4 self-start">
 {mode&&<section className={f.impact?'border-red-600 bg-red-50':''}>
 <small>Synthetic · Single-lane bend</small><h2 aria-live="polite">{f.phase}</h2>
 <p>{f.warning_at!=null?'Warning at '+f.warning_at+' s · 80 m from bend':'Both vehicles approach at 36 km/h'}</p>
 {f.impact&&(receipt?.id?<><p>{f.sensor?'Pending operator review':receipt.voice_status||'Simulated SOS · Local only'}</p>
 {receipt.voice_status&&<CallHistory api={api} incident={receipt.id}/>}
 <button className="mt-2" onClick={()=>inspect(receipt.id)}>View incident in Emergency SOS</button></>:receipt?.error?<button onClick={record}>Retry · {receipt.error}</button>:<p>{receipt?'Saving incident…':'Preview only · Play through impact to save'}</p>)}
 </section>}
 <section className={w.light==='OFF'?'':'alert'}><div className="flex gap-2 items-center uppercase text-xs font-bold tracking-wider"><TriangleAlert size={18}/>{clean(w.mode)}</div>
 <h2 className="my-3 text-2xl">{w.message.replace(' - ',' — ')}</h2>
 <div className="row text-sm capitalize">{clean(w.light).toLowerCase()}<b>Collision risk · {f.risk}</b></div></section>
 {f.cars.map((c,k)=><section key={k}><div className="row"><b className="flex gap-2 items-center"><CarFront color={k?'#c7502d':'#2267d1'} size={20}/> Vehicle {c.side}</b><small>{c.reliable?c.phase:'Unreliable'}</small></div>
 {f.sensor&&<div className="mt-3 text-sm"><div className="flex gap-2">{[0,1].map(n=><span key={n} className={'rounded px-2 py-1 '+(c.edges[n]!=null?'bg-teal-100 text-teal-900':'bg-slate-100')}>IR {n+1} · {c.edges[n]!=null?c.edges[n]+' s':'—'}</span>)}</div>
 <p className="mt-1">IR entry speed · {c.ir_speed==null?'—':c.ir_speed+' km/h'}</p></div>}
 <div className="grid grid-cols-2 gap-y-3 my-4">{Object.entries({[f.sensor?'Radar speed':'Speed']:[c.speed,'km/h'],'Distance':[c.reliable&&(!f.sensor||c.radar==="Tracking")?Math.max(c.position,0):null,'m'],'Arrival':[c.eta,'s'],'Stopping distance':[c.stop,'m']}).map(([label,[value,unit]])=><div key={label}><p>{label}</p><strong className="text-lg">{value==null?'—':+value.toFixed(1)} <small>{unit}</small></strong></div>)}</div>
 <div className="row border-t border-slate-200 pt-3"><small>{f.sensor?'Radar':'Camera'} {c.side} · {f.sensor?c.radar:!c.reliable?'Caution':c.position>f.camera?'Waiting':'Reliable'}</small><small>{clean(f.lights[c.side].light).toLowerCase()}</small></div></section>)}
 </aside></div>)}
 <p className="mt-5">{sensor?'IR beams measure entry speed over 10 m. Radar tracks speed and distance. Sensor-only incidents require review and cannot place calls.':mode?'Single-lane simulation · 1.5 s reaction time and 3 m/s² braking in the prevention scenario. Only an explicitly enabled impact run can call verified test phones.':'Constant-speed simulation · Zone overlap represents a potential conflict.'}</p></div>
}
import Insights from './Insights'
function Analysis({active,inspect}){
 const [accident,change]=state(false)
 const container=React.useRef(null)
 effect(()=>{if(!active||accident)container.current?.querySelectorAll('video').forEach(v=>v.pause())},[active,accident])
 const [cam,set]=state('camera01'),[data,save]=state({}),[source,pick]=state('camera01'),[job,update]=state(null),[error,fail]=state(''),[file,upload]=state(null),[seconds,duration]=state(10),[busy,wait]=state(false),[view,mode]=state(false),[videos,list]=state([])
 effect(()=>{api('cameras').then(save).catch(e=>fail(e.message));api('videos').then(list).catch(e=>fail(e.message))},[])
 async function start(){
 wait(true);fail('');update(null)
 try{
 let key=source
 if(source==='upload'){const body=new FormData();body.append('file',file);key=(await api('videos/upload',body)).source}
 let j=await api('analysis/start',{source:key,seconds})
 update(j)
 while(['running','queued'].includes(j.state)){
 await new Promise(r=>setTimeout(r,900))
 j=await api('analysis/'+j.id+'/status');update(j)
 }
 }catch(e){fail(e.message)}finally{wait(false)}
 }
 const done=job?.state==='complete'
 return <div className="analysis"><h1>AI video analysis</h1><div className="flex flex-wrap gap-2 my-4"><button aria-current={!accident} onClick={()=>change(false)}>Vehicle Analysis</button>{!hosted&&<button aria-current={accident} onClick={()=>change(true)}>Accident Detection</button>}</div><div hidden={!accident}>{accident&&<CCTV api={api} inspect={inspect} visible={active}/>}</div><div ref={container} hidden={accident}><p>RoundaboutHD cameras cover separate roundabouts. No shared conflict geometry is available.</p>
 <div className="flex gap-2 my-5"><button aria-current={!view} onClick={()=>mode(false)}>Recorded results</button>{!hosted&&<button aria-current={view} onClick={()=>mode(true)}>New inference</button>}</div>
 {view?<><section><div className="row"><select aria-label="Source" value={source} disabled={busy} onChange={e=>pick(e.target.value)}>{videos.map(c=><option key={c} value={c}>Camera {c.slice(-2)} · calibrated sample</option>)}<option value="upload">Upload · tracking only</option></select>
 {source==='upload'&&<input type="file" accept=".mp4,.avi,.mov,.webm" onChange={e=>upload(e.target.files[0])}/>}
 <label>First <input type="number" min="1" max="300" value={seconds} onChange={e=>duration(+e.target.value)}/> seconds</label>
 <button className="primary" disabled={busy||source==='upload'&&!file} onClick={start}>Start analysis</button>
 {busy&&job&&<button onClick={()=>api('analysis/'+job.id+'/cancel',{}).catch(e=>fail(e.message))}>Cancel</button>}</div>
 <p className="mt-3">Fine-tuned YOLO26n · ByteTrack · 250 MiB upload limit. Speed and physical distance unavailable for uploads.</p>
 {busy&&!job&&'Preparing input…'}
 {job&&<><progress className="w-full my-3" value={job.progress} max="100"/><b>{job.state} · {job.progress}% · {job.device} · {job.frames} frames · {job.observations} tracked observations</b><p>{job.history.join(' → ')}</p>{job.error}</>}</section>
 {done&&<div className="video-grid mt-4"><section><h2>New inference · {job.results.tracks} tracks</h2><p>{job.results.measurements} · {clean(job.results.visibility)}</p><p>Warnings · {job.results.warnings}</p><video controls src={'/api/media/'+job.id}/></section><Insights data={job.results.tables}/></div>}</>:<div className="video-grid">
 <section><div className="row"><h2>Recorded tracking · ByteTrack</h2><select aria-label="Camera" value={cam} onChange={e=>set(e.target.value)}>{['camera01','camera02'].map(c=><option key={c} value={c}>Camera {c.slice(-2)}</option>)}</select></div>
 {hosted?<p className="mt-4">Saved measurements only. Video playback and new AI analysis are available in the local installation.</p>:<><video controls preload="none" src={'/api/media/'+cam} onError={()=>fail('Playback unavailable. Open outputs/tracking/'+cam+'_optimized.mp4 locally.')}/><p>First playback converts the recording to H.264. Insights cover saved results and do not follow playback.</p></>}</section><Insights data={data[cam]||{}}/></div>}
 {error&&<section role="alert">{error}</section>}</div></div>
}
function About(){
 return <>
 <section className="my-5"><h2>Seeing around a bend</h2><p>Trees and terrain can hide approaching vehicles. Two roadside cameras could inform amber signals before the turn, without a driver app.</p>
 <div className="flex items-center gap-3 flex-wrap my-6">{['YOLO26n','ByteTrack','Road ROI','Calibration','Speed & reliability','CV / CTRV / hybrid','Mapped risk','Signals'].map((s,i)=><React.Fragment key={s}>{i>0&&<ArrowRight size={15}/>}<span className="pill">{s}</span></React.Fragment>)}</div>
 <p>React and SVG display FastAPI results. OpenCV, PyTorch and CameraTransform process video. The last two stages run on synthetic geometry in this prototype.</p></section>
 <section><h2>Roadside signals</h2><p>Steady amber asks drivers to slow for a hazard. Flashing amber warns of oncoming traffic. Missing or unreliable observations trigger a caution message. An unlit signal gives no assurance of safety.</p></section>
 <section className="mt-5"><h2>Before deployment</h2><p>Validate sightlines, warning distances, thresholds, braking and flash patterns with traffic engineers. Brightness depends on exposure. Test mapped approaches with synchronized cameras and independent speed references. Live cameras and physical signals are not connected.</p></section></>
}
createRoot(document.getElementById('root')).render(<App/>)
