// Headless smoke test for the isolated installed copy.
const assert=require('node:assert/strict'),path=require("node:path"),{chromium}=require(process.env.PLAYWRIGHT_CORE||"playwright-core");
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking']});
 try{
 const page=await browser.newPage({viewport:{width:1310,height:830}});
 const home=path.resolve(process.argv[2]);
 const port=Number(process.argv[3]);
 await page.goto('http://127.0.0.1:'+port+'/');
 assert.match(await page.title(),/FlowLab/);
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.screenshot({path:path.join(home,'start.png')});
 await page.click('#body');
 await page.setInputFiles('#input',path.join(home,'body/input.mp4'));
 await page.click('#start');
 await page.waitForFunction(()=>!document.querySelector('#exports').hidden||document.querySelector('#error').textContent,null,{timeout:90000});
 assert.equal(await page.locator('#error').textContent(),'');
 await page.waitForFunction(()=>document.querySelector('video').readyState>=2);
 for (const k of ['glb','csv','npz']){
  const [out]=await Promise.all([page.waitForEvent('download'),page.click('#'+k)]);
  await out.saveAs(path.join(home,'verified.'+k));
 }
 await page.screenshot({path:path.join(home,'output.png')});
 console.log(await page.locator('#state').textContent());
 await page.click('#advanced');
 await page.waitForSelector('a[href="/quick/"]');
 await page.waitForSelector('#flModes');
 await page.click('a[href="/quick/"]');
 await page.waitForSelector('#history button');
 assert.deepEqual(errors,[]);
 console.log("PASS installed page, upload, capture, playback, 3 exports, studio, history");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
