/* Local acceptance fixture. Supply init JSON on stdin for a blank E31 trial.
   Credentials never enter the page URL, file tree, logs or screenshots. */
"use strict";
const fs = require("node:fs");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const {chromium} = require("playwright");
const [port, out, mode] = process.argv.slice(2);
assert(/^[0-9]+$/.test(port));
const url = `http://127.0.0.1:${port}`;
const credential = JSON.parse(fs.readFileSync(0,"utf8")).alice;
fs.mkdirSync(out);
(async()=>{
 const settings={};
 if(process.env.BUNDLED_CHROMIUM==="1"){
  const bundle=require("@sparticuz/chromium");
  settings.executablePath=await bundle.executablePath();
  settings.args=bundle.args.filter(a=>a!=="--disable-web-security");
 }
 const browser=await chromium.launch(settings);
 const size={width:1440,height:1000};
 const page=await browser.newPage({viewport:size,locale:"ja-JP",timezoneId:"Asia/Tokyo"});
 const errors=[];
 page.on("pageerror",e=>{errors.push(e.message);console.error(e.message)});
 page.on("response",r=>{if(!r.ok()&&!r.url().endsWith("/api/session"))errors.push(r.status())});
 await page.route("**/*",r=>new URL(r.request().url()).origin===url?r.continue():r.abort());
 const shot=n=>page.screenshot({path:out+"/"+n+".png"});
 const until=async(fn,arg,{timeout=15000}={})=>{
  const start=Date.now();
  while(!await page.evaluate(fn,arg)){
   if(Date.now()-start>timeout)throw Error("condition timeout "+arg);
   await page.waitForTimeout(150);
  }
 };
 const stage=async s=>{
  await until(s=>typeof data!=="undefined"&&data?.case?.status===s&&!busy(data.case)&&!waiting,s,{timeout:125000});
  console.log(s,await page.evaluate(()=>[data.case.rev,data.case.runs?.at(-1)?.calls??"—"]));
 };
 const click=async key=>{
  await page.locator(`[data-do="${key}"]:visible`).first().click();
  await until(()=>!waiting);
 };
 const confirm=async()=>{await page.click("#confirm");await until(()=>!waiting)};
 const approve=async (op,s)=>{await click(op);await confirm();await stage(s)};
 const talk=async(who,message)=>{
  await page.selectOption("#speaker",who);
  await page.fill("#speak textarea",message);
  await page.click(".send");await stage("Draft");
  assert.equal(await page.evaluate(()=>draft().chat.at(-1)?.source),"Qwen3 4B");
 };
 const change=async role=>{
  await click("role:"+role);
  await until(r=>auth.role===r&&!!data?.case&&!waiting,role);
 };
 const sample=async n=>{await click("catalog");await click("sample:"+n);await stage("Draft")};
 const ship=async()=>{
  if(await page.evaluate(()=>draft().status!=="Ready")){await click("check");await stage("Ready")}
  await approve("go","Delivered");
  const pending=page.waitForEvent("download");
  await click("download");
  const file=await pending;
  const digest=crypto.createHash("sha256").update(fs.readFileSync(await file.path())).digest("hex");
  assert.equal(digest,await page.evaluate(()=>draft().runs.at(-1).sha256));
  console.log("download",file.suggestedFilename(),digest);
 };
 try {
  await page.goto(url);
  await page.fill("#token",credential);await page.click("#login button");
  await stage("Draft");
  if(mode==="software"){await sample("software");await ship();await shot("software");return}
  await talk("expand","開発票を担当別に整理し、朝会の準備を短くしたい。別の活用案も考えてください。");
  await sample("ops");
  await talk("narrow","先ほどの案を踏まえ、今回の納品と将来候補を分けてください。");
  await click("candidate:1");await confirm();await click("use:3");
  await click("check");await stage("Ready");await shot("consultation");
  await page.setViewportSize({width:390,height:844});
  await click("tab:talk");await shot("mobile");
  await click("tab:side");await click("go");await shot("confirmation");await click("close");
  await page.setViewportSize(size);
  if(mode==="probe")return;
  await ship();
  await click("review");
  await page.fill('[name="score"]',"5");
  await page.fill('[name="note"]',"担当別の配分と工数を確認しました。");
  await confirm();await stage("Accepted");await shot("acceptance");
  await change("owner");
  await talk("analyst","納品品質を維持し、開発票の手直しと呼出回数を減らせますか。");
  await click("use:1");await click("check");await stage("Ready");
  await approve("experiment","Reviewed");await shot("review");
  await approve("adopt","Adopted");await approve("apply","Active");
  await change("client");await click("new");await stage("Draft");await sample("ops");await ship();
  await change("owner");await approve("measure","Measured");await shot("measurement");
  await approve("rollback","RolledBack");await shot("rollback");
  await change("client");await click("new");await stage("Draft");await sample("ops");await ship();
  await change("owner");
  for(const op of ["stop","resume"]){
   await click(op);await confirm();assert.equal(await page.evaluate(()=>data.site.stopped),op==="stop");
   console.log(op);
  }
  await click("logout");await page.waitForSelector("#login");
 }catch(e){
  console.log("status",await page.evaluate(()=>[typeof data!=="undefined"&&data?.case?.status,document.querySelector("#toast")?.innerText]));
  throw e;
 }finally{await browser.close();assert.deepEqual(errors,[])}
})().catch(e=>{console.error(e.message);process.exitCode=1});
