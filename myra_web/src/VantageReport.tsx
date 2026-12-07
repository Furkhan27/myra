import {useEffect,useRef,useState,type ReactNode} from 'react';
import {ShieldCheck,X,CheckCircle2,FileText,Copy,ArrowUpRight} from 'lucide-react';
import {indianAmount,number} from './vantageNumbers';
import {reportSections,countChecks,type ReportBlock} from './vantageReportFormat';
type Data=Record<string,any>;
const valid=(v:unknown):v is number=>typeof v==='number'&&Number.isFinite(v);
const percent=(v:unknown)=>valid(v)?number(v)+'%':'—';
const date=(v:unknown)=>typeof v==='string'&&v?v.slice(0,10):'Not available';
const roleNames:Record<string,string>={technical:'Technical analyst',fundamental:'Fundamental analyst',news:'News & filings analyst',quantitative:'Quantitative analyst',risk:'Risk analyst',synthesis:'Consolidated synthesis'};
export function ResearchConsent({ticker,company,provider,model,deep,remaining,onCancel,onConfirm}:{ticker:string;company:string;provider:string;model:string;deep:boolean;remaining:number;onCancel:()=>void;onConfirm:()=>void}){
  const ref=useRef<HTMLDialogElement>(null),focus=useRef<HTMLElement|null>(null);
  const need=deep?6:1,allowed=remaining>=need;
  useEffect(()=>{
    const dialog=ref.current;focus.current=document.activeElement as HTMLElement|null;
    dialog?.showModal();
    const before=document.body.style.overflow;document.body.style.overflow='hidden';
    return()=>{if(dialog?.open)dialog.close();document.body.style.overflow=before;focus.current?.focus()};
  },[]);
  return <dialog ref={ref} className="research-consent" aria-labelledby="consent-title" aria-describedby="consent-description" onCancel={e=>{e.preventDefault();onCancel()}} onClick={e=>{if(e.target===e.currentTarget){const r=e.currentTarget.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)onCancel()}}}>
    <div className="consent-top"><div className="consent-icon"><ShieldCheck size={25}/></div><button type="button" className="icon-button" aria-label="Close confirmation" onClick={onCancel}><X size={20}/></button></div>
    <div className="eyebrow">VANTAGE / RESEARCH CONSENT</div><h2 id="consent-title">Begin {deep?'deep':'quick'} research?</h2>
    <p id="consent-description">Send public company research evidence for <strong>{company}</strong> ({ticker}) to your configured AI provider.</p>
    <div className="consent-facts"><div><small>Provider</small><strong>{provider} · {model}</strong></div><div><small>Requests reserved</small><strong>{need} of {remaining} remaining</strong></div><div><small>After reservation</small><strong>{allowed?remaining-need:'Insufficient quota'} {allowed?'remaining today':''}</strong></div></div>
    <div className="consent-privacy"><ShieldCheck size={19}/><div><strong>Only public company evidence</strong><p>No holdings, watchlists, paper ledger or capital are transmitted. Provider privacy terms and possible charges apply. Reserved requests are not refunded on failure.</p></div></div>
    <div className="consent-actions"><button type="button" className="secondary" autoFocus onClick={onCancel}>Cancel</button><button type="button" className="primary" disabled={!allowed} onClick={onConfirm}>{deep?'Run deep research':'Generate research'} <ArrowUpRight size={15}/></button></div>
  </dialog>;
}
function Inline({text}:{text:string}){
  // React renders all provider text as escaped text. Never inject HTML or activate model-generated links.
  return <>{text.split(/(\*\*[^*\n]+\*\*|__[^_\n]+__)/g).map((s,i)=>s.startsWith('**')&&s.endsWith('**')||s.startsWith('__')&&s.endsWith('__')?<strong key={i}>{s.slice(2,-2)}</strong>:s)}</>;
}
function Narrative({text}:{text:string}){
  return <div className="report-narrative">{reportSections(text).map((section,i)=>{
    const nodes:ReactNode[]=[];let bullets:ReportBlock[]=[];
    function flush(){if(bullets.length){nodes.push(<ul key={'list-'+nodes.length}>{bullets.map((b,j)=><li key={j}><Inline text={b.text}/></li>)}</ul>);bullets=[]}}
    for(const b of section.blocks){if(b.kind==='bullet')bullets.push(b);else{flush();nodes.push(<p key={'p-'+nodes.length}><Inline text={b.text}/></p>)}}
    flush();
    return <section className="report-chapter" key={i}><div className="eyebrow">SECTION {String(i+1).padStart(2,'0')}</div><h3><Inline text={section.title}/></h3>{nodes}</section>;
  })}</div>;
}
function Metric({label,value,detail}:{label:string;value:ReactNode;detail?:string}){
  return <div className="report-metric"><small>{label}</small><strong>{value}</strong>{detail&&<small>{detail}</small>}</div>;
}
function Checks({title,checks,status}:{title:string;checks:Data[];status?:string}){
  const c=countChecks(checks),total=checks.length;
  return <div className="report-visual"><h3>{title}</h3><p className="fine">{status||'Not available'}</p>{total?<><div className="check-count"><strong>{c.passed}/{total}</strong><span>conditions met</span></div><div className="report-check-bar" role="img" aria-label={c.passed+' met, '+c.failed+' not met, '+c.unknown+' unknown'}>{[['met',c.passed],['failed',c.failed],['unknown',c.unknown]].map(([k,v])=><span key={String(k)} className={String(k)} style={{width:Number(v)/total*100+'%'}}/>)}</div><div className="report-legend"><span>● {c.passed} met</span><span>● {c.failed} not met</span><span>● {c.unknown} unknown</span></div><details><summary>View individual checks</summary>{checks.map((r,i)=><div className="report-check-row" key={i}><span>{String(r.label||'Check')}</span><b className={r.passed===true?'up':r.passed===false?'down':'muted'}>{r.passed===true?'Met':r.passed===false?'Not met':'Unknown'}</b></div>)}</details></>:<p>No rule evidence available.</p>}</div>;
}
function Returns({earlier,holdout}:{earlier:Data;holdout:Data}){
  const items=[{name:'Earlier 70%',v:earlier.mean_net_pct},{name:'Later 30% holdout',v:holdout.mean_net_pct}];
  const max=Math.max(.01,...items.map(r=>valid(r.v)?Math.abs(r.v):0));
  return <div className="report-visual"><h3>Historical mean net return</h3><p className="fine">Per simulated trade · after estimated costs</p>{items.map(r=><div className="return-row" key={r.name}><span>{r.name}</span><b className={valid(r.v)?r.v>=0?'up':'down':''}>{percent(r.v)}</b><div className="return-track">{valid(r.v)&&<span className={r.v>=0?'positive':'negative'} style={{width:Math.abs(r.v)/max*50+'%',left:r.v>=0?'50%':50-Math.abs(r.v)/max*50+'%'}}/>}</div></div>)}<div className="report-facts"><Metric label="Holdout trades" value={number(holdout.trades,0)}/><Metric label="Holdout win rate" value={percent(holdout.win_rate)}/><Metric label="Profit factor" value={number(holdout.profit_factor)}/></div><p className="fine">Historical evidence only; small samples and negative returns do not establish an edge.</p></div>;
}
function Annual({rows,currency,source,retrieved}:{rows:Data[];currency:string;source:string;retrieved:string}){
  const sorted=rows.filter(r=>typeof r.period_end==='string').slice().sort((a,b)=>a.period_end.localeCompare(b.period_end));
  const keys=['Total Revenue','Net Income'];
  if(!sorted.length||!sorted.some(r=>keys.some(k=>valid(r[k]))))return null;
  return <div className="report-visual report-annual"><h3>Annual financial history</h3><p className="fine">{source||'Secondary source'} · {currency||'Currency unknown'} · retrieved {date(retrieved)}</p><div className="report-annual-grid">{keys.map(k=>{
    const max=Math.max(1,...sorted.map(r=>valid(r[k])?Math.abs(r[k]):0));
    return <div key={k}><h4>{k}</h4>{sorted.map((r,i)=><div className="annual-row" key={i}><span>{date(r.period_end)}</span><b>{indianAmount(r[k],currency||'',false)}</b><div className="return-track">{valid(r[k])&&<span className={r[k]>=0?'positive':'negative'} style={{width:Math.abs(r[k])/max*50+'%',left:r[k]>=0?'50%':50-Math.abs(r[k])/max*50+'%'}}/>}</div></div>)}</div>
  })}</div><p className="fine">Separate scales for revenue and net income. Missing values are shown as —, not zero.</p></div>;
}
export function VantageReport({result}:{result:Data}){
  const e=result.evidence||{},t=e.technical||{},s=t.setup||{},f=e.fundamental||{},snapshot=f.snapshot||{},trends=f.trends||{},q=e.quantitative||{},news=e.news||{};
  const [copied,setCopied]=useState(false);
  const failures=Object.entries(result.failures||{}),drafts=Object.entries(result.specialists||{});
  async function copy(){try{await navigator.clipboard.writeText(String(result.analysis||''));setCopied(true)}catch{setCopied(false)}}
  return <article className="vantage-report"><header className="report-header"><div><div className="eyebrow">VANTAGE / RESEARCH NOTE</div><h2>{e.risk?.identity?.name||result.ticker||'Company research'}</h2><p>{result.mode==='deep'?'Deep research · specialist synthesis':'Quick research'} · {date(result.generated_at)} · {result.provider} / {result.model}</p></div><button className="secondary" type="button" onClick={copy}><Copy size={15}/>{copied?'Copied':'Copy report'}</button></header>
    <div className="report-source-note"><FileText size={18}/><span>Numbers and charts below come from the exact cached evidence used for this report, not from AI-generated estimates. The narrative is AI-generated and may contain errors.</span></div>
    {failures.length>0&&<div className="notice error" role="status"><strong>Partial research results</strong>{failures.map(([k,v])=><p key={k}>{roleNames[k]||k}: {String(v)}</p>)}</div>}
    {result.evidence&&<><div className="report-facts report-kpis"><Metric label="Last close" value={indianAmount(t.metrics?.close)} detail={date(t.date)}/><Metric label="Return on equity" value={percent(snapshot.roe)}/><Metric label="Revenue CAGR" value={percent(trends.revenue_cagr_pct)}/><Metric label="Earnings CAGR" value={percent(trends.earnings_cagr_pct)}/><Metric label="Approx. ROCE" value={percent(trends.roce_proxy_pct)}/><Metric label="P/E ratio" value={number(snapshot.pe)}/></div>
      <div className="report-visual-grid"><Checks title="Swing setup" checks={Array.isArray(s.checks)?s.checks:[]} status={s.status}/><Checks title="Financial trend filters" checks={Array.isArray(trends.checks)?trends.checks:[]} status={trends.status}/></div>
      <Annual rows={Array.isArray(f.annual_income)?f.annual_income:[]} currency={f.currency} source={f.statement_source} retrieved={f.statement_retrieved}/>
      {q.unavailable?<p className="notice">Historical evidence unavailable: {String(q.unavailable)}</p>:<Returns earlier={q.earlier||{}} holdout={q.holdout||{}}/>}
      <div className="report-facts"><Metric label="Cached headlines supplied" value={number(Array.isArray(news.headlines)?news.headlines.length:0,0)}/><Metric label="Exchange filings supplied" value={number(Array.isArray(news.filings)?news.filings.length:0,0)}/></div>
    </>}
    <div className="report-section-label"><h2>AI research analysis</h2><p className="fine">Interpretation of the supplied public evidence · verify against original sources</p></div>
    <Narrative text={String(result.analysis||'No consolidated analysis returned.')}/>
    {drafts.length>0&&<div className="report-specialists"><h2>Specialist research</h2><p className="fine">{drafts.length} of 5 specialist drafts returned.</p>{drafts.map(([k,v])=><details key={k}><summary><CheckCircle2 size={16}/>{roleNames[k]||k}</summary><Narrative text={String(v)}/></details>)}</div>}
    <p className="fine">{result.note||'AI-generated interpretation; not independently verified.'}</p>
  </article>;
}
