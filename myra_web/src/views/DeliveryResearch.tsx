import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { API_BASE } from '../config';

type Mode = 'home' | 'swing' | 'quality' | 'replay';
type RecordData = Record<string, unknown>;
const format = (v: unknown) => v == null ? '—' : typeof v === 'number' ? v.toLocaleString('en-IN', { maximumFractionDigits: 2 }) : String(v);

async function get(path: string, signal?: AbortSignal) {
  const res = await fetch(API_BASE + '/delivery/' + path, { signal });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Request failed');
  return data;
}

const fields: Record<'swing' | 'quality', [string, string][]> = {
  swing: [['symbol','Stock'],['score','Checks passed'],['observed','Observed'],['close','Close ₹'],['return5','5-session %'],['return20','20-session %'],['volume_ratio','Volume ×'],['delivery_change_pp','Delivery change pp']],
  quality: [['symbol','Stock'],['score','Checks passed'],['observed','Observed'],['sector','Sector'],['roe','ROE %'],['sales_growth','Revenue growth %'],['profit_growth','Earnings growth %'],['pe','P/E'],['debt_to_equity','Debt/equity'],['last_updated','Snapshot retrieved']],
};

const links = [
  ['/swing','Swing opportunities','Daily momentum candidates for research'],
  ['/quality','Long-term research','Initial business-quality screen'],
  ['/trade-replay','Historical replay & risk','Test 5–10 session outcomes and size cash-only positions'],
  ['/portfolio','Portfolio','Holdings and performance'],
  ['/chart','Stock charts','Existing technical chart'],
  ['/fundamentals','Company fundamentals','Existing financial research'],
  ['/data-sync','Data health','Existing pipeline and diagnostics'],
];

export default function DeliveryResearch({ mode }: { mode: Mode }) {
  const [data,setData] = useState<RecordData | null>(null);
  const [error,setError] = useState('');
  const [loading,setLoading] = useState(false);
  const [symbol,setSymbol] = useState('RELIANCE');
  const [horizon,setHorizon] = useState(5);
  const [stop,setStop] = useState(3);
  const [target,setTarget] = useState(6);
  const [fee,setFee] = useState(0.2);
  const [entry,setEntry] = useState(100);
  const [stopPrice,setStopPrice] = useState(97);
  const [capital,setCapital] = useState(100000);
  const [risk,setRisk] = useState(1);
  const [size,setSize] = useState<RecordData|null>(null);
  const [sizeError,setSizeError] = useState('');
  const [sizeBusy,setSizeBusy] = useState(false);
  useEffect(() => {
    setData(null); setError(''); setLoading(false);
    if (mode === 'replay') return;
    const controller = new AbortController();
    setLoading(true);
    get(mode === 'home' ? 'status' : mode, controller.signal)
      .then(setData).catch(e => { if (!controller.signal.aborted) setError(String(e.message)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [mode]);

  async function replay() {
    setLoading(true); setError(''); setData(null);
    try {
      const query = new URLSearchParams({symbol:symbol.trim().toUpperCase(),horizon:String(horizon),stop_pct:String(stop),target_pct:String(target),fee_pct:String(fee)});
      setData(await get('replay?' + query));
    } catch(e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setLoading(false); }
  }

  async function calculate() {
    setSize(null); setSizeError(''); setSizeBusy(true);
    try {
      const query = new URLSearchParams({entry:String(entry),stop:String(stopPrice),capital:String(capital),risk_pct:String(risk),fee_pct:String(fee)});
      setSize(await get('size?' + query));
    } catch(e) { setSizeError(e instanceof Error ? e.message : String(e)); }
    finally { setSizeBusy(false); }
  }

  const inputClass = 'w-full bg-[#10151e] border border-white/15 rounded-lg p-2.5 text-sm text-white';
  const buttonClass = 'px-4 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 font-semibold text-sm';
  const panel = 'rounded-xl border border-white/10 bg-[#171d28] p-5';
  const numberField = (label: string, value: number, change: (v:number)=>void, step=1) => (
    <label className="block text-sm text-gray-300">{label}<input type="number" step={step} value={value} onChange={e=>change(Number(e.target.value))} className={inputClass}/></label>
  );
  return <section className="max-w-7xl mx-auto space-y-5 pb-8">
    <div>
      <p className="text-xs uppercase tracking-widest text-blue-400">MYRA · Delivery research</p>
      <h1 className="text-2xl font-semibold mt-2">{mode==='home'?'Research overview':mode==='swing'?'Swing opportunities':mode==='quality'?'Long-term research':'Historical replay & position sizing'}</h1>
      <p className="text-sm text-gray-400 mt-2">Indian cash equities · No order execution · Research estimates, not guarantees.</p>
    </div>
    {mode==='home' && <>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {([['market_date','Latest stored session'],['market_symbols','Securities with latest prices'],['fundamentals','NIFTY 500 fundamental records'],['float_coverage','Free-float records']] as const).map(([key,label])=><div key={key} className={panel}><p className="text-xs text-gray-400">{label}</p><p className="text-2xl font-semibold mt-2">{format(data?.[key])}</p></div>)}
      </div>
      <p className="text-sm text-gray-400">Fundamentals last retrieved: {format(data?.last_fundamentals)}. {format(data?.coverage_note)} Automatic daily price ingestion is not enabled by this view.</p>
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3">{links.map(([path,name,desc])=><Link key={path} to={path} className={panel+' hover:border-blue-400/60'}><h2 className="font-semibold">{name}</h2><p className="text-sm text-gray-400 mt-2">{desc}</p></Link>)}</div>
    </>}
    {mode==='replay' && <div className="grid lg:grid-cols-2 gap-4">
      <div className={panel+' space-y-4'}>
        <h2 className="font-semibold">Historical replay</h2>
        <label className="block text-sm text-gray-300">NSE symbol<input className={inputClass} value={symbol} onChange={e=>setSymbol(e.target.value)}/></label>
        <label className="block text-sm text-gray-300">Holding period<select className={inputClass} value={horizon} onChange={e=>setHorizon(Number(e.target.value))}><option value={5}>5 sessions</option><option value={10}>10 sessions</option></select></label>
        {numberField('Stop loss %',stop,setStop,0.1)}
        {numberField('Target %',target,setTarget,0.1)}
        {numberField('Estimated costs per side % (shared)',fee,setFee,0.1)}
        <button className={buttonClass} disabled={loading} onClick={replay}>Run historical replay</button>
        <p className="text-xs text-gray-400">Unconditional historical windows, not simulated future probabilities. Overnight gaps can exceed a planned stop.</p>
      </div>
      <div className={panel+' space-y-4'}>
        <h2 className="font-semibold">Cash-only position sizing</h2>
        {numberField('Available cash ₹',capital,setCapital)}
        {numberField('Entry ₹',entry,setEntry,0.05)}
        {numberField('Stop price ₹',stopPrice,setStopPrice,0.05)}
        {numberField('Maximum planned risk %',risk,setRisk,0.1)}
        <button className={buttonClass} disabled={sizeBusy} onClick={calculate}>Calculate shares</button>
        {sizeError && <p role="alert" className="text-red-400">{sizeError}</p>}
        {size && <dl className="space-y-2">{Object.entries(size).map(([k,v])=><div key={k} className="flex justify-between"><dt>{k.replaceAll('_',' ')}</dt><dd>{format(v)}</dd></div>)}</dl>}
        <p className="text-xs text-gray-400">No leverage. Actual loss can exceed the planned amount.</p>
      </div>
    </div>}
    {loading && <p role="status" className="text-gray-400">Reading local data…</p>}
    {error && <p role="alert" className="text-red-400">{error}</p>}
    {(mode==='swing'||mode==='quality') && data && <div className={panel}>
      <p className="text-sm text-gray-300 mb-2">{format(data.matched)} matched / {format(data.evaluated)} evaluated / {format(data.universe)} universe. {mode==='swing'?'As of '+format(data.as_of):''}</p>
      <p className="text-xs text-gray-400 mb-4">{format(data.method)} Showing up to 40 candidates. {mode==='quality'?'Equal scores are alphabetical, not a ranking of investment quality.':''}</p>
      <div className="overflow-x-auto"><table className="w-full text-sm text-left whitespace-nowrap"><thead><tr>{fields[mode].map(([key,label])=><th key={key} className="p-2 text-gray-400">{label}</th>)}</tr></thead><tbody>
        {((data.candidates||[]) as RecordData[]).map(row=><tr key={String(row.symbol)} className="border-t border-white/10">{fields[mode].map(([key])=><td key={key} className="p-2">{key==='symbol'?<Link className="text-blue-300" to={(mode==='quality'?'/fundamentals':'/chart')+'?symbol='+encodeURIComponent(String(row.symbol))}>{format(row[key])}</Link>:format(row[key])}</td>)}</tr>)}
      </tbody></table></div>
      {Number(data.matched)===0 && <p className="text-gray-400 mt-3">No candidates matched the stated rules.</p>}
    </div>}
    {mode==='replay' && data && <div className={panel}><h2 className="font-semibold mb-3">Observed historical outcomes · {format(data.symbol)}</h2>
      <p className="text-sm text-gray-400">{format(data.windows)} valid windows · {format(data.first_date)} to {format(data.last_date)}</p>
      <div className="grid grid-cols-3 gap-3 mt-3">{Object.entries((data.counts||{}) as RecordData).map(([k,v])=><div key={k} className="bg-black/20 p-3 rounded-lg"><p className="text-gray-400">{k}</p><p className="text-xl">{format(v)} ({format(Number(v)/Number(data.windows)*100)}%)</p></div>)}</div>
      <p className="mt-4">Mean net return: {format(data.mean_net_return_pct)}% · Worst: {format(data.worst_net_return_pct)}%</p>
      <p className="text-xs text-gray-400 mt-2">{format(data.method)}</p>
    </div>}
  </section>;
}
