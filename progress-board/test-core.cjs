const assert=require('node:assert/strict'),C=require('./core.js');
const t={id:'a',name:'Việc, "A"\nDòng mới',team:'Nhóm A',start:'2026-12-31',duration:2,actual:0,people:3};
assert.equal(C.date(C.finish(t)),'2027-01-01');assert.equal(C.status(t,'2026-12-30'),'future');assert.equal(C.status(t,'2026-12-31'),'waiting');assert.equal(C.status(t,'2027-01-01'),'waiting');assert.equal(C.status(t,'2027-01-02'),'late');assert.equal(C.status({...t,actual:100},'2027-01-02'),'done');assert.equal(C.status({...t,actual:1},'2026-12-31'),'active');
assert.equal(C.date(C.day('2024-02-29')+1),'2024-03-01');assert.throws(()=>C.day('2025-02-29'));for(const patch of [{duration:0},{actual:101},{people:-1},{duration:1.5},{name:''},{team:''}])assert.throws(()=>C.task({...t,...patch}));assert.throws(()=>C.validate([t,t]));
const b={...t,id:'b',people:null,actual:99};assert.deepEqual(C.fromCSV(C.toCSV([t,b])),[t,b]);
assert.throws(()=>C.fromCSV('id,name,start,duration,team,actual,people\na,"broken'));assert.throws(()=>C.fromCSV('id,name,start,duration,team,actual,people\na,x,2026-01-01,1,t,0,0\na,x,2026-01-01,1,t,0,0'));
const a=C.day(t.start);assert.deepEqual(C.workload([t,b],a-1,a+2)[0].days,[{tasks:0,people:0,unknown:0},{tasks:2,people:3,unknown:1},{tasks:2,people:3,unknown:1},{tasks:0,people:0,unknown:0}]);
const dangerous={...t,name:'=2+3',team:"'@literal"};assert.deepEqual(C.fromCSV(C.toCSV([dangerous])),[dangerous]);assert.match(C.toCSV([dangerous]),/'=2\+3/);
console.log('Core tests passed: dates, statuses, validation, CSV, workload');
assert.throws(()=>C.day('1899-12-31'));assert.throws(()=>C.day('2100-01-01'));assert.throws(()=>C.task({...t,start:'2099-12-31',duration:2}));assert.equal(C.finish(C.task({...t,start:'2099-12-31',duration:1})),C.MAX);
console.log('Date boundaries passed');

for(const v of [' ','0x10','1e2',true,[],{},'1.0','-0'])assert.throws(()=>C.task({...t,actual:v}));
for(const field of ['id','name','team'])for(const v of [{},true,42])assert.throws(()=>C.task({...t,[field]:v}));
assert.throws(()=>C.task({...t,start:['2026-12-31']}));
assert.throws(()=>C.fromCSV('"id,name,start,duration,team,actual,people"\na,x,2026-01-01,1,t,0,0'));
for(const name of ['＝1+1','＋2','－2','＠SUM',"'＝literal"]){const x={...t,name};assert.deepEqual(C.fromCSV(C.toCSV([x])),[x]);assert.ok(C.toCSV([x]).includes("'"+name));}
console.log('Strict numeric, display-text, headers and Unicode formula-prefix regressions passed');
