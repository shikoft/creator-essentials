(function(){
  "use strict";
  const L=globalThis.LedgerLens, el=id=>document.getElementById(id);
  const DEMO=/*__DEMO__*/null;
  const sides={left:{file:null,name:"",text:null,rows:null,generation:0},right:{file:null,name:"",text:null,rows:null,generation:0}};
  const DEFAULT_MAP={key:"reference",amount:"amount",date:"date"};
  const PAGE_SIZE=25;
  let report=null,page=0,filtered=[],demoActive=false;
  const NAMES={matched:"Khớp chính xác",amount_mismatch:"Sai số tiền",date_mismatch:"Sai ngày",amount_and_date_mismatch:"Sai tiền và ngày",left_only:"Chỉ có ở A",right_only:"Chỉ có ở B",ambiguous_duplicate:"Mã trùng — cần xem"};
  const ORDER=["ambiguous_duplicate","left_only","right_only","amount_and_date_mismatch","amount_mismatch","date_mismatch","matched"];
  const ERRORS={
    input_exceeds_16_mib:"File vượt quá 16 MiB.",invalid_utf8:"File không phải UTF-8 hợp lệ. Xuất lại CSV dưới dạng UTF-8.",
    invalid_delimiter_or_input:"Dấu phân tách hoặc dữ liệu đầu vào không hợp lệ.",malformed_csv:"CSV sai cú pháp dấu ngoặc kép hoặc cột.",
    field_exceeds_limit:"Ô vượt quá giới hạn 1 triệu ký tự.",column_limit_exceeded:"Vượt quá 500 cột.",input_exceeds_100000_records:"Vượt quá 100.000 bản ghi.",
    invalid_header:"Hàng tiêu đề bị trống hoặc không hợp lệ.",duplicate_header:"Tên cột bị trùng. Đổi tên để mỗi cột duy nhất.",
    invalid_mapping:"Phải chọn 3 cột khác nhau.",missing_required_column:"Thiếu cột đã ánh xạ.",input_has_no_records:"File chưa có bản ghi dữ liệu.",
    column_count_mismatch:"Số ô khác số cột tiêu đề.",invalid_key:"Mã giao dịch trống hoặc chứa ký tự điều khiển.",
    invalid_amount:"Số tiền sai định dạng: dùng số thập phân có dấu, không có ký hiệu tiền hoặc phân cách hàng nghìn.",
    excess_decimal_places:"Số chữ số thập phân nhiều hơn cấu hình.",invalid_date:"Ngày không hợp lệ; dùng YYYY-MM-DD.",
    invalid_scale:"Cấu hình số lẻ phải là số nguyên từ 0 đến 6.",invalid_date_window:"Giới hạn lệch ngày phải là số nguyên 0–366.",
    cannot_read_input:"Trình duyệt không thể đọc file.",internal_error:"Không thể hoàn tất đối soát. Không có kết quả đáng tin cậy."
  };
  const titleFor=s=>s==="left"?"A":"B";
  const knownError=e=>ERRORS[e?.code]||ERRORS.internal_error;
  const fmt=(v,scale=report?.scale??2)=>L.formatMinor(v,scale,"vi-VN");
  const count=v=>new Intl.NumberFormat("vi-VN").format(v);
  function text(id,value){el(id).textContent=String(value);}
  function show(id,visible){el(id).hidden=!visible;}
  function clearErrors(side){text(side+"-error","");show(side+"-error",false);}
  function setSideError(side,e){
    const rec=Number.isInteger(e?.record)?" Bản ghi "+e.record+".":"";
    text(side+"-error",knownError(e)+rec);show(side+"-error",true);
  }
  function clearReport(){
    report=null;filtered=[];page=0;show("results",false);show("run-error",false);
    el("detail-body").replaceChildren();el("contributions").replaceChildren();el("error-list").replaceChildren();
  }
  function mapping(side){return Object.fromEntries(["key","amount","date"].map(k=>[k,el(side+"-"+k).value]));}
  function validMapping(side){
    const values=Object.values(mapping(side));
    return !!sides[side].rows&&values.every(Boolean)&&new Set(values).size===3;
  }
  function dayWindow(){
    const raw=el("date-window").value;
    return raw!==""?Number(raw):NaN;
  }
  function likelySameFile(){
    const a=sides.left,b=sides.right;
    return !!(a.file&&b.file&&a.text!==null&&a.text===b.text&&a.file.name===b.file.name&&
      a.file.size===b.file.size&&a.file.lastModified===b.file.lastModified);
  }
  function syncRun(){
    const valid=validMapping("left")&&validMapping("right")&&Number.isInteger(dayWindow())&&dayWindow()>=0&&dayWindow()<=366;
    el("run").disabled=!valid||likelySameFile();
    if(!validMapping("left")||!validMapping("right")) text("run-note","Chọn đủ hai bảng và 3 cột khác nhau mỗi bảng.");
    else if(!valid) text("run-note","Nhập giới hạn lệch ngày hợp lệ từ 0 đến 366.");
    else if(likelySameFile()) text("run-note","Hai file có cùng tên, thời gian sửa và nội dung. Chọn hai bản xuất khác nhau; nếu là hai bản xuất độc lập, đổi tên một file để phân biệt.");
    else text("run-note","Sẵn sàng đối soát cục bộ. Không thay đổi file gốc.");
  }
  function option(value,label=value){
    const node=document.createElement("option");
    node.value=value;node.textContent=label;return node;
  }
  function resetMaps(side,header=[]){
    const old=mapping(side);
    for(const k of ["key","amount","date"]){
      const select=el(side+"-"+k);
      select.replaceChildren(option("","Chọn cột"));
      for(const col of header) select.append(option(col));
      select.value=header.includes(old[k])?old[k]:header.includes(DEFAULT_MAP[k])?DEFAULT_MAP[k]:"";
    }
    el(side+"-mapping").disabled=header.length===0;
  }
  function parseSide(side){
    const state=sides[side];
    state.rows=null;clearErrors(side);clearReport();
    if(state.text===null) {resetMaps(side);syncRun();return false;}
    try {
      const rows=L.parseCSV(state.text,el(side+"-delimiter").value), header=L.columns(rows);
      if(rows.length<2) throw new L.InputError("input_has_no_records");
      state.rows=rows;
      resetMaps(side,header);
      text(side+"-note",state.name+" · "+count(rows.length-1)+" bản ghi · "+count(header.length)+" cột");
      syncRun();return true;
    } catch(e){
      resetMaps(side);setSideError(side,e);
      text(side+"-note",state.name+" · Cần kiểm tra CSV.");
      syncRun();return false;
    }
  }
  async function loadFile(side,file){
    if(demoActive){
      // Never silently compare a real upload with the other synthetic demo input.
      const other=side==="left"?"right":"left", previous=sides[other];
      previous.file=null;previous.name="";previous.rows=null;previous.text=null;previous.generation++;
      el(other+"-file").value="";resetMaps(other);clearErrors(other);
      text(other+"-note","Chưa chọn file. Tối đa 16 MiB.");
    }
    demoActive=false;
    const state=sides[side],generation=++state.generation;
    state.file=file||null;state.name=file?.name||"";state.text=null;state.rows=null;
    clearErrors(side);clearReport();resetMaps(side);syncRun();
    if(!file){text(side+"-note","Chưa chọn file. Tối đa 16 MiB.");return;}
    text(side+"-note","Đang đọc file cục bộ…");
    try {
      if(file.size>L.LIMITS.maxBytes) throw new L.InputError("input_exceeds_16_mib");
      const buffer=await file.arrayBuffer();
      if(generation!==state.generation)return;
      state.text=L.decodeUTF8(buffer);
      parseSide(side);
    }catch(e){
      if(generation!==state.generation)return;
      setSideError(side,e instanceof L.InputError?e:new L.InputError("cannot_read_input"));
      text(side+"-note",file.name+" · Không đọc được.");syncRun();
    }
  }
  function resetAll(){
    demoActive=false;clearReport();
    for(const side of ["left","right"]){
      const state=sides[side];state.file=null;state.name="";state.rows=null;state.text=null;state.generation++;
      el(side+"-file").value="";el(side+"-delimiter").value="comma";resetMaps(side);clearErrors(side);
      text(side+"-note","Chưa chọn file. Tối đa 16 MiB.");
    }
    el("scale").value="2";el("date-window").value="0";el("include-keys").checked=false;
    syncRun();
  }
  function loadDemo(){
    resetAll();demoActive=true;
    for(const side of ["left","right"]){
      const state=sides[side];state.name=side==="left"?"book.csv (dữ liệu mẫu)":"bank.csv (dữ liệu mẫu)";
      state.text=DEMO[side];parseSide(side);
    }
    run(true);
  }
  function run(focus=true){
    clearReport();syncRun();
    if(el("run").disabled)return;
    try {
      report=L.reconcileFiles({left:sides.left.rows,right:sides.right.rows,mappingLeft:mapping("left"),mappingRight:mapping("right"),
        scale:Number(el("scale").value),dateWindow:dayWindow(),includeKeys:el("include-keys").checked});
      renderReport();
      if(focus) {el("results").focus({preventScroll:true});el("results").scrollIntoView({block:"start"});}
    } catch(e) {
      report=null;text("run-error",knownError(e));show("run-error",true);
    }
  }

  function renderReport(){
    show("results",true);
    const mode=report.status;
    const banner=el("summary-status");
    banner.className="status-banner "+mode;
    const prefix=demoActive?"Dữ liệu mẫu · ":"";
    show("invalid-panel",mode==="invalid");show("valid-panel",mode!=="invalid");
    if(mode==="invalid"){
      text("summary-icon","!");text("status-title",prefix+"Đầu vào không hợp lệ");
      text("status-copy","Chưa có phép tính tổng đáng tin cậy. Sửa các vấn đề trước khi chạy lại.");
      const list=el("error-list");list.replaceChildren();
      for(const issue of report.errors.slice(0,100)){
        const li=document.createElement("li");
        li.textContent="Bảng "+titleFor(issue.side)+(issue.record?" · Bản ghi "+issue.record:"")+" — "+(ERRORS[issue.code]||issue.code);
        list.append(li);
      }
      text("error-more",report.errors.length>100?"Hiển thị 100 / "+count(report.errors.length)+" vấn đề. Tải JSON để xem toàn bộ.":"Tổng cộng "+count(report.errors.length)+" vấn đề.");
      return;
    }
    if(mode==="clean"){
      text("summary-icon","✓");text("status-title",prefix+"Tất cả nhóm khớp theo quy tắc");
      text("status-copy","Các cột và giới hạn ngày đã chọn cho kết quả khớp. Vẫn cần xác thực nghiệp vụ trước khi ghi nhận chính thức.");
    } else {
      text("summary-icon","!");text("status-title",prefix+"Có nhóm cần kiểm tra");
      text("status-copy","Đối soát xác định được chênh lệch, nhưng chưa thể coi mọi giao dịch đã được xác nhận.");
    }
    const s=report.summary, review=report.groups.length-(s.group_counts.matched||0);
    text("left-total",fmt(s.left_total_minor_units));text("right-total",fmt(s.right_total_minor_units));text("gap-total",fmt(s.gap_minor_units));
    text("left-count",count(report.records.left)+" bản ghi");text("right-count",count(report.records.right)+" bản ghi");
    text("review-count",count(review));text("group-count",count(report.groups.length)+" nhóm tổng cộng");
    text("conservation",s.conservation_verified?"ĐÃ KIỂM TỔNG":"CHƯA KIỂM TỔNG");
    renderContributions();
    const filter=el("filter");
    filter.replaceChildren(option("review","Cần kiểm tra"),option("all","Tất cả"));
    for(const key of ORDER) if(s.group_counts[key])filter.append(option(key,NAMES[key]+" ("+count(s.group_counts[key])+")"));
    filter.value=review?"review":"all";applyFilter();
  }
  function span(className,value){const node=document.createElement("span");node.className=className;node.textContent=String(value);return node;}
  function renderContributions(){
    const panel=el("contributions");panel.replaceChildren();
    const summary=report.summary;
    const values=Object.values(summary.gap_contributions_minor_units).map(BigInt).map(n=>n<0n?-n:n);
    const max=values.reduce((a,b)=>a>b?a:b,0n);
    for(const key of ORDER){
      if(!summary.group_counts[key])continue;
      const value=BigInt(summary.gap_contributions_minor_units[key]),mag=value<0n?-value:value;
      const row=document.createElement("div");row.className="contribution";
      const name=span("contribution-name",NAMES[key]),small=document.createElement("small");
      small.textContent=count(summary.group_counts[key])+" nhóm";name.append(small);
      const progress=document.createElement("progress");progress.className="track"+(value<0n?" negative":"");
      progress.max=1000;progress.value=max?Number(mag*1000n/max):0;progress.setAttribute("aria-hidden","true");
      row.append(name,progress,span("contribution-value",fmt(String(value))));panel.append(row);
    }
  }
  function applyFilter(){
    const value=el("filter").value;
    filtered=report.groups.map((group,index)=>({group,index})).filter(({group})=>value==="all"||(value==="review"?group.status!=="matched":group.status===value));
    // Preserve original deterministic sorted group order and logical references.
    page=0;renderPage();
  }
  function rowList(arr,cap=8){
    if(!arr.length)return "—";
    return arr.slice(0,cap).join(", ")+(arr.length>cap?" … ("+count(arr.length)+" bản ghi)":"");
  }
  function makeCell(tr,value,className){
    const td=document.createElement("td");if(className)td.className=className;
    if(value instanceof Node)td.append(value);else td.textContent=String(value);tr.append(td);return td;
  }
  function makeDetail(tr,group,index,btn){
    const id="group-detail-"+index, old=el(id);
    if(old){old.remove();btn.setAttribute("aria-expanded","false");btn.removeAttribute("aria-controls");btn.textContent="Mở";return;}
    const detail=document.createElement("tr");detail.id=id;detail.className="detail-expanded";
    const td=document.createElement("td");td.colSpan=6;
    const dl=document.createElement("dl");
    const fields=[
      ["Bản ghi A",rowList(group.left_records,40)],
      ["Bản ghi B",rowList(group.right_records,40)],
      ["Độ lệch ngày A − B",Object.hasOwn(group,"date_delta_days")?group.date_delta_days+" ngày":"Không thể xác định duy nhất"],
      ["Mã giao dịch",report.raw_keys_in_report?group.key:"Đã ẩn theo mặc định"]
    ];
    if(group.left_records.length>40||group.right_records.length>40)fields.push(["Chi tiết đầy đủ","Danh sách dài được giới hạn trong giao diện. Tải JSON để xem mọi bản ghi."]);
    for(const [label,value] of fields){
      const dt=document.createElement("dt"),dd=document.createElement("dd");
      dt.textContent=label;dd.textContent=String(value);dl.append(dt,dd);
    }
    td.append(dl);detail.append(td);tr.after(detail);btn.setAttribute("aria-expanded","true");btn.setAttribute("aria-controls",id);btn.textContent="Đóng";
  }
  function renderPage(){
    const body=el("detail-body");body.replaceChildren();
    const start=page*PAGE_SIZE,end=Math.min(start+PAGE_SIZE,filtered.length);
    if(!filtered.length){const tr=document.createElement("tr"),td=makeCell(tr,"Không có nhóm phù hợp bộ lọc.");td.colSpan=6;body.append(tr);}
    for(const {group,index} of filtered.slice(start,end)){
      const tr=document.createElement("tr");
      makeCell(tr,span("badge "+(group.status==="matched"?"matched":""),NAMES[group.status]));
      makeCell(tr,rowList(group.left_records)+" / "+rowList(group.right_records),"records");
      makeCell(tr,fmt(group.left_minor_units),"numeric");
      makeCell(tr,fmt(group.right_minor_units),"numeric");
      makeCell(tr,fmt(group.delta_minor_units),"numeric");
      const btn=document.createElement("button");btn.type="button";btn.className="detail-btn";btn.textContent="Mở";
      btn.setAttribute("aria-label","Mở chi tiết nhóm "+(index+1));
      btn.setAttribute("aria-expanded","false");
      btn.addEventListener("click",()=>{makeDetail(tr,group,index,btn);btn.setAttribute("aria-label",(btn.getAttribute("aria-expanded")==="true"?"Đóng":"Mở")+" chi tiết nhóm "+(index+1));});
      makeCell(tr,btn);body.append(tr);
    }
    text("page-summary",filtered.length?count(start+1)+"–"+count(end)+" / "+count(filtered.length)+" nhóm":"0 nhóm");
    el("previous").disabled=page===0;el("next").disabled=end===filtered.length;
  }
  function download(){
    if(!report)return;
    const blob=new Blob([JSON.stringify(report,null,2)+"\n"],{type:"application/json;charset=utf-8"});
    const url=URL.createObjectURL(blob),anchor=document.createElement("a");
    anchor.href=url;anchor.download="ledger-lens-report.json";document.body.append(anchor);anchor.click();anchor.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  for(const side of ["left","right"]){
    el(side+"-file").addEventListener("change",e=>{
      const selected=e.target.files[0];
      // Clear the chooser after capturing its File: Chrome otherwise suppresses
      // change when the user chooses the same path after editing its contents.
      e.target.value="";
      if(selected)loadFile(side,selected);
    });
    el(side+"-delimiter").addEventListener("change",()=>{parseSide(side);});
    for(const k of ["key","amount","date"])el(side+"-"+k).addEventListener("change",()=>{clearReport();syncRun();});
  }
  for(const id of ["scale","date-window","include-keys"])el(id).addEventListener("input",()=>{clearReport();syncRun();});
  el("demo").addEventListener("click",loadDemo);el("reset").addEventListener("click",resetAll);
  el("run").addEventListener("click",()=>run(true));el("filter").addEventListener("change",applyFilter);
  el("previous").addEventListener("click",()=>{if(page>0){page--;renderPage();}});
  el("next").addEventListener("click",()=>{if((page+1)*PAGE_SIZE<filtered.length){page++;renderPage();}});
  el("download").addEventListener("click",download);
  resetAll();
}());
