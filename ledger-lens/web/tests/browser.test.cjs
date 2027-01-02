const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),os=require("node:os");
const {pathToFileURL}=require("node:url");
const {chromium}=require("playwright");
(async()=>{
  const site=path.resolve(__dirname,"..");
  const browser=await chromium.launch({...(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{}),headless:true,args:["--no-sandbox"]});
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),"ledger-ui-"));
  const context=await browser.newContext({viewport:{width:1440,height:1000},acceptDownloads:true});
  const page=await context.newPage();
  const errors=[],unsafeRequests=[];
  page.on("pageerror",error=>errors.push(error.message));
  page.on("request",req=>{if(/^https?:/i.test(req.url()))unsafeRequests.push(req.url());});
  const waitText=(sel,text)=>page.locator(sel).waitFor().then(()=>page.waitForFunction(([sel,text])=>document.querySelector(sel)?.textContent.includes(text),[sel,text]));
  try{
    await page.goto(pathToFileURL(path.join(site,"index.html")).href);
    // Force all three bundled faces to resolve on actual Vietnamese text.
    const fonts=await page.evaluate(async()=>{
      const sample="Đối soát – số tiền chính xác – tiếng Việt";
      const weights=[400,600,700];
      const loaded=await Promise.all(weights.map(w=>document.fonts.load(w+" 24px 'Be Vietnam Pro'",sample)));
      await document.fonts.ready;
      return {loaded:loaded.map((faces,i)=>faces.some(f=>f.status==="loaded"&&Number(f.weight)===weights[i])),
              root:getComputedStyle(document.documentElement).fontFamily,
              heading:getComputedStyle(document.querySelector("h1")).fontFamily,
              tracking:getComputedStyle(document.querySelector("h1")).letterSpacing};
    });
    assert.deepEqual(fonts.loaded,[true,true,true]);
    assert.match(fonts.root,/Be Vietnam Pro/);assert.match(fonts.heading,/Be Vietnam Pro/);
    // Chromium versions may serialize computed zero spacing as normal.
    assert.match(fonts.tracking,/^(?:0px|normal)$/);
    assert.match(fs.readFileSync(path.join(site,"src/style.css"),"utf8"),/h1\{[^}]*letter-spacing:0(?:;|})/);
    assert.equal(await page.locator("#run").isDisabled(),true);
    await page.screenshot({path:path.join(site,"preview-start.png"),fullPage:true});
    // Actual keyboard activation of local demo.
    await page.locator("#demo").focus();await page.keyboard.press("Enter");
    await waitText("#status-title","Có nhóm");assert.equal(await page.locator("#gap-total").textContent(),"175,00");
    assert.equal(await page.locator("#review-count").textContent(),"5");
    assert.equal(await page.locator("#detail-body tr").count(),5);
    await page.locator("#filter").selectOption("ambiguous_duplicate");
    assert.equal(await page.locator("#detail-body tr").count(),1);
    await page.locator(".detail-btn").first().focus();await page.keyboard.press("Enter");
    assert.match(await page.locator(".detail-expanded").textContent(),/Đã ẩn theo mặc định/);
    await page.locator("#filter").selectOption("all");
    assert.equal(await page.locator("#detail-body tr").count(),7);
    // Export actual JSON and compare to verified CLI result.
    const exported=page.waitForEvent("download");
    await page.locator("#download").click();
    const download=await exported;
    await download.saveAs(path.join(dir,"demo.json"));
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir,"demo.json"))),JSON.parse(fs.readFileSync(path.join(site,"examples/report.json"))));
    await page.screenshot({path:path.join(site,"preview-demo.png"),fullPage:true});
    // Use native file inputs and custom semicolon mapping, exact VND scale,
    // malicious HTML-like keys kept out of DOM HTML even when included.
    const a="Mã;Tiền;Ngày\n<img src=x onerror=alert(1)>;999999999999999999;2026-01-01\n";
    const b="reference,amount,date\n<img src=x onerror=alert(1)>,999999999999999998,2026-01-02\n";
    const ap=path.join(dir,"custom.csv"),bp=path.join(dir,"bank.csv");
    fs.writeFileSync(ap,a);fs.writeFileSync(bp,b);
    await page.locator("#left-delimiter").selectOption("semicolon");
    await page.locator("#left-file").setInputFiles(ap);await waitText("#left-note","1 bản ghi");
    assert.match(await page.locator("#right-note").textContent(),/Chưa chọn file/);assert.equal(await page.locator("#run").isDisabled(),true);
    await page.locator("#left-key").selectOption("Mã");await page.locator("#left-amount").selectOption("Tiền");await page.locator("#left-date").selectOption("Ngày");
    await page.locator("#right-file").setInputFiles(bp);await waitText("#right-note","1 bản ghi");
    await page.locator("#scale").selectOption("0");await page.locator("#date-window").fill("1");
    await page.locator("#include-keys").check();await page.locator("#run").click();
    await waitText("#status-title","Có nhóm");assert.equal(await page.locator("#gap-total").textContent(),"1");
    await page.locator(".detail-btn").first().click();
    assert.match(await page.locator(".detail-expanded").textContent(),/<img src=x onerror=alert\(1\)>/);
    assert.equal(await page.locator(".detail-expanded img").count(),0);
    assert.equal(fs.readFileSync(ap,"utf-8"),a);assert.equal(fs.readFileSync(bp,"utf-8"),b);
    // Any setting change invalidates stale displayed result.
    await page.locator("#include-keys").uncheck();assert.equal(await page.locator("#results").isHidden(),true);
    // Same physical input selected twice must never look like a reconciliation of independent exports.
    await page.locator("#reset").click();
    const twin=path.join(dir,"same.csv");fs.writeFileSync(twin,"reference,amount,date\nK,1,2026-01-01\n");
    await page.locator("#left-file").setInputFiles(twin);await waitText("#left-note","1 bản ghi");
    await page.locator("#right-file").setInputFiles(twin);await waitText("#right-note","1 bản ghi");
    assert.equal(await page.locator("#run").isDisabled(),true);
    assert.match(await page.locator("#run-note").textContent(),/Hai file có cùng tên/);
    const renamed=path.join(dir,"different-export.csv");fs.copyFileSync(twin,renamed);
    await page.locator("#right-file").setInputFiles(renamed);await page.waitForFunction(()=>!document.querySelector("#run").disabled);
    await page.locator("#run").click();await waitText("#status-title","Tất cả nhóm khớp");
    // Invalid input = explicit blocked and no partial totals.
    const bad=path.join(dir,"bad.csv");fs.writeFileSync(bad,"reference,amount,date\nA,1.001,2026-01-01\n");
    await page.locator("#reset").click();await page.locator("#left-file").setInputFiles(bad);await waitText("#left-note","1 bản ghi");
    await page.locator("#right-file").setInputFiles(bp);await waitText("#right-note","1 bản ghi");await page.locator("#run").click();
    await waitText("#status-title","không hợp lệ");
    assert.equal(await page.locator("#valid-panel").isHidden(),true);
    assert.match(await page.locator("#error-list").textContent(),/thập phân/);
    // Structural CSV syntax and UTF-8 failure are visible before reconciling.
    fs.writeFileSync(bad,'reference,amount,date\n"unclosed');
    await page.locator("#left-file").setInputFiles(bad);await waitText("#left-error","CSV sai");
    assert.equal(await page.locator("#run").isDisabled(),true);
    fs.writeFileSync(bad,Buffer.from([255]));
    await page.locator("#left-file").setInputFiles(bad);await waitText("#left-error","UTF-8");
    // Pagination with 65 review groups; no large results DOM.
    const left=path.join(dir,"left65.csv"),right=path.join(dir,"right65.csv");
    fs.writeFileSync(left,"reference,amount,date\n"+Array.from({length:65},(_,i)=>"K"+String(i).padStart(2,"0")+",1,2026-01-01\n").join(""));
    fs.writeFileSync(right,"reference,amount,date\n"+Array.from({length:65},(_,i)=>"K"+String(i).padStart(2,"0")+",2,2026-01-01\n").join(""));
    await page.locator("#reset").click();await page.locator("#left-file").setInputFiles(left);await waitText("#left-note","65 bản ghi");
    await page.locator("#right-file").setInputFiles(right);await waitText("#right-note","65 bản ghi");await page.locator("#run").click();
    assert.equal(await page.locator("#detail-body tr").count(),25);
    await page.locator("#next").click();assert.match(await page.locator("#page-summary").textContent(),/26–50/);
    await page.locator("#next").click();assert.equal(await page.locator("#detail-body tr").count(),15);assert.equal(await page.locator("#next").isDisabled(),true);
    // Responsive layout: body must not scroll sideways (table has its own scroller).
    for(const width of [390,768,1440]){
      await page.setViewportSize({width,height:844});
      const d=await page.evaluate(()=>({viewport:innerWidth,scroll:document.documentElement.scrollWidth}));
      assert.ok(d.scroll<=d.viewport+1,JSON.stringify(d));
      if(width===390){await page.locator("#demo").click();await page.screenshot({path:path.join(site,"preview-mobile.png"),fullPage:true});}
    }
    await page.locator("#reset").click();
    assert.equal(await page.locator("#results").isHidden(),true);assert.equal(await page.locator("#run").isDisabled(),true);
    assert.deepEqual(errors,[]);assert.deepEqual(unsafeRequests,[]);
    console.log("Browser integration: demo keyboard activation, report parity, export, manual local upload/mapping, BigInt, malicious key display, input immutability, stale result clearing, invalid/malformed UTF-8, 65-row pagination, 390/768/1440 widths, reset, 0 page errors, 0 HTTP(S) requests — PASS");
  }finally{await browser.close();fs.rmSync(dir,{recursive:true,force:true});}
})().catch(error=>{console.error(error);process.exitCode=1;});
