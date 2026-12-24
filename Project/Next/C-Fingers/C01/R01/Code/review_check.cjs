// Local regression for player navigation; no network or sign-in.
const fs=require("node:fs"),path=require("node:path"),url=require("node:url"),assert=require("node:assert/strict");
const {chromium}=require(process.env.PLAYWRIGHT_CORE||"playwright-core");
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe",
 headless:true,args:["--disable-background-networking","--disable-sync","--disable-gpu"]});
try{
 const tab=await browser.newPage({viewport:{width:1500,height:930}});
 const errors=[];tab.on("pageerror",e=>errors.push(e.message));
 const report=path.resolve(__dirname,"../Runs");
 await tab.goto(url.pathToFileURL(path.resolve(__dirname,"../../../../../../Deliveries/FlowLab-C01/Review.html")).href);
 async function expect(f){
  await tab.waitForFunction(f=>{const player=document.querySelector("video");
   return !player.seeking&&player.readyState>=2&&document.querySelector("output").textContent.startsWith("F"+String(f).padStart(3,"0"));},f,{timeout:16000});
  assert.equal(await tab.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
 }
 await expect(642);
 assert.equal(await tab.locator("#after").textContent(),"96.5°");
 await tab.screenshot({path:path.join(report,"Viewer.png")});
 await tab.click("#prev");await expect(641);
 await tab.click("#next");await expect(642);
 await tab.click("button[data-f='548']");await expect(548);
 await tab.click("button[data-f='555']");await expect(555);
 assert.match(await tab.locator("#diag").textContent(),/腕部推算/);
 await tab.click("#manny");await expect(555);
 await tab.click("#aa");await expect(642);await tab.click("#closeup");await expect(642);
 await tab.setViewportSize({width:420,height:915});await expect(642);
 await tab.screenshot({path:path.join(report,"ViewerSmall.png"),fullPage:true});
 assert.deepEqual(errors,[]); console.log("PASS 4 modes, step, notes, 2 widths");
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1;});
