import { useState } from 'react';
import { Link,useLocation } from 'react-router-dom';
import { API_BASE } from '../config';

type Data = Record<string,unknown>;
const fmt=(v:unknown)=>v==null?'Unavailable':typeof v==='number'?v.toLocaleString('en-IN',{maximumFractionDigits:2}):typeof v==='object'?JSON.stringify(v):String(v);

export default function StockResearch() {
  const location=useLocation();
  const [ticker,setTicker]=useState(new URLSearchParams(location.search).get('ticker')||'RELIANCE.NS');
  const [model,setModel]=useState('');
  const [brief,setBrief]=useState<Data|null>(null);
  const [analysis,setAnalysis]=useState('');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  async function run(ai=false, refresh=false) {
    setBusy(true);setError('');setAnalysis('');setBrief(null);
    try {
      const t=ticker.trim().toUpperCase();
      const symbol=t.includes('.')?t:t+'.NS';
      if (refresh) {
        const publicRes=await fetch(API_BASE+'/delivery/company-evidence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ticker:symbol})});
        if(!publicRes.ok)throw new Error('Public evidence refresh failed; try again later.');
      }
      const res=await fetch(API_BASE+'/delivery/'+(ai?'local-ai':'brief?ticker='+encodeURIComponent(symbol)),ai?{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ticker:symbol,model})
      }:undefined);
      const data=await res.json();
      if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:'Request failed');
      setBrief(ai?data.evidence:data); if(ai)setAnalysis(String(data.analysis));
    } catch(e) {setError(e instanceof Error?e.message:String(e));}
    finally{setBusy(false);}
  }
  const evidence=(brief?.company_evidence||{}) as Data;
  const statements=(evidence.statements||{}) as Record<string,Data[]>;
  const news=(evidence.news||[]) as Data[];
  const panel='rounded-xl border border-white/10 bg-[#171d28] p-5';
  const input='bg-[#10151e] border border-white/15 rounded-lg p-2 text-white';
  return <section className="max-w-6xl mx-auto space-y-4 pb-8">
    <h1 className="text-2xl font-semibold">Stock research</h1>
    <p className="text-sm text-gray-400">Local evidence first. Optional local Ollama summary; no cloud AI or portfolio data.</p>
    <div className={panel+' flex flex-wrap items-end gap-3'}>
      <label className="flex flex-col text-sm">Ticker<input className={input} value={ticker} onChange={e=>setTicker(e.target.value)}/></label>
      <button className="bg-blue-600 rounded-lg p-2.5" disabled={busy} onClick={()=>run()}>Research</button>
      <button className="border border-white/20 rounded-lg p-2.5 disabled:opacity-50" disabled={busy} onClick={()=>run(false,true)}>Fetch public financials & news</button>
      <label className="flex flex-col text-sm">Installed Ollama model<input className={input} value={model} placeholder="Model name" onChange={e=>setModel(e.target.value)}/></label>
      <button className="border border-blue-400 rounded-lg p-2.5 disabled:opacity-50" disabled={busy||!model.trim()} onClick={()=>run(true)}>Local AI summary</button>
    </div>
    {busy&&<p role="status">Loading evidence…</p>}
    {error&&<p role="alert" className="text-red-400">{error}</p>}
    {brief&&<>
      <div className={panel}><h2 className="text-lg font-semibold">{fmt(brief.ticker)}</h2><p className="text-gray-400 text-sm">{fmt(brief.price_source)} · {fmt(brief.price_date)}</p>
      {String(brief.ticker).endsWith('.NS')&&<Link className="text-blue-300" to={'/chart?symbol='+encodeURIComponent(String(brief.ticker).slice(0,-3))}>Open existing EOD2 chart</Link>}</div>
      <div className="grid lg:grid-cols-2 gap-4">{['technical','fundamentals','observed_levels'].map(group=><div className={panel} key={group}><h2 className="capitalize font-semibold mb-3">{group}</h2>{Object.entries((brief[group]||{}) as Data).filter(([key])=>key!=='checks').map(([k,v])=><div key={k} className="flex justify-between gap-4 text-sm border-b border-white/5 py-1.5"><span className="text-gray-400">{k.replaceAll('_',' ')}</span><span>{fmt(v)}</span></div>)}</div>)}</div>
      {brief.company_evidence!=null&&<div className={panel+' space-y-4'}><h2 className="font-semibold">Public company evidence</h2><p className="text-xs text-gray-400">{fmt(evidence.provider)} · retrieved {fmt(evidence.retrieved)} · statement currency {fmt(evidence.currency)} · annual period ends, not release dates.</p>
      {Object.entries(statements).map(([group,rows])=><div key={group} className="overflow-x-auto"><h3 className="font-semibold capitalize mb-2">{group.replaceAll('_',' ')}</h3>{rows.length===0?<p className="text-sm text-gray-400">Not available.</p>:<table className="text-sm w-full whitespace-nowrap"><thead><tr>{Object.keys(rows[0]).map(k=><th key={k} className="text-left p-2 text-gray-400">{k}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i} className="border-t border-white/10">{Object.keys(rows[0]).map(k=><td key={k} className="p-2">{fmt(r[k])}</td>)}</tr>)}</tbody></table>}</div>)}
      <h3 className="font-semibold">Recent provider headlines</h3>{news.length===0?<p className="text-sm text-gray-400">No headlines retrieved.</p>:news.map((item,i)=><div key={i} className="border-t border-white/10 py-2"><a className="text-blue-300" href={String(item.url)} target="_blank" rel="noopener noreferrer">{fmt(item.title)}</a><p className="text-xs text-gray-400">{fmt(item.publisher)} · {fmt(item.published)}</p></div>)}
      {Object.keys((evidence.errors||{}) as Data).length>0&&<p className="text-amber-300 text-sm">Provider issues: {fmt(evidence.errors)}</p>}</div>}
      <div className={panel}><h2 className="font-semibold">Limitations</h2>{((brief.limitations||[]) as string[]).map(x=><p key={x} className="text-sm text-gray-400 mt-1">{x}</p>)}</div>
    </>}
    {analysis&&<div className={panel}><h2 className="font-semibold">Local model summary — unverified</h2><p className="whitespace-pre-wrap mt-3">{analysis}</p></div>}
  </section>
}
