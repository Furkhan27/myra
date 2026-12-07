import {test} from 'node:test';
import assert from 'node:assert/strict';
import {dateLabel,rangeStart,selectRange,weeklyBars,nearestIndex,performance} from './vantageChartMath';
test('exact date and Indian intraday time',()=>{
 assert.match(dateLabel('2026-12-04'),/4 Dec 2026/);
 assert.match(dateLabel('2026-12-04T09:20:00+05:30',true),/09:20|9:20/);
 assert.match(dateLabel('2026-12-04T03:50:00Z',true),/IST/);
});
test('calendar range end clamping and year-to-date',()=>{
 assert.equal(rangeStart('2026-03-31','1M'),'2026-02-28');
 assert.equal(rangeStart('2026-12-04','YTD'),'2026-01-01');
});
test('intraday latest day and five available sessions',()=>{
 const rows=Array.from({length:6},(_,i)=>({date:'2026-12-0'+(i+1)+'T09:20:00+05:30',close:100+i}));
 assert.equal(selectRange(rows,'1D',true).length,1);
 assert.equal(selectRange(rows,'5D',true).length,5);
});
test('aggregate weekly OHLC without invented volume',()=>{
 const rows=[{date:'2026-12-01',open:100,high:107,low:98,close:105,volume:100},{date:'2026-12-02',open:105,high:111,low:103,close:110,volume:200}];
 assert.deepEqual(weeklyBars(rows),[{date:'2026-12-02',open:100,high:111,low:98,close:110,volume:300}]);
 assert.equal(weeklyBars([{...rows[0],volume:null},rows[1]])[0].volume,null);
});
test('cursor clamps at plot edges and compares actual prices',()=>{
 assert.equal(nearestIndex(-10,10,90,5,false),0);
 assert.equal(nearestIndex(100,10,90,5,false),4);
 assert.equal(nearestIndex(50,10,90,5,true),2);
 assert.deepEqual(performance(100,110),{change:10,pct:10});
});
