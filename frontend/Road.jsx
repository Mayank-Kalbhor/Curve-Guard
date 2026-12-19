import React from 'react'
import {Cctv,Radio} from 'lucide-react'

// Signed arc length from the bend midpoint. Both lanes share the same longitudinal stations.
function point(s,dead){
 if(dead)return [610+s,210,0]
 const a=Math.max(-Math.PI/4,Math.min(Math.PI/4,s/100)), extra=s-100*a
 return [400+100*Math.sin(a)+extra*Math.cos(a),180-100*Math.cos(a)+extra*Math.sin(a),a*180/Math.PI]
}
function Tree({x,y,r}){
 return <g transform={`translate(${x} ${y}) scale(${r/28})`}>
 <circle cx="4" cy="6" r="29" fill="#25392d" opacity=".16"/>
 <circle r="28" fill="#628966"/><circle cx="-3" cy="-4" r="25" fill="#80a478"/>
 <circle cx="-10" cy="-10" r="14" fill="#96b887"/><circle cx="10" cy="-6" r="11" fill="#8aae7d"/>
 </g>
}
export default function Road({scene,frame}){
 const dead=scene.road==='dead_end', path=dead?'M-20 210H610':'M-50 489.29L329.289 109.289 A100 100 0 0 1 470.711 109.289 L850 489.29'
 const trees=dead?[[54,40],[110,65],[324,60],[410,320],[670,90],[730,152],[679,255],[719,312],[142,362]]:[[26,124],[79,107],[122,67],[54,53],[174,21],[694,35],[757,72],[780,131],[400,182],[356,211],[437,217],[312,254],[394,246],[481,253],[345,289],[444,300],[390,327],[493,347],[289,342],[551,379],[231,389],[352,395],[446,390]]
 // Fixed landmarks share the same longitudinal projection as the cars.
 const Device=frame.sensor?Radio:Cctv
 const offset=dead?0:4
 // Hatch the closed shoulders as both approaches narrow into one shared lane.
 function shoulder(side){
   const edge=(s,w)=>{
     const [x,y,a]=point(s,false),rad=a*Math.PI/180
     return [x-side*w*Math.sin(rad),y+side*w*Math.cos(rad)].join(',')
   }
   const stations=Array.from({length:83},(_,i)=>4*i-164)
   return [...stations.map(s=>edge(s,43)),...stations.reverse().map(s=>edge(s,17+26*Math.max(0,(Math.abs(s)-35)/129)))].join(' ')
 }
 const far=Math.max(frame.camera+50,...scene.tracks.map(t=>t.distance))+offset+2.25
 function project(d){
   const end=frame.camera+offset
   if(d<=20)return d*8
   if(d<=end)return 160+(d-20)*135/(end-20)
   return 295+(d-end)*150/(far-end)
 }
 function roadside(side,d){
   const [x,y,angle]=point((side==='A'?-1:1)*project(d+offset),dead)
   const rad=angle*Math.PI/180
   return 'translate('+(x+90*Math.sin(rad))+' '+(y-90*Math.cos(rad))+')'
 }
 return <svg viewBox="0 0 800 420" className="w-full" role="img" aria-label="Synthetic road and approach signals">
 <defs>
 <pattern id="grass" width="48" height="36" patternUnits="userSpaceOnUse"><path d="M5 6l2 4 3-5M33 24l3 4 1-3" stroke="#709169" opacity=".23" fill="none"/></pattern>
 <linearGradient id="beam"><stop stopColor="#fffad1" stopOpacity=".86"/><stop offset="1" stopColor="#fffad1" stopOpacity="0"/></linearGradient>
 <pattern id="stripe" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="12" fill="#ffb22e"/></pattern>
 </defs>
 <rect width="800" height="420" fill="#dce8d5"/><rect width="800" height="420" fill="url(#grass)"/>
 {!dead&&<path d="M160 420L353 203Q400 140 447 203L640 420" fill="#bdd4b2"/>}
 {trees.map(([x,y],i)=><Tree key={i} x={x} y={y} r={25+i*7%16}/>)}
 {[['#acb8a6',119],['#f6f4ed',111],['#48515a',101],['#faf8eb',89],['#48515a',85]].map(([stroke,w])=><path d={path} key={w} stroke={stroke} strokeWidth={w} fill="none"/>)}
 <path d={path} fill="none" stroke="#ffdb87" strokeWidth="3" strokeDasharray="19 13"/>
 {frame.phase&&<g>
 <path d={path} stroke="#48515a" strokeWidth="5" fill="none" strokeDasharray="328 2000" strokeDashoffset="-451"/>
 {[-1,1].map(side=><polygon key={side} points={shoulder(side)} fill="url(#stripe)" stroke="#fff" strokeWidth="2"/>)}
 </g>}
 {dead?<g><rect x="604" y="148" width="18" height="124" fill="#202732"/><rect x="604" y="148" width="18" height="124" fill="url(#stripe)"/><text x="639" y="215" fontWeight="bold">DEAD END</text></g>:
 <path d="M358 44Q400 32 442 44L417 124Q400 118 383 124Z" stroke="#ffb42b" strokeWidth="2" strokeDasharray="5 4" fill="#ffaf2855"/>}
 {scene.night&&<rect width="800" height="420" fill="#07162c" opacity=".73"/>}
 {!dead&&<g><rect x="333" y="7" width="134" height="26" rx="13" fill="#222c37"/><text x="400" y="25" fontSize="14" textAnchor="middle" fill="white">{frame.impact?'Impact':frame.phase?'Single lane':'Conflict zone'}</text></g>}
 {Object.entries(frame.lights).map(([side,l])=>{
 return <g key={side}>
 {frame.sensor&&[100,90].map((d,index)=>{
 const [x,y,a]=point((side==='A'?-1:1)*project(d+offset),dead)
 const car=frame.cars.find(c=>c.side===side)
 const time=car?.edges[index]
 const active=time!=null&&frame.time-time<.5
 const color=!car?.reliable?'#94a3b8':active?'#ffbe35':'#2de4dd'
 return <g key={d} transform={`translate(${x} ${y}) rotate(${a})`}>
 <path d="M0 -48V48" stroke={color} strokeWidth={active?5:2} strokeDasharray={active?'none':'5 4'}/>
 {[-48,48].map(y=><rect key={y} x="-5" y={y-5} width="10" height="10" rx="2" fill="#152536" stroke={color} strokeWidth="2"/>)}
 </g>})}
 <g transform={roadside(side,frame.camera)}>
 <rect x="-49" y="-18" width="98" height="36" rx="8" fill="white" stroke="#a3b1aa"/>
 <Device x="-42" y="-11" size={22}/><text x="-17" y="5" fontSize={frame.sensor?11:15} fontWeight="600">{frame.sensor?'IR + radar':'Cam'} {side}</text>
 </g>
 <g transform={roadside(side,frame.signal)}><g transform="translate(0 -15)">
 <rect x="-17" y="-7" width="34" height="44" rx="10" fill="#222938" stroke="white" strokeWidth="2"/>
 <circle cy="15" r="11" fill={l.light==='OFF'?'#505968':'#ffb21b'} className={l.light==='FLASHING_AMBER'?'flash':''}/>
 {l.light!=='OFF'&&<circle cy="15" r="28" fill="#ffae2633"/>}</g></g></g>})}
 {frame.cars.map((c,i)=>{
 const dir=c.side==='A'?1:-1
 const scale=8
 const station=-dir*(c.position+2.25+offset)
 const screen=project(Math.abs(station))
 const [x,y,a]=point(Math.sign(station)*screen,dead)
 return <g key={i} transform={`translate(${x} ${y}) rotate(${a+(dir<0?180:0)}) translate(0 ${21*(1-(frame.merge||0))})`}>
 {scene.night&&<path d="M14 -10L124 -37V37L14 10Z" fill="url(#beam)"/>}
 <g transform={`scale(${scale/8} 1)`}><rect x="-18" y="-10" width="36" height="20" rx="6" fill={i?'#fa7852':'#499aff'} stroke="white" strokeWidth="1.6"/>
 <path d="M5 -7L11 -8V8L5 7ZM-8 -7H-13V7H-8Z" fill="#172a40"/><path d="M16 -7v4m0 6v4" stroke="white" strokeWidth="3"/></g>
 <g transform={`rotate(${-a-(dir<0?180:0)}) translate(0 ${frame.merge?31:-29})`}><circle r="12" fill={i?'#ba4928':'#185fca'} stroke="white"/><text textAnchor="middle" y="5" fontSize="14" fontWeight="bold" fill="white">{c.side}</text></g>
 </g>})}
 {frame.impact&&<g transform="translate(400 80)"><circle r="44" stroke="#dc2626" strokeWidth="3" fill="none"/><path d="M-5 -6L-4 -21L2 -8L12 -16L6 -3L15 4L5 4L4 18L-2 8L-10 15L-6 2L-15 -3Z" fill="#ffca39" stroke="#b42318" strokeWidth="2"/></g>}
 </svg>
}
