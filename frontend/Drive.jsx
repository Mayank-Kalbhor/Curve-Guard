import React,{useState,useRef,useEffect} from 'react'
import {LocateFixed,Play,Square,Navigation} from 'lucide-react'

function local(key,otherwise){
 try{return JSON.parse(localStorage.getItem(key))||otherwise}catch{return otherwise}
}
function cache(key,value){
 try{localStorage.setItem(key,JSON.stringify(value))}catch{}
}
// Browser-local location processing. Coordinates never leave this page.
function delta(a,b){
 return [(b[0]-a[0])*111195*Math.cos(a[1]*Math.PI/180),(b[1]-a[1])*111195]
}
export default function Drive({api}){
 const [sites,save]=useState(local('cg-sites',[])),[route,setRoute]=useState(local('cg-route',null))
 const [threshold,set]=useState(150),[voice,toggle]=useState(false),[state,mode]=useState('Ready')
 const [info,show]=useState(null),[active,start]=useState(false)
 const cleanup=useRef(()=>{}),history=useRef({}),session=useRef(0)
 useEffect(()=>{
   api('georisk/sites').then(s=>{save(s);cache('cg-sites',s)}).catch(()=>{})
   api('drive/route').then(r=>{setRoute(r);cache('cg-route',r)}).catch(()=>{})
   return ()=>{session.current++;cleanup.current()}
 },[])
 function stop(message){
   session.current++;cleanup.current();cleanup.current=()=>{};start(false);mode(message)
   if(message!=='Simulated route complete')show(null)
 }
 function run(demo){
  const id=++session.current
  start(true);show(null);mode(demo?'Simulated GPS · Jabalpur':'Awaiting location permission')
  let prev=null
  if(demo)history.current={}
  function update(p,t,acc){
    if(id!==session.current)return
    if(!demo)mode('Browser GPS · local only')
    const v=prev?delta(prev.p,p):[0,0],len=Math.hypot(...v),dt=t-(prev?.t??t)
    const reliable=prev&&dt>0&&dt<=15&&len>Math.max(3,acc+prev.acc)&&len<dt*70&&Math.max(acc,prev.acc)<=30
    const candidates=(demo?[route.site]:sites).map(s=>{
      const w=delta(p,s.point),d=Math.hypot(...w)
      const toward=reliable&&d>acc&&(w[0]*v[0]+w[1]*v[1])>Math.cos(55*Math.PI/180)*d*len&&Math.hypot(...delta(prev.p,s.point))-d>Math.max(2,acc)
      return {...s,d,toward}
    }).sort((a,b)=>Number(!!b.toward)-Number(!!a.toward)||a.d-b.d)
    const next=candidates[0],warn=next?.toward&&next.d<=threshold
    if(warn&&t-(history.current[next.id]??-100)>60){
      history.current[next.id]=t
      if(voice&&window.speechSynthesis)window.speechSynthesis.speak(new SpeechSynthesisUtterance('Caution. Road hazard ahead.'))
    }
    show({next,warn,heading:reliable?Math.round((Math.atan2(...v)*180/Math.PI+360)%360):null})
    if(!prev||reliable||dt>15)prev={p,t,acc}
  }
  if(demo){
    let i=0
    const timer=setInterval(()=>{if(i===route.points.length){stop('Simulated route complete');return}
      update(route.points[i],i,1);i++},650)
    cleanup.current=()=>clearInterval(timer)
  }else{
    if(!navigator.geolocation){stop('GPS unavailable');return}
    const watch=navigator.geolocation.watchPosition(pos=>update([pos.coords.longitude,pos.coords.latitude],pos.timestamp/1000,pos.coords.accuracy),
      err=>{if(id===session.current)stop(err.code===1?'Location permission denied':'Position unavailable')},
      {enableHighAccuracy:true,maximumAge:0,timeout:12000})
    cleanup.current=()=>navigator.geolocation.clearWatch(watch)
  }
 }
 return <div className="atlas max-w-3xl mx-auto"><h1>Drive</h1><p>Configure while parked. GPS proximity only · Cannot detect oncoming vehicles.</p>
 <section className={'my-5 text-center py-10 '+(info?.warn?'alert':'')}>
 <Navigation className="mx-auto mb-3"/><b>{state}</b>
 <h1 className="my-4">{info?.warn?'CAUTION · HAZARD AHEAD':info?.next?.toward?'Approaching mapped location':'No approach established'}</h1>
 {info?.next&&<><h2>{info.next.name}</h2><p>{Math.round(info.next.d)} m straight-line distance · {info.heading==null?'Direction uncertain':info.heading+'° heading'}</p></>}
 </section>
 <section className="row"><label>Warning distance (m) <input type="number" min="10" max="1000" disabled={active} value={threshold} onChange={e=>set(+e.target.value)}/></label>
 <label><input type="checkbox" disabled={active||!window.speechSynthesis} checked={voice} onChange={()=>toggle(!voice)}/> Voice alerts</label>
 {active?<button className="primary" onClick={()=>stop('Stopped')}><Square/>Stop</button>:<><button disabled={!route||threshold<10||threshold>1000} onClick={()=>run(true)}><Play/>Simulate route</button><button disabled={threshold<10||threshold>1000} onClick={()=>run(false)}><LocateFixed/>Use my GPS</button></>}</section>
 <p className="mt-4">{sites.length} registered sites cached for this browser. The simulation follows one unverified curve from the offline Jabalpur extract. © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>. No map matching or official speed advice.</p>
 </div>
}
