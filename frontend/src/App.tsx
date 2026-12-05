import {useEffect,useRef,useState} from 'react';
import {api,errText,sleep,MOCK} from './api';
import Studio from './Studio';
import Live from './Live';
import type {Report} from './types';
type Page='upload'|'studio'|'live'|'report';
export default function App(){
 const [p,setP]=useState<Page>('upload'),[id,setId]=useState<string|null>(null);
 useEffect(()=>{api.session().catch(()=>{})},[]);
 const tabs:[Page,string,boolean][]=[['upload','Upload',true],['studio','Review Studio',!!id],['live','Live Camera',true],['report','Report',!!id]];
 return<><nav aria-label="Main"><b>PrivacyShield</b>{tabs.map(([k,l,ok])=><button key={k} disabled={!ok} title={ok?'':'Upload a video first'} aria-current={p===k?'page':undefined} onClick={()=>setP(k)}>{l}</button>)}</nav>
  {MOCK&&<p role="status" style={{margin:0,padding:'12px 16px',background:'#fff2cc',color:'#57420a'}}><strong>Development mock only.</strong> Progress, detections, reports and render readiness are artificial. No selected file is uploaded or analyzed and no protected export is produced.</p>}
  {p==='upload'&&<Upload onReady={i=>{setId(i);setP('studio')}}/>}
  {id&&<div hidden={p!=='studio'}><Studio key={id} jobId={id}/></div>}
  {p==='live'&&<Live onUpload={()=>setP('upload')}/>}
  {p==='report'&&id&&<ReportPage jobId={id}/>}</>}
function Upload({onReady}:{onReady:(id:string)=>void}){
 const [f,setF]=useState<File|null>(null),[info,setInfo]=useState(''),[busy,setBusy]=useState(false),[prog,setProg]=useState(0),[status,setStatus]=useState(''),[err,setErr]=useState('');
 const stop=useRef(false),jid=useRef('');
 useEffect(()=>()=>{stop.current=true},[]);
 const pick=(file:File|null)=>{setF(file);setErr('');setInfo('');if(!file)return;
  const u=URL.createObjectURL(file),v=document.createElement('video');
  v.onloadedmetadata=()=>{setInfo(`${(file.size/1048576).toFixed(1)} MiB · ${v.duration.toFixed(1)} s · ${v.videoWidth}×${v.videoHeight}`);if(file.size>200*1048576||v.duration>60)setErr('Over the default limit (60 s, 200 MiB). The server decides.');URL.revokeObjectURL(u)};
  v.onerror=()=>{setInfo(`${(file.size/1048576).toFixed(1)} MiB`);URL.revokeObjectURL(u)};v.src=u};
 const go=async()=>{if(!f||busy)return;setBusy(true);setErr('');stop.current=false;
  try{jid.current=await api.upload(f);
   while(!stop.current){const j=await api.job(jid.current);setStatus(j.status);setProg(j.progress);
    if(j.status==='review_required'){onReady(jid.current);break}
    if(j.status==='failed'||j.status==='cancelled'){setErr(j.error?.message??`Job ${j.status}.`);break}
    await sleep(600)}}catch(e){setErr(errText(e))}setBusy(false)};
 const cancel=async()=>{stop.current=true;try{await api.cancel(jid.current)}catch(e){setErr(errText(e))}setBusy(false);setStatus('cancelled')};
 return<div className="page"><div className="card"><h1>Protect personal details in your videos</h1>
  <p>Finds Malaysian phone numbers and addresses. Processing stays on your laptop. You must review the result before export.</p>
  <label>Video (MP4 or WebM, up to 60 s, 200 MiB)<br/><input type="file" accept="video/mp4,video/webm" disabled={busy} onChange={e=>pick(e.target.files?.[0]??null)}/></label>
  {f&&<p>{f.name} · {info}</p>}{err&&<p role="alert" className="err">✕ {err}</p>}
  <div className="acts"><button className="pri" disabled={!f||busy} onClick={go}>Start analysis</button>{busy&&<button onClick={cancel}>Cancel</button>}</div>
  {(busy||status)&&<p role="status">{status||'uploading'}{busy&&status?` · ${Math.round(prog*100)}%`:''}{busy&&!status?' (uploading…)':''}</p>}</div></div>}
function ReportPage({jobId}:{jobId:string}){
 const [r,setR]=useState<Report|null>(null),[e,setE]=useState('');
 useEffect(()=>{api.report(jobId).then(setR).catch(x=>setE(errText(x)))},[jobId]);
 if(e)return<div className="page"><p role="alert" className="err">✕ {e}</p></div>;if(!r)return<div className="page"><p role="status">Loading report…</p></div>;
 const vs={not_run:'○ Not automatically checked',passed:'✓ No residual risk found by this check',needs_review:'! Needs review',failed:'✕ Check failed'}[r.verification.status];
 return<div className="page"><div className="card"><h1>Privacy report</h1>
  <p>Phone detections: {r.counts.phone} · Address detections: {r.counts.address} · Reviewed masks: {r.counts.reviewed_masks} · Unresolved intervals: {r.counts.unresolved_intervals}</p>
  <p>Human review complete: {r.human_review_complete?'✓ yes':'! no'} · Duration: {(r.video_duration_ms/1000).toFixed(1)} s</p>
  <p>Verification: <b>{vs}</b> ({r.verification.method}, {r.verification.residual_candidates} residual candidate(s))</p>
  <h2>Limitations</h2><ul>{r.verification.limitations.map(l=><li key={l}>{l}</li>)}</ul>
  <h2>Methods</h2><ul>{Object.entries(r.methods).map(([k,v])=><li key={k}>{k}: {v}</li>)}</ul>
  <p className="mu">Counts are not accuracy. Inspect the exported video before sharing.</p></div></div>}
