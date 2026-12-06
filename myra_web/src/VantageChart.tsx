import {useEffect,useId,useMemo,useState,type PointerEvent} from 'react';
import {api} from './vantageRequests';
import {indianAmount,number} from './vantageNumbers';
type Bar={date:string;close:number;open?:number;high?:number;low?:number;volume?:number|null};
type Feed={history:Bar[];source:string;interval:string;note?:string;session?:string};
const valid=(x:unknown):x is number=>typeof x==='number'&&Number.isFinite(x);
const ohlc=(r:Bar)=>[r.open,r.high,r.low,r.close].every(valid)&&r.high!>=Math.max(r.open!,r.close!,r.low!)&&r.low!<=Math.min(r.open!,r.close!);
const intervals=['1D','1W','1M','3M','6M','1Y','ALL'];
const days:Record<string,number>={'1W':7,'1M':31,'3M':92,'6M':183,'1Y':365};
const fmtDate=(s:string,minute=false)=>minute?s.slice(11,16)+' IST':s.slice(0,10);
export function VantageChart({history=[],ticker,equity=false,source}: {history?:Bar[];ticker?:string;equity?:boolean;source?:string}){
  const [range,setRange]=useState(equity?'ALL':'3M'),[mode,setMode]=useState<'line'|'candles'>('line'),[hover,setHover]=useState<number|null>(null);
  const [daily,setDaily]=useState<Feed|null>(null),[minute,setMinute]=useState<Feed|null>(null),[dailyError,setDailyError]=useState(''),[minuteError,setMinuteError]=useState(''),[dailyLoading,setDailyLoading]=useState(false),[minuteLoading,setMinuteLoading]=useState(false);
  const grad=useId().replace(/:/g,'');
  useEffect(()=>{setDaily(null);setMinute(null);setRange(equity?'ALL':'3M');setHover(null);setDailyError('');setMinuteError('')},[ticker,equity]);
  useEffect(()=>{
    if(!ticker)return;
    const c=new AbortController();
    setDailyLoading(true);
    api('chart?ticker='+encodeURIComponent(ticker),{signal:c.signal}).then(d=>{if(!c.signal.aborted){setDaily(d);setDailyError('')}}).catch(e=>{if(!c.signal.aborted)setDailyError(String(e.message||e))}).finally(()=>{if(!c.signal.aborted)setDailyLoading(false)});
    return()=>c.abort();
  },[ticker]);
  useEffect(()=>{
    if(!ticker||range!=='1D')return;
    const c=new AbortController();
    setMinuteLoading(true);setMinuteError('');setMinute(null);
    api('chart?ticker='+encodeURIComponent(ticker)+'&interval=5m',{signal:c.signal}).then(d=>{if(!c.signal.aborted)setMinute(d)}).catch(e=>{if(!c.signal.aborted)setMinuteError(String(e.message||e))}).finally(()=>{if(!c.signal.aborted)setMinuteLoading(false)});
    return()=>c.abort();
  },[range,ticker]);
  const intraday=Boolean(ticker&&range==='1D');
  const feed=intraday?minute:daily;
  const error=intraday?minuteError:dailyError,loading=intraday?minuteLoading:dailyLoading;
  const points=useMemo(()=>{
    const all=(intraday?(minute?.history||[]):(daily?.history||history)).filter(r=>valid(r.close)&&typeof r.date==='string').slice().sort((a,b)=>a.date.localeCompare(b.date));
    if(range==='ALL'||intraday||!all.length)return all;
    const end=Date.parse(all.at(-1)!.date);
    if(!Number.isFinite(end))return all;
    if(range==='1D')return all.slice(-2); // Equity uses daily valuations only.
    const cutoff=end-days[range]*86400000;
    return all.filter(r=>Date.parse(r.date)>=cutoff);
  },[range,intraday,minute,daily,history]);
  const candles=!equity&&points.length>0&&points.every(ohlc);
  const candleMode=mode==='candles'&&candles;
  const n=points.length, selected=n?points[Math.min(hover??n-1,n-1)]:null;
  const w=760,h=280,left=18,right=676,top=16,bottom=238;
  const min=n?Math.min(...points.map(r=>candleMode?r.low!:r.close)):0,max=n?Math.max(...points.map(r=>candleMode?r.high!:r.close)):1;
  const span=max-min||Math.max(Math.abs(max)*.02,.01),lo=min-span*.08,hi=max+span*.08;
  const x=(i:number)=>left+(i+.5)/Math.max(1,n)*(right-left);
  const y=(v:number)=>bottom-(v-lo)/(hi-lo)*(bottom-top);
  const line=points.map((r,i)=>(i?'L':'M')+x(i).toFixed(2)+' '+y(r.close).toFixed(2)).join(' ');
  const change=n>1?points[n-1].close-points[0].close:0;
  const changePct=n>1&&points[0].close!==0?change/points[0].close*100:null;
  const tone=change>=0?'#22734e':'#b24c42',color=equity?'#906b46':tone;
  const activeIndex=Math.min(hover??n-1,n-1);
  const choose=(e:PointerEvent<SVGSVGElement>)=>{const b=e.currentTarget.getBoundingClientRect();const px=(e.clientX-b.left)/b.width*w;setHover(Math.max(0,Math.min(n-1,Math.floor((px-left)/(right-left)*n))))};
  function pick(r:string){if(r===range)return;setHover(null);setRange(r)}
  return <div className="interactive-chart">
    <div className="chart-toolbar"><div className="chart-ranges" role="group" aria-label="Chart time range">{intervals.map(r=><button type="button" key={r} aria-pressed={range===r} className={range===r?'active':''} onClick={()=>pick(r)}>{r}</button>)}</div>{!equity&&<div className="chart-ranges" role="group" aria-label="Chart style"><button type="button" aria-pressed={mode==='line'} className={mode==='line'?'active':''} onClick={()=>setMode('line')}>Line</button><button type="button" aria-pressed={mode==='candles'} className={mode==='candles'?'active':''} onClick={()=>setMode('candles')} disabled={!candles}>Candles</button></div>}</div>
    <div className="chart-readout"><div><small>{hover===null?'Latest in range':'Selected point'} · {selected?fmtDate(selected.date,intraday):'—'}</small><strong>{indianAmount(selected?.close)}</strong></div><div className={change>=0?'up':'down'}>{changePct===null?'—':(change>=0?'+':'')+number(changePct)+'%'}<small>Over displayed range</small></div>{selected&&ohlc(selected)&&<div className="chart-ohlc">{(['open','high','low','close'] as const).map(k=><span key={k}>{k[0].toUpperCase()} {number(selected[k])}</span>)}<span>Vol {number(selected.volume,0)}</span></div>}</div>
    {loading&&<div className="chart-loading"><span/> Loading available candles…</div>}
    {error&&<p className="notice error" role="alert">{error}</p>}
    {n>0?<svg className="interactive-plot" viewBox={'0 0 '+w+' '+h} preserveAspectRatio="none" role="img" aria-label={equity?'Historical virtual equity':'Interactive historical price chart'} tabIndex={0} onPointerMove={choose} onPointerDown={choose} onPointerLeave={()=>setHover(null)} onKeyDown={e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();setHover(i=>Math.max(0,Math.min(n-1,(i??n-1)+(e.key==='ArrowLeft'?-1:1))))}if(e.key==='Escape')setHover(null)}}>
      <defs><linearGradient id={grad} x1="0" x2="0" y1="0" y2="1"><stop stopColor={color} stopOpacity=".17"/><stop offset="1" stopColor={color} stopOpacity=".015"/></linearGradient></defs>
      {[0,1,2,3,4].map(i=>{const v=hi-(hi-lo)*i/4,yy=y(v);return <g key={i}><line x1={left} x2={right} y1={yy} y2={yy} stroke="#e6e0d6"/><text x={right+8} y={yy+4} fill="#77716a" fontSize="11">{indianAmount(v,'INR',false)}</text></g>})}
      {candleMode?points.map((r,i)=>{const c=r.close>=r.open!?'#26805a':'#b14d44',bw=Math.max(.65,Math.min(12,(right-left)/n*.65));return <g key={r.date}><line x1={x(i)} x2={x(i)} y1={y(r.high!)} y2={y(r.low!)} stroke={c} strokeWidth="1"/><rect x={x(i)-bw/2} y={Math.min(y(r.open!),y(r.close))} width={bw} height={Math.max(1,Math.abs(y(r.open!)-y(r.close)))} fill={c}/></g>}):<><path d={line+' L'+x(n-1)+' '+bottom+' L'+x(0)+' '+bottom+' Z'} fill={'url(#'+grad+')'}/><path d={line} stroke={color} strokeWidth="2" fill="none" strokeLinejoin="round" vectorEffect="non-scaling-stroke"/>{n===1&&<circle cx={x(0)} cy={y(points[0].close)} r="4" fill={color}/>}</>}
      {[...new Set([0,Math.floor((n-1)/2),n-1])].map(i=><text key={i} x={x(i)} y={260} fontSize="11" textAnchor={i===0?'start':i===n-1?'end':'middle'} fill="#77716a">{fmtDate(points[i].date,intraday)}</text>)}
      {hover!==null&&selected&&<g pointerEvents="none"><line x1={x(activeIndex)} x2={x(activeIndex)} y1={top} y2={bottom} stroke="#8c8172" strokeDasharray="4 4"/><line x1={left} x2={right} y1={y(selected.close)} y2={y(selected.close)} stroke="#8c8172" strokeDasharray="4 4"/><circle cx={x(activeIndex)} cy={y(selected.close)} r="4" fill={color} stroke="#fffefa" strokeWidth="1.5"/></g>}
    </svg>:!loading&&<p className="fine">No chart points available for this range.</p>}
    <small>{equity?'Simulated daily equity · candles not applicable':feed?.source||source||'Stored closing prices'}{intraday&&minute?.session?' · '+minute.session:''} · {n} points {equity&&range==='1D'?'· Last daily change':''}</small>
    <p className="fine">{feed?.note||(equity?'Daily valuations only; no fabricated OHLC.':'Hover, tap or use arrow keys to inspect prices. Ranges end at the latest available observation.')}{mode==='candles'&&!candles?' OHLC data is unavailable for this range.':''}</p>
  </div>;
}
