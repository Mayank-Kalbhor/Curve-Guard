import React,{useState as state,useEffect as effect} from 'react'
import {createRoot} from 'react-dom/client'
import {MapPinned,Navigation,Server,Shield,Siren,Radio,Activity,Video,ChartColumn,Info,Play,Pause,RotateCcw,Sun,Moon,TriangleAlert,Cctv,CarFront,ArrowRight} from 'lucide-react'
import {GeoRisk} from './Atlas'
import Drive from './Drive'
import Sentinel from './Sentinel'
import Emergency from './Emergency'
import Hybrid from './Hybrid'
import Overview from './Overview'
import Road from './Road'
import './style.css'

async function api(path,data){
 const r=await fetch('/api/'+path,data===undefined?{}:data instanceof FormData?{method:'POST',body:data}:{method:'POST',headers:{'Content-Type':'application/json','x-curve-demo':'local-operator'},body:JSON.stringify(data)})
 const json=await r.json()
 if(!r.ok)throw Error(json.detail?.[0]?.msg||json.detail||'Request failed')
 return json
}
const clean=s=>s.replaceAll('_',' ')
const tabs=['Overview','Collision Prevention','AI Video Analysis','Hybrid Sensors','Emergency SOS','GeoRisk and Planner','Infrastructure Monitoring','Driver Assistance','Evaluation and Reports']
function App(){
 const [page,set]=state(0)
 return <><header><div className="wrap flex items-center justify-between flex-wrap gap-3">
 <div className="flex items-center gap-3"><div className="logo"><Shield size={26} strokeWidth={2.5}/></div><div><strong className="text-xl tracking-tight">CurveGuard AI</strong><div className="text-xs text-slate-500">Predict. Warn. Protect.</div></div></div>
 <nav>{tabs.map((t,i)=>{const Icon=[Activity,Shield,Video,Radio,Siren,MapPinned,Server,Navigation,ChartColumn][i];return <button key={t} aria-current={page===i} onClick={()=>set(i)}><Icon size={17}/>{t}</button>})}</nav></div></header>
 <main className="wrap">{[<Overview api={api} open={set}/>,<Demo/>,<Analysis/>,<Hybrid api={api}/>,<Emergency api={api}/>,<GeoRisk api={api}/>,<Sentinel api={api}/>,<Drive api={api}/>,<><Results/><About/></>].map((p,i)=><div hidden={page!==i} key={i}>{(page===i||i===2)&&p}</div>)}</main></>
}
function Demo(){
 const [list,save]=state([]),[id,choose]=state(0),[custom,edit]=state(null),[frames,load]=state([]),[i,seek]=state(0),[playing,play]=state(false),[rate,speed]=state(1),[error,fail]=state(''),[reduce,toggle]=state(matchMedia('(prefers-reduced-motion: reduce)').matches)
 const scene=list[id]||custom
 effect(()=>{api('scenarios').then(l=>{save(l);edit({...l[0],name:'Custom',expected:''})}).catch(e=>fail(e.message))},[])
 effect(()=>{
 if(!scene)return
 let current=true
 play(false);seek(0);load([]);fail('')
 api('simulate',scene).then(f=>{if(current)load(f)}).catch(e=>{if(current)fail(e.message)})
 return ()=>{current=false}
 },[scene])
 const end=frames.length-1
 effect(()=>{
 if(!playing)return
 const timer=setInterval(()=>seek(x=>Math.min(x+1,end)),100/rate)
 return ()=>clearInterval(timer)
 },[playing,end,rate])
 effect(()=>{if(i>=end)play(false)},[i,end])
 const f=frames[i],w=f?.warning
 return <div className={reduce?'reduce':''}>
 <div className="row mb-5"><div><h1>Road simulation</h1><p>Synthetic scenario · {scene&&clean(scene.road)}</p></div>
 <div className="flex gap-3 items-center flex-wrap"><span className="pill">{scene?.night?<Moon/>:<Sun/>}{scene?.night?'Night':'Day'}</span>
 <select aria-label="Scenario" value={id} onChange={e=>choose(+e.target.value)}>{list.map((s,j)=><option value={j} key={j}>{s.name}</option>)}<option value={10}>Custom scenario</option></select></div></div>
 {id===10&&<section className="row mb-4"><select aria-label="Road" value={scene.road} onChange={e=>edit({...scene,road:e.target.value,...(e.target.value==='dead_end'?{single:true,tracks:scene.tracks.slice(0,1)}:{})})}>{['blind_corner','sharp_turn','dead_end'].map(s=><option key={s} value={s}>{clean(s)}</option>)}</select>
 <label><input type="checkbox" checked={scene.night} onChange={()=>edit({...scene,night:!scene.night})}/> Night</label>
 {scene.road!=='dead_end'&&<label><input type="checkbox" checked={!scene.single} onChange={()=>edit({...scene,single:!scene.single,tracks:scene.single?[...scene.tracks,list[0].tracks[1]]:scene.tracks.slice(0,1)})}/> Vehicle B</label>}
 {scene.tracks.map((v,k)=><div key={k}>{v.side} {['speed','distance'].map((field,j)=><label key={field}><input type="number" min="0" max={j?300:160} value={v[field]} onChange={e=>edit({...scene,tracks:scene.tracks.map(t=>v===t?{...v,[field]:+e.target.value}:t)})}/>{j?'m':'km/h'} </label>)}</div>)}</section>}
 {error||(!f?'Loading scenario…':<div className="grid lg:grid-cols-[2.15fr_1fr] gap-5">
 <div className="panel self-start"><Road scene={scene} frame={f}/>
 <div className="row px-5 py-3 border-b border-slate-200 text-xs text-slate-600"><span className="flex items-center gap-2"><Cctv size={16}/> Camera ? {f.camera} m <span className="dot bg-amber-400 ml-3"/> Signal ? {f.signal} m</span><label><input type="checkbox" checked={reduce} onChange={()=>toggle(!reduce)}/> Reduce flashing</label></div>
 <div className="p-5"><div className="flex items-center gap-4 mb-4 tabular-nums text-xs">{f.time.toFixed(1)}s<input className="flex-1 min-w-0" aria-label="Timeline" type="range" min="0" max={end} value={i} onChange={e=>{play(false);seek(+e.target.value)}}/>{frames[end].time.toFixed(1)}s</div>
 <div className="row"><div className="flex gap-2"><button className="primary" onClick={()=>{if(i===end)seek(0);play(!playing)}}>{playing?<Pause/>:<Play fill="currentColor"/>}{playing?'Pause':'Play'}</button><button onClick={()=>{play(false);seek(0)}}><RotateCcw/>Reset</button></div>
 <select aria-label="Playback speed" value={rate} onChange={e=>speed(+e.target.value)}>{[.25,.5,1,1.5,2].map(r=><option value={r} key={r}>{r}×</option>)}</select></div></div></div>
 <aside className="grid gap-4 self-start">
 <section className={w.light==='OFF'?'':'alert'}><div className="flex gap-2 items-center uppercase text-xs font-bold tracking-wider"><TriangleAlert size={18}/>{clean(w.mode)}</div>
 <h2 className="my-3 text-2xl">{w.message.replace(' - ',' — ')}</h2>
 <div className="row text-sm capitalize">{clean(w.light).toLowerCase()}<b>Collision risk · {f.risk}</b></div></section>
 {f.cars.map((c,k)=><section key={k}><div className="row"><b className="flex gap-2 items-center"><CarFront color={k?'#c7502d':'#2267d1'} size={20}/> Vehicle {c.side}</b><small>{c.reliable?c.phase:'Unreliable'}</small></div>
 <div className="grid grid-cols-2 gap-y-3 my-4">{Object.entries({'Speed':[c.speed,'km/h'],'Distance':[c.reliable?Math.max(c.position,0):null,'m'],'Arrival':[c.eta,'s'],'Stopping distance':[c.stop,'m']}).map(([label,[value,unit]])=><div key={label}><p>{label}</p><strong className="text-lg">{value==null?'—':+value.toFixed(1)} <small>{unit}</small></strong></div>)}</div>
 <div className="row border-t border-slate-200 pt-3"><small>Camera {c.side} · {!c.reliable?'Caution':c.position>f.camera?'Waiting':'Reliable'}</small><small>{clean(f.lights[c.side].light).toLowerCase()}</small></div></section>)}
 </aside></div>)}
 <p className="mt-5">Prototype assumptions · Constant speed, 1.5 s reaction time and 3 m/s² braking. Zone overlap represents a potential conflict.</p></div>
}
function Tables({data}){
 return Object.entries(data).map(([name,rows])=><section key={name} className="mt-4"><h2>{name}</h2><div className="overflow-auto max-h-80"><table><thead><tr>{Object.keys(rows[0]||{}).map(k=><th key={k}>{clean(k)}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i}>{Object.values(r).map((x,j)=><td key={j}>{x===''?'—':isNaN(+x)?clean(x):+Number(x).toFixed(3)}</td>)}</tr>)}</tbody></table></div></section>)
}
function Analysis(){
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
 return <><h1>AI video analysis</h1><p>RoundaboutHD cameras cover separate roundabouts. No shared conflict geometry is available.</p>
 <div className="flex gap-2 my-5"><button aria-current={!view} onClick={()=>mode(false)}>Recorded results</button><button aria-current={view} onClick={()=>mode(true)}>New inference</button></div>
 {view?<><section><div className="row"><select aria-label="Source" value={source} disabled={busy} onChange={e=>pick(e.target.value)}>{videos.map(c=><option key={c} value={c}>Camera {c.slice(-2)} · calibrated sample</option>)}<option value="upload">Upload · tracking only</option></select>
 {source==='upload'&&<input type="file" accept=".mp4,.avi,.mov,.webm" onChange={e=>upload(e.target.files[0])}/>}
 <label>First <input type="number" min="1" max="300" value={seconds} onChange={e=>duration(+e.target.value)}/> seconds</label>
 <button className="primary" disabled={busy||source==='upload'&&!file} onClick={start}>Start analysis</button>
 {busy&&job&&<button onClick={()=>api('analysis/'+job.id+'/cancel',{}).catch(e=>fail(e.message))}>Cancel</button>}</div>
 <p className="mt-3">Fine-tuned YOLO26n · ByteTrack · 250 MiB upload limit. Speed and physical distance unavailable for uploads.</p>
 {busy&&!job&&'Preparing input…'}
 {job&&<><progress className="w-full my-3" value={job.progress} max="100"/><b>{job.state} · {job.progress}% · {job.device} · {job.frames} frames · {job.observations} tracked observations</b><p>{job.history.join(' → ')}</p>{job.error}</>}</section>
 {done&&<><section className="mt-4"><h2>New inference · {job.results.tracks} tracks</h2><p>{job.results.measurements} · {clean(job.results.visibility)}</p><p>Warnings · {job.results.warnings}</p><video controls src={'/api/media/'+job.id}/></section><Tables data={job.results.tables}/></>}</>:<>
 <section><div className="row"><h2>Recorded tracking · ByteTrack</h2><select aria-label="Camera" value={cam} onChange={e=>set(e.target.value)}>{['camera01','camera02'].map(c=><option key={c} value={c}>Camera {c.slice(-2)}</option>)}</select></div>
 <video controls preload="none" src={'/api/media/'+cam} onError={()=>fail('Playback unavailable. Open outputs/tracking/'+cam+'_optimized.mp4 locally.')}/><p>First playback converts the recording to H.264. Tables show samples from the full recording.</p></section><Tables data={data[cam]||{}}/></>}
 {error&&<section role="alert">{error}</section>}</>
}
function Results(){
 const [data,set]=state({}),[error,fail]=state('')
 effect(()=>{Promise.all(['test-results','model-metrics'].map(p=>api(p))).then(([a,b])=>set({...a,...b})).catch(e=>fail(e.message))},[])
 return <><h1>Test results</h1><p>Functional checks exercise synthetic cases. Model validation uses recorded data. Neither establishes real-world accident prevention.</p><p>Speed agreement uses annotation-derived references with shared calibration. Trajectory errors are mean final displacement errors.</p>{error}<Tables data={data}/></>
}
function About(){
 return <><h1>About CurveGuard AI</h1><p>Predict. Warn. Protect.</p>
 <section className="my-5"><h2>Seeing around a bend</h2><p>Trees and terrain can hide approaching vehicles. Two roadside cameras could inform amber signals before the turn, without a driver app.</p>
 <div className="flex items-center gap-3 flex-wrap my-6">{['YOLO26n','ByteTrack','Road ROI','Calibration','Speed & reliability','CV / CTRV / hybrid','Mapped risk','Signals'].map((s,i)=><React.Fragment key={s}>{i>0&&<ArrowRight size={15}/>}<span className="pill">{s}</span></React.Fragment>)}</div>
 <p>React and SVG display FastAPI results. OpenCV, PyTorch and CameraTransform process video. The last two stages run on synthetic geometry in this prototype.</p></section>
 <section><h2>Roadside signals</h2><p>Steady amber asks drivers to slow for a hazard. Flashing amber warns of oncoming traffic. Missing or unreliable observations trigger a caution message. An unlit signal gives no assurance of safety.</p></section>
 <section className="mt-5"><h2>Before deployment</h2><p>Validate sightlines, warning distances, thresholds, braking and flash patterns with traffic engineers. Brightness depends on exposure. Test mapped approaches with synchronized cameras and independent speed references. Live cameras and physical signals are not connected.</p></section></>
}
createRoot(document.getElementById('root')).render(<App/>)
