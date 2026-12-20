import {Visual,Switch} from './Insights'
import React,{useEffect,useState} from 'react'
import {ShieldCheck,TriangleAlert,Route,Video,ChevronDown,Download,RefreshCw,CheckCircle2,XCircle,Info} from 'lucide-react'
import './reports.css'

const groups=['Collision risk','Road hazards','Simulation · original runs','Detection · percentages and latency']
const icons=[ShieldCheck,TriangleAlert,Route,Video]
const titles=['Collision checks','Road hazards','Simulation runs','Vehicle models']
const clean=s=>String(s??'').replaceAll('_',' ')
const name=s=>{const text=clean(s);return text.charAt(0).toUpperCase()+text.slice(1)}
const fmt=v=>v==null||v===''?'—':Number.isFinite(+v)?String(+Number(v).toFixed(3)):clean(v)
const passed=r=>String(r.test_passed).toLowerCase()==='true'
const ratio=rows=>rows.length?rows.filter(passed).length+' / '+rows.length:'—'
const fields={risk_level:'Observed risk',expected_risk:'Expected risk',mode:'Observed warning',expected_mode:'Expected warning',test_passed:'Passed',simulation_frames:'Frames',first_warning_s:'First warning (s)',first_conflict_s:'First conflict (s)',warning_lead_time_s:'Warning lead (s)',Inference_ms:'Inference (ms)',horizon_seconds:'Horizon (s)',num_switches:'ID switches',mae_kmh:'Mean absolute error (km/h)',rmse_kmh:'RMSE (km/h)',within_5_kmh_percent:'Within 5 km/h (%)',idf1:'IDF1',mota:'MOTA'}
function download(rows,title){
 const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"'
 const keys=Object.keys(rows[0])
 const csv=[keys,...rows.map(r=>keys.map(k=>r[k]))].map(line=>line.map(quote).join(',')).join('\r\n')
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}))
 a.download=title.toLowerCase().replace(/[^a-z0-9]+/g,'-')+'.csv'
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function Checks({rows,simulation}){
 return rows.map(r=>{
 const success=simulation?r.warning_before_conflict==='True':passed(r)
 const neutral=simulation&&!Number(r.conflict_frames)
 const Icon=neutral?Info:success?CheckCircle2:XCircle
 return <details className="report-case" key={r.scenario}>
 <summary><Icon size={18} color={neutral?'#64748b':success?'#087357':'#ab3626'}/>
 <span>{name(r.scenario)}<small className="block">{simulation?r.warning_frames+' warning frames · '+r.conflict_frames+' conflict frames':clean(r.risk_level||r.mode).toLowerCase()}</small></span>
 <span className={neutral?'':success?'tone1':'tone2'}>{simulation?neutral?'No conflict':success?fmt(r.warning_lead_time_s)+' s lead':'Late warning':success?'Passed':'Failed'}</span><ChevronDown size={16}/></summary>
 <dl>{Object.entries(r).slice(1).map(([k,v])=><div key={k}><dt>{fields[k]||name(k)}</dt><dd>{fmt(v)}</dd></div>)}</dl></details>
 })
}
function Bars({rows,metric}){
 const max=metric==='Inference_ms'?Math.max(...rows.map(r=>+r[metric]),.001):100
 return rows.map((r,i)=><div key={r.Model} className="my-4"><div className="row text-sm"><span>{r.Model}</span><b>{fmt(r[metric])}{metric==='Inference_ms'?' ms':'%'}</b></div>
 <div className="report-track"><div style={{width:100*r[metric]/max+'%',background:i?'var(--accent)':'#99999f'}}/></div></div>)
}
function Metrics({rows}){
 return !rows.length?<p>No saved measurements.</p>:<div className="overflow-auto"><table><thead><tr>{Object.keys(rows[0]).map(k=><th key={k}>{fields[k]||name(k)}</th>)}</tr></thead>
 <tbody>{rows.map((r,i)=><tr key={i}>{Object.values(r).map((v,j)=><td key={j}>{fmt(v)}</td>)}</tr>)}</tbody></table></div>
}
const measurements=['tracking ratios','speed agreement','trajectory error (m)']
export default function Reports({api,children}){
 const [data,set]=useState({}),[group,change]=useState(0),[filter,select]=useState('All')
 const [tableMode,setTable]=useState(false)
 const [camera,cam]=useState('Camera 01'),[measure,view]=useState(0),[metric,compare]=useState('mAP50')
 const [busy,wait]=useState(true),[error,fail]=useState('')
 async function load(){
  wait(true)
  const results=await Promise.allSettled(['test-results','model-metrics'].map(x=>api(x)))
  set(Object.assign({},...results.map(r=>r.value||{})))
  fail(results.some(r=>r.status==='rejected')?'Some saved reports could not be loaded. Try refreshing.':'')
  wait(false)
 }
 useEffect(()=>{load()},[])
 const lists=groups.map(k=>data[k]||[])
 const models=lists[3],testing=group<2
 const rows=lists[group].filter(r=>!testing||filter==='All'||passed(r)===(filter==='Passed'))
 const table=camera+' · '+measurements[measure],values=data[table]||[]
 const speed=data[camera+' · speed agreement']?.[0]
 return <div className="monitor reports">
 <div className="row"><div><h1>Evaluation and reports</h1><p>Explore saved test runs and recorded video measurements.</p></div>
 <button disabled={busy} onClick={load}><RefreshCw/>{busy?'Loading…':'Refresh reports'}</button></div>
 {error&&<p role="alert" className="text-red-800">{error}</p>}
 <div className="health-filters">{titles.map((title,i)=>{
 const Icon=icons[i]
 return <button className={'tone'+[0,1,3,0][i]} key={title} aria-pressed={i===group} onClick={()=>{change(i);select('All')}}>
 <Icon/><span>{title}<small className="block">{i<2?'Passed / total':i===2?'Original scenarios':'YOLO26n variants'}</small></span>
 <strong>{data[groups[i]]?i<2?ratio(lists[i]):lists[i].length:'—'}</strong></button>
 })}</div>
 <div className="reports-grid">
 <section><div className="row"><h2>{testing?'Test results':group===2?'Warning timing':'Vehicle detection'}</h2>
 <button disabled={!rows.length} onClick={()=>download(rows,titles[group]+'-'+filter)}><Download/>Export CSV</button></div>
 <p className="my-2">{testing?titles[group]+' · Synthetic cases. Expand a row to compare expected and observed outcomes.':group===2?'Archived simulations. Lead time measures the interval from first warning to first conflict.':'Recorded validation · Detection scores are percentages. Lower inference time is faster.'}</p>
 {testing&&<div className="flex gap-2 my-4">{['All','Passed','Failed'].map(k=><button key={k} aria-current={filter===k} onClick={()=>select(k)}>{k}</button>)}</div>}
 {!rows.length?<p className="py-6">{busy?'Loading…':lists[group].length?'No '+filter.toLowerCase()+' checks in this group.':'No saved results available.'}</p>:group===3?<Metrics rows={rows}/>:<Checks rows={rows} simulation={!testing}/>}
 </section>
 <aside>
 <section><div className="row"><h2>Model comparison</h2><select aria-label="Comparison metric" value={metric} onChange={e=>compare(e.target.value)}>{['mAP50','mAP50-95','Precision','Recall','Inference_ms'].map(k=><option key={k} value={k}>{fields[k]||k}</option>)}</select></div>
 <Bars rows={models} metric={metric}/>
 <p>{{mAP50:'Average precision at 50% overlap. Higher is better.','mAP50-95':'Average precision across stricter overlap thresholds.',Precision:'Share of detections that matched labelled vehicles.',Recall:'Share of labelled vehicles that were detected.',Inference_ms:'Model processing time in milliseconds. Lower is faster.'}[metric]}</p>
 </section>
 <section><div className="row"><h2>Camera performance</h2><select aria-label="Report camera" value={camera} onChange={e=>cam(e.target.value)}><option>Camera 01</option><option>Camera 02</option></select></div>
 <p className="mt-3">Mean absolute speed error</p><strong className="text-2xl">{fmt(speed?.mae_kmh)} km/h</strong>
 <p>{fmt(speed?.valid_speed_pairs)} matched speed samples · {fmt(speed?.within_5_kmh_percent)}% within 5 km/h</p>
 <div className="row my-3"><select aria-label="Camera report" value={measure} onChange={e=>view(+e.target.value)}>{['Tracking','Speed','Trajectory'].map((m,i)=><option value={i} key={m}>{m}</option>)}</select>
 <Switch table={tableMode} set={setTable}/>
 <button disabled={!values.length} onClick={()=>download(values,table)}><Download/>CSV</button></div>
 <p>{['IDF1 measures tracking identity consistency. Higher is better.','Reference speeds use annotations and shared calibration.','Hybrid model error by forecast time. Smaller values are better.'][measure]}</p>
 <div className="insight-scroll" key={camera+measure+tableMode}>
 {tableMode?<Metrics rows={values}/>:<Visual name={['Tracking','Agreement','Error'][measure]} rows={values}/>}</div></section></aside></div>
 <section><details><summary>About CurveGuard — Surakshit Bharat and evaluation limits</summary><p className="mt-3">These checks cannot establish crash prevention. Recorded accident detection has produced false alarms and missed collisions.</p>{children}</details></section>
 </div>
}
