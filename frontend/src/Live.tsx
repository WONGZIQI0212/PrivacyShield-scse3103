import {useEffect,useRef,useState} from 'react';
import {MOCK} from './api';
import type {Detection} from './types';
type S='idle'|'starting'|'live'|'denied'|'insecure'|'error'|'closed';
const TXT:Record<S,string>={idle:'Camera is off.',starting:'Starting camera…',live:'Live. Alerts are advisory only; nothing is masked or recorded.',denied:'Camera permission denied. Allow it in the browser, or upload a video instead.',insecure:'Camera needs HTTPS or localhost. Upload a video instead.',error:'Camera or engine error. Retry, or upload a video instead.',closed:'Connection to the engine closed. Retry, or upload a video instead.'};
export default function Live({onUpload}:{onUpload:()=>void}){
 const v=useRef<HTMLVideoElement>(null),stop=useRef<()=>void>(()=>{});
 const [s,setS]=useState<S>('idle'),[facing,setFacing]=useState('environment'),[dets,setDets]=useState<Detection[]>([]),[dim,setDim]=useState({w:1280,h:720});
 const [lat,setLat]=useState<number|null>(null),[drop,setDrop]=useState(0),[log,setLog]=useState<{t:number;c:string;e:string}[]>([]);
 useEffect(()=>()=>stop.current(),[]);
 const start=async(f=facing)=>{stop.current();
  if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia){setS('insecure');return}
  setS('starting');let stream:MediaStream;
  try{stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:f}},audio:false})}catch(e){setS((e as DOMException).name==='NotAllowedError'?'denied':'error');return}
  const el=v.current!;el.srcObject=stream;await el.play().catch(()=>{});
  const vw=el.videoWidth||1280,vh=el.videoHeight||720,k=Math.min(1,1280/vw,720/vh),w=Math.round(vw*k),h=Math.round(vh*k);setDim({w,h});
  const cv=document.createElement('canvas');cv.width=w;cv.height=h;
  let ws:WebSocket|null=null,seq=0,inflight=0,sentAt=0,lastAt=0;
  if(!MOCK){ws=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.host}/api/v1/live`);
   ws.onopen=()=>ws!.send(JSON.stringify({type:'hello',protocol:1,client_id:crypto.randomUUID(),frame_width:w,frame_height:h}));
   ws.onmessage=ev=>{const m=JSON.parse(ev.data);
    if(m.type==='result'){inflight=0;lastAt=Date.now();setLat(lastAt-sentAt);if(m.dropped)setDrop(d=>d+1);setDets(m.detections);
     setLog(l=>{let n=l;for(const d of m.detections as Detection[]){if(d.category!=='PHONE'&&d.category!=='ADDRESS')continue;if(!n.some(x=>x.c===d.category&&lastAt-x.t<5000))n=[{t:lastAt,c:d.category,e:d.evidence[0]?.code??''},...n].slice(0,8)}return n})}
    else if(m.type==='error'){inflight=0;setS('error')}};
   ws.onclose=()=>setS(p=>p==='live'?'closed':p)}
  const timer=window.setInterval(()=>{if(Date.now()-lastAt>2500)setDets([]);
   if(inflight&&Date.now()-sentAt>5000){inflight=0;setDrop(d=>d+1)}
   if(!ws||ws.readyState!==1||inflight||!el.videoWidth)return;
   cv.getContext('2d')!.drawImage(el,0,0,w,h);seq++;inflight=seq;sentAt=Date.now();
   ws.send(JSON.stringify({type:'frame',seq,captured_at_ms:Math.round(performance.now()),jpeg_base64:cv.toDataURL('image/jpeg',.7).split(',')[1]}))},800);
  stop.current=()=>{clearInterval(timer);ws?.close();stream.getTracks().forEach(t=>t.stop());el.srcObject=null;setDets([]);stop.current=()=>{}};
  setS('live')};
 const on=s==='live'||s==='starting';
 return<div className="page"><div className="card"><h1>Live Camera</h1>
  <p role="status">{on?'● ':''}{TXT[s]}{MOCK&&on?' (mock mode: no engine connected)':''}</p>
  <div className="stage cam"><video ref={v} muted playsInline/><svg viewBox={`0 0 ${dim.w} ${dim.h}`} preserveAspectRatio="xMidYMid meet">
   {dets.map(d=><g key={d.detection_id}><rect {...d.box} className={d.category==='UNCERTAIN'?'unc':`mk ${d.category}`}/><text x={d.box.x+4} y={d.box.y-6} fontSize={dim.w/50}>{d.category==='UNCERTAIN'?'! ':''}{d.category}</text></g>)}</svg></div>
  <div className="acts">{on?<button onClick={()=>{stop.current();setS('idle')}}>Stop</button>:<button className="pri" onClick={()=>start()}>Start camera</button>}
   <button disabled={!on} onClick={()=>{const f=facing==='user'?'environment':'user';setFacing(f);start(f)}}>Switch camera</button>
   <button onClick={()=>{stop.current();setS('idle');onUpload()}}>Upload a video instead</button></div>
  <p>Scan about every 0.8 s, one frame at a time · latency: {lat==null?'n/a':`${lat} ms`} · dropped: {drop}</p>
  <h2>Alerts this session</h2>{log.length?<ul>{log.map(l=><li key={l.t+l.c}>! {l.c} · {l.e}</li>)}</ul>:<p className="mu">No alerts yet. No alert does not mean the scene is safe.</p>}</div></div>}
