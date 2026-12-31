const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const os=require("node:os");
const {spawnSync}=require("node:child_process");
const L=require("../src/ledger-core.js");
const header="reference,amount,date\n";
const mapping={key:"reference",amount:"amount",date:"date"};
const run=(a,b,opts={})=>L.reconcileFiles({left:L.parseCSV(a,opts.leftDelimiter||"comma"),right:L.parseCSV(b,opts.rightDelimiter||"comma"),mappingLeft:opts.mappingLeft||mapping,mappingRight:opts.mappingRight||mapping,...opts});
const oracle=process.env.LEDGER_CLI || path.resolve(__dirname,"oracle/ledger_lens.py");

function compareOracle(a,b,opts={}){
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),"ledger-web-"));
  try {
    const left=path.join(temp,"left.csv"),right=path.join(temp,"right.csv");fs.writeFileSync(left,a);fs.writeFileSync(right,b);
    const args=[oracle,left,right,"--scale",String(opts.scale??2),"--date-window",String(opts.dateWindow??0)];
    if(opts.includeKeys)args.push("--include-keys");
    if(opts.leftDelimiter)args.push("--left-delimiter",opts.leftDelimiter);
    if(opts.rightDelimiter)args.push("--right-delimiter",opts.rightDelimiter);
    if(opts.mappingLeft)for(const k of ["key","amount","date"])args.push("--left-"+k,opts.mappingLeft[k]);
    if(opts.mappingRight)for(const k of ["key","amount","date"])args.push("--right-"+k,opts.mappingRight[k]);
    const expected=spawnSync("python",args,{encoding:"utf-8"});
    assert.ok([0,1,2].includes(expected.status),expected.stderr);
    const python=JSON.parse(expected.stdout),actual=run(a,b,opts);
    assert.deepEqual(actual,python);
  }finally{fs.rmSync(temp,{recursive:true,force:true});}
}

test("included realistic sample agrees with checked Python report and actual CLI",()=>{
  const a=fs.readFileSync(path.resolve(__dirname,"../examples/book.csv"),"utf-8");
  const b=fs.readFileSync(path.resolve(__dirname,"../examples/bank.csv"),"utf-8");
  const x=run(a,b),expected=JSON.parse(fs.readFileSync(path.resolve(__dirname,"../examples/report.json"),"utf-8"));
  assert.deepEqual(x,expected);compareOracle(a,b);
});
test("parser handles BOM, tabs, embedded comma and escaped quotes; preserves quoted newlines",()=>{
  assert.deepEqual(L.parseCSV("\ufeffreference,amount,date,desc\r\nA,1,2026-01-01,\"one,\"\"two\"\"\r\nthree\"\r\n"),[["reference","amount","date","desc"],["A","1","2026-01-01",'one,"two"\r\nthree']]);
  assert.deepEqual(L.parseCSV("a\tb\n1\t2","tab"),[["a","b"],["1","2"]]);
  assert.deepEqual(L.parseCSV("a,b\n\n\"\",\n"),[["a","b"],[],["",""]]);
  const raw=header.replace("\n",",memo\n")+'A,2.00,2026-01-02,"hello, \"\"world\"\"\nmore"\n';
  compareOracle(raw,raw);
});
test("malformed CSV and invalid UTF-8 are rejected",()=>{
  for(const value of ['a,b\n"unclosed,b','a,b\n"ok"x,b','a,b\nabc"def,x']){
    assert.throws(()=>L.parseCSV(value),{code:"malformed_csv"});
  }
  assert.throws(()=>L.decodeUTF8(Uint8Array.from([0xff])),{code:"invalid_utf8"});
  assert.equal(L.decodeUTF8(Uint8Array.from([239,187,191,65])),"\ufeffA");
  assert.deepEqual(L.parseCSV(L.decodeUTF8(Uint8Array.from([239,187,191,65]))),[["A"]]);
  assert.deepEqual(L.parseCSV("\ufeff\ufeffreference,amount,date"),[["\ufeffreference","amount","date"]]);
});
test("BigInt exactness and scale 0–6 with large and signed values",()=>{
  assert.equal(L.integerUnits("999999999999999999.123456",6),999999999999999999123456n);
  assert.equal(L.integerUnits("-12.01",2),-1201n);
  assert.equal(L.integerUnits("+123",0),123n);
  assert.equal(L.formatMinor("999999999999999999123456",6,"en-US"),"999,999,999,999,999,999.123456");
  assert.throws(()=>L.integerUnits("1.0",0),{code:"excess_decimal_places"});
  for(const val of ["NaN","1e3","1,000","1.","+","--5","1234567890123456789"]){assert.throws(()=>L.integerUnits(val,2),{code:"invalid_amount"});}
  const a=header+"K,999999999999999999.123456,2026-01-01\nM,-999999999999999999.123455,2026-01-01\n";
  const b=header+"K,999999999999999999.123455,2026-01-01\nM,-999999999999999999.123455,2026-01-01\n";
  compareOracle(a,b,{scale:6});
});
test("dates use Gregorian validity and UTC calendar days, including years 0001-0099",()=>{
  assert.equal(L.civilDay("2024-03-01")-L.civilDay("2024-02-29"),1);
  assert.equal(L.civilDay("0001-01-02")-L.civilDay("0001-01-01"),1);
  for(const val of ["2026-02-29","2026-04-31","0000-01-01","2026-00-02","2026-12-32","2026-1-01"]){
    assert.throws(()=>L.civilDay(val),{code:"invalid_date"});
  }
  compareOracle(header+"A,1,0001-01-01\n",header+"A,1,0001-01-02\n",{dateWindow:1});
});
test("zero balance gap does not hide duplicate ambiguity, missing or date mismatch",()=>{
  const a=header+"A,1,2026-01-01\nA,2,2026-01-01\nB,5,2026-01-01\nC,0,2026-01-03\n";
  const b=header+"A,3,2026-01-01\nD,5,2026-01-01\nC,0,2026-01-01\n";
  const x=run(a,b);assert.equal(x.status,"review");assert.equal(x.summary.gap_minor_units,"0");assert.equal(x.summary.group_counts.ambiguous_duplicate,1);
  assert.equal(x.summary.group_counts.date_mismatch,1);compareOracle(a,b);
});
test("date window, explicit mapping and semicolon CSV",()=>{
  const a="\ufeffMã;Tiền;Ngày\nA;100000000000000000;2026-01-01\n";
  const b=header+"A,100000000000000000,2026-01-02\n";
  compareOracle(a,b,{scale:0,dateWindow:1,leftDelimiter:"semicolon",mappingLeft:{key:"Mã",amount:"Tiền",date:"Ngày"}});
  assert.equal(run(a,b,{scale:0,dateWindow:0,leftDelimiter:"semicolon",mappingLeft:{key:"Mã",amount:"Tiền",date:"Ngày"}}).groups[0].status,"date_mismatch");
});
test("preserve codepoint ordering, leading zero, case, Python-compatible trimming",()=>{
  const a=header+"\u0085a\u0085,1,2026-01-01\n001,1,2026-01-01\n𐐷,1,2026-01-01\n😀,1,2026-01-01\n\uE000,1,2026-01-01\n";
  const b=header+"A,1,2026-01-01\n1,1,2026-01-01\n𐐷,1,2026-01-01\n😀,1,2026-01-01\n\uE000,1,2026-01-01\n";
  compareOracle(a,b,{includeKeys:true});
  assert.equal(run(a,b).summary.group_counts.matched,3);
});
test("raw keys are absent by default; optional formula-like key stays JSON text, never executable",()=>{
  const raw=header+'=SENSITIVE,2,2026-01-01\n<img src=x>,1,2026-01-01\n';
  assert.ok(!JSON.stringify(run(raw,raw)).includes("SENSITIVE"));
  const explicit=run(raw,raw,{includeKeys:true});
  assert.equal(explicit.groups[1].key,"=SENSITIVE");
  compareOracle(raw,raw,{includeKeys:true});
});
test("invalid rows prevent any partial balance claim",()=>{
  const raw=header+"A,3.001,2026-01-01\nB,1,2026-02-30\n\tK,1,2026-01-01\nBAD,1\n";
  const good=header+"A,1,2026-01-01\n";
  const actual=run(raw,good);
  assert.equal(actual.status,"invalid");assert.ok(!("summary" in actual));
  assert.deepEqual(actual.errors.map(x=>x.code),["excess_decimal_places","invalid_date","invalid_key","column_count_mismatch"]);
  compareOracle(raw,good);
});
test("headers and mapping fail closed; no records rejected",()=>{
  for(const [csv,reason] of [[header,"input_has_no_records"],["reference,reference,date\nA,1,2026-01-01\n","duplicate_header"],["reference,amount,x\nA,1,2026-01-01\n","missing_required_column"]]){
    assert.equal(run(csv,header+"A,1,2026-01-01\n").errors[0].code,reason);
  }
  assert.equal(run(header+"A,1,2026-01-01\n",header+"A,1,2026-01-01\n",{mappingLeft:{key:"reference",amount:"reference",date:"date"}}).errors[0].code,"invalid_mapping");
});
test("row, column, field and input byte limits reject oversized data",()=>{
  assert.throws(()=>L.parseCSV("a\n"+"a\n".repeat(100001)),{code:"input_exceeds_100000_records"});
  assert.throws(()=>L.parseCSV(Array(501).fill("a").join(",")),{code:"column_limit_exceeded"});
  assert.throws(()=>L.parseCSV("h\n"+"a".repeat(1000001)),{code:"field_exceeds_limit"});
  assert.throws(()=>L.decodeUTF8(new Uint8Array(L.LIMITS.maxBytes+1)),{code:"input_exceeds_16_mib"});
});
test("twelve seeded independent differential fixture sets agree with Python CLI",()=>{
  let seed=8;const rnd=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed;};
  for(let n=0;n<12;n++){
    const data=()=>{
      let raw=header;
      for(let i=0;i<45;i++){
        const key="K"+(rnd()%40),amount=String(BigInt(rnd()%20000)-10000n),day=String(1+rnd()%28).padStart(2,"0");
        raw+=key+","+amount+",2026-12-"+day+"\n";
      }
      return raw;
    };
    compareOracle(data(),data(),{scale:0,dateWindow:n%5,includeKeys:n%2===0});
  }
});

test("standalone build includes only hash-approved inline scripts and style, with no remote resources",()=>{
  const html=fs.readFileSync(path.resolve(__dirname,"../index.html"),"utf-8");
  const crypto=require("node:crypto");
  const policy=html.match(/http-equiv="Content-Security-Policy" content="([^"]+)"/)?.[1];
  assert.ok(policy.includes("connect-src 'none'")&&policy.includes("default-src 'none'"));
  assert.equal(/(?:src|href)\s*=\s*["'](?:https?:|\/\/)/i.test(html),false);
  assert.equal(/<script[^>]+src=/i.test(html),false);
  const chunks=[...html.matchAll(/<(?:script|style)>([\s\S]*?)<\/(?:script|style)>/g)].map(m=>m[1]);
  assert.equal(chunks.length,3);
  for(const chunk of chunks)assert.ok(policy.includes("'sha256-"+crypto.createHash("sha256").update(chunk).digest("base64")+"'"));
  assert.equal(policy.includes("'unsafe-inline'"),false);
});

test("bundled Vietnamese font data matches licensed local WOFFs; no remote font or heading fallback policy",()=>{
  const html=fs.readFileSync(path.resolve(__dirname,"../index.html"),"utf-8");
  const policy=html.match(/http-equiv="Content-Security-Policy" content="([^"]+)"/)?.[1];
  assert.equal(policy.split("; ").find(s=>s.startsWith("font-src ")),"font-src data:");
  const css=html.match(/<style>([\s\S]*?)<\/style>/)[1];
  const embedded=[...css.matchAll(/font-weight:(400|600|700);font-display:swap;src:url\(data:font\/woff;base64,([A-Za-z0-9+/=]+)\)/g)];
  assert.deepEqual(embedded.map(m=>Number(m[1])),[400,600,700]);
  const names={400:"Regular",600:"SemiBold",700:"Bold"};
  for (const m of embedded) {
    const local=fs.readFileSync(path.resolve(__dirname,"../src/fonts/BeVietnamPro-"+names[m[1]]+".woff"));
    assert.equal(local.subarray(0,4).toString(),"wOFF");
    assert.deepEqual(Buffer.from(m[2],"base64"),local);
  }
  assert.match(fs.readFileSync(path.resolve(__dirname,"../src/fonts/BeVietnamPro-OFL.txt"),"utf-8"),/SIL Open Font License, Version 1.1/i);
  assert.equal(/url\(\s*["']?(?:https?:|\/\/)/i.test(css),false);
  assert.match(css,/h1\{font-family:"Be Vietnam Pro",Arial,sans-serif;font-weight:700;line-height:1\.12;letter-spacing:0;/);
  assert.match(css,/\.section-head h2,\.guide h2\{[^}]*font-family:"Be Vietnam Pro",Arial,sans-serif;[^}]*letter-spacing:0;/);
  assert.equal(/Georgia|Times New Roman/i.test(css),false);
});
