import type {ApiError,Job,Mask,Report} from './types';
export const MOCK=import.meta.env.DEV&&import.meta.env.VITE_MOCK==='1';
const BASE='/api/v1';
export class ApiFail extends Error{constructor(public err:ApiError,public status:number){super(err.message)}}
const MSG:Record<string,string>={INVALID_VIDEO:'The video is corrupt or cannot be decoded.',UNSUPPORTED_FORMAT:'Use an MP4 or WebM video.',FILE_TOO_LARGE:'File is over the size limit (200 MiB).',DURATION_TOO_LONG:'Video is longer than 60 s.',JOB_BUSY:'Another job is running. Wait or cancel it, then retry.',JOB_NOT_FOUND:'This job no longer exists. Upload again.',REVISION_CONFLICT:'The job changed on the server. Reload the latest version, then redo your edit.',REVIEW_REQUIRED:'Unresolved review items remain. Resolve them first.',MODEL_UNAVAILABLE:'The OCR model is not ready on the laptop.',RENDER_FAILED:'Rendering failed; no export was produced. Retry.',VERIFICATION_FAILED:'The post-render check failed. This is not a pass.'};
export const errText=(e:unknown)=>e instanceof ApiFail?(MSG[e.err.code]??e.err.message)+(e.err.request_id?` (ref ${e.err.request_id})`:''):'Network error. Is the backend running?';
export const sleep=(ms:number)=>new Promise(r=>setTimeout(r,ms));
export const sourceUrl=(id:string)=>MOCK?'/sample.mp4':`${BASE}/jobs/${id}/source`;
export const exportUrl=(id:string)=>`${BASE}/jobs/${id}/export`;
export interface Api{session():Promise<void>;upload(f:File):Promise<string>;job(id:string):Promise<Job>;save(id:string,revision:number,masks:Mask[],resolved:string[],complete:boolean):Promise<{revision:number;job:Job}>;render(id:string,revision:number):Promise<void>;report(id:string):Promise<Report>;cancel(id:string):Promise<void>}
async function req<T>(path:string,init?:RequestInit):Promise<T>{
 const r=await fetch(BASE+path,{credentials:'same-origin',...init});
 if(!r.ok){let e:ApiError;try{e=(await r.json()).error}catch{e={code:'HTTP_'+r.status,message:'Request failed',retryable:true,request_id:''}}throw new ApiFail(e,r.status)}
 return(r.status===204?undefined:await r.json())as T}
const json=(b:unknown):RequestInit=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});
const real:Api={
 session:async()=>{await req('/session')},
 upload:async f=>{const fd=new FormData();fd.append('file',f);return(await req<{job_id:string}>('/jobs',{method:'POST',body:fd})).job_id},
 job:id=>req(`/jobs/${id}`),
 save:(id,revision,masks,resolved_interval_ids,review_complete)=>req(`/jobs/${id}/review`,{...json({revision,masks,resolved_interval_ids,review_complete}),method:'PUT'}),
 render:async(id,revision)=>{await req(`/jobs/${id}/render`,json({revision}))},
 report:id=>req(`/jobs/${id}/report`),
 cancel:id=>req(`/jobs/${id}`,{method:'DELETE'})};
// ---- mock (exact v1 shapes) ----
const bx=(x:number,y:number,width:number,height:number)=>({x,y,width,height});
const fixture=():Job=>({job_id:'mock-1',status:'review_required',progress:1,revision:1,review_complete:false,
 video:{width:1280,height:720,duration_ms:30000,fps:30,has_audio:true,rotation_applied:true},
 detections:[
  {detection_id:'d1',track_id:'t1',category:'PHONE',confidence:.92,box:bx(420,330,260,50),start_ms:2000,end_ms:10000,review_status:'unreviewed',evidence:[{code:'CUE_TEL_EN',detail:'Tel label beside Malaysian mobile format'}],text_preview:'01******67'},
  {detection_id:'d2',track_id:'t2',category:'ADDRESS',confidence:.81,box:bx(420,410,320,90),start_ms:4000,end_ms:17000,review_status:'unreviewed',evidence:[{code:'CUE_ALAMAT_MS',detail:'Alamat label above two lines'}],text_preview:'No. ** Jalan ****'},
  {detection_id:'d3',track_id:null,category:'UNCERTAIN',confidence:.48,box:bx(300,250,200,40),start_ms:19000,end_ms:24000,review_status:'unreviewed',evidence:[{code:'NEGATIVE_ORDER_ID',detail:'Digits near Order ID; cues conflict'}],text_preview:'12******90'}],
 masks:[
  {mask_id:'m1',source_detection_id:'d1',category:'PHONE',style:'solid',start_ms:2000,end_ms:10000,keyframes:[{time_ms:2000,box:bx(420,330,260,50)},{time_ms:9999,box:bx(470,340,260,50)}],review_status:'unreviewed'},
  {mask_id:'m2',source_detection_id:'d2',category:'ADDRESS',style:'solid',start_ms:4000,end_ms:17000,keyframes:[{time_ms:4000,box:bx(420,410,320,90)}],review_status:'unreviewed'}],
 review_intervals:[
  {interval_id:'r1',start_ms:12000,end_ms:16000,reason:'tracking_gap',detection_id:'d2',resolved:false},
  {interval_id:'r2',start_ms:19000,end_ms:24000,reason:'uncertain_classification',detection_id:'d3',resolved:false}],
 verification_status:'not_run',error:null});
let mj:Job|null=null,n=0;
const fail=(code:string,status:number)=>new ApiFail({code,message:code,retryable:false,request_id:'mock'},status);
const mock:Api={
 session:async()=>{},
 upload:async()=>{n=0;mj={...fixture(),status:'detecting',progress:0};return mj.job_id},
 job:async()=>{if(!mj)throw fail('JOB_NOT_FOUND',404);
  if(mj.status==='detecting'){n++;mj.progress=Math.min(.95,n/5);if(n>=5)mj=fixture()}
  else if(mj.status==='rendering'&&++n>3)mj.status='ready';
  return structuredClone(mj)},
 save:async(_i,revision,masks,resolved,complete)=>{if(!mj)throw fail('JOB_NOT_FOUND',404);if(revision!==mj.revision)throw fail('REVISION_CONFLICT',409);
  if(complete&&mj.review_intervals.some(r=>!resolved.includes(r.interval_id)))throw fail('REVIEW_REQUIRED',409);
  mj={...mj,masks,revision:revision+1,review_complete:complete,review_intervals:mj.review_intervals.map(r=>({...r,resolved:resolved.includes(r.interval_id)}))};
  return{revision:mj.revision,job:structuredClone(mj)}},
 render:async(_i,revision)=>{if(!mj||!mj.review_complete||revision!==mj.revision)throw fail('REVIEW_REQUIRED',409);n=0;mj.status='rendering'},
 report:async id=>({job_id:id,generated_at:new Date().toISOString(),video_duration_ms:30000,counts:{phone:1,address:1,reviewed_masks:mj?.masks.length??0,unresolved_intervals:0},verification:{status:'not_run',residual_candidates:0,method:'none',limitations:['Automatic checking cannot guarantee complete protection']},methods:{ocr:'mock',rules:'mock-rules',classifier:'none',tracking:'mock'},performance:{analysis_ms:0,render_ms:0,verification_ms:0},human_review_complete:!!mj?.review_complete}),
 cancel:async()=>{mj=null}};
export const api:Api=MOCK?mock:real;
