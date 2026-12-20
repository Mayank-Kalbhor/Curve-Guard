import React,{useState,useEffect} from 'react'
import {Phone,Volume2} from 'lucide-react'

const title=r=>r==='police'?'Police':'Hospital'
const contact=role=>({role,phone:'',point:null})
const blank={location:'',language:'en-IN',point:null,contacts:[contact('police'),contact('hospital')],consent:false}
function Coordinates({point,change,prefix}){
 return <div className="flex gap-2 flex-wrap">{['lat','lon'].map(k=><label key={k}>{k==='lat'?'Latitude':'Longitude'} <input aria-label={prefix+' '+k} type="number" step="any" min={k==='lat'?-90:-180} max={k==='lat'?90:180} value={point?.[k]??''} onChange={e=>change({...point,[k]:e.target.value===''?null:+e.target.value})}/></label>)}</div>
}
function point(p){
 if(p?.lat==null&&p?.lon==null)return null
 if(p.lat==null||p.lon==null)throw Error('Enter both coordinates or leave both empty.')
 return p
}
export function CallHistory({api,incident}){
 if(import.meta.env.VITE_RENDER_DEMO==='true')return null
 const [rows,set]=useState([]),[error,fail]=useState('')
 useEffect(()=>{
  let active=true,timer
  async function read(){
   try{
    const history=await api('voice/history',{})
    if(active){set(history.filter(r=>!incident||r.incident===incident));fail('')}
   }catch(e){if(active)fail(e.message)}
   if(active)timer=setTimeout(read,8000)
  }
  read()
  return ()=>{active=false;clearTimeout(timer)}
 },[incident])
 if(!rows.length&&!error)return null
 return <section className="mt-4"><h2>Test call history</h2>
 {error&&<p role="alert">{error}</p>}
 {rows.map(r=><details className="my-2" key={r.id}><summary>{title(r.role)} · •••• {r.last} · {r.status}{r.refresh_error?' (last known)':''}</summary>
 <p>{new Date(r.time*1000).toLocaleString()} · Incident {r.incident.slice(0,7)}</p><p>{r.message}</p></details>)}
 <p>Completed calls do not confirm that a person heard the message.</p></section>
}
export default function Voice({api,busy,armed,arm,calling,simulation=false}){
 if(import.meta.env.VITE_RENDER_DEMO==='true')return null
 const [form,set]=useState(blank),[saved,store]=useState(null),[error,fail]=useState(''),[saving,wait]=useState(false)
 useEffect(()=>{api('voice/settings',{}).then(v=>{store(v);if(v.config)set(v.config)}).catch(e=>fail(e.message))},[])
 function edit(x){arm(null);tell("");store(null);set({...form,...x,consent:false});fail('')}
 function update(i,x){edit({contacts:form.contacts.map((c,j)=>i===j?{...c,...x}:c)})}
 async function save(e){
  e.preventDefault();wait(true);fail('');arm(null)
  try{
   const config={...form,point:point(form.point),contacts:form.contacts.map(c=>({...c,phone:c.phone.replace(/[ ()-]/g,''),point:point(c.point)}))}
   const result=await api('voice/save',config)
   set(result.config);store(result)
  }catch(e){fail(e.message)}finally{wait(false)}
 }
 const [notice,tell]=useState('')
 const preview=simulation?saved?.simulation_preview:saved?.preview
 async function connect(e){
  e.preventDefault()
  const formElement=e.currentTarget
  const data=Object.fromEntries(new FormData(formElement))
  formElement.reset();wait(true);arm(null);fail('');tell('')
  try{
   const result=await api('voice/connect',data)
   store(result);set(result.config||blank)
   tell('Twilio caller verified. Check the test recipients before enabling calls.')
  }catch(e){fail(e.message)}finally{wait(false)}
 }
 async function verify(){
  wait(true);fail('');tell('')
  try{await api('voice/check/'+saved.revision,{});tell('Both recipient numbers verified. No calls placed.')}
  catch(e){fail(e.message)}finally{wait(false)}
 }
 function speak(){
  if(!window.speechSynthesis)return fail('Voice preview unavailable in this browser.')
  speechSynthesis.cancel()
  const speech=new SpeechSynthesisUtterance(preview)
  speech.lang=form.language
  speech.onerror=()=>fail('Could not play this language. Check your browser voices.')
  speechSynthesis.speak(speech)
 }
 return <section>
 <details><summary className="cursor-pointer font-bold">Test phone setup · {saved?.revision?'Saved':'Configure contacts and location'}</summary>
 <p className="my-3">Use consenting personal test phones only. Never enter operational emergency or public service numbers. Numbers and the exercise location are saved in local SQLite.</p>
 <form onSubmit={save}><fieldset disabled={busy||saving} className="space-y-4 min-w-0">
 <label className="block">Test location or landmark
 <input required className="block w-full p-2 border rounded mt-1" value={form.location} maxLength={100} onChange={e=>edit({location:e.target.value})}/></label>
 <Coordinates prefix="Site" point={form.point} change={point=>edit({point})}/>
 <p>Coordinates are optional for one phone per role. For multiple phones, enter site and contact coordinates for nearest straight-line selection.</p>
 {form.contacts.map((c,i)=><div key={i} className="flex items-center flex-wrap gap-3">
 <label>{title(c.role)} test phone <input className="border p-2 rounded w-48" type="tel" required autoComplete="off" placeholder="+91…" value={c.phone} onChange={e=>update(i,{phone:e.target.value})}/></label>
 <Coordinates prefix={'Contact '+(i+1)} point={c.point} change={point=>update(i,{point})}/>
 {i>=2&&<button type="button" onClick={()=>edit({contacts:form.contacts.filter((_,j)=>j!==i)})}>Remove</button>}</div>)}
 <div className="flex flex-wrap gap-2">{['police','hospital'].map(role=><button disabled={form.contacts.length>=12} key={role} type="button" onClick={()=>edit({contacts:[...form.contacts,contact(role)]})}>Add {role} contact</button>)}
 <select aria-label="Call language" value={form.language} onChange={e=>edit({language:e.target.value})}><option value="en-IN">English</option><option value="hi-IN">हिन्दी</option></select></div>
 <label className="block"><input required type="checkbox" checked={form.consent} onChange={e=>{arm(null);set({...form,consent:e.target.checked})}}/> All recipients agreed to automated test calls. These are private test phones.</label>
 <div className="flex flex-wrap gap-2"><button disabled={!form.consent}>Save test contacts</button>
 {saved?.revision&&<button type="button" onClick={async()=>{
  if(!window.confirm('Remove saved test contacts and location? Earlier call records will remain.'))return
  arm(null)
  try{store(await api('voice/clear',{}));set(blank)}catch(e){fail(e.message)}
 }}>Clear saved contacts</button>}</div>
 </fieldset></form>
 {preview&&<div className="my-4"><p>{preview}</p><button className="mt-2" onClick={speak}><Volume2/>Preview voice on this device</button></div>}
 <hr className="my-4 border-slate-200"/>
 <h2>Twilio · {saved?.connected?'Connected':saved?.ready?'Launcher credentials':'Not connected'}</h2>
 {!saved?.ready&&<form autoComplete="off" className="space-y-3" onSubmit={connect}>
 <p>To connect Twilio, enter your credentials here after saving contacts. They stay in backend memory until disconnect or restart. Both test phones must be verified in Twilio.</p>
 <div className="grid md:grid-cols-3 gap-3">{[['sid','Account SID'],['token','Auth Token'],['caller','Twilio caller number (+country code)']].map(([name,label])=><label key={name}>{label}<input className="block p-2 border rounded w-full" name={name} type={name==='token'?'password':'text'} autoComplete="off" required/></label>)}</div>
 <button disabled={saving||busy||!saved?.revision}>Connect Twilio</button></form>}
 <div className="flex flex-wrap gap-2 my-2">
 {saved?.ready&&saved.revision&&<button disabled={busy||saving} onClick={verify}>Check test phones without calling</button>}
 {saved?.connected&&<button disabled={busy||saving} onClick={async()=>{arm(null);tell('');fail('');try{store(await api('voice/disconnect',{}))}catch(e){fail(e.message)}}}>Disconnect Twilio</button>}
 </div>
 {notice&&<p role="status">{notice}</p>}
 {error&&<p className="text-red-800" role="alert">{error}</p>}
 </details>
 {saved?.revision&&<p className="my-2">{saved.targets.map(t=>title(t.role)+' •••• '+t.last).join(' · ')} · {form.location}</p>}
 <label className="block mt-2"><input type="checkbox" disabled={!saved?.ready||!saved?.revision||!form.consent||busy||saving} checked={!!armed} onChange={e=>arm(e.target.checked?saved.revision:null)}/> Call both verified test phones {simulation?"at impact during playback":"on the first detection in this run"}</label>
 <p>{armed||calling?'Real Twilio calls enabled for one run. Charges may apply. Location and message are shared with Twilio.':'Calls off · Local simulation only'}</p>
 </section>
}

