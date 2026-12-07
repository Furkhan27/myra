import {test} from 'node:test';
import assert from 'node:assert/strict';
import {reportSections,countChecks} from './vantageReportFormat';
test('renders markdown heading and bullets as structured text',()=>{
 const s=reportSections('**1. Technical Overview**\n- **Price:** 100\n## Risks\nNo guarantee.');
 assert.equal(s[0].title,'Technical Overview');
 assert.equal(s[0].blocks[0].kind,'bullet');
 assert.equal(s[1].title,'Risks');
});
test('unknown is not a failed or passed check',()=>{
 assert.deepEqual(countChecks([{passed:true},{passed:false},{passed:null},{}]),{passed:1,failed:1,unknown:2});
});
test('provider markup stays plain text for React escaping',()=>{
 assert.equal(reportSections('<script>alert(1)</script>')[0].blocks[0].text,'<script>alert(1)</script>');
});
