import {useEffect,useId,useMemo,useRef,useState,type PointerEvent} from 'react';
import {Maximize2,Minimize2,ZoomIn,ZoomOut,ChevronLeft,ChevronRight,RotateCcw} from 'lucide-react';
import {api} from './vantageRequests';
import {indianAmount,number} from './vantageNumbers';
import {type Bar,valid,hasOHLC,dateLabel,axisLabel,rangeStart,selectRange,performance,weeklyBars,nearestIndex} from './vantageChartMath';
type Feed={history:Bar[];source:string;interval:string;note?:string;session?:string;previous_close?:number|null};
const EMPTY:Bar[]=[];
const intervals=['1D','5D','1W','1M','3M','6M','YTD','1Y','5Y','MAX'];
const exact=(v:unknown)=>valid(v)?'₹'+v.toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2}):'—';
const signed=(v:number)=> (v>=0?'+':'−')+number(Math.abs(v));
const percent=(v:number|null)=>v===null?'—':signed(v)+'%';
export function VantageChart({history=EMPTY,ticker,equity=false,source,title}: {history?:Bar[];ticker?:string;equity?:boolean;source?:string;title?:string}){
  const [range,setRange]=useState(equity?'MAX':ticker?'1D':'3M'),[mode,setMode]=useState<'line'|'candles'>('line'),[hover,setHover]=useState<number|null>(null);
  const [daily,setDaily]=useState<Feed|null>(null),[minute,setMinute]=useState<Feed|null>(null),[dailyError,setDailyError]=useState(''),[minuteError,setMinuteError]=useState(''),[dailyLoading,setDailyLoading]=useState(false),[minuteLoading,setMinuteLoading]=useState(false);
  const [minuteRequest,setMinuteRequest]=useState(0);
  const [expanded,setExpanded]=useState(false),[volume,setVolume]=useState(false),[zoom,setZoom]=useState<{start:number;end:number}|null>(null);
  const [comparison,setComparison]=useState<{start:number;end:number}|null>(null),[dimensions,setDimensions]=useState({w:760,h:320});
  const plotRef=useRef<HTMLDivElement>(null),dialogRef=useRef<HTMLDialogElement>(null),expandRef=useRef<HTMLButtonElement>(null),restoreFocus=useRef(false),drag=useRef<number|null>(null);
  const grad=useId().replace(/[^a-zA-Z0-9_-]/g,'');
  const intraday=Boolean(ticker&&(range==='1D'||range==='5D'));
  useEffect(()=>{setDaily(null);setMinute(null);setRange(equity?'MAX':ticker?'1D':'3M');setHover(null);setZoom(null);setComparison(null);setDailyError('');setMinuteError('')},[ticker,equity]);
  useEffect(()=>{
    if(!ticker)return;
    const c=new AbortController();setDailyLoading(true);
    api('chart?ticker='+encodeURIComponent(ticker),{signal:c.signal}).then(d=>{if(!c.signal.aborted){setDaily(d);setDailyError('')}}).catch(e=>{if(!c.signal.aborted)setDailyError(String(e.message||e))}).finally(()=>{if(!c.signal.aborted)setDailyLoading(false)});
    return()=>c.abort();
  },[ticker]);
  useEffect(()=>{
    if(!ticker||!intraday)return;
    const c=new AbortController();let inFlight=false,first=true;
    const load=async()=>{
      if(inFlight||c.signal.aborted)return;
      inFlight=true;
      if(first)setMinuteLoading(true);
      try{
        const d=await api('chart?ticker='+encodeURIComponent(ticker)+'&interval=5m&automatic='+String(!first||minuteRequest===0),{signal:c.signal});
        if(!c.signal.aborted){setMinute(d);setMinuteError('')}
      }catch(e:any){if(!c.signal.aborted)setMinuteError(String(e.message||e))}
      finally{inFlight=false;first=false;if(!c.signal.aborted)setMinuteLoading(false)}
    };
    void load();
    const timer=window.setInterval(load,60000);
    return()=>{c.abort();window.clearInterval(timer)};
  },[intraday,ticker,minuteRequest]);
  useEffect(()=>{
    const el=plotRef.current;
    if(!el)return;
    const resize=()=>{const r=el.getBoundingClientRect();if(r.width>0&&r.height>0)setDimensions({w:Math.round(r.width),h:Math.round(r.height)})};
    resize();const ro=new ResizeObserver(resize);ro.observe(el);return()=>ro.disconnect();
  },[expanded]);
  useEffect(()=>{
    if(!expanded){if(restoreFocus.current){restoreFocus.current=false;expandRef.current?.focus()}return}
    const dialog=dialogRef.current;
    if(!dialog)return;
    dialog.showModal();restoreFocus.current=true;
    const before=document.body.style.overflow;document.body.style.overflow='hidden';
    return()=>{if(dialog.open)dialog.close();document.body.style.overflow=before}
  },[expanded]);
  const feed=intraday?minute:daily,error=intraday?minuteError:dailyError,loading=intraday?minuteLoading:dailyLoading;
  const all=useMemo(()=>(intraday?(minute?.history||EMPTY):(daily?.history||history)).filter(r=>valid(r.close)&&typeof r.date==='string').slice().sort((a,b)=>a.date.localeCompare(b.date)),[intraday,minute,daily,history]);
  const raw=useMemo(()=>selectRange(all,range,intraday),[all,range,intraday]);
  const aggregated=!intraday&&!equity&&raw.length>1500;
  const full=useMemo(()=>aggregated?weeklyBars(raw):raw,[aggregated,raw]);
  const start=Math.min(zoom?.start??0,Math.max(0,full.length-1)),end=Math.max(start+1,Math.min(zoom?.end??full.length,full.length));
  const points=full.slice(start,end),n=points.length;
  const candles=!equity&&n>0&&points.every(hasOHLC),candleMode=mode==='candles'&&candles;
  const showVolume=volume&&!equity&&points.some(r=>valid(r.volume));
  const activeIndex=Math.max(0,Math.min(hover??n-1,n-1)),selected=points[activeIndex];
  const {w,h}=dimensions,left=w<420?51:68,right=Math.max(left+20,w-15),top=20,bottom=Math.max(top+20,h-40-(showVolume?50:0));
  const previous=intraday&&range==='1D'&&raw.length?all.filter(r=>r.date.slice(0,10)<raw[0].date.slice(0,10)).at(-1)?.close:undefined;
  const prior=valid(previous)?previous:undefined;
  const baseline=prior??raw[0]?.close;
  const baseChange=valid(baseline)&&selected?performance(baseline,selected.close):null;
  const rangeChange=raw.length&&valid(baseline)?performance(baseline,raw.at(-1)!.close):null;
  const baseVisible=prior!==undefined&&range==='1D'&&!zoom;
  const values=points.flatMap(r=>candleMode?[r.low!,r.high!]:[r.close]);if(baseVisible)values.push(prior!);
  const min=values.length?Math.min(...values):0,max=values.length?Math.max(...values):1;
  const span=max-min||Math.max(Math.abs(max)*.02,.01),lo=min-span*.10,hi=max+span*.10;
  const x=(i:number)=>left+(candleMode||showVolume?(i+.5)/Math.max(1,n):n===1?.5:i/(n-1))*(right-left);
  const y=(v:number)=>bottom-(v-lo)/(hi-lo)*(bottom-top);
  const line=points.map((r,i)=>(i?'L':'M')+x(i).toFixed(2)+' '+y(r.close).toFixed(2)).join(' ');
  const color=(rangeChange?.change??0)>=0?'#188038':'#d93025';
  const compare=comparison&&points[comparison.start]&&points[comparison.end]&&comparison.start!==comparison.end?{a:points[Math.min(comparison.start,comparison.end)],b:points[Math.max(comparison.start,comparison.end)],left:Math.min(comparison.start,comparison.end),right:Math.max(comparison.start,comparison.end)}:null;
  const cmp=compare?performance(compare.a.close,compare.b.close):null;
  const labelChange=cmp??baseChange;
  const displayedDate=selected?dateLabel(selected.date,intraday):'—';
  const hoverDate=hover!==null&&selected;
  const tooltipX=selected?Math.max(4,Math.min(w-8,x(activeIndex)+(x(activeIndex)<w/2?12:-12))):0;
  const labelX=Math.max(left,Math.min(right,x(activeIndex)));
  const pointAt=(e:PointerEvent<SVGSVGElement>)=>{const rect=e.currentTarget.getBoundingClientRect();return nearestIndex((e.clientX-rect.left)/rect.width*w,left,right,n,candleMode||showVolume)};
  const move=(e:PointerEvent<SVGSVGElement>)=>{if(!n)return;const i=pointAt(e);setHover(i);if(drag.current!==null)setComparison({start:drag.current,end:i})};
  const down=(e:PointerEvent<SVGSVGElement>)=>{if(!n)return;const i=pointAt(e);setHover(i);setComparison(null);if(e.pointerType==='mouse'&&e.button===0){drag.current=i;e.currentTarget.setPointerCapture(e.pointerId)}};
  const up=(e:PointerEvent<SVGSVGElement>)=>{if(drag.current!==null){const i=pointAt(e);if(i===drag.current)setComparison(null);else setComparison({start:drag.current,end:i});drag.current=null;if(e.currentTarget.hasPointerCapture(e.pointerId))e.currentTarget.releasePointerCapture(e.pointerId)}};
  function clearSelection(){drag.current=null;setHover(null);setComparison(null)}
  function pick(r:string){if(ticker&&(r==='1D'||r==='5D'))setMinuteRequest(v=>v+1);if(r===range)return;clearSelection();setZoom(null);setRange(r)}
  function adjustZoom(factor:number){if(full.length<3)return;const current=end-start,length=Math.max(3,Math.min(full.length,Math.round(current*factor))),middle=start+current/2;const s=Math.max(0,Math.min(full.length-length,Math.round(middle-length/2)));setZoom(length===full.length?null:{start:s,end:s+length});clearSelection()}
  function pan(direction:number){const length=end-start,s=Math.max(0,Math.min(full.length-length,start+direction*Math.max(1,Math.floor(length/3))));setZoom({start:s,end:s+length});clearSelection()}
  const tickCount=Math.min(n,Math.max(2,Math.floor((right-left)/(intraday?100:91))));
  const ticks=[...new Set(Array.from({length:tickCount},(_,i)=>Math.round(i*Math.max(0,n-1)/Math.max(1,tickCount-1))))].filter((i,j,a)=>j===0||axisLabel(points[i].date,range)!==axisLabel(points[a[j-1]].date,range));
  const volMax=Math.max(1,...points.map(r=>valid(r.volume)?r.volume:0));
  const requested=raw.length?rangeStart(raw.at(-1)!.date,range):'';
  const shortHistory=Boolean(requested&&all[0]&&Date.parse(all[0].date.slice(0,10))-Date.parse(requested)>7*86400000);
  const titleText=title||ticker||'Historical virtual equity';
  const body=<div className={'interactive-chart google-style-chart'+(expanded?' expanded-chart':'')}>
    <div className="chart-top"><div className="chart-main-price"><span>{expanded?titleText:equity?'Simulated equity':'Price history'}</span><strong>{equity?indianAmount(selected?.close):exact(selected?.close)}</strong><div className={'chart-performance '+((labelChange?.change??0)>=0?'up':'down')}>{labelChange?<>{signed(labelChange.change)} ({percent(labelChange.pct)}) {labelChange.change>=0?'↑':'↓'} </>:null}<span>{cmp&&compare?dateLabel(compare.a.date,intraday)+' – '+dateLabel(compare.b.date,intraday):hoverDate?'to '+displayedDate:range==='1D'&&prior!==undefined?'vs previous available close':'over '+range+' range'}</span></div><small>{displayedDate} · {hoverDate?'Selected '+(intraday?'5-minute candle':aggregated?'weekly candle':'observation'):'Latest available in view'}</small></div><button ref={!expanded?expandRef:undefined} type="button" className="chart-expand" onClick={()=>{clearSelection();setExpanded(!expanded)}} aria-label={expanded?'Close expanded chart':'Expand chart'} title={expanded?'Close expanded chart (Esc)':'Expand chart'}>{expanded?<Minimize2 size={19}/>:<Maximize2 size={19}/>}<span>{expanded?'Close':'Expand'}</span></button></div>
    <div className="chart-toolbar"><div className="chart-ranges" role="group" aria-label="Chart time range">{intervals.map(r=><button type="button" key={r} aria-pressed={range===r} className={range===r?'active':''} onClick={()=>pick(r)}>{r}</button>)}</div><div className="chart-tool-actions">{!equity&&<><div className="chart-ranges chart-mode" role="group" aria-label="Chart style"><button type="button" aria-pressed={mode==='line'} className={mode==='line'?'active':''} onClick={()=>{setMode('line');clearSelection()}}>Line</button><button type="button" aria-pressed={mode==='candles'} className={mode==='candles'?'active':''} onClick={()=>{setMode('candles');clearSelection()}} disabled={!candles}>Candles</button></div><button type="button" className={'chart-tool '+(volume?'active':'')} aria-pressed={volume} disabled={!points.some(r=>valid(r.volume))} onClick={()=>setVolume(v=>!v)}>Volume</button></>}{expanded&&<div className="chart-zoom"><button type="button" title="Zoom in" aria-label="Zoom in" disabled={n<=3} onClick={()=>adjustZoom(.65)}><ZoomIn size={17}/></button><button type="button" title="Zoom out" aria-label="Zoom out" disabled={!zoom} onClick={()=>adjustZoom(1.55)}><ZoomOut size={17}/></button><button type="button" title="Earlier dates" aria-label="Earlier dates" disabled={!zoom||start===0} onClick={()=>pan(-1)}><ChevronLeft size={17}/></button><button type="button" title="Later dates" aria-label="Later dates" disabled={!zoom||end>=full.length} onClick={()=>pan(1)}><ChevronRight size={17}/></button><button type="button" title="Reset zoom and comparison" aria-label="Reset zoom and comparison" onClick={()=>{setZoom(null);clearSelection()}}><RotateCcw size={16}/></button></div>}</div></div>
    {loading&&<div className="chart-loading"><span/> Loading available candles…</div>}{error&&<p className="notice error" role="alert">{error}</p>}
    <div ref={plotRef} className="chart-plot-frame">
    {n>0?<><svg className="interactive-plot" viewBox={'0 0 '+w+' '+h} role="img" aria-label={equity?'Historical virtual equity':'Interactive historical price chart. Use arrow keys to inspect points.'} tabIndex={0} onPointerMove={move} onPointerDown={down} onPointerUp={up} onPointerCancel={()=>{drag.current=null;clearSelection()}} onPointerLeave={e=>{if(e.pointerType==='mouse'&&drag.current===null&&!comparison)setHover(null)}} onKeyDown={e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();setComparison(null);setHover(i=>Math.max(0,Math.min(n-1,(i??n-1)+(e.key==='ArrowLeft'?-1:1))))}if(e.key==='Escape'&&!expanded)clearSelection()}}>
      <defs><linearGradient id={grad} x1="0" x2="0" y1="0" y2="1"><stop stopColor={color} stopOpacity=".15"/><stop offset="1" stopColor={color} stopOpacity=".015"/></linearGradient></defs>
      {[0,1,2,3,4].map(i=>{const v=hi-(hi-lo)*i/4,yy=y(v);return <g key={i}><line x1={left} x2={right} y1={yy} y2={yy} stroke="#e7e5e0"/><text x={left-9} y={yy+4} textAnchor="end" className="chart-axis">{equity?indianAmount(v,'INR',false):number(v,2)}</text></g>})}
      {baseVisible&&<line x1={left} x2={right} y1={y(prior!)} y2={y(prior!)} stroke="#8c9197" strokeDasharray="3 4"/>}
      {compare&&<rect x={x(compare.left)} y={top} width={Math.max(1,x(compare.right)-x(compare.left))} height={bottom-top} fill="#b9c9dc" opacity=".24"/>}
      {candleMode?points.map((r,i)=>{const c=r.close>=r.open!?'#188038':'#d93025',bw=Math.max(.7,Math.min(14,(right-left)/n*.65));return <g key={r.date}><line x1={x(i)} x2={x(i)} y1={y(r.high!)} y2={y(r.low!)} stroke={c}/><rect x={x(i)-bw/2} y={Math.min(y(r.open!),y(r.close))} width={bw} height={Math.max(1,Math.abs(y(r.open!)-y(r.close)))} fill={c}/></g>}):<><path d={line+' L'+x(n-1)+' '+bottom+' L'+x(0)+' '+bottom+' Z'} fill={'url(#'+grad+')'}/><path d={line} stroke={color} strokeWidth="1.8" fill="none" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke"/><circle cx={x(n-1)} cy={y(points[n-1].close)} r="3.5" fill={color}/></>}
      {showVolume&&points.map((r,i)=>valid(r.volume)?<rect key={r.date} x={x(i)-Math.max(.5,(right-left)/n*.28)} y={bottom+43-39*r.volume/volMax} width={Math.max(1,(right-left)/n*.56)} height={39*r.volume/volMax} fill={hasOHLC(r)&&r.close<r.open!?'#d93025':'#188038'} opacity=".34"/>:null)}
      <line x1={left} x2={right} y1={bottom+(showVolume?48:0)} y2={bottom+(showVolume?48:0)} stroke="#c8c8c4"/>
      {ticks.map((i,j)=><text key={i} x={x(i)} y={h-14} textAnchor={j===0?'start':j===ticks.length-1?'end':'middle'} className="chart-axis">{axisLabel(points[i].date,range)}</text>)}
      {hoverDate&&<g pointerEvents="none"><line x1={x(activeIndex)} x2={x(activeIndex)} y1={top} y2={bottom+(showVolume?48:0)} stroke="#80868b" strokeDasharray="3 4"/>{candleMode&&<line x1={left} x2={right} y1={y(selected.close)} y2={y(selected.close)} stroke="#80868b" strokeDasharray="3 4"/>}<circle cx={x(activeIndex)} cy={y(selected.close)} r="4.5" fill={color} stroke="#fff" strokeWidth="1.5"/></g>}
      {compare&&[compare.left,compare.right].map(i=><g key={i} pointerEvents="none"><line x1={x(i)} x2={x(i)} y1={top} y2={bottom} stroke="#697d96" strokeDasharray="3 3"/><circle cx={x(i)} cy={y(points[i].close)} r="4" fill={color}/></g>)}
    </svg>{hoverDate&&!compare&&<div className={'chart-hover-tooltip '+(x(activeIndex)>=w/2?'tooltip-left':'')} style={{left:tooltipX,top:4}}><strong>{exact(selected.close)}</strong><span>{displayedDate}</span>{candleMode&&hasOHLC(selected)&&<div className="chart-hover-ohlc">O {number(selected.open)} · H {number(selected.high)}<br/>L {number(selected.low)} · C {number(selected.close)}{valid(selected.volume)&&<><br/>Vol {number(selected.volume,0)}</>}</div>}</div>}{hoverDate&&<div className="chart-axis-date" style={{left:Math.max(Math.min(102,w/2),Math.min(w-Math.min(102,w/2),labelX)),bottom:0}}>{displayedDate}</div>}{compare&&cmp&&<div className="chart-comparison" style={{left:Math.max(4,Math.min(w-4,(x(compare.left)+x(compare.right))/2))}}><strong className={cmp.change>=0?'up':'down'}>{signed(cmp.change)} ({percent(cmp.pct)})</strong><span>{dateLabel(compare.a.date,intraday)} – {dateLabel(compare.b.date,intraday)}</span></div>}</>:!loading&&<div className="chart-empty">No chart points available for this range.</div>}
    </div>
    {selected&&hasOHLC(selected)&&<div className="chart-ohlc-strip">{(['open','high','low','close'] as const).map(k=><div key={k}><small>{k}</small><strong>{exact(selected[k])}</strong></div>)}<div><small>Volume</small><strong>{number(selected.volume,0)}</strong></div></div>}
    <div className="chart-footer"><small>{equity?'Simulated daily equity · no OHLC':feed?.source||source||'Stored closing prices'} · {n} {intraday?'5-minute':aggregated?'weekly':'daily'} points{shortHistory?' · Partial requested history':''}{raw.length?' · '+dateLabel(raw[0].date)+' – '+dateLabel(raw.at(-1)!.date):''}</small>{comparison&&<button type="button" className="chart-tool" onClick={clearSelection}>Clear comparison</button>}</div>
    <p className="fine">{feed?.note||(equity?'Daily valuations only; 1D compares the last two stored daily values.':'Stored prices, not live quotes.')}{shortHistory?' The requested period exceeds the available price series.':''}{aggregated?' Long histories use actual weekly OHLC aggregation.':''} Hover or tap for date and price; drag to compare two dates.{mode==='candles'&&!candles?' OHLC data unavailable for this range.':''}</p>
  </div>;
  return expanded?<dialog className="vantage-chart-dialog" ref={dialogRef} aria-label={titleText+' expanded chart'} onCancel={e=>{e.preventDefault();clearSelection();setExpanded(false)}}>{body}</dialog>:body;
}
