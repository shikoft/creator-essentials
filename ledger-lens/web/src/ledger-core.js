/* Ledger Lens Web — deterministic local reconciliation. MIT, Shiko Works 2026. */
(function(root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.LedgerLens = api;
}(typeof globalThis !== "undefined" ? globalThis : this, function() {
  "use strict";
  const VERSION = "1.0.1";
  const LIMITS = Object.freeze({ maxBytes: 16 * 1024 * 1024, maxRows: 100000, maxCols: 500, maxCell: 1000000 });
  const DELIMITERS = Object.freeze({ comma: ",", semicolon: ";", tab: "\t" });
  const NUM = /^[+-]?[0-9]{1,18}(?:\.[0-9]{1,6})?$/;
  const ISO = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/;
  const STRIP = /^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g;

  class InputError extends Error {
    constructor(code, record = null) {
      super(code); this.code = code; this.record = record;
    }
  }

  function fail(code, record) { throw new InputError(code, record); }
  function strip(text) { return text.replace(STRIP, ""); }
  function isControl(text) {
    return /[\u0000-\u001f\u007f]/.test(text);
  }
  function compareUnicode(a, b) {
    let i=0,j=0;
    while(i<a.length&&j<b.length) {
      const x=a.codePointAt(i),y=b.codePointAt(j);
      if(x!==y) return x-y;
      const step=x>0xffff?2:1; i+=step;j+=step;
    }
    return a.length-i-(b.length-j);
  }
  function decodeUTF8(buffer) {
    if (buffer.byteLength > LIMITS.maxBytes) fail("input_exceeds_16_mib");
    try { return new TextDecoder("utf-8", {fatal:true, ignoreBOM:true}).decode(buffer); }
    catch { fail("invalid_utf8"); }
  }

  // Strict delimited CSV: quotes start a field, following a closing quote must
  // be delimiter/newline/EOF. Quoted newlines and doubled quotes are retained.
  // A blank logical record is retained as []; only final record terminator is consumed.
  function parseCSV(text, delimiterName = "comma") {
    if (typeof text !== "string" || !Object.hasOwn(DELIMITERS,delimiterName)) fail("invalid_delimiter_or_input");
    if (new TextEncoder().encode(text).byteLength > LIMITS.maxBytes) fail("input_exceeds_16_mib");
    if (text.startsWith("\ufeff")) text = text.slice(1);
    const delimiter=DELIMITERS[delimiterName], rows=[];
    let row=[], field="", mode=0, touched=false; // start=0, unquoted=1, quoted=2, closed=3
    const record=()=>rows.length+1;
    function add(c) {
      field += c;
      if(field.length > LIMITS.maxCell) fail("field_exceeds_limit", record());
    }
    function finishField() {
      row.push(field);
      if(row.length > LIMITS.maxCols) fail("column_limit_exceeded",record());
      field=""; mode=0;
    }
    function finishRow() {
      if(touched || row.length || mode!==0) finishField();
      rows.push(row);
      if(rows.length > LIMITS.maxRows+1) fail("input_exceeds_100000_records",record()-1);
      row=[]; field=""; mode=0; touched=false;
    }
    for(let i=0;i<text.length;i++) {
      const c=text[i];
      if(mode===2) {
        if(c==='"') {
          if(text[i+1]==='"') { add('"'); i++; }
          else mode=3;
        } else add(c);
        continue;
      }
      if(c===delimiter) { finishField(); touched=true; continue; }
      if(c==="\n" || c==="\r") {
        if(c==="\r" && text[i+1]==="\n") i++;
        finishRow(); continue;
      }
      if(mode===3) fail("malformed_csv",record());
      if(c==='"') {
        if(mode!==0) fail("malformed_csv",record());
        mode=2; touched=true; continue;
      }
      mode=1; touched=true; add(c);
    }
    if(mode===2) fail("malformed_csv",record());
    if(touched || row.length || mode!==0) finishRow();
    return rows;
  }

  function columns(rows) {
    const header=rows[0];
    if(!header || !header.length || header.some(x=>!strip(x) || x!==strip(x) || x.includes("\0"))) fail("invalid_header",1);
    if(new Set(header).size!==header.length) fail("duplicate_header",1);
    return header;
  }

  function checkScale(scale) {
    if(!Number.isInteger(scale)||scale<0||scale>6) fail("invalid_scale");
  }

  function integerUnits(text, scale) {
    checkScale(scale);
    const value=strip(text);
    if(!NUM.test(value)) fail("invalid_amount");
    const sign=value.startsWith("-")?-1n:1n;
    const [whole,frac=""]=value.replace(/^[+-]/,"").split(".");
    if(frac.length>scale) fail("excess_decimal_places");
    return sign*(BigInt(whole)*10n**BigInt(scale)+BigInt(frac.padEnd(scale,"0")||"0"));
  }

  function civilDay(text) {
    const value=strip(text);
    if(!ISO.test(value)) fail("invalid_date");
    const [y,m,d]=value.split("-").map(Number);
    if(y<1) fail("invalid_date");
    const dt=new Date(0);
    dt.setUTCFullYear(y,m-1,d);
    if(dt.getUTCFullYear()!==y||dt.getUTCMonth()!==m-1||dt.getUTCDate()!==d) fail("invalid_date");
    return dt.getTime()/86400000;
  }

  function readLedger(rows, mapping, scale, side) {
    const header=columns(rows);
    if(!mapping||["key","amount","date"].some(k=>typeof mapping[k]!=="string")||
       new Set([mapping.key,mapping.amount,mapping.date]).size!==3) fail("invalid_mapping");
    if(![mapping.key,mapping.amount,mapping.date].every(c=>header.includes(c))) fail("missing_required_column");
    if(rows.length<2) fail("input_has_no_records");
    const ix=[mapping.key,mapping.amount,mapping.date].map(c=>header.indexOf(c)), data=[], errors=[];
    for(let i=1;i<rows.length;i++) {
      const record=i+1, row=rows[i];
      if(row.length!==header.length) {errors.push({side,record,code:"column_count_mismatch"});continue;}
      const [rawKey,amount,day]=ix.map(k=>row[k]), key=strip(rawKey);
      if(!key||isControl(rawKey)) {errors.push({side,record,code:"invalid_key"});continue;}
      try { data.push({key,record,amount:integerUnits(amount,scale),day:civilDay(day)}); }
      catch(e) { if(!(e instanceof InputError)) throw e; errors.push({side,record,code:e.code}); }
    }
    return {data,errors};
  }

  function sum(rows) { return rows.reduce((n,r)=>n+r.amount,0n); }
  function index(rows) {
    const m=new Map();
    for(const row of rows) {
      if(!m.has(row.key)) m.set(row.key,[]);
      m.get(row.key).push(row);
    }
    return m;
  }

  function reconcileRows(left,right,dateWindow,includeKeys=false) {
    const l=index(left),r=index(right),keys=Array.from(new Set([...l.keys(),...r.keys()]));
    // Native sort is code-point equivalent for BMP-only strings; retain explicit comparator for surrogate pairs.
    if(keys.some(k=>/[\ud800-\udfff]/.test(k))) keys.sort(compareUnicode);else keys.sort();
    const counts={}, contributions={}, groups=[];
    for(const key of keys) {
      const a=l.get(key)||[],b=r.get(key)||[];
      const la=sum(a),rb=sum(b),delta=la-rb;
      let status;
      if(a.length>1||b.length>1) status="ambiguous_duplicate";
      else if(!b.length) status="left_only";
      else if(!a.length) status="right_only";
      else {
        const amountDiff=delta!==0n, dateDiff=Math.abs(a[0].day-b[0].day)>dateWindow;
        status=amountDiff&&dateDiff?"amount_and_date_mismatch":amountDiff?"amount_mismatch":dateDiff?"date_mismatch":"matched";
      }
      counts[status]=(counts[status]||0)+1;
      contributions[status]=(contributions[status]||0n)+delta;
      const result={left_records:a.map(x=>x.record),right_records:b.map(x=>x.record),
        left_minor_units:String(la),right_minor_units:String(rb),delta_minor_units:String(delta),status};
      if(a.length===1&&b.length===1) result.date_delta_days=a[0].day-b[0].day;
      if(includeKeys) result.key=key;
      groups.push(result);
    }
    const leftTotal=sum(left),rightTotal=sum(right),gap=leftTotal-rightTotal;
    const contributionTotal=Object.values(contributions).reduce((a,b)=>a+b,0n);
    if(contributionTotal!==gap) throw new Error("internal_conservation_failure");
    const sorted=obj=>Object.fromEntries(Object.keys(obj).sort().map(k=>[k,obj[k]]));
    return {status:(counts.matched||0)===groups.length?"clean":"review",records:{left:left.length,right:right.length},groups,
      summary:{group_counts:sorted(counts),left_total_minor_units:String(leftTotal),right_total_minor_units:String(rightTotal),
        gap_minor_units:String(gap),gap_contributions_minor_units:sorted(Object.fromEntries(Object.entries(contributions).map(([k,v])=>[k,String(v)]))),
        conservation_verified:true}};
  }

  function reconcileFiles({left,right,mappingLeft,mappingRight,scale=2,dateWindow=0,includeKeys=false}) {
    checkScale(scale);
    if(!Number.isInteger(dateWindow)||dateWindow<0||dateWindow>366) fail("invalid_date_window");
    const base={tool:"Ledger Lens",version:VERSION,scale,date_window_days:dateWindow,raw_keys_in_report:!!includeKeys};
    const sides=[["left",left,mappingLeft],["right",right,mappingRight]].map(([side,rows,map])=>{
      try{return readLedger(rows,map,scale,side);}
      catch(e){if(!(e instanceof InputError)) throw e;
        return {data:[],errors:[{side,code:e.code,...(e.record===null?{}:{record:e.record})}]};}
    });
    const errors=sides.flatMap(x=>x.errors);
    return {...base,...(errors.length?{status:"invalid",errors}:reconcileRows(sides[0].data,sides[1].data,dateWindow,includeKeys))};
  }

  function formatMinor(minor,scale,language="en-US") {
    checkScale(scale);
    if(!/^-?[0-9]+$/.test(minor)) fail("invalid_minor_units");
    const value=BigInt(minor), negative=value<0n;
    const abs=(negative?-value:value).toString().padStart(scale+1,"0");
    const whole=scale?abs.slice(0,-scale):abs, fractional=scale?abs.slice(-scale):"";
    // Intl NumberFormat formats BigInt exactly. Fraction is appended without converting to Number.
    const formatted=new Intl.NumberFormat(language,{useGrouping:true,maximumFractionDigits:0}).format(BigInt(whole));
    const dec=new Intl.NumberFormat(language).formatToParts(1.1).find(x=>x.type==="decimal")?.value||".";
    return (negative?"−":"")+formatted+(scale?dec+fractional:"");
  }
  return Object.freeze({VERSION,LIMITS,DELIMITERS,InputError,decodeUTF8,parseCSV,columns,integerUnits,civilDay,readLedger,reconcileFiles,formatMinor});
}));
