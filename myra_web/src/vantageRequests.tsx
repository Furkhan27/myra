import { useEffect,useState } from 'react';
import { API_BASE } from './config';
type Work={id:string;label:string;percent:number|null;detail:string;started:number;measured:boolean};
const active=new Map<string,Work>();
const listeners=new Set<()=>void>();
const emit=()=>listeners.forEach(f=>f());
const measuredPaths=['data/import-local','opportunities','recover-stock','quant/compare','watchlist','swing','quality','quant/replay','quant/walk-forward','quant/portfolio','company-evidence','cloud-ai','chart'];
const labels:Record<string,string>={'data/import-local':'Importing local market histories','opportunities':'Scanning early opportunities','recover-stock':'Recovering company evidence','quant/compare':'Comparing five strategies','swing':'Scanning swing setups','quality':'Screening business quality','quant/replay':'Time Machine','quant/walk-forward':'Walk-forward validation','quant/portfolio':'Portfolio backtest','company-evidence':'Fetching financials and news','cloud-ai':'Cloud research','chart':'Loading chart','brief':'Reading company research','watchlist':'Updating watchlists','paper':'Paper trading','status':'Reading provider coverage','size':'Calculating position size','plans':'Trade plans','portfolio':'Portfolio','securities/search':'Finding company'};
export async function api(path:string,init?:RequestInit){
  const route=path.split('?')[0],measured=measuredPaths.includes(route)&&(route!=='quant/compare'||init?.method==='POST')&&(route!=='watchlist'||!init?.method||init.method==='GET'),id=crypto.randomUUID();
  const work:Work={id,label:labels[route]||'Updating workspace',percent:null,detail:'',started:Date.now(),measured};
  active.set(id,work);emit();
  const headers=new Headers(init?.headers);
  if(measured)headers.set('X-Vantage-Progress',id);
  let polling=false,finished=false;
  const poll=async()=>{
    if(polling||finished||init?.signal?.aborted)return;
    polling=true;
    try{
      const response=await fetch(API_BASE+'/delivery/progress/'+id,{cache:'no-store',signal:init?.signal});
      if(response.ok){const s=await response.json();if(!finished&&active.has(id)&&s.state==='running'){
        work.percent=typeof s.percent==='number'?Math.max(work.percent??0,s.percent):null;
        work.label=s.stage||work.label;work.detail=s.detail||'';emit();
      }}
    }catch{/* Main request reports its own errors. */}finally{polling=false}
  };
  const timer=measured?window.setInterval(poll,500):undefined;
  try{
    const r=await fetch(API_BASE+'/delivery/'+path,{...init,headers});
    const d=await r.json();
    if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:'Request failed');
    return d;
  }finally{
    finished=true;if(timer!==undefined)window.clearInterval(timer);
    active.delete(id);emit();
  }
}
export function WorkIndicator(){
  const [jobs,setJobs]=useState<Work[]>([]),[now,setNow]=useState(Date.now());
  useEffect(()=>{const update=()=>setJobs([...active.values()].map(x=>({...x})));listeners.add(update);update();const t=window.setInterval(()=>setNow(Date.now()),500);return()=>{listeners.delete(update);window.clearInterval(t)}},[]);
  const visible=jobs.filter(j=>Math.max(now,Date.now())-j.started>=250);
  const job=visible.find(j=>j.measured)||visible[0];
  if(!job)return null;
  const p=job.percent,elapsed=Math.max(0,Math.floor((Math.max(now,Date.now())-job.started)/1000));
  return <div className="work-indicator" role="status" aria-live="polite"><div className="work-ring" aria-hidden="true" style={p===null?undefined:{background:'conic-gradient(#9f764e '+p+'%,#eee7dc 0)'}}><div>{p===null?'':p+'%'}</div></div><div className="work-content"><strong>{job.label}</strong><small>{job.detail||'Processing request'} · {elapsed}s elapsed{visible.length>1?' · '+visible.length+' active requests':''}</small><div className={'work-track '+(p===null?'indeterminate':'')} role="progressbar" aria-label={job.label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={p??undefined}><span style={p===null?undefined:{width:p+'%'}}/></div><small>{p===null?'Waiting for a measurable response':'Work completed by stage · not time remaining'}</small></div></div>;
}
