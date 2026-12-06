import {test} from 'node:test';
import assert from 'node:assert/strict';
import {indianAmount} from './vantageNumbers';
test('Indian financial units and signs',()=>{
  assert.equal(indianAmount(100000),'₹1 Lakh');
  assert.equal(indianAmount(12500000),'₹1.25 Cr');
  assert.equal(indianAmount(-250000),'−₹2.5 Lakh');
  assert.equal(indianAmount(10572190000000,'INR',false),'10,57,219 Cr');
  assert.equal(indianAmount(97.84),'₹97.84');
  assert.equal(indianAmount(null),'—');
  assert.equal(indianAmount(100000,'USD'),'USD 1,00,000');
});
