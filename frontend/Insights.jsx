import React,{useState} from 'react'
import {ChartColumn,Table2} from 'lucide-react'

const track=r=>'#'+r.track_id+' · '+r.class_name
const horizon=r=>r.horizon_seconds+' s'
const views={
 Tracks:['Detection confidence','confidence',r=>track(r)+' · frame '+r.frame_id,'%',1],
 Speed:['Mean speed','mean_speed_kmh',track,' km/h'],
 'Road ROI · ground coordinates':['Distance from camera','distance_from_camera_m',r=>'#'+r.track_id+' · frame '+r.frame_id,' m'],
 'Motion reliability':['Motion reliability','observations',r=>r.motion_reliability,' observations'],
 'Prediction selection':['Turning model share','ctrv_selection_percent',horizon,'%',100],
 Trajectory:['Predicted positions'],
 Tracking:['Tracking IDF1','idf1',r=>r.run,'%',1],
 Agreement:['Speed agreement'],
 Error:['Hybrid trajectory error','Hybrid',horizon,' m']
}
const valid=v=>v!=null&&String(v).trim()!==''&&Number.isFinite(+v)
const fmt=v=>Number((+v).toFixed(2))
export function Visual({name,rows}){
 const [,field,label,unit,limit]=views[name]||[]
 if(!rows.length)return <p>No measurements available.</p>
 if(name==='Agreement'){
  const value=rows[0].within_5_kmh_percent
  return valid(value)?<div className="agreement"><b style={{'--share':value+'%'}}><span>{fmt(value)}%</span></b>Within 5 km/h of the reference</div>:<p>No matched speeds.</p>
 }
 if(name==='Trajectory'){
  const points=rows.filter(r=>valid(r.predicted_x_m)&&valid(r.predicted_y_m))
  if(!points.length)return <p>No projected positions.</p>
  const xs=points.map(r=>+r.predicted_x_m),ys=points.map(r=>+r.predicted_y_m)
  const scale=Math.min(270/Math.max(.01,Math.max(...xs)-Math.min(...xs)),140/Math.max(.01,Math.max(...ys)-Math.min(...ys)))
  return <><svg className="positions" viewBox="0 0 320 180" role="img" aria-label="Predicted positions in ground coordinates, x right and y up">
   {points.map((r,i)=><g key={i} transform={'translate('+(22+(xs[i]-Math.min(...xs))*scale)+' '+(160-(ys[i]-Math.min(...ys))*scale)+')'}>
    <title>Track {r.track_id} · {horizon(r)} · ({fmt(xs[i])}, {fmt(ys[i])}) m</title>
    <circle r="5" fill="var(--accent)"/><text x="6" y="-6" fontSize="10">#{r.track_id}</text></g>)}
  </svg><p>Track positions in metres · X increases right, Y increases up. See table for prediction times.</p></>
 }
 const values=rows.filter(r=>valid(r[field])&&String(r.projection_valid).toLowerCase()!=='false')
 const max=limit||Math.max(.001,...values.map(r=>+r[field]))
 if(!values.length)return <p>No valid measurements for this view.</p>
 return <div className="visual-bars">{values.map((r,i)=><div key={i}>
 <div className="row"><span>{String(label(r)).replaceAll('_',' ')}</span><b>{fmt(+r[field]*(limit===1?100:1))}{unit}</b></div>
 <div className="report-track"><div style={{width:Math.min(100,100*r[field]/max)+'%'}}/></div>
 </div>)}</div>
}
export function Switch({table,set}){
 return <button className="visual-switch" onClick={()=>set(!table)}>{table?<ChartColumn/>:<Table2/>}{table?'Visual':'Table'}</button>
}
export default function Insights({data}){
 const [choice,pick]=useState('Tracks'),[table,set]=useState(false)
 const name=Object.hasOwn(data,choice)?choice:Object.keys(data)[0]
 const rows=data[name]||[],keys=Object.keys(rows[0]||{})
 if(!name)return <section>Waiting for camera results…</section>
 return <section className="insights">
 <div className="row"><h2>Video insights</h2><Switch table={table} set={set}/></div>
 <select aria-label="Video insight" value={name} onChange={e=>pick(e.target.value)}>
 {Object.keys(data).map(k=><option key={k} value={k}>{views[k]?.[0]||k}</option>)}</select>
 <p>{['Motion reliability','Prediction selection'].includes(name)?'Summary':'Sample'} · {rows.length} rows {name==='Prediction selection'?'· CTRV by forecast time':''}</p>
 <div className="insight-scroll" key={name+table}>
 {table&&rows.length?<table><thead><tr>{keys.map(k=><th key={k}>{k.replaceAll('_',' ')}</th>)}</tr></thead>
 <tbody>{rows.map((r,i)=><tr key={i}>{keys.map(k=><td key={k}>{r[k]===''?'—':String(r[k]??'—')}</td>)}</tr>)}</tbody></table>:<Visual name={name} rows={rows}/>}
 </div></section>
}
