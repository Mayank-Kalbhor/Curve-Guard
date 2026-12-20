import React,{useState,useEffect,useRef} from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import {MapPinned,Download} from 'lucide-react'

const money=n=>'₹'+n.toLocaleString('en-IN')
const flip=p=>[p[1],p[0]]
const color=['#94a3b8','#2563ab','#8b52ca','#c55c08']
const title=s=>s.replaceAll('_',' ')
const val=v=>v==null||v===''?'Unknown':String(v)

function MapView({data,rows,chosen,select,plan}){
 const node=useRef(null),map=useRef(),group=useRef(),pin=useRef()
 useEffect(()=>{
  const m=L.map(node.current,{preferCanvas:true,attributionControl:false,zoomSnap:.1})
  map.current=m
  L.control.attribution({prefix:false}).addAttribution(data.source==='user GeoJSON'?'User GeoJSON':'<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>').addTo(m)
  const layers=L.featureGroup().addTo(m)
  for(const s of data.segments){
    const major=['primary','secondary','trunk'].includes(s.attributes.highway)
    const line=L.polyline(s.coords.map(flip),{color:major?'#778899':'#a6b5c1',weight:major?5:3}).addTo(layers)
    line.on('click',e=>{
      const closest=data.hazards.filter(h=>h.segment===s.id).sort((a,b)=>e.latlng.distanceTo(flip(a.point))-e.latlng.distanceTo(flip(b.point)))[0]
      select(closest||{segment:s.id,attributes:s.attributes,point:[e.latlng.lng,e.latlng.lat],length_m:s.length_m,types:['Selected road']})
    })
  }
  const extent=data.center?L.latLng(flip(data.center)).toBounds(data.radius*2):layers.getBounds()
  m.fitBounds(extent,{padding:[8,8],maxZoom:17})
  group.current=L.layerGroup().addTo(m)
  const resize=new ResizeObserver(()=>m.invalidateSize())
  resize.observe(node.current)
  return ()=>{resize.disconnect();m.remove()}
 },[data])
 useEffect(()=>{
  group.current.clearLayers()
  for(const r of plan?.rows||rows){
    const h=data.hazards.find(x=>x.id===r.id)
    if(!h)continue
    const fill=plan?color[r.tier]:h.score>=32?'#b74017':h.score>=20?'#d58303':'#447597'
    const marker=L.circleMarker(flip(h.point),{radius:plan?9:h.score>=30?7:4,weight:1,color:'white',fillColor:fill,fillOpacity:.94})
    marker.bindTooltip((plan?(r.tier?'Tier '+r.tier:'Deferred'):h.types[0])+' · '+h.score)
    marker.on('click',()=>select(h)).addTo(group.current)
  }
 },[data,rows,plan])
 useEffect(()=>{
   pin.current?.remove()
   if(chosen){
     pin.current=L.circleMarker(flip(chosen.point),{radius:12,fill:false,color:'#172334',weight:3,interactive:false}).addTo(map.current)
     if(!map.current.getBounds().contains(flip(chosen.point)))map.current.panTo(flip(chosen.point))
   }
 },[data,chosen])
 return <div ref={node} className="atlas-map"/>
}

const base={budget:600000,count:12,years:3,conditions:{power:true,network:true,infrastructure:true,maintenance:true,evidence:false,harsh:false,tamper:false},
 costs:[{install:15000,annual:1500,protection:1000},{install:75000,annual:7500,protection:8000},{install:200000,annual:25000,protection:20000}]}

function Settings({req,edit,alt,setAlt,run}){
 return <section><h2>Funding assumptions</h2><p>Illustrative INR costs · No supplier quotations</p>
 <div className="grid grid-cols-2 gap-2 my-3">
 {Object.entries({budget:'Budget',count:'Top sites',years:'Years',alternate:'Compare budget'}).map(([k,n])=><label key={k}>{n}
 <input type="number" min="0" value={k==='alternate'?alt:req[k]} onChange={e=>k==='alternate'?setAlt(+e.target.value):edit({...req,[k]:+e.target.value})}/></label>)}</div>
 <div className="grid grid-cols-[32px_repeat(3,1fr)] gap-1 items-center text-xs">
 <span/><b>Install</b><b>Annual</b><b>Protection</b>
 {req.costs.map((c,i)=><React.Fragment key={i}><b>T{i+1}</b>{Object.keys(c).map(k=><input type="number" aria-label={'Tier '+(i+1)+' '+k} min="0" key={k} value={c[k]} onChange={e=>edit({...req,costs:req.costs.map(x=>x===c?{...x,[k]:+e.target.value}:x)})}/>)}</React.Fragment>)}</div>
 <div className="grid grid-cols-2 gap-2 text-sm my-4">{Object.entries({power:'Power',network:'Connectivity',infrastructure:'Infrastructure',maintenance:'Servicing',harsh:'Harsh conditions',tamper:'Tamper risk',evidence:'Video evidence'}).map(([k,n])=><label key={k}><input type="checkbox" checked={req.conditions[k]} onChange={e=>edit({...req,conditions:{...req.conditions,[k]:e.target.checked}})}/> {n}</label>)}</div>
 <button className="primary" onClick={run}>Optimize plan</button></section>
}

function Details({h,tier,register}){
 const [name,set]=useState(h.attributes.name||'Road '+h.segment)
 const [verified,verify]=useState(false),[survey,change]=useState({})
 return <section><div className="row"><h2>{h.types[0]}</h2><b>{h.score!=null?h.score+' / 100':'Road'}</b></div>
 <p>{h.types.slice(1).join(' · ')}</p><p>{h.attributes.name||'Way '+h.segment} · {flip(h.point).map(n=>n.toFixed(5)).join(', ')}</p>
 <div className="grid grid-cols-2 gap-2 my-4">{Object.entries({'Class':h.attributes.highway,'Mapped limit':h.attributes.maxspeed,'Width':h.attributes.width,'Lanes':h.attributes.lanes,'Way length':h.length_m+' m','Turn':h.angle!=null?h.angle+'°':null,'Radius':h.radius_m?h.radius_m+' m':null,'Gradient %':h.survey?.gradient??h.attributes.incline}).map(([k,v])=><div key={k}><p>{k}</p><b>{val(v)}</b></div>)}</div>
 {h.id&&<><p>{h.verified?'User marked verified':'Field check needed'} · {h.completeness}% data completeness</p>
 <b>Suggested tier {tier??'…'} · illustrative setup</b>
 <details className="my-3"><summary>Score contributions</summary>{Object.entries(h.points).map(([k,v])=><div className="row capitalize" key={k}><span>{title(k)}</span>{val(v)}</div>)}</details></>}
 <details><summary>Register location</summary>
 <label>Site name<input value={name} onChange={e=>set(e.target.value)}/></label>
 {h.id&&<><label><input type="checkbox" checked={verified} onChange={e=>verify(e.target.checked)}/> I verified this site in the field</label>
 {verified&&<><select aria-label="Visibility" onChange={e=>change({...survey,visibility:e.target.value||null})}><option value="">Visibility unknown</option><option value="restricted">Restricted</option><option value="clear">Clear</option></select>
 {['crashes','traffic','gradient'].map(k=><label key={k}>{k==='traffic'?'Vehicles/day':k==='crashes'?'Crashes/year':'Gradient %'}<input type="number" onChange={e=>change({...survey,[k]:e.target.value===''?null:+e.target.value})}/></label>)}</>}</>}
 <button onClick={()=>register(name,{...survey,verified})}>Save location</button></details>
 </section>
}

export function GeoRisk({api,initialPlan=false}){
 const [data,set]=useState(null),[selected,select]=useState(null),[filter,choose]=useState(''),[error,fail]=useState('')
 const [query,update]=useState({mode:'offline',name:'Jabalpur',radius:1200})
 const [planning,toggle]=useState(initialPlan),[req,edit]=useState(base),[alt,setAlt]=useState(1000000)
 const [plan,save]=useState(null),[compare,setCompare]=useState(null),[tier,recommend]=useState(null)
 const [loading,wait]=useState(false),[cache,list]=useState([])
 async function load(q){
  wait(true);fail('');save(null);setCompare(null)
  try{
    const result=q.mode==='cached'?await api('georisk/data/'+q.key):await api('georisk/analyze',q)
    set(result);select(result.hazards[0]);choose('');list(await api('georisk/regions'))
  }catch(e){fail(e.message+' Previous results, if any, remain labeled below.')}finally{wait(false)}
 }
 useEffect(()=>{load(query)},[])
 useEffect(()=>{
   if(!data||!selected?.id)return
   let live=true
   recommend(null)
   api('planner/recommend',{...base,region:data.id,ids:[selected.id]}).then(r=>{if(live)recommend(r[0]?.preferred)}).catch(e=>fail(e.message))
   return ()=>{live=false}
 },[selected])
 async function run(){
   try{
    fail('')
    const plans=await Promise.all([req.budget,alt].map(budget=>api('planner/optimize',{...req,budget,region:data.id})))
    save(plans[0]);setCompare(plans[1])
   }catch(e){fail(e.message)}
 }
 async function register(name,survey){
   try{
    await api('georisk/register',{region:data.id,candidate:selected.id,name,survey,lat:selected.point[1],lon:selected.point[0]})
    await load({mode:'cached',key:data.id});fail('Location saved.')
   }catch(e){fail(e.message)}
 }
 const rows=data?.hazards.filter(h=>!filter||h.types.includes(filter))||[]
 return <div className="atlas">
 <div className="row mb-4"><div><h1>GeoRisk</h1><p>Road screening · Verify sight distance and site conditions in the field.</p></div>
 <div className="flex gap-2"><button aria-current={!planning} onClick={()=>toggle(false)}>Map</button><button aria-current={planning} onClick={()=>toggle(true)}>Planner</button></div></div>
 <section className="flex flex-wrap items-center gap-2 mb-4">
 <select aria-label="Region input" value={query.mode} onChange={e=>update({mode:e.target.value,name:'Jabalpur',radius:1200,...(e.target.value==='coordinates'?{lat:23.1701522,lon:79.9324505}:{})})}>
 <option value="offline">Jabalpur · Offline OSM</option><option value="search">City or region</option><option value="coordinates">Coordinates</option><option value="import">Import GeoJSON</option><option value="cached">Saved region</option></select>
 {query.mode==='cached'&&<select aria-label="Saved region" onChange={e=>update({...query,key:e.target.value})}><option value="">Choose region</option>{cache.map(x=><option key={x.id} value={x.id}>{x.name} · {x.radius} m · {x.id.slice(0,4)}</option>)}</select>}
 {query.mode==='search'&&<input aria-label="City" value={query.name} onChange={e=>update({...query,name:e.target.value})}/>}
 {query.mode==='coordinates'&&['lat','lon'].map(k=><label key={k}>{k} <input type="number" value={query[k]} onChange={e=>update({...query,[k]:+e.target.value})}/></label>)}
 {['coordinates','search'].includes(query.mode)&&<label>Radius (m) <input type="number" value={query.radius} onChange={e=>update({...query,radius:+e.target.value})}/></label>}
 {query.mode==='import'&&<input type="file" accept=".json,.geojson" onChange={async e=>{try{const file=e.target.files[0];if(file.size>4000000)throw Error('Maximum 4 MB');update({...query,name:file.name,geojson:JSON.parse(await file.text())})}catch(e){fail(e.message)}}}/>}
 <button disabled={loading} onClick={()=>load(query)}><MapPinned/>{loading?'Loading…':'Analyze'}</button>
 {data&&['csv','geojson'].map(type=><a className="flex gap-1 items-center ml-2" key={type} href={'/api/georisk/export?region_id='+data.id+'&format='+type}><Download size={15}/>{type.toUpperCase()}</a>)}</section>
 {error&&<p role="status" className="alert p-3">{error}</p>}
 {data&&<>
 <div className="grid lg:grid-cols-[1.85fr_1fr] items-start gap-4">
 <section><div className="row mb-3"><div><h2>{data.name} · {data.source}</h2><p>{data.segments.length} ways · {data.hazards.length} candidates · {data.junctions?.length??"Legacy"} junctions inventoried · {data.radius?data.radius+' m radius':'Imported extent'}</p></div>
 {!planning&&<select aria-label="Hazard filter" value={filter} onChange={e=>{choose(e.target.value);select(data.hazards.find(h=>!e.target.value||h.types.includes(e.target.value)))}}><option value="">All candidates</option>{[...new Set(data.hazards.flatMap(h=>h.types))].map(t=><option key={t}>{t}</option>)}</select>}</div>
 <MapView data={data} rows={rows} chosen={selected} select={select} plan={planning?plan:null}/>
 <div className="flex gap-4 flex-wrap mt-3">{(planning&&plan?['Defer','T1 Passive','T2 Sensors','T3 Hybrid']:['Below 20','20–31.99','32 and up']).map((n,i)=><small key={n}><span className="inline-block dot mr-1" style={{background:planning&&plan?color[i]:['#447597','#d58303','#b74017'][i]}}/>{n}</small>)}</div>
 <p>Illustrative priority points, not crash probability. Road width and speed tags may be unavailable. {data.as_of?.slice(0,10)}</p>
 {!planning&&<select className="mt-3 w-full" aria-label="Candidate" value={selected?.id||''} onChange={e=>select(rows.find(h=>h.id===e.target.value))}>{rows.map(h=><option key={h.id} value={h.id}>{h.score} · {h.types[0]} · {h.id}</option>)}</select>}</section>
 {planning?<Settings req={req} edit={x=>{edit(x);save(null)}} alt={alt} setAlt={x=>{setAlt(x);save(null)}} run={run}/>:selected?<Details key={selected.id||selected.segment} h={selected} tier={tier} register={register}/>:<section>Choose a road on the map.</section>}
 </div>
 {planning&&plan&&<section className="mt-4"><div className="row"><h2>Deployment plan</h2><a href={'/api/planner/plans/'+plan.id}>Download report</a></div>
 {[plan,compare].map((x,i)=>x&&<p key={i}>{i?'Alternative':'Selected'} · {money(x.settings.budget)} budget · {money(x.spent)} spent · {money(x.remaining)} remaining · {x.deferred} deferred · {x.utility} utility points</p>)}
 <p>{plan.objective}</p><div className="overflow-auto"><table><thead><tr>{['Priority','Site','Score','Suggested','Allocated','Install','Maintenance','Protection','Total'].map(n=><th key={n}>{n}</th>)}</tr></thead>
 <tbody>{plan.rows.map(r=><tr key={r.id}><td>{r.priority}</td><td><button onClick={()=>select(data.hazards.find(h=>h.id===r.id))}>{r.id}</button></td><td>{r.score}</td><td>T{r.preferred}</td><td><details><summary>{r.tier?'Tier '+r.tier:'Deferred'}</summary><p className="whitespace-normal w-60">{r.reason}</p></details></td>{[r.install,r.maintenance,r.protection,r.total].map((v,i)=><td key={i}>{money(v)}</td>)}</tr>)}</tbody></table></div></section>}
 </>}
 </div>
}
