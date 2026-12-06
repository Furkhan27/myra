export const number=(v:unknown,d=2)=>typeof v==='number'&&Number.isFinite(v)?v.toLocaleString('en-IN',{maximumFractionDigits:d}):'—';
export function indianAmount(v:unknown,currency='INR',symbol=true){
  if(typeof v!=='number'||!Number.isFinite(v))return '—';
  const abs=Math.abs(v),prefix=currency==='INR'?(symbol?'₹':''):currency?currency+' ':'';
  if(currency!=='INR')return (v<0?'−':'')+prefix+number(abs);
  const [divisor,suffix]=abs>=1e7?[1e7,' Cr']:abs>=1e5?[1e5,' Lakh']:[1,''];
  return (v<0?'−':'')+prefix+number(abs/Number(divisor))+suffix;
}
