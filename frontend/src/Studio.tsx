import {useCallback,useEffect,useRef,useState} from 'react';
import type {PointerEvent} from 'react';
import {api,ApiFail,errText,exportUrl,sleep,sourceUrl} from './api';
import {boxAt,clipBox,fit,setBoxAt,toDisplay,toOriginal} from './coords';
import type {Box,Detection,Job,Mask} from './types';
const EV:Record<string,string>={CUE_TEL_EN:'Nearby "Tel" cue',CUE_ALAMAT_MS:'Nearby "Alamat" cue (Malay)',PHONE_FORMAT_MY:'Malaysian phone format',NEGATIVE_ORDER_ID:'Looks like an order ID',SPATIAL_LABEL_VALUE:'Label above value',TRACK_PROPAGATED:'Carried from earlier frame'};
const RS:Record<string,string>={tracking_gap:'Tracking gap',uncertain_classification:'Uncertain',low_ocr_confidence:'Low OCR confidence',verification_candidate:'Verification candidate'};
const band=(c:number)=>c>=.8?'High':c>=.5?'Medium':'Low';
const sec=(v:number)=>`${(v/1000).toFixed(1)}s`;
type Cat='PHONE'|'ADDRESS';
type Drag={mode:'draw'|'move'|'resize';id:string;px:number;py:number;orig:Box}|null;

export default function Studio({jobId}:{jobId:string}){
 const [job,setJob]=useState<Job|null>(null),[masks,setMasks]=useState<Mask[]>([]),[resolved,setResolved]=useState<Set<string>>(new Set());
 const [dec,setDec]=useState<Partial<Record<string,'accepted'|'dismissed'>>>({}),[sel,setSel]=useState<string|null>(null),[tool,setTool]=useState<'select'|'add'>('select');
 const [t,setT]=useState(0),[dirty,setDirty]=useState(false),[msg,setMsg]=useState(''),[conflict,setConflict]=useState(false),[noVideo,setNoVideo]=useState(false);
 const [size,setSize]=useState({cw:640,ch:360}),[playing,setPlaying]=useState(false);
 const vref=useRef<HTMLVideoElement>(null),stage=useRef<HTMLDivElement>(null),drag=useRef<Drag>(null),alive=useRef(true);
 useEffect(()=>()=>{alive.current=false},[]);
 const load=useCallback(async()=>{const j=await api.job(jobId);setJob(j);setMasks(j.masks);setResolved(new Set(j.review_intervals.filter(r=>r.resolved).map(r=>r.interval_id)));setDirty(false);setConflict(false)},[jobId]);
 useEffect(()=>{load().catch(e=>setMsg(errText(e)))},[load]);
 const ready=!!job;
 useEffect(()=>{const el=stage.current;if(!el)return;const ro=new ResizeObserver(()=>setSize({cw:el.clientWidth,ch:el.clientHeight}));ro.observe(el);return()=>ro.disconnect()},[ready]);
 useEffect(()=>{let r=0;const f=()=>{const v=vref.current;if(v&&!v.paused)setT(Math.round(v.currentTime*1000));r=requestAnimationFrame(f)};r=requestAnimationFrame(f);return()=>cancelAnimationFrame(r)},[]);
 if(!job||!job.video)return<div className="page"><p role="status">{msg||'Loading job…'}</p></div>;
 const V=job.video,st={vw:V.width,vh:V.height,...size},dur=V.duration_ms;
 const seek=(ms:number)=>{const v=vref.current;if(v)v.currentTime=ms/1000;setT(Math.round(ms))};
 const upd=(id:string,f:(m:Mask)=>Mask)=>{setMasks(a=>a.map(m=>m.mask_id===id?f(m):m));setDirty(true)};
 const cur=masks.find(m=>m.mask_id===sel)||null,curBox=cur?(boxAt(cur,t)??cur.keyframes[0]?.box??null):null;
 const pt=(e:PointerEvent<SVGSVGElement>)=>{const r=e.currentTarget.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top}};
 const down=(e:PointerEvent<SVGSVGElement>)=>{const p=pt(e),tg=e.target as SVGElement,mid=tg.dataset.mask;
  if(mid){const m=masks.find(x=>x.mask_id===mid),b=m&&boxAt(m,t);setSel(mid);if(!b)return;drag.current={mode:tg.dataset.handle?'resize':'move',id:mid,px:p.x,py:p.y,orig:b};e.currentTarget.setPointerCapture(e.pointerId)}
  else if(tool==='add'){const id=crypto.randomUUID(),b=toOriginal({x:p.x,y:p.y,width:1,height:1},st);
   setMasks(a=>[...a,{mask_id:id,source_detection_id:null,category:'PHONE',style:'solid',start_ms:t,end_ms:Math.min(dur,t+3000),keyframes:[{time_ms:t,box:b}],review_status:'edited'}]);
   setSel(id);setDirty(true);drag.current={mode:'draw',id,px:p.x,py:p.y,orig:b};e.currentTarget.setPointerCapture(e.pointerId)}
  else setSel(null)};
 const move=(e:PointerEvent<SVGSVGElement>)=>{const d=drag.current;if(!d)return;const p=pt(e),s=fit(st),dx=(p.x-d.px)/s.scale,dy=(p.y-d.py)/s.scale;let b:Box;
  if(d.mode==='move')b=clipBox({...d.orig,x:d.orig.x+dx,y:d.orig.y+dy},V.width,V.height);
  else if(d.mode==='resize')b=clipBox({...d.orig,width:Math.max(8,d.orig.width+dx),height:Math.max(8,d.orig.height+dy)},V.width,V.height);
  else b=toOriginal({x:Math.min(p.x,d.px),y:Math.min(p.y,d.py),width:Math.abs(p.x-d.px),height:Math.abs(p.y-d.py)},st);
  upd(d.id,m=>setBoxAt(m,t,b))};
 const up=()=>{const d=drag.current;drag.current=null;if(d?.mode==='draw'){const m=masks.find(x=>x.mask_id===d.id),b=m&&m.keyframes[0].box;if(b&&(b.width<8||b.height<8)){setMasks(a=>a.filter(x=>x.mask_id!==d.id));setSel(null)}setTool('select')}};
 const retime=(m:Mask,k:'start_ms'|'end_ms',v:number)=>{const s=k==='start_ms'?v:m.start_ms,e=k==='end_ms'?v:m.end_ms;
  if(!(s>=0&&e<=dur&&s<e)){setMsg('Start must be before end and inside the video.');return}setMsg('');
  upd(m.mask_id,x=>({...x,start_ms:s,end_ms:e,review_status:'edited',keyframes:x.keyframes.map(q=>({...q,time_ms:Math.min(Math.max(q.time_ms,s),e-1)}))}))};
 const act=(d:Detection,a:'accept'|'dismiss',cat?:Cat)=>{const c=cat??(d.category==='PHONE'||d.category==='ADDRESS'?d.category:null);
  if(a==='dismiss'){setMasks(x=>x.filter(m=>m.source_detection_id!==d.detection_id));setDec(s=>({...s,[d.detection_id]:'dismissed'}))}
  else if(c){setMasks(x=>x.some(m=>m.source_detection_id===d.detection_id)?x.map(m=>m.source_detection_id===d.detection_id?{...m,review_status:'accepted'}:m)
   :[...x,{mask_id:crypto.randomUUID(),source_detection_id:d.detection_id,category:c,style:'solid',start_ms:d.start_ms,end_ms:d.end_ms,keyframes:[{time_ms:d.start_ms,box:d.box}],review_status:'accepted'}]);setDec(s=>({...s,[d.detection_id]:'accepted'}))}
  setDirty(true)};
 const open=job.review_intervals.filter(r=>!resolved.has(r.interval_id)).length;
 const pend=job.detections.filter(d=>d.category==='UNCERTAIN'&&!dec[d.detection_id]).length+masks.filter(m=>m.review_status==='unreviewed').length;
 const save=async(complete=false)=>{setMsg('Saving…');try{const r=await api.save(jobId,job.revision,masks,[...resolved],complete);setJob(r.job);setMasks(r.job.masks);setDirty(false);setMsg(complete?'Review marked complete.':'Saved.')}
  catch(e){if(e instanceof ApiFail&&e.err.code==='REVISION_CONFLICT')setConflict(true);setMsg(errText(e))}};
 const render=async()=>{setMsg('');try{await api.render(jobId,job.revision);while(alive.current){await sleep(600);const j=await api.job(jobId);setJob(j);if(j.status!=='rendering'&&j.status!=='verifying'){if(j.status==='review_required')setMsg('Review required again. Check unresolved items.');break}}}catch(e){setMsg(errText(e))}};
 const busy=job.status==='rendering'||job.status==='verifying';
 const vlabel={not_run:'Not automatically checked',passed:'No residual risk found by this check',needs_review:'Needs review',failed:'Check failed'}[job.verification_status];
 return<div className="studio">
  <aside className="panel" aria-label="Tools"><h2>Tools</h2>
   <button aria-pressed={tool==='select'} onClick={()=>setTool('select')}>Select / move</button>
   <button aria-pressed={tool==='add'} onClick={()=>setTool('add')}>Add mask</button>
   <button disabled={!cur} onClick={()=>{if(cur){setMasks(a=>a.filter(m=>m.mask_id!==cur.mask_id));setSel(null);setDirty(true)}}}>Delete mask</button>
   <p className="mu">Drag a mask to move, drag its square to resize. Exact values are in the right panel.</p></aside>
  <main className="panel"><div className="stage" ref={stage}>
    <video ref={vref} src={sourceUrl(jobId)} onError={()=>setNoVideo(true)} onPlay={()=>setPlaying(true)} onPause={()=>setPlaying(false)} onSeeked={e=>setT(Math.round(e.currentTarget.currentTime*1000))}/>
    <svg aria-label="Mask overlay" onPointerDown={down} onPointerMove={move} onPointerUp={up} style={{touchAction:'none',cursor:tool==='add'?'crosshair':'default'}}>
     {job.detections.filter(d=>d.category==='UNCERTAIN'&&t>=d.start_ms&&t<d.end_ms).map(d=>{const b=toDisplay(d.box,st);return<g key={d.detection_id}><rect {...b} className="unc"/><text x={b.x+4} y={b.y-5}>! UNCERTAIN</text></g>})}
     {masks.map(m=>{const b=boxAt(m,t);if(!b)return null;const d=toDisplay(b,st),on=m.mask_id===sel;
      return<g key={m.mask_id}><rect data-mask={m.mask_id} {...d} className={`mk ${m.category}${on?' on':''}`}/><text x={d.x+4} y={d.y-5}>{m.category} · {m.review_status}</text>
       {on&&<rect data-mask={m.mask_id} data-handle="1" x={d.x+d.width-6} y={d.y+d.height-6} width={12} height={12} className="hd"/>}</g>})}
    </svg>{noVideo&&<p className="mu over">No video source. In mock mode put a clip at public/sample.mp4.</p>}</div>
   <div className="ctl"><button onClick={()=>{const v=vref.current;if(v)playing?v.pause():v.play()}}>{playing?'Pause':'Play'}</button>
    <span className="tab">{sec(t)} / {sec(dur)}</span>
    <input type="range" aria-label="Seek" min={0} max={dur} step={Math.round(1000/V.fps)} value={t} onChange={e=>seek(+e.target.value)}/></div>
   <p className="mu">Overlay is a preview of mask position only. The server renders the real output.</p></main>
  <aside className="panel" aria-label="Review"><h2>AI Detections</h2>
   <ul className="list">{job.detections.map(d=>{const mk=masks.find(m=>m.source_detection_id===d.detection_id),s=dec[d.detection_id]??mk?.review_status??d.review_status;
    return<li key={d.detection_id}><button className="item" onClick={()=>{seek(d.start_ms);if(mk)setSel(mk.mask_id)}}>
     <b>{d.category}</b> {sec(d.start_ms)}–{sec(d.end_ms)} · {band(d.confidence)} ({d.confidence.toFixed(2)}) {d.text_preview}<br/><small>{d.evidence.map(e=>EV[e.code]??e.code).join(', ')} · {s==='accepted'||s==='edited'?'✓':'!'} {s}</small></button>
     <span className="acts">{d.category==='UNCERTAIN'?<><button onClick={()=>act(d,'accept','PHONE')}>Mask as phone</button><button onClick={()=>act(d,'accept','ADDRESS')}>Mask as address</button></>:<button onClick={()=>act(d,'accept')}>Accept</button>}<button onClick={()=>act(d,'dismiss')}>Dismiss</button></span></li>})}</ul>
   <h3>Review queue ({open} open)</h3>
   <ul className="list">{job.review_intervals.map(r=>{const ok=resolved.has(r.interval_id);return<li key={r.interval_id}><button className="item" onClick={()=>seek(r.start_ms)}>{ok?'✓':'!'} {RS[r.reason]} {sec(r.start_ms)}–{sec(r.end_ms)} · {ok?'resolved':'needs action'}</button>
    <span className="acts"><button disabled={ok} onClick={()=>{setResolved(s=>new Set(s).add(r.interval_id));setDirty(true)}}>I checked this</button></span></li>})}</ul>
   {cur&&curBox&&<fieldset><legend>Selected mask</legend>
    {(['x','y','width','height'] as const).map(k=><label key={k}>{k}<input type="number" value={curBox[k]} onChange={e=>upd(cur.mask_id,m=>setBoxAt(m,t,clipBox({...curBox,[k]:+e.target.value},V.width,V.height)))}/></label>)}
    <label>start ms<input type="number" value={cur.start_ms} onChange={e=>retime(cur,'start_ms',+e.target.value)}/></label>
    <label>end ms<input type="number" value={cur.end_ms} onChange={e=>retime(cur,'end_ms',+e.target.value)}/></label>
    <label>style<select value={cur.style} onChange={e=>upd(cur.mask_id,m=>({...m,style:e.target.value as Mask['style'],review_status:'edited'}))}><option value="solid">Solid</option><option value="blur">Blur</option><option value="pixelate">Pixelate</option></select></label>
    <label>type<select value={cur.category} onChange={e=>upd(cur.mask_id,m=>({...m,category:e.target.value as Cat,review_status:'edited'}))}><option>PHONE</option><option>ADDRESS</option></select></label></fieldset>}
   <p role="status">{msg}</p>
   {conflict&&<button onClick={()=>load().then(()=>setMsg('Reloaded latest server version.'))}>Reload latest (discards my unsaved edits)</button>}
   <div className="acts"><button disabled={!dirty||busy} onClick={()=>save()}>{dirty?'Save (unsaved changes)':'Saved'}</button>
    <button disabled={dirty||open>0||pend>0||busy} onClick={()=>save(true)} title={open||pend?`${open} interval(s) and ${pend} item(s) still need action`:''}>Mark review complete</button>
    <button className="pri" disabled={!job.review_complete||dirty||busy||job.status==='ready'} onClick={render}>Render</button></div>
   <p role="status">Status: {job.status==='ready'?'✓':busy?'…':'•'} {job.status} · Verification: {vlabel}</p>
   {job.status==='ready'&&<p><a className="btn" href={exportUrl(jobId)} download>Download protected video</a><br/><small>Inspect the output before sharing. Automatic detection is limited.</small></p>}</aside>
  <section className="panel tl" aria-label="Timeline"><h2>Timeline</h2>
   <div className="rows"><div className="row"><span className="head">Video</span><i className="bar vid" style={{left:0,width:'100%'}}/></div>
    {masks.map(m=><div className="row" key={m.mask_id}><span className="head">{m.category} {m.mask_id.slice(0,4)}</span><button className={`bar ${m.category}${m.mask_id===sel?' on':''}`} aria-label={`${m.category} mask ${sec(m.start_ms)} to ${sec(m.end_ms)}`} style={{left:`${m.start_ms/dur*100}%`,width:`${(m.end_ms-m.start_ms)/dur*100}%`}} onClick={()=>{setSel(m.mask_id);seek(m.start_ms)}}>◆{m.keyframes.length}</button></div>)}
    <div className="row"><span className="head">Review</span>{job.review_intervals.map(r=><button key={r.interval_id} className="bar warn" aria-label={`${RS[r.reason]} ${sec(r.start_ms)}`} style={{left:`${r.start_ms/dur*100}%`,width:`${(r.end_ms-r.start_ms)/dur*100}%`}} onClick={()=>seek(r.start_ms)}>{resolved.has(r.interval_id)?'✓':'!'}</button>)}</div>
    <div className="play" style={{left:`calc(90px + (100% - 90px) * ${t/dur})`}}/></div></section>
 </div>}
