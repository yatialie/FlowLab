// Non-destructive UI round-trip. Reopen saved UE jobs, play their dual views and compare served FBX bytes.
const path=require("node:path"),fs=require("node:fs"),assert=require("node:assert/strict");
const {chromium}=require(process.env.PLAYWRIGHT_CORE||"playwright-core");
const lab=path.resolve(__dirname,"../../.."),report=path.join(lab,"Project/Next/UI02");
const port=+fs.readFileSync(path.join(lab,"FlowHMR/.cache/desktop-port.txt"),"utf8");
const url="http://127.0.0.1:"+port;
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe",headless:true,
      args:["--disable-background-networking","--disable-sync","--disable-gpu","--enable-unsafe-swiftshader"]});
  try {
    const page=await browser.newPage({viewport:{width:1660,height:960}}), errors=[];
    page.on("pageerror",err=>errors.push(err.message));page.setDefaultTimeout(20000);
    await page.goto(url,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>document.getElementById("fbTasks")&&!btnPlay.disabled);
    const entries=await (await page.request.get(url+"/hands/ue/jobs")).json();
    for(const mode of ["body","hands"]) {
      const data=entries.find(d=>d.status==="done"&&d.mode===mode&&d.video);
      assert.ok(data);
      if(mode==="hands"){
        await page.click("#flHands");
        await page.waitForFunction(()=>hSourceVideo.readyState>=2&&hOverlay.hidden);
      }
      await page.click("#fbTasks");
      await page.waitForFunction(asset=>fbPath.textContent===asset,data.asset);
      const href=await page.locator("#fbOps a").getAttribute("href");
      const response=await page.request.get(url+href);
      assert.match(response.headers()["content-disposition"],/^attachment/);
      assert.ok((await response.body()).equals(fs.readFileSync(path.join(lab,"Results/UI02",data.id,"Manny",data.fbx))));
      await page.locator("#fbOps button").filter({hasText:"同步对比"}).click();
      await page.waitForFunction(()=>fbMovie.readyState>=2&&fbMovie.currentTime>.15);
      await page.evaluate(t=>{fbMovie.pause();fbMovie.currentTime=t;},mode==="hands"?2.48:1.95);
      await page.waitForFunction(()=>fbMovie.readyState>=2&&!fbMovie.seeking&&fbMovie.videoWidth===3840);
      await page.screenshot({path:path.join(report,"UE-"+mode+".png")});
      await page.click("#fbClose");
      console.log("PASS",data.asset,"FBX + video");
    }
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
