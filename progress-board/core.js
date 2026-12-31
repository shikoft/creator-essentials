(function(root){
'use strict';
const DAY=86400000, MIN=Date.parse('1900-01-01T00:00:00Z')/86400000, MAX=Date.parse('2099-12-31T00:00:00Z')/86400000;
const STATUS={future:'Chưa đến hạn',waiting:'Chưa bắt đầu',active:'Đang làm',late:'Quá hạn',done:'Hoàn thành'};
function day(s){ if(!/^\d{4}-\d{2}-\d{2}$/.test(s)) throw Error('Ngày phải có dạng YYYY-MM-DD'); const n=Date.parse(s+'T00:00:00Z'); if(!Number.isFinite(n)||new Date(n).toISOString().slice(0,10)!==s)throw Error('Ngày không hợp lệ: '+s);if(n/DAY<MIN||n/DAY>MAX)throw Error('Ngày phải nằm trong 1900–2099');return n/DAY; }
const date=n=>new Date(n*DAY).toISOString().slice(0,10);
function localToday(d=new Date()){return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');}
function integer(x,min,max,label){if(x===''||x===null||x===undefined||!Number.isInteger(Number(x))||Number(x)<min||Number(x)>max)throw Error(label+' phải là số nguyên '+min+'–'+max);return Number(x);}
function task(t){let name=String(t.name??'').trim(), team=String(t.team??'').trim(),id=String(t.id??'').trim();if(!name||name.length>150)throw Error('Tên công việc dài 1–150 ký tự');if(!team||team.length>80)throw Error('Tên nhóm dài 1–80 ký tự');if(!id||id.length>100)throw Error('ID không hợp lệ');const startDay=day(t.start),duration=integer(t.duration,1,365,'Số ngày');if(startDay+duration-1>MAX)throw Error('Ngày kết thúc không được sau 31/12/2099');
return {id,name,team,start:t.start,duration,actual:integer(t.actual,0,100,'Tiến độ'),people:t.people===''||t.people==null?null:integer(t.people,0,999,'Nhân lực')};}
function validate(rows){if(!Array.isArray(rows)||rows.length>500)throw Error('Tối đa 500 công việc');const ids=new Set();return rows.map(t=>{const v=task(t);if(ids.has(v.id))throw Error('ID bị trùng: '+v.id);ids.add(v.id);return v;});}
const finish=t=>day(t.start)+t.duration-1;
function status(t,asOf){const a=day(asOf),s=day(t.start);return t.actual>=100?'done':a>finish(t)?'late':a<s&&t.actual===0?'future':t.actual===0?'waiting':'active';}
function workload(tasks,first,last){const groups=new Map(),length=last-first+1;if(length<1||length>366)throw Error('Khoảng thời gian không hợp lệ');for(const t of tasks){if(!groups.has(t.team))groups.set(t.team,Array.from({length},()=>({tasks:0,people:0,unknown:0})));const days=groups.get(t.team),begin=Math.max(first,day(t.start)),end=Math.min(last,finish(t));for(let d=begin;d<=end;d++){const entry=days[d-first];entry.tasks++;entry.people+=t.people??0;entry.unknown+=t.people==null?1:0;}}return [...groups].sort(([a],[b])=>a.localeCompare(b,'vi')).map(([team,days])=>({team,days}));}
const headers=['id','name','start','duration','team','actual','people'];
function csvParse(s){s=String(s).replace(/^\uFEFF/,'');const rows=[];let row=[],field='',quoted=false,closed=false;for(let i=0;i<s.length;i++){const c=s[i];if(quoted){if(c==='"'){if(s[i+1]==='"'){field+='"';i++;}else {quoted=false;closed=true;}}else field+=c;continue;}if(closed&&c!==','&&c!=='\r'&&c!=='\n')throw Error('Ký tự sau dấu ngoặc kép không hợp lệ');if(c==='"'){if(field!==''||closed)throw Error('Dấu ngoặc kép không hợp lệ');quoted=true;}else if(c===','){row.push(field);field='';closed=false;}else if(c==='\n'||c==='\r'){if(c==='\r'&&s[i+1]==='\n')i++;row.push(field);rows.push(row);row=[];field='';closed=false;}else field+=c;}if(quoted)throw Error('Thiếu dấu ngoặc kép đóng');if(row.length||field!==''||closed){row.push(field);rows.push(row);}return rows;}
function fromCSV(s){if(String(s).length>2e6)throw Error('CSV quá lớn');const rows=csvParse(s);if(!rows.length||rows[0].join(',')!==headers.join(','))throw Error('Sai tiêu đề CSV. Hãy dùng file mẫu xuất từ công cụ.');return validate(rows.slice(1).filter(r=>!(r.length===1&&r[0]==='')).map((r,i)=>{if(r.length!==headers.length)throw Error('Sai số cột ở dòng '+(i+2));return Object.fromEntries(headers.map((h,j)=>[h,['id','name','team'].includes(h)?unescapeText(r[j]):r[j]]));}));}
function escapeText(s){s=String(s??'');return /^[=+\-@'\t\r\n]/.test(s)?"'"+s:s;}
function unescapeText(s){return /^'[=+\-@'\t\r\n]/.test(s)?s.slice(1):s;}
function csvCell(x){let s=String(x??'');return '"'+s.replace(/"/g,'""')+'"';}
function toCSV(tasks){return '\uFEFF'+[headers.join(','),...validate(tasks).map(t=>headers.map(h=>csvCell(['id','name','team'].includes(h)?escapeText(t[h]):t[h])).join(','))].join('\r\n');}
const api={MIN,MAX,day,date,localToday,task,validate,finish,status,workload,fromCSV,toCSV,STATUS};if(typeof module!=='undefined')module.exports=api;else root.ProgressCore=api;
})(globalThis);
