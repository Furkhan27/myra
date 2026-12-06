import { useEffect,useState } from 'react';
import { API_BASE } from '../config';

type Holding={symbol:string,ticker:string|null,qty:number,avg_price:number,invested:number,close:number|null,price_date:string|null,price_source:string|null,value:number|null,pnl:number|null,weight_pct:number|null};
type Summary={holdings:Holding[],total_holdings:number,priced:number,invested:number,covered_value:number,total_value:number|null,total_pnl:number|null,top3_weight_pct:number|null,note:string};
const fmt=(v:number|null|undefined)=>v==null?'—':v.toLocaleString('en-IN',{maximumFractionDigits:2});
export default function DeliveryPortfolio(){
  const [data,setData]=useState<Summary|null>(null);
  const [symbol,setSymbol]=useState('');
  const [qty,setQty]=useState(1);
  const [cost,setCost]=useState(0);
  const [edit,setEdit]=useState<string|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  async function load(){
    setBusy(true);setError('');
    try{
      const res=await fetch(API_BASE+'/delivery/portfolio');
      if(!res.ok)throw new Error('Local portfolio unavailable.');
      setData(await res.json());
    }catch(e){setError(e instanceof Error?e.message:String(e));}
    finally{setBusy(false);}
  }
  useEffect(()=>{void load();},[]);
  function reset(){setEdit(null);setSymbol('');setQty(1);setCost(0);}
  async function save(){
    const ticker=symbol.trim().toUpperCase();
    if(!/^[A-Z0-9&_-]{1,40}(\.(NS|BO))?$/.test(ticker)||!Number.isInteger(qty)||qty<=0||!Number.isFinite(cost)||cost<=0){setError('Enter a valid ticker, positive whole shares and acquisition price.');return;}
    setBusy(true);setError('');
    try{
      const res=await fetch(API_BASE+'/portfolio/holdings'+(edit?'/'+encodeURIComponent(edit):''),{
        method:edit?'PUT':'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(edit?{net_qty:qty,avg_price:cost}:{symbol:ticker,qty,avg_price:cost,category:ticker.endsWith('.BO')?'BSE EQ':'NSE EQ'})
      });
      const result=await res.json();
      if(!res.ok||result.status!=='ok')throw new Error(result.message||'Holding update failed');
      reset();await load();
    }catch(e){setError(e instanceof Error?e.message:String(e));setBusy(false);}
  }
  async function remove(h:Holding){
    if(!window.confirm('Remove '+h.symbol+' from the tracker? This does not place a sell order.'))return;
    setBusy(true);setError('');
    try{
      const res=await fetch(API_BASE+'/portfolio/holdings/'+encodeURIComponent(h.symbol),{method:'DELETE'});
      const result=await res.json();
      if(!res.ok||result.status!=='ok')throw new Error(result.message||'Removal failed');
      reset();await load();
    }catch(e){setError(e instanceof Error?e.message:String(e));setBusy(false);}
  }
  const panel='rounded-xl border border-white/10 bg-[#171d28] p-5';
  const input='bg-[#10151e] border border-white/15 rounded-lg p-2 text-white';
  return <section className="max-w-7xl mx-auto space-y-4 pb-8">
    <h1 className="text-2xl font-semibold">Portfolio</h1>
    <p className="text-sm text-gray-400">Local holdings tracker · Closing prices only · No brokerage access or external portfolio refresh</p>
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      {([['Invested ₹',data?.invested],['Portfolio value ₹',data?.total_value],['Unrealized P&L ₹',data?.total_pnl],['Top 3 weight %',data?.top3_weight_pct]] as const).map(([label,value])=><div className={panel} key={label}><p className="text-xs text-gray-400">{label}</p><p className="text-xl font-semibold mt-2">{fmt(value)}</p></div>)}
    </div>
    {data&&<p className="text-sm text-gray-400">{data.priced}/{data.total_holdings} holdings priced. {data.note}</p>}
    <div className={panel+' flex flex-wrap gap-3 items-end'}>
      <label className="flex flex-col text-sm">Ticker<input className={input} value={symbol} disabled={!!edit} onChange={e=>setSymbol(e.target.value)} placeholder="RELIANCE or 500325.BO"/></label>
      <label className="flex flex-col text-sm">Shares<input className={input} type="number" min="1" value={qty} onChange={e=>setQty(Number(e.target.value))}/></label>
      <label className="flex flex-col text-sm">Average cost ₹<input className={input} type="number" min="0.01" step="0.01" value={cost} onChange={e=>setCost(Number(e.target.value))}/></label>
      <button className="bg-blue-600 rounded-lg p-2.5 disabled:opacity-50" disabled={busy} onClick={save}>{edit?'Save changes':'Add holding'}</button>
      {edit&&<button onClick={reset} className="p-2">Cancel</button>}
      <button className="border border-white/20 rounded-lg p-2.5" disabled={busy} onClick={load}>Refresh local data</button>
    </div>
    {busy&&<p role="status">Reading local holdings…</p>}
    {error&&<p role="alert" className="text-red-400">{error}</p>}
    <div className={panel+' overflow-x-auto'}>
      <table className="w-full text-sm text-left whitespace-nowrap"><thead><tr>{['Stock','Shares','Avg cost','Close','Price date / source','Value','P&L','Weight %','Manage'].map(x=><th className="p-2 text-gray-400" key={x}>{x}</th>)}</tr></thead>
      <tbody>{data?.holdings.map(h=><tr key={h.symbol} className="border-t border-white/10"><td className="p-2">{h.symbol}</td><td className="p-2">{fmt(h.qty)}</td><td className="p-2">{fmt(h.avg_price)}</td><td className="p-2">{fmt(h.close)}</td><td className="p-2">{h.price_date||'Unavailable'} · {h.price_source||'—'}</td><td className="p-2">{fmt(h.value)}</td><td className="p-2">{fmt(h.pnl)}</td><td className="p-2">{fmt(h.weight_pct)}</td><td className="p-2 space-x-2"><button disabled={busy} className="text-blue-300" onClick={()=>{setEdit(h.symbol);setSymbol(h.symbol);setQty(h.qty);setCost(h.avg_price)}}>Edit</button><button disabled={busy} className="text-red-300" onClick={()=>remove(h)}>Remove</button></td></tr>)}</tbody></table>
      {data?.holdings.length===0&&<p className="text-gray-400 p-3">No holdings yet. Use dummy entries until security validation is complete.</p>}
    </div>
  </section>
}
