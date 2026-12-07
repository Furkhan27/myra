import {useEffect,useState} from 'react';
import {api} from './vantageRequests';
import {number,indianAmount} from './vantageNumbers';
import {STRATEGIES} from './VantageOpportunities';
import {VantageChart} from './VantageChart';
type Data=Record<string,any>;
const pct=(v:any)=>typeof v==='number'?(v>0?'+':'')+number(v)+'%':'—';
export function StrategyLab({inputs,busy}:{inputs:Data,busy:boolean}){
 const [result,setResult]=useState<Data|null>(null),[error,setError]=useState(''),[running,setRunning]=useState(false),[selected,setSelected]=useState('baseline');
 useEffect(()=>{const c=new AbortController();api('quant/compare',{signal:c.signal}).then(r=>{if(!c.signal.aborted)setResult(r.comparison)}).catch(e=>{if(!c.signal.aborted)setError(String(e))});return()=>c.abort()},[]);
 async function compare(){setRunning(true);setError('');try{const r=await api('quant/compare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(inputs)});setResult(r)}catch(e){setError(String(e))}finally{setRunning(false)}}
 const rows:Data[]=result?.results||[],r=rows.find(x=>x.strategy===selected),a=result?.assumptions||{};
 return <section className="panel"><div className="section-head"><div><h2>Strategy lab · compare all five</h2><p>Test the baseline and four price setups on the same stocks, dates, costs and cash-risk rules.</p></div><button className="primary" disabled={busy||running} onClick={compare}>{running?'Comparing…':'Compare strategies'}</button></div>
 {error&&<p className="notice error">{error}</p>}
 {result?<><p className="fine">Saved run · {result.generated?.slice(0,16).replace('T',' ')} IST · {result.from} to {result.to} · {result.common_coverage}/{result.universe} common complete histories.</p><p className="fine">Inputs: {a.horizon} sessions · {a.stop}% stop · {a.target}% target · {a.fee}% fee & {a.slippage}% slippage each side · {indianAmount(a.capital)} capital · {a.risk_pct}% risk · {a.max_positions} positions. Size on previous marked equity.</p><div className="table-scroll"><table><thead><tr>{['Strategy','Trades','Net return','Index return','Drawdown','Profit factor','Evidence'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{rows.map(x=><tr key={x.strategy}><td><button className="text-button" onClick={()=>setSelected(x.strategy)}>{x.strategy==='baseline'?'Legacy baseline':STRATEGIES[x.strategy]}</button></td><td>{number(x.stats?.trades,0)}</td><td className={x.net_return_pct<0?'down':'up'}>{pct(x.net_return_pct)}</td><td>{pct(x.benchmark_return_pct)}</td><td>{pct(x.max_drawdown_pct)}</td><td>{number(x.stats?.profit_factor)}</td><td>{x.evidence_status}</td></tr>)}</tbody></table></div>{r?.curve?.length>0&&<><h3>{selected==='baseline'?'Legacy baseline':STRATEGIES[selected]} · simulated equity</h3><VantageChart key={selected+result.generated} equity history={r.curve.map((x:Data)=>({date:x.date,close:x.equity}))}/></>}<p className="fine">{result.note}</p></>:<p className="fine">No comparison saved yet. Run a comparison using the settings above. A profitable historical result is not proof of a future edge.</p>}</section>
}
