import React,{useEffect,useState} from 'react'
import {Radio,Play,Pause,RotateCcw} from 'lucide-react'

const names={camera:'Camera',ir:'IR sensors',radar:'Radar','camera+ir':'Hybrid · Camera + IR',
 'camera+radar':'Hybrid · Camera + radar','camera+backup':'Hybrid · Radar backup'}
const format=(v,u)=>v==null?'Unavailable':Number(v.toFixed(2))+' '+u
const pretty=x=>x.replaceAll('-',' ').replaceAll('_',' ')

export default function Hybrid({api}){
 const [menu,setMenu]=useState(null)
 const [mode,setMode]=useState('camera+ir')
 const [scenario,setScenario]=useState('simultaneous')
 const [data,setData]=useState(null)
 const [index,seek]=useState(0)
 const [playing,play]=useState(false)
 const [error,fail]=useState('')
 useEffect(()=>{api('simulation/scenarios').then(setMenu).catch(e=>fail(e.message))},[])
 useEffect(()=>{
   let current=true
   setData(null);seek(0);play(false);fail('')
   api('simulation/run',{mode,scenario}).then(d=>{if(current)setData(d)}).catch(e=>{if(current)fail(e.message)})
   return ()=>{current=false}
 },[mode,scenario])
 const end=data?.frames.length-1
 useEffect(()=>{
   if(!playing)return
   const timer=setInterval(()=>seek(i=>Math.min(i+1,end)),100)
   return ()=>clearInterval(timer)
 },[playing,end])
 useEffect(()=>{if(index===end)play(false)},[index,end])
 const f=data?.frames[index]
 const options=menu?.scenarios.filter(s=>{
   if(['missed','duplicate','ambiguous','missing-exit'].includes(s))return mode.includes('ir')
   if(s==='camera-failure')return mode.includes('camera')
   if(s==='signal-loss')return mode!=='ir'
   return true
 })
 const events=data?.events.filter(e=>e.time<=f.time)
 return <>
 <h1>Hybrid simulation</h1>
 <p>Synthetic shared bend · No hardware connected. Suspected incidents require verification. No emergency calls are made.</p>
 <section className="my-5 row">
 <label>Source <select aria-label="Hybrid source" value={mode} onChange={e=>{setMode(e.target.value);setScenario('simultaneous')}}>
 {menu?.modes.map(m=><option key={m} value={m}>{names[m]}</option>)}</select></label>
 <label>Scenario <select aria-label="Hybrid scenario" value={scenario} onChange={e=>setScenario(e.target.value)}>
 {options?.map(s=><option key={s} value={s}>{pretty(s)}</option>)}</select></label>
 </section>
 {error||(!f?'Running simulation…':<>
 <section className="mb-4">
 <div className="row"><h2>Collision risk · {f.risk}</h2><b>{f.time.toFixed(1)} / {data.frames[end].time.toFixed(1)} s</b></div>
 <input aria-label="Hybrid timeline" className="w-full my-4" type="range" min={0} max={end} value={index} onChange={e=>{play(false);seek(+e.target.value)}}/>
 <div className="flex gap-2"><button className="primary" onClick={()=>{if(index===end)seek(0);play(!playing)}}>{playing?<Pause/>:<Play/>}{playing?'Pause':'Play'}</button>
 <button onClick={()=>{play(false);seek(0)}}><RotateCcw/> Reset</button></div>
 </section>
 <div className="grid md:grid-cols-2 gap-4">
 {Object.entries(f.lights).map(([side,light])=><section key={side}>
 <div className="row"><h2>Approach {side}</h2><b className="flex items-center gap-2"><span className={'dot '+(light.light==='OFF'?'bg-slate-400':'bg-amber-500')}/>{pretty(light.light)}</b></div>
 <div className={'rounded-lg p-3 my-3 font-bold '+(light.light==='OFF'?'bg-slate-100':'alert')}>{light.message}</div>
 {f.observations.filter(o=>o.approach===side).map(o=><div key={o.vehicle_id} className="border-t border-slate-200 py-3">
 <div className="row"><b>{o.vehicle_id} · {names[o.source]} {o.backup?'backup':''}</b><small>{o.reliable?'Reliable':'Unreliable'} · {o.freshness}</small></div>
 <p>{o.issue||o.direction} · {o.basis} · {o.occupancy}</p>
 <div className="row mt-3">{[['Speed',o.speed_kmh,'km/h'],['Arrival',o.eta,'s'],['Distance',o.distance_m,'m']].map(([k,v,u])=><div key={k}><p>{k}</p><b>{format(o.reliable?v:null,u)}</b></div>)}</div>
 </div>)}
 </section>)}
 <section><h2 className="flex items-center gap-2"><Radio size={20}/> IR trigger events</h2>
 {!events.length&&<p>No beam events at this time.</p>}
 {events.map((e,i)=><p key={i}>{e.time.toFixed(2)} s · {e.approach} {e.beam} · {e.result}</p>)}
 </section>
 <section><h2>Suspected incidents</h2>
 {!f.incidents.length&&<p>No open reports at this time.</p>}
 {f.incidents.map(i=><div key={i.incident_id} className="mt-2"><b>{i.vehicle_id} · {i.reason}</b><p>{i.verification} · {i.action}</p></div>)}
 </section>
 </div>
 <p className="mt-4">IR positions use elapsed time since a beam crossing. An unverified exit keeps caution active. Seek to replay the recorded simulation steps.</p>
 </>)}
 </>
}
