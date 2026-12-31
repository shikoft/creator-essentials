const L=require("../src/ledger-core"),{performance}=require("node:perf_hooks");
const header="reference,amount,date\n";
let a=header,b=header;
for(let i=0;i<50000;i++){
  const key="K"+String(i).padStart(6,"0");
  a+=key+",10000,2026-12-31\n";
  b+=key+","+(i%100===0?10001:10000)+",2026-12-31\n";
}
const mapping={key:"reference",amount:"amount",date:"date"};
const start=performance.now();
const report=L.reconcileFiles({left:L.parseCSV(a),right:L.parseCSV(b),mappingLeft:mapping,mappingRight:mapping,scale:0});
console.log(JSON.stringify({elapsed_ms:performance.now()-start,records:report.records,summary:report.summary,engine:process.version},null,2));
if(report.summary.gap_minor_units!=="-500"||report.summary.group_counts.amount_mismatch!==500||report.summary.group_counts.matched!==49500||!report.summary.conservation_verified)process.exit(1);
