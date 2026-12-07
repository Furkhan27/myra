export type Bar={date:string;close:number;open?:number;high?:number;low?:number;volume?:number|null};
export const valid=(x:unknown):x is number=>typeof x==='number'&&Number.isFinite(x);
export const hasOHLC=(r:Bar)=>[r.open,r.high,r.low,r.close].every(valid)&&r.high!>=Math.max(r.open!,r.close!,r.low!)&&r.low!<=Math.min(r.open!,r.close!);
const dateFmt=new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',year:'numeric',timeZone:'Asia/Kolkata'});
const timeFmt=new Intl.DateTimeFormat('en-IN',{hour:'2-digit',minute:'2-digit',hour12:true,timeZone:'Asia/Kolkata'});
const shortFmt=new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',timeZone:'Asia/Kolkata'});
const monthFmt=new Intl.DateTimeFormat('en-IN',{month:'short',year:'2-digit',timeZone:'Asia/Kolkata'});
const day=(s:string)=>s.slice(0,10);
export function dateLabel(s:string,intraday=false){
  const d=new Date(s.length===10?s+'T00:00:00+05:30':s);
  if(!Number.isFinite(d.getTime()))return s;
  return dateFmt.format(d)+(intraday?' · '+timeFmt.format(d)+' IST':'');
}
export function axisLabel(s:string,range:string){
  const d=new Date(s.length===10?s+'T00:00:00+05:30':s);
  if(!Number.isFinite(d.getTime()))return s;
  if(range==='1D'&&s.length>10)return timeFmt.format(d);
  if(range==='5D'&&s.length>10)return shortFmt.format(d);
  return ['1Y','5Y','MAX','YTD','6M'].includes(range)?monthFmt.format(d):shortFmt.format(d);
}
export function rangeStart(end:string,range:string){
  const d=new Date(day(end)+'T00:00:00Z');
  if(!Number.isFinite(+d))return '';
  if(range==='YTD')return d.getUTCFullYear()+'-01-01';
  if(range==='1W'){d.setUTCDate(d.getUTCDate()-7);return d.toISOString().slice(0,10)}
  const months:Record<string,number>={'1M':1,'3M':3,'6M':6,'1Y':12,'5Y':60};
  if(!(range in months))return '';
  const original=d.getUTCDate();d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()-months[range]);
  const last=new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate();
  d.setUTCDate(Math.min(original,last));return d.toISOString().slice(0,10);
}
export function selectRange(all:Bar[],range:string,intraday=false){
  if(!all.length||range==='MAX')return all;
  if(intraday){
    const dates=[...new Set(all.map(r=>day(r.date)))];
    return all.filter(r=>dates.slice(range==='1D'?-1:-5).includes(day(r.date)));
  }
  if(range==='1D')return all.slice(-2);
  if(range==='5D')return all.slice(-5);
  const start=rangeStart(all.at(-1)!.date,range);
  return start?all.filter(r=>day(r.date)>=start):all;
}
export function performance(from:number,to:number){
  return {change:to-from,pct:from===0?null:(to-from)/from*100};
}
// Weekly aggregation uses real OHLC: first open, last close, extrema, summed known volume.
// The timestamp identifies the last actual observed session in the week.
export function weeklyBars(rows:Bar[]):Bar[]{
  const groups=new Map<string,Bar[]>();
  for(const r of rows){
    const d=new Date(day(r.date)+'T00:00:00Z');
    if(!Number.isFinite(+d))continue;
    d.setUTCDate(d.getUTCDate()-((d.getUTCDay()+6)%7));
    const k=d.toISOString().slice(0,10);
    const g=groups.get(k)||[];g.push(r);groups.set(k,g);
  }
  return [...groups.values()].map(g=>{
    const first=g[0],last=g.at(-1)!;
    return {date:last.date,close:last.close,...(g.every(hasOHLC)?{open:first.open,high:Math.max(...g.map(r=>r.high!)),low:Math.min(...g.map(r=>r.low!))}:{}),volume:g.every(r=>valid(r.volume))?g.reduce((v,r)=>v+r.volume!,0):null};
  });
}
export function nearestIndex(px:number,left:number,right:number,n:number,centered:boolean){
  if(n<=1)return 0;
  const t=(px-left)/Math.max(1,right-left);
  return Math.max(0,Math.min(n-1,centered?Math.floor(t*n):Math.round(t*(n-1))));
}
