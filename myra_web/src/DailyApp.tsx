import { useEffect, useState, useRef, type ReactNode } from 'react';
import { Link, NavLink, Route, Routes, Navigate, useLocation } from 'react-router-dom';
import { LayoutDashboard, List, Search, ChartNoAxesCombined, Wallet, Settings, ArrowUpRight, RefreshCw, Plus, X, ShieldCheck, ChevronRight } from 'lucide-react';
import { API_BASE } from './config';

type Data = Record<string, any>;
const num=(v:any,d=2)=>typeof v==='number'&&Number.isFinite(v)?v.toLocaleString('en-IN',{maximumFractionDigits:d}):'—';
const money=(v:any)=>typeof v==='number'&&Number.isFinite(v)?'₹'+num(v):'—';
const pct=(v:any)=>typeof v==='number'&&Number.isFinite(v)?(v>0?'+':'')+num(v)+'%':'—';
const stamp=(v:any)=>v?String(v).slice(0,10):'Not available';
const stockLink=(t:string)=>'/stock?ticker='+encodeURIComponent(t);
const ticker=(s:string)=>s.trim().toUpperCase().includes('.')?s.trim().toUpperCase():s.trim().toUpperCase()+'.NS';
async function api(path:string,init?:RequestInit){
  const r=await fetch(API_BASE+'/delivery/'+path,init);
  const d=await r.json();
  if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:'Request failed');
  return d;
}
const post=(path:string,body:Data)=>api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
const message=(e:unknown)=>e instanceof Error?e.message:String(e);

function useLoad(path:string, pollMs=0){
  const [data,setData]=useState<Data|null>(null),[error,setError]=useState(''),[loading,setLoading]=useState(true);
  const [version,setVersion]=useState(0);
  const lastPath=useRef(path);
  useEffect(()=>{
    const c=new AbortController();setLoading(true);setError('');
    if(lastPath.current!==path){setData(null);lastPath.current=path;}
    api(path,{signal:c.signal}).then(d=>{if(!c.signal.aborted)setData(d)}).catch(e=>{if(!c.signal.aborted)setError(message(e))}).finally(()=>{if(!c.signal.aborted)setLoading(false)});
    return ()=>c.abort();
  },[path,version]);
  useEffect(()=>{if(!pollMs)return;const id=window.setInterval(()=>setVersion(v=>v+1),pollMs);return ()=>window.clearInterval(id)},[pollMs]);
  return {data,error,loading,refresh:()=>setVersion(v=>v+1)};
}

function Header({title,description,action}:{title:string,description:string,action?:ReactNode}){
  return <div className="page-head"><div><h1>{title}</h1><p>{description}</p></div>{action}</div>;
}
function Pill({value}:{value:string}){
  const positive=value.startsWith('Review');
  return <span className={'pill '+(positive?'positive':value.includes('refresh')||value.includes('needed')?'caution':'neutral')}>{value}</span>;
}
function Notice({error,loading}:{error?:string,loading?:boolean}){
  return <>{loading&&<p className="notice" role="status">Reading your local data…</p>}{error&&<p className="notice error" role="alert">{error}</p>}</>;
}
function Metric({label,value,sub}:{label:string,value:ReactNode,sub?:string}){
  return <div className="metric"><span>{label}</span><strong>{value}</strong>{sub&&<small>{sub}</small>}</div>;
}
function StockTable({rows,remove}:{rows:Data[],remove?:(t:string)=>void}){
  return <div className="table-scroll"><table><thead><tr><th>Stock</th><th>Last close</th><th>Past week</th><th>Short-term setup</th><th>Long-term quality</th><th>News checked</th>{remove&&<th/>}</tr></thead>
    <tbody>{rows.map(r=><tr key={r.ticker}>
      <td><Link className="stock-name" to={stockLink(r.ticker)}>{r.ticker.endsWith('.BO')&&r.identity?.name?r.identity.name:r.symbol}<ChevronRight size={14}/></Link><small>{r.ticker.endsWith('.BO')?'BSE '+r.symbol:'NSE'} · {stamp(r.price_date)}</small>{r.identity?.status&&r.identity.status!=='Exchange catalog match'&&<small>{r.identity.status}</small>}{!r.fresh_price&&r.price_error&&<small title={r.price_error}>Price check failed · {stamp(r.price_checked)}</small>}{!r.fresh_price&&r.provider_ticker&&r.provider_ticker!==r.ticker&&<small>Provider: {r.provider_ticker}</small>}</td>
      <td>{money(r.last_close)}</td><td className={r.technical?.return5>0?'up':r.technical?.return5<0?'down':''}>{pct(r.technical?.return5)}</td>
      <td><Pill value={r.swing_status}/></td><td><Pill value={r.long_status}/></td>
      <td>{r.news_error?'Check failed':r.news_retrieved?stamp(r.news_retrieved):'Not fetched'}{r.news?.length>0&&<small>{r.news.length} headlines</small>}</td>
      {remove&&<td><button className="icon-button" aria-label={'Remove '+r.symbol} onClick={()=>remove(r.ticker)}><X size={16}/></button></td>}
    </tr>)}</tbody></table></div>;
}
function WatchEditor({done,monitoring,worker,groupId,groupName}:{done:()=>void,monitoring:boolean,worker:boolean,groupId:string,groupName:string}){
  const [open,setOpen]=useState(false),[text,setText]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[result,setResult]=useState('');
  async function save(){
    setBusy(true);setError('');setResult('');
    try{const d=await post('watchlist',{text,group_id:groupId});setResult(d.added+' added'+(d.rejected.length?' · Invalid: '+d.rejected.join(', '):''));setText(d.rejected.join('\n'));done();}
    catch(e){setError(message(e))}finally{setBusy(false)}
  }
  async function toggle(){
    setBusy(true);setError('');
    try{await post('watchlist/monitor',{enabled:!monitoring});done()}catch(e){setError(message(e))}finally{setBusy(false)}
  }
  return <section className="panel">
    <div className="section-head"><div><h2>Your daily monitoring</h2><p>{monitoring?(worker?'Enabled · checks run in bounded batches while StockLens is open':'Enabled · offline launcher is not checking providers'):'Off · enable to prioritize your symbols and check public news'}</p></div><button className="secondary" disabled={busy} onClick={toggle}>{monitoring?'Pause monitoring':'Enable monitoring'}</button></div>
    <p className="fine">Monitoring queries public ticker symbols individually through Yahoo Finance. It never sends quantities, account details or your Groww login. News coverage is not guaranteed.</p>
    <button className="primary" onClick={()=>setOpen(!open)}><Plus size={16}/> {open?'Hide import':'Add stocks to '+groupName}</button>
    {open&&<div className="import-form"><label>Paste NSE symbols or BSE codes<textarea value={text} onChange={e=>setText(e.target.value)} placeholder={'RELIANCE, TCS, INFY\nNSE:SBIN, BSE:500325'} rows={4}/></label><p className="fine">Use exchange symbols, not company names. Up to 500 unique tickers across all lists. No broker credentials.</p><button className="primary" disabled={busy||!text.trim()} onClick={save}>Import into {groupName}</button></div>}
    {result&&<p role="status" className="notice">{result}</p>}<Notice error={error}/>
  </section>
}
function WatchPage({today=false}:{today?:boolean}){
  const {data,error,loading,refresh}=useLoad('watchlist',300000);
  const plans=useLoad('plans',300000);
  const [filter,setFilter]=useState('all'),[query,setQuery]=useState(''),[mutationError,setMutationError]=useState('');
  const [selectedGroup,setSelectedGroup]=useState('default');
  const [groupForm,setGroupForm]=useState<'new'|'rename'|null>(null),[groupName,setGroupName]=useState('');
  const [transferStock,setTransferStock]=useState(''),[destination,setDestination]=useState('');
  const [busy,setBusy]=useState(false);
  const groups:Data[]=data?.groups||[];
  const active=groups.find(g=>g.id===selectedGroup);
  useEffect(()=>{if(data&&!loading&&selectedGroup!=='all'&&!groups.some(g=>g.id===selectedGroup))setSelectedGroup('default')},[data,loading,selectedGroup]);
  const allRows:Data[]=data?.rows||[];
  const rows= today||selectedGroup==='all'?allRows:allRows.filter(r=>r.group_ids?.includes(selectedGroup));
  const importGroup= today||selectedGroup==='all'?'default':selectedGroup;
  const importName=groups.find(g=>g.id===importGroup)?.name||'My watchlist';
  async function mutate(fn:()=>Promise<any>){
    setBusy(true);setMutationError('');
    try{await fn();refresh()}catch(e){setMutationError(message(e))}finally{setBusy(false)}
  }
  async function saveGroup(){
    await mutate(async()=>{
      const d=groupForm==='rename'?await api('watchlists/'+encodeURIComponent(selectedGroup),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:groupName})}):await post('watchlists',{name:groupName});
      setSelectedGroup(d.id);setGroupForm(null);setGroupName('');setTransferStock('');setDestination('');
    });
  }
  async function deleteGroup(){
    if(!active||active.protected||!window.confirm('Delete “'+active.name+'”? Stocks in other lists and cached research are kept.'))return;
    await mutate(async()=>{await api('watchlists/'+encodeURIComponent(active.id),{method:'DELETE'});setSelectedGroup('default');setTransferStock('');setDestination('');setGroupForm(null)});
  }
  async function transfer(move:boolean){
    await mutate(async()=>{await post('watchlists/transfer',{source:selectedGroup,destination,ticker:transferStock,move});setTransferStock('');setDestination('')});
  }
  const swing=rows.filter(r=>r.swing_status==='Review swing setup'),quality=rows.filter(r=>r.long_status==='Review long-term quality');
  const stale=rows.filter(r=>!r.fresh_price);
  const visible=rows.filter(r=>(r.ticker.includes(query.toUpperCase())||String(r.identity?.name||'').toUpperCase().includes(query.toUpperCase()))&&(filter==='all'||filter==='swing'&&r.swing_status==='Review swing setup'||filter==='quality'&&r.long_status==='Review long-term quality'||filter==='stale'&&!r.fresh_price));
  const news=rows.flatMap(r=>(r.news||[]).map((item:Data)=>({...item,ticker:r.ticker}))).sort((a,b)=>String(b.published||'').localeCompare(String(a.published||''))).slice(0,6);
  async function remove(t:string){await mutate(()=>api('watchlist/'+encodeURIComponent(t)+'?group_id='+encodeURIComponent(selectedGroup),{method:'DELETE'}))}
  return <>
    <Header title={today?'Your market briefing':'My watchlists'} description={today?'A clear look at what deserves your attention today.':'Track the companies you care about, in one place.'} action={<button className="secondary" onClick={()=>{refresh();plans.refresh()}}><RefreshCw size={16}/> Refresh view</button>}/>
    {!today&&<section className="panel watchlist-panel">
      <div className="section-head"><div><h2>My lists</h2><p>Organize your stocks into separate collections. Shared stocks are monitored once.</p></div><button className="primary" disabled={busy||loading} onClick={()=>{setGroupForm('new');setGroupName('')}}><Plus size={16}/> New watchlist</button></div>
      <div className="list-switcher"><button className={selectedGroup==='all'?'list-chip selected':'list-chip'} onClick={()=>{setSelectedGroup('all');setGroupForm(null);setTransferStock('');setDestination('')}}>All stocks <span>{allRows.length}</span></button>{groups.map(g=><button key={g.id} className={selectedGroup===g.id?'list-chip selected':'list-chip'} onClick={()=>{setSelectedGroup(g.id);setGroupForm(null);setTransferStock('');setDestination('')}}>{g.name} <span>{g.count}</span></button>)}</div>
      {active&&<div className="list-actions"><strong>{active.name}</strong><button className="text-button" disabled={busy} onClick={()=>{setGroupForm('rename');setGroupName(active.name)}}>Rename</button>{!active.protected&&<button className="text-button danger" disabled={busy} onClick={deleteGroup}>Delete list</button>}</div>}
      {groupForm&&<form className="form-row" onSubmit={e=>{e.preventDefault();void saveGroup()}}><label>{groupForm==='new'?'New watchlist name':'Rename watchlist'}<input autoFocus maxLength={60} value={groupName} onChange={e=>setGroupName(e.target.value)} placeholder="e.g. Groww — Long term"/></label><button className="primary" disabled={busy||!groupName.trim()}>{groupForm==='new'?'Create':'Save name'}</button><button type="button" className="secondary" onClick={()=>setGroupForm(null)}>Cancel</button></form>}
    </section>}
    <div className="date-line"><span className="live-dot"/> Expected completed session: {stamp(data?.expected_session)} <span>·</span> Local research, not live quotes</div>
    <div className="metrics four"><Metric label="Stocks tracked" value={rows.length}/><Metric label="Swing setups to review" value={swing.length} sub="5–10 sessions"/><Metric label="Long-term quality matches" value={quality.length}/><Metric label="Prices needing refresh" value={stale.length}/></div>
    <Notice error={error||mutationError} loading={loading}/>
    {data&&<WatchEditor key={importGroup} groupId={importGroup} groupName={importName} done={refresh} monitoring={!!data.monitoring} worker={!!data.worker_enabled}/>}
    <section className="panel">
      <div className="section-head"><div><h2>{today?'Today’s watchlist':active?.name||'All tracked stocks'}</h2><p>Open any stock to see the evidence, financials and trade-planning tools.</p></div><input className="search" placeholder="Find symbol…" value={query} onChange={e=>setQuery(e.target.value)} aria-label="Find symbol"/></div>
      <div className="tabs">{[['all','All stocks'],['swing','Swing setups'],['quality','Long-term'],['stale','Needs refresh']].map(([v,l])=><button key={v} className={filter===v?'selected':''} onClick={()=>setFilter(v)}>{l}</button>)}</div>
      {visible.length?<StockTable rows={visible} remove={today||selectedGroup==='all'||busy?undefined:remove}/>:<div className="empty"><List size={28}/><h3>{rows.length?'No stocks match this filter':'Start with your Groww watchlist'}</h3><p>{rows.length?'Try another filter.':'Add your stock symbols above. The briefing will be built from available local market data.'}</p></div>}
    </section>
    {!today&&active&&rows.length>0&&groups.length>1&&<section className="panel"><h2>Copy or move a stock</h2><p className="fine">Copy keeps a stock in both lists. Move removes it from this list only.</p><div className="form-row"><label>Stock<select value={transferStock} onChange={e=>setTransferStock(e.target.value)}><option value="">Choose stock</option>{rows.map(r=><option key={r.ticker} value={r.ticker}>{r.ticker}</option>)}</select></label><label>Destination<select value={destination} onChange={e=>setDestination(e.target.value)}><option value="">Choose watchlist</option>{groups.filter(g=>g.id!==selectedGroup).map(g=><option key={g.id} value={g.id}>{g.name}</option>)}</select></label><button className="secondary" disabled={busy||!transferStock||!destination} onClick={()=>transfer(false)}>Copy</button><button className="primary" disabled={busy||!transferStock||!destination} onClick={()=>transfer(true)}>Move</button></div></section>}
    {today&&<section className="panel"><div className="section-head"><div><h2>Trade plans to review</h2><p>Daily closing-price checks for your saved reference levels.</p></div><Link className="inline-link" to="/planner">Manage plans <ChevronRight size={14}/></Link></div><Notice error={plans.error}/>{(plans.data?.plans||[]).length?<div className="table-scroll"><table><thead><tr><th>Stock</th><th>Latest close</th><th>Price date</th><th>Plan status</th></tr></thead><tbody>{plans.data?.plans.map((p:Data)=><tr key={p.id}><td><Link to={stockLink(p.ticker)}>{p.ticker}</Link></td><td>{money(p.close)}</td><td>{stamp(p.price_date)}</td><td>{p.status}</td></tr>)}</tbody></table></div>:<p className="fine">No saved plans yet. Create one in Trade planner after reviewing a stock.</p>}</section>}
    {<section className="panel"><div className="section-head"><div><h2>Company news</h2><p>Latest cached headlines from your watchlist. Read the original source before acting.</p></div></div>{news.length?news.map((r,i)=><div className="news" key={i}><span className="tag">{r.ticker}</span><a href={r.url} target="_blank" rel="noopener noreferrer">{r.title}<ArrowUpRight size={14}/></a><small>{r.publisher} · {stamp(r.published)}</small></div>):<p className="fine">No headlines retrieved yet. Enable monitoring and keep the normal launcher running.</p>}</section>}
    <p className="fine">{data?.notes}</p>
  </>;
}
function Discover(){
  const [mode,setMode]=useState('swing');
  const {data,error,loading,refresh}=useLoad(mode);
  const rows:Data[]=data?.candidates||[];
  return <><Header title="Discover opportunities" description="Explore the wider market, then add interesting companies to your own watchlist." action={<button className="secondary" onClick={refresh}><RefreshCw size={16}/> Refresh</button>}/>
    <div className="tabs large"><button className={mode==='swing'?'selected':''} onClick={()=>setMode('swing')}>Weekly swing setups</button><button className={mode==='quality'?'selected':''} onClick={()=>setMode('quality')}>Long-term companies</button></div>
    <Notice error={error} loading={loading}/>
    <div className="metrics three"><Metric label="Matching filters" value={num(data?.matched,0)}/><Metric label="Stocks evaluated" value={num(data?.evaluated,0)}/><Metric label="Known universe" value={num(data?.universe,0)}/></div>
    <section className="panel"><div className="section-head"><div><h2>{mode==='swing'?'Momentum shortlist':'Business quality shortlist'}</h2><p>{mode==='swing'?'Expected session: '+stamp(data?.as_of)+' · NIFTY benchmark: '+stamp(data?.benchmark_date):'Financial snapshots plus multi-year statement checks'} · up to 40 matches shown</p></div></div>
    <div className="table-scroll"><table><thead><tr><th>Stock</th>{mode==='swing'?<><th>Close</th><th>Past week</th><th>Past month</th><th>Vs NIFTY 50 (20 days)</th><th>Setup</th><th>Typical daily range</th></>:<><th>Return on equity</th><th>Annual revenue CAGR</th><th>Annual earnings CAGR</th><th>P/E</th><th>Sector median P/E</th></>}<th/></tr></thead><tbody>{rows.map(r=><tr key={r.ticker}><td><Link to={stockLink(r.ticker)} className="stock-name">{r.symbol}</Link><small>{r.exchange} · {r.sector||r.source}</small></td>{mode==='swing'?<><td>{money(r.close)}</td><td>{pct(r.return5)}</td><td>{pct(r.return20)}</td><td>{num(r.relative_nifty_pp)} pp</td><td>{r.setup}</td><td>{num(r.atr_pct)}%</td></>:<><td>{num(r.roe)}%</td><td>{pct(r.revenue_cagr_pct)}</td><td>{pct(r.earnings_cagr_pct)}</td><td>{num(r.pe)}</td><td>{num(r.sector_median_pe)}</td></>}<td><Link className="inline-link" to={stockLink(r.ticker)}>Research <ChevronRight size={14}/></Link></td></tr>)}</tbody></table></div>
    {!loading&&!rows.length&&<p className="empty">No candidates with the available data and current rules.</p>}<details><summary>How these filters work</summary><p className="fine">{data?.method}</p><p className="fine">These are research candidates. Data coverage, costs, liquidity and future price movement can differ materially.</p></details></section></>
}
function PriceChart({history}:{history:Data[]}){
  const good=history.filter(r=>typeof r.close==='number'&&Number.isFinite(r.close));
  if(good.length<2)return <p className="fine">Price history unavailable.</p>;
  const min=Math.min(...good.map(r=>r.close)),max=Math.max(...good.map(r=>r.close)),range=max-min||1;
  const coords=good.map((r,i)=>[18+i/(good.length-1)*604,120-(r.close-min)/range*100]);
  const path=coords.map(([x,y],i)=>(i?'L':'M')+x.toFixed(1)+' '+y.toFixed(1)).join(' ');
  return <div className="price-chart"><svg viewBox="0 0 640 140" role="img" aria-label="Historical closing prices">
    {[20,70,120].map(y=><line key={y} x1="18" y1={y} x2="622" y2={y} stroke="#e3e8e5"/>)}
    <path d={path+' L622 120 L18 120 Z'} fill="#e5f2eb"/><path d={path} stroke="#20704f" strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
    </svg><div className="chart-label"><span>{stamp(good[0].date)}</span><span>{money(min)} – {money(max)}</span><span>{stamp(good.at(-1)?.date)}</span></div></div>;
}
function Stock(){
  const location=useLocation(),initial=new URLSearchParams(location.search).get('ticker')||'RELIANCE.NS';
  const [input,setInput]=useState(initial),[selected,setSelected]=useState(initial),[model,setModel]=useState(''),[analysis,setAnalysis]=useState(''),[error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false);
  const {data,loading,error:loadError,refresh}=useLoad('brief?ticker='+encodeURIComponent(selected));
  const [addGroup,setAddGroup]=useState('default');
  const [matches,setMatches]=useState<Data[]|null>(null);
  async function findCompany(){setBusy(true);setError('');setMatches(null);try{const d=await api('securities/search?q='+encodeURIComponent(input.trim()));setMatches(d.results)}catch(e){setError(message(e))}finally{setBusy(false)}}
  const watch=useLoad('watchlist'),row=(watch.data?.rows||[]).find((r:Data)=>r.ticker===selected);
  useEffect(()=>{setInput(initial);setSelected(initial);setAnalysis('');setNotice('')},[initial]);
  async function action(kind:string){
    setBusy(true);setError('');setNotice('');
    try{if(kind==='add'){const d=await post('watchlist',{text:selected,group_id:addGroup});setNotice(d.rejected.length?'Invalid symbol.':d.added?'Added to selected watchlist.':'Already in selected watchlist.');watch.refresh()}
    else if(kind==='evidence'){await post('company-evidence',{ticker:selected});refresh();watch.refresh();setNotice('Provider response retrieved. Check coverage below.')}
    else{const d=await post('local-ai',{ticker:selected,model});setAnalysis(d.analysis)}}
    catch(e){setError(message(e))}finally{setBusy(false)}
  }
  const swing=data?.swing_analysis||{},finance=data?.financial_analysis||{},disclosures=data?.disclosures||{},owner=disclosures.ownership||{};
  const f=data?.fundamentals||{},t=data?.technical||{},evidence=data?.company_evidence||{},news=[...(row?.news||[]),...(evidence.news||[])].filter((r:Data,i:number,a:Data[])=>a.findIndex(x=>x.url===r.url)===i);
  return <><Header title="Stock research" description="Understand the company, the price trend and what is still uncertain."/>
    <form className="search-bar" onSubmit={e=>{e.preventDefault();setSelected(ticker(input));setAnalysis('');setNotice('')}}><Search size={20}/><input aria-label="Stock ticker" value={input} onChange={e=>setInput(e.target.value)} placeholder="Company name, NSE symbol or BSE code"/><button type="button" className="secondary" disabled={busy||input.trim().length<2} onClick={findCompany}>Find symbol</button><button className="primary">Research</button></form>
    {matches&&<section className="panel"><h2>Exchange catalog matches</h2>{matches.length?matches.map(m=><div className="news" key={m.ticker}><Link className="inline-link" to={stockLink(m.ticker)} onClick={()=>setMatches(null)}>{m.name||m.ticker} · {m.ticker}</Link><small>{m.exchange} · {m.isin}</small></div>):<p className="fine">No local catalog match. Check spelling or wait for the exchange listing refresh.</p>}</section>}
    <Notice error={error||loadError} loading={loading||busy}/>{notice&&<p className="notice">{notice}</p>}
    {data&&<><section className="panel"><div className="section-head"><div><div className="eyebrow">{data.price_source||'Local data'} · {stamp(data.price_date)}</div><h2 className="stock-heading">{data.identity?.name||data.ticker}</h2><small>{data.ticker} · {data.identity?.status||"Identity unavailable"}{data.identity?.isin?" · "+data.identity.isin:""}</small></div><div className="stock-add"><select aria-label="Destination watchlist" value={addGroup} onChange={e=>setAddGroup(e.target.value)}>{(watch.data?.groups||[]).map((g:Data)=><option key={g.id} value={g.id}>{g.name}</option>)}</select><button className="secondary" disabled={busy||!watch.data?.groups?.length} onClick={()=>action('add')}><Plus size={16}/> Add to list</button></div></div><div className="quote">{money(t.close)} <span className={t.return5>=0?'up':'down'}>{pct(t.return5)} past week</span></div>
      <PriceChart history={data.history||[]}/>{row&&<div className="status-pair"><Pill value={row.swing_status}/><Pill value={row.long_status}/></div>}</section>
      <div className="split"><section className="panel"><h2>Price and momentum</h2><div className="facts"><div>Past month <b>{pct(t.return20)}</b></div><div>20-day average price <b>{money(t.sma20)}</b></div><div>50-day average price <b>{money(t.sma50)}</b></div><div>Volume compared with normal <b>{num(t.volume_ratio)}×</b></div><div>Typical daily price range <b>{num(t.atr_pct)}%</b></div><div>Typical daily traded value <b>₹{num(t.turnover_cr)} Cr</b></div><div>Relative strength vs NIFTY (20 days) <b>{num(swing.relative_nifty_pp)} pp</b></div><div>Relative to sampled sector peers <b>{num(swing.relative_sector_pp)} pp</b></div><div>Prior 20-session resistance <b>{money(swing.resistance)}</b></div><div>Recent support <b>{money(swing.support)}</b></div></div>
      <Link className="inline-link" to={'/planner?ticker='+encodeURIComponent(selected)}>Check historical setups & plan risk <ChevronRight size={15}/></Link></section>
      <section className="panel"><h2>Business fundamentals</h2><p className="fine">{f.source||'Source unavailable'} · Retrieved {stamp(f.last_updated)}</p><div className="facts"><div>Sector <b>{f.sector||'—'}</b></div><div>Return on equity <b>{num(f.roe)}%</b></div><div>Revenue growth <b>{pct(f.sales_growth)}</b></div><div>Earnings growth <b>{pct(f.profit_growth)}</b></div><div>Price / earnings <b>{num(f.pe)}</b></div><div>Debt / equity <b>{num(f.debt_to_equity)}</b></div></div><button className="secondary" disabled={busy} onClick={()=>action('evidence')}>Fetch public financials & news</button></section></div>
      <section className="panel"><div className="section-head"><div><h2>Weekly setup and reference levels</h2><p>{swing.setup||"Unavailable"} · {swing.reference_note}</p></div>{swing.status&&<Pill value={swing.status}/>}</div>{swing.status==="Review swing setup"?<div className="metrics three"><Metric label="Entry reference" value={money(swing.entry_reference)}/><Metric label="Stop reference" value={money(swing.stop_reference)}/><Metric label="Target reference" value={money(swing.target_reference)}/></div>:<p className="fine">No qualifying setup. Trade reference levels are withheld until all required conditions pass.</p>}<details><summary>Why this setup qualifies or does not</summary>{(swing.checks||[]).map((r:Data)=><p className="check-line" key={r.label}><span className={r.passed===true?"up":"muted"}>{r.passed===true?"✓":r.passed===false?"Not met":"Unknown"}</span>{r.label}</p>)}</details></section>
      <section className="panel"><div className="section-head"><div><h2>Multi-year financial trends</h2><p>Annual period: {stamp(finance.latest_period)} · {finance.annual_periods||0} annual periods available</p></div>{finance.status&&<Pill value={finance.status}/>}</div><div className="metrics three"><Metric label="Annual revenue CAGR" value={pct(finance.revenue_cagr_pct)}/><Metric label="Annual earnings CAGR" value={pct(finance.earnings_cagr_pct)}/><Metric label="Approximate ROCE" value={pct(finance.roce_proxy_pct)}/></div><details><summary>Financial trend checks and method</summary>{(finance.checks||[]).map((r:Data)=><p className="check-line" key={r.label}><span className={r.passed===true?"up":"muted"}>{r.passed===true?"✓":r.passed===false?"Not met":"Unknown"}</span>{r.label}</p>)}<p className="fine">{finance.note}</p></details></section>
      {row&&<section className="panel"><h2>Watchlist assessment</h2><div className="split"><div><h3>Weekly setup</h3>{row.swing_checks.map((r:Data)=><p className="check-line" key={r.label}><span className={r.passed?'up':'muted'}>{r.passed?'✓':'—'}</span>{r.label}</p>)}</div><div><h3>Long-term quality</h3>{row.quality_checks.map((r:Data)=><p className="check-line" key={r.label}><span className={r.passed?'up':'muted'}>{r.passed?'✓':'—'}</span>{r.label}</p>)}</div></div></section>}
      <section className="panel"><h2>Company news</h2><p className="fine">Headlines from secondary sources. No retrieved news does not mean nothing happened.</p>{news.length?news.map((r:Data,i:number)=><div className="news" key={i}><a href={r.url} target="_blank" rel="noopener noreferrer">{r.title}<ArrowUpRight size={14}/></a><small>{r.publisher} · {stamp(r.published)}</small></div>):<p className="fine">No headlines available.</p>}</section>
      <section className="panel"><h2>Exchange filings & ownership</h2><p className="fine">{disclosures.coverage}</p><div className="facts"><div>Promoter holding <b>{owner.promoter_pct==null?"—":num(owner.promoter_pct)+"%"}</b></div><div>Public holding <b>{owner.public_pct==null?"—":num(owner.public_pct)+"%"}</b></div><div>Ownership reporting period <b>{stamp(owner.period)}</b></div><div>FII holding (local record) <b>{disclosures.institutional?.fii_pct==null?"—":num(disclosures.institutional.fii_pct)+"%"}</b></div><div>DII holding (local record) <b>{disclosures.institutional?.dii_pct==null?"—":num(disclosures.institutional.dii_pct)+"%"}</b></div><div>Institutional record date <b>{stamp(disclosures.institutional?.date)}</b></div><div>Promoter pledge (local record) <b>{disclosures.pledge?.pledged_pct==null?"—":num(disclosures.pledge.pledged_pct)+"%"}</b></div><div>Pledge record date <b>{stamp(disclosures.pledge?.date)}</b></div></div>{owner.url&&<a className="inline-link" href={owner.url} target="_blank" rel="noopener noreferrer">Source: NSE shareholding filings <ArrowUpRight size={14}/></a>}{(disclosures.filings||[]).length?(disclosures.filings||[]).map((x:Data,i:number)=><div className="news" key={i}><a href={x.url} target="_blank" rel="noopener noreferrer">{x.title}<ArrowUpRight size={14}/></a><small>{x.kind} · {stamp(x.date)}</small></div>):<p className="fine">No matching filings cached. This does not establish an absence of filings.</p>}<details><summary>Exchange feed status</summary>{Object.entries(disclosures.checks||{}).map(([k,v])=><p className="fine" key={k}>{k}: {stamp((v as Data).checked)} · {(v as Data).error||"Checked"}</p>)}</details></section>
      {evidence.retrieved&&<section className="panel"><h2>Annual and quarterly financial statements</h2><p className="fine">{evidence.provider} · {evidence.currency||'Currency unknown'} · retrieved {stamp(evidence.retrieved)}. Period ends are not publication dates.</p>{Object.entries({...Object.fromEntries(Object.entries(evidence.statements||{}).map(([k,v])=>["Annual "+k,v])),...Object.fromEntries(Object.entries(evidence.quarterly_statements||{}).map(([k,v])=>["Quarterly "+k,v]))}).map(([group,items])=>{const records=items as Data[];return <details key={group}><summary>{group.replaceAll('_',' ')}</summary>{records.length?<div className="table-scroll"><table><thead><tr>{Object.keys(records[0]).map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{records.map((r,i)=><tr key={i}>{Object.entries(r).map(([k,v])=><td key={k}>{typeof v==='number'?num(v):v==null?'—':String(v)}</td>)}</tr>)}</tbody></table></div>:<p className="fine">Not available.</p>}</details>})}{Object.keys(evidence.errors||{}).length>0&&<p className="notice">Some provider fields could not be retrieved.</p>}</section>}
      {evidence.events&&<section className="panel"><h2>Company events</h2><p className="fine">Secondary-source calendar and historical dividends/splits; verify with the exchange.</p><p>Estimated earnings dates: {(evidence.events.estimated_earnings_dates||[]).join(", ")||"Unavailable"}</p>{(evidence.events.corporate_actions||[]).map((x:Data,i:number)=><div className="news" key={i}>{x.type} · {num(x.value)}<small>{stamp(x.date)}</small></div>)}</section>}
      <details className="panel"><summary>Optional local AI (hosted AI planned for Release 2)</summary><h2>AI research summary</h2><p className="fine">Optional: use an installed Ollama model locally. Only public company evidence is sent to the local model; no cloud fallback.</p><div className="form-row"><input placeholder="Installed model name" value={model} onChange={e=>setModel(e.target.value)}/><button className="primary" disabled={busy||!model.trim()} onClick={()=>action('ai')}>Generate summary</button></div>{analysis&&<div className="ai-text">{analysis}</div>}</details>
      <details className="panel"><summary>Data limitations</summary>{(data.limitations||[]).map((x:string)=><p className="fine" key={x}>{x}</p>)}</details>
    </>}</>
}
function NumberField({label,value,set,step=1}:{label:string,value:number,set:(v:number)=>void,step?:number}){
  return <label>{label}<input type="number" step={step} value={value} onChange={e=>set(Number(e.target.value))}/></label>
}
function Planner(){
  const plans=useLoad('plans');
  const [planTarget,setPlanTarget]=useState(106),[planError,setPlanError]=useState('');
  const initial=new URLSearchParams(useLocation().search).get('ticker')||'RELIANCE.NS';
  const [symbol,setSymbol]=useState(initial),[horizon,setHorizon]=useState(5),[stop,setStop]=useState(3),[target,setTarget]=useState(6),[fee,setFee]=useState(.2),[entry,setEntry]=useState(100),[exit,setExit]=useState(97),[cash,setCash]=useState(100000),[risk,setRisk]=useState(1);
  const [replay,setReplay]=useState<Data|null>(null),[size,setSize]=useState<Data|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function run(kind:string){setBusy(true);setError('');try{if(kind==='replay'){setReplay(null);setReplay(await api('conditioned?'+new URLSearchParams({ticker:ticker(symbol),horizon:String(horizon),stop_pct:String(stop),target_pct:String(target),fee_pct:String(fee)})))}else{setSize(null);setSize(await api('size?'+new URLSearchParams({entry:String(entry),stop:String(exit),capital:String(cash),risk_pct:String(risk),fee_pct:String(fee)})))}}catch(e){setError(message(e))}finally{setBusy(false)}}
  async function savePlan(){setPlanError('');setBusy(true);try{await post('plans',{ticker:ticker(symbol),entry,stop:exit,target:planTarget,horizon});plans.refresh()}catch(e){setPlanError(message(e))}finally{setBusy(false)}}
  async function removePlan(id:string){setPlanError('');try{await api('plans/'+encodeURIComponent(id),{method:'DELETE'});plans.refresh()}catch(e){setPlanError(message(e))}}
  return <><Header title="Trade planner" description="Test past setups and calculate the cash and risk before you decide to enter."/><Notice error={error} loading={busy}/><div className="split"><section className="panel"><h2>How similar setups performed</h2><p className="fine">Historical replay currently uses the earlier baseline momentum rules, not the Release 1 shortlist. Next-open entries and estimated trading costs are included.</p><label>Stock<input value={symbol} onChange={e=>setSymbol(e.target.value)}/></label><label>Holding period<select value={horizon} onChange={e=>setHorizon(Number(e.target.value))}><option value={5}>5 trading sessions</option><option value={10}>10 trading sessions</option></select></label><div className="form-row"><NumberField label="Stop distance %" value={stop} set={setStop} step={.1}/><NumberField label="Target distance %" value={target} set={setTarget} step={.1}/></div><NumberField label="Estimated cost per side %" value={fee} set={setFee} step={.1}/><button className="primary" disabled={busy} onClick={()=>run('replay')}>Check historical outcomes</button></section>
    <section className="panel"><h2>How much capital is at risk?</h2><p className="fine">Cash-only position sizing. A stop does not guarantee the maximum loss.</p><NumberField label="Available cash ₹" value={cash} set={setCash}/><div className="form-row"><NumberField label="Planned entry ₹" value={entry} set={setEntry} step={.05}/><NumberField label="Planned stop ₹" value={exit} set={setExit} step={.05}/></div><NumberField label="Maximum planned loss (% of cash)" value={risk} set={setRisk} step={.1}/><button className="primary" disabled={busy} onClick={()=>run('size')}>Calculate position size</button>{size&&<div className="facts"><div>Shares <b>{num(size.shares,0)}</b></div><div>Cash required <b>{money(size.capital_used)}</b></div><div>Planned loss <b>{money(size.planned_loss)}</b></div><div>Risk budget <b>{money(size.risk_budget)}</b></div></div>}</section></div>
    {replay&&<section className="panel"><h2>Historical evidence · {replay.ticker}</h2><p className="fine">{replay.windows} qualifying windows · {stamp(replay.first_date)} to {stamp(replay.last_date)}</p><div className="metrics three">{['target','stop','timeout'].map(k=><Metric key={k} label={k==='target'?'Target reached':k==='stop'?'Stop reached':'Period expired'} value={num(replay.counts?.[k],0)} sub={replay.windows>=20?num(replay.counts?.[k]/replay.windows*100)+'% of observed windows':undefined}/>)}</div>{replay.mean_net_return_pct!=null&&<p>Mean net outcome: <b>{pct(replay.mean_net_return_pct)}</b> · Worst observed: <b>{pct(replay.worst_net_return_pct)}</b></p>}<p className="fine">{replay.warning}</p><details><summary>Method and limitations</summary><p className="fine">{replay.method}</p>{replay.resampled_scenarios&&<p className="fine">10,000 resampled historical outcomes: {JSON.stringify(replay.scenario_counts)}. These are not independent future market simulations.</p>}</details></section>}
    <section className="panel"><div className="section-head"><div><h2>Save and monitor your trade plan</h2><p>Uses the stock, holding period, entry and stop entered above. Saving also adds the ticker to your watchlist; enable monitoring there for priority refreshes.</p></div></div><div className="form-row"><NumberField label="Target reference ₹" value={planTarget} set={setPlanTarget} step={.05}/><button className="primary" disabled={busy} onClick={savePlan}>Save plan</button></div><Notice error={planError||plans.error}/><p className="fine">{plans.data?.note}</p><div className="table-scroll"><table><thead><tr>{['Stock','Entry','Stop','Target','Reward / risk','Sessions elapsed','Latest close','Status',''].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{(plans.data?.plans||[]).map((p:Data)=><tr key={p.id}><td>{p.ticker}</td><td>{money(p.entry)}</td><td>{money(p.stop)}</td><td>{money(p.target)}</td><td>{num(p.reward_to_risk)}×</td><td>{p.elapsed}/{p.horizon}</td><td>{money(p.close)}<small>{stamp(p.price_date)}</small></td><td>{p.status}</td><td><button className="text-button" onClick={()=>removePlan(p.id)}>Remove</button></td></tr>)}</tbody></table></div></section>
    <p className="fine">No orders are placed. Historical outcomes do not establish that a trade will be profitable.</p></>
}
function Portfolio(){
  const {data,error,loading,refresh}=useLoad('portfolio');
  const [symbol,setSymbol]=useState(''),[qty,setQty]=useState(1),[cost,setCost]=useState(0),[edit,setEdit]=useState(''),[busy,setBusy]=useState(false),[failure,setFailure]=useState('');
  async function save(remove?:string){setBusy(true);setFailure('');try{
    const s=remove||edit||symbol.trim().toUpperCase();
    if(!remove&&(!/^[A-Z0-9&_-]{1,40}(\.(NS|BO))?$/.test(s)||!Number.isInteger(qty)||qty<=0||!Number.isFinite(cost)||cost<=0))throw Error('Enter a valid ticker, whole shares and positive average cost.');
    const res=await fetch(API_BASE+'/portfolio/holdings'+(remove||edit?'/'+encodeURIComponent(s):''),{method:remove?'DELETE':edit?'PUT':'POST',headers:{'Content-Type':'application/json'},...(remove?{}:{body:JSON.stringify(edit?{net_qty:qty,avg_price:cost}:{symbol:s,qty,avg_price:cost,category:s.endsWith('.BO')?'BSE EQ':'NSE EQ'})})});
    const d=await res.json();if(!res.ok||d.status!=='ok')throw Error(d.message||'Update failed');setSymbol('');setEdit('');setQty(1);setCost(0);refresh()
  }catch(e){setFailure(message(e))}finally{setBusy(false)}}
  return <><Header title="My portfolio" description="Track your holdings privately with the latest stored closing prices." action={<button className="secondary" onClick={refresh}><RefreshCw size={16}/> Refresh local prices</button>}/><Notice error={error||failure} loading={loading||busy}/><div className="metrics four"><Metric label="Invested" value={money(data?.invested)}/><Metric label="Portfolio value" value={money(data?.total_value)}/><Metric label="Unrealized gain / loss" value={money(data?.total_pnl)}/><Metric label="Top 3 stock weight" value={data?.top3_weight_pct==null?'—':num(data.top3_weight_pct)+'%'}/></div>
  <section className="panel"><h2>{edit?'Edit holding':'Add holding'}</h2><div className="form-row"><label>Stock symbol<input value={symbol} disabled={!!edit} onChange={e=>setSymbol(e.target.value)} placeholder="RELIANCE"/></label><NumberField label="Shares" value={qty} set={setQty}/><NumberField label="Average cost ₹" value={cost} set={setCost} step={.01}/><button className="primary" disabled={busy} onClick={()=>save()}>{edit?'Save':'Add holding'}</button>{edit&&<button className="secondary" onClick={()=>{setEdit('');setSymbol('')}}>Cancel</button>}</div><p className="fine">Use dummy holdings until integration and security checks pass. This does not place orders.</p></section>
  <section className="panel"><h2>Holdings</h2><p className="fine">{data?.priced||0}/{data?.total_holdings||0} holdings priced. Missing quotes are not treated as zero.</p><div className="table-scroll"><table><thead><tr>{['Stock','Shares','Avg cost','Last close','Price date','Value','Gain / loss',''].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{(data?.holdings||[]).map((h:Data)=><tr key={h.symbol}><td><Link to={stockLink(h.ticker||ticker(h.symbol))}>{h.symbol}</Link></td><td>{num(h.qty)}</td><td>{money(h.avg_price)}</td><td>{money(h.close)}</td><td>{stamp(h.price_date)}</td><td>{money(h.value)}</td><td>{money(h.pnl)}</td><td><button className="text-button" onClick={()=>{setEdit(h.symbol);setSymbol(h.symbol);setQty(h.qty);setCost(h.avg_price)}}>Edit</button> <button className="text-button" disabled={busy} onClick={()=>{if(window.confirm('Remove this holding from the local tracker?'))save(h.symbol)}}>Remove</button></td></tr>)}</tbody></table></div>{!data?.holdings?.length&&<p className="empty">No holdings recorded.</p>}</section></>
}
function DataSettings(){
  const {data,error,loading,refresh}=useLoad('status'),m=data?.expanded_market||{},s=m.sync||{},r1=data?.release1||{};
  return <><Header title="Data & settings" description="See exactly which data StockLens has, what is missing, and when providers were checked." action={<button className="secondary" onClick={refresh}><RefreshCw size={16}/> Refresh</button>}/><Notice error={error} loading={loading}/><div className="metrics three"><Metric label="Historical NSE securities" value={num(data?.market_symbols,0)} sub={stamp(data?.market_date)}/><Metric label="Expanded listing catalog" value={num(m.catalog_total,0)}/><Metric label="New-cache latest prices" value={num(m.prices_latest,0)} sub={stamp(m.price_latest)}/></div>
    <section className="panel"><h2>Coverage and updates</h2><div className="facts"><div>Catalog NSE <b>{num(m.NSE,0)}</b></div><div>Catalog BSE not matched to NSE <b>{num(m.BSE_only,0)}</b></div><div>Original NIFTY fundamental snapshots <b>{num(data?.fundamentals,0)}</b></div><div>New-cache fundamental snapshots <b>{num(m.fundamental_count,0)}</b></div><div>Official NSE delivery report <b>{stamp(m.official_delivery_date)} · {num(m.official_delivery_count,0)} stocks</b></div><div>NIFTY 50 benchmark <b>{stamp(r1.benchmark_date)}</b></div><div>Exchange filings cached <b>{num(r1.filings,0)}</b></div><div>Ownership filings by company <b>{num(r1.ownership_symbols,0)}</b></div><div>Last refresh status <b>{s.state||'Not started'}</b></div><div>Last attempt completed <b>{s.finished||'—'}</b></div></div>{(s.error||Object.keys(s.catalog_errors||{}).length>0)&&<p className="notice error">{s.error||JSON.stringify(s.catalog_errors)}</p>}<details><summary>Provider diagnostics</summary><pre>{JSON.stringify({market:s,research:r1.checks},null,2)}</pre></details></section>
    <section className="panel"><h2>Privacy and daily use</h2><p>Run the normal launcher for background data checks. StockLens only works while its backend is running. Offline mode does not contact market providers automatically. The existing EOD2 and new Yahoo price series stay separate.</p><p className="fine">No direct Groww access, no automated orders, no guarantee of complete coverage or profit. The protected local launcher is required; this is not a comprehensive security audit.</p></section></>
}
const nav=[['/home','Today',LayoutDashboard],['/watchlist','Watchlist',List],['/discover','Discover',Search],['/stock','Stock research',ChartNoAxesCombined],['/planner','Trade planner',ShieldCheck],['/portfolio','Portfolio',Wallet],['/data','Data & settings',Settings]] as const;
export default function DailyApp(){
  return <div className="daily-shell"><aside className="sidebar"><Link to="/home" className="brand"><img className="brand-logo" src="/stocklens.svg" alt=""/><div>StockLens<small>Investment research</small></div></Link><div className="nav-label">WORKSPACE</div><nav>{nav.map(([to,label,Icon])=><NavLink key={to} to={to} className={({isActive})=>isActive?'active':''}><Icon size={18}/><span>{label}</span></NavLink>)}</nav><div className="sidebar-foot"><ShieldCheck size={18}/><div>Private by design<small>Local research · Cash equities</small></div></div></aside><main className="workspace"><div className="topline"><span>INDIAN EQUITIES</span><span>Research workspace</span></div><div className="content"><Routes><Route path="/home" element={<WatchPage today/>}/><Route path="/watchlist" element={<WatchPage/>}/><Route path="/discover" element={<Discover/>}/><Route path="/stock" element={<Stock/>}/><Route path="/planner" element={<Planner/>}/><Route path="/portfolio" element={<Portfolio/>}/><Route path="/data" element={<DataSettings/>}/><Route path="/swing" element={<Navigate to="/discover" replace/>}/><Route path="/quality" element={<Navigate to="/discover" replace/>}/><Route path="/trade-replay" element={<Navigate to="/planner" replace/>}/><Route path="*" element={<Navigate to="/home" replace/>}/></Routes><footer>StockLens · Research support only. Review sources and make your own decisions.</footer></div></main></div>
}
