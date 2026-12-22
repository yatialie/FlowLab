// Run through check.py only. The system file dialog is replaced by a test selection.
const {chromium} = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const assert = require("node:assert/strict");
const path = require("node:path"), fs = require("node:fs");
const origin = process.env.UI05_ORIGIN, rig = process.env.UI05_FILE;
const proof = name => path.join(process.env.UI05_PROOF, name);

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe",
    args:["--disable-background-networking", "--disable-gpu", "--enable-unsafe-swiftshader"]
  });
  const p = await browser.newPage({viewport:{width:1440,height:900}});
  const errors = [];
  p.on("pageerror", e => { errors.push(e.message); console.error(e.message); });
  p.setDefaultTimeout(20000);
  const shot = name => p.screenshot({path:proof(name + ".png")});
  const reset = async () => {
    await p.setInputFiles("#fileInput", path.resolve(__dirname, "../../../../Video/QuickCheck.mp4"));
    await p.waitForSelector("#previewCharacter", {state:"hidden"});
  };
  const ready = async () => {
    await p.waitForSelector("#previewCharacter");
    if (process.env.UI05_WIRE === "1") {
      await p.check("#optSkin");
      await p.click("#toggleWire");
    }
  };
  const applied = async () => {
    await p.click("#pmxApply");
    await p.waitForFunction(() => !previewCharacterDialog.open || !pmxError.classList.contains("hidden")
      || !characterRetargetPrompt.classList.contains("hidden"));
    assert.equal(await p.locator("#pmxError").innerText(), "");
    await p.waitForSelector("#retargetCurrent");
    assert.match(await p.locator("#bodyModelStatus").innerText(), /Mixamo/);
  };
  try {
    if (process.env.UI05_SKELETON === "1" || process.env.UI05_WIRE === "1") {
      await p.addInitScript(() => {
        localStorage.setItem("flowhmr-skin","off");
      });
      await p.route("**/static/js/character-thumbnail.js", route=>route.abort());
    }
    await p.goto(origin, {waitUntil:"domcontentloaded"});
    await ready();
    await reset();
    await shot("Import");
    const choose = p.waitForEvent("filechooser");
    await p.click("#bodyImport");
    await (await choose).setFiles({name:"broken.fbx", mimeType:"application/octet-stream", buffer:Buffer.from("invalid")});
    await p.waitForSelector("#bodyModelError");
    console.log("Rejected invalid FBX:", await p.innerText("#bodyModelError"));
    await p.setInputFiles("#bodyModelFile", rig);
    await p.waitForFunction(() => bodyModelStatus.textContent.startsWith("待应用"));
    await p.click("#historyList .run-open");
    await p.click("#bodyUse");
    await applied();
    assert.equal((await (await p.request.get(origin+"/api/character-library")).json()).models.length, 0);
    console.log("PASS temporary browser selection and application");
    await p.addInitScript(choice => {
      window.pywebview = {api:{choose_character_file: async () => choice}};
    }, JSON.parse(process.env.UI05_PICK));
    await p.reload({waitUntil:"domcontentloaded"});
    await ready();
    await reset();
    await p.click("#bodyImport");
    await p.waitForFunction(() => bodyModelStatus.textContent.startsWith("已入库"));
    await p.click("#historyList .run-open");
    await p.click("#bodyUse");
    await p.waitForSelector('#characterLibraryGrid [aria-pressed="true"]');
    await shot("Select");
    await applied();
    if (process.env.UI05_WIRE === "1") {
      assert.equal(await p.getAttribute("#toggleWire","aria-pressed"), "true");
      await p.check("#optSkin");
      await p.waitForSelector("#bodyOverlayHint");
      await p.uncheck("#optSkeleton");
      await p.waitForSelector("#bodyOverlayHint", {state:"hidden"});
    } else if (process.env.UI05_SKELETON !== "1") await p.uncheck("#optSkeleton");
    await p.waitForFunction(() => previewVideo.readyState >= 2 && !previewVideo.seeking);
    await shot("Applied");
    await p.evaluate(()=>{scrub.value="40";scrub.dispatchEvent(new Event("input"));});
    await p.waitForFunction(() => !previewVideo.seeking && previewVideo.currentTime>1.2);
    await shot("Motion");
    if (process.env.UI05_MOVIE === "1") {
      await p.setViewportSize({width:1900,height:932});
      await p.waitForFunction(() => viewer.getBoundingClientRect().height >= 650);
      const bounds = await p.locator("#viewer").boundingBox();
      const clip = {x:Math.round(bounds.x + bounds.width/2 - 480),y:Math.round(bounds.y + bounds.height/2 - 300),
                    width:960,height:600};
      fs.mkdirSync(proof("Frames"), {recursive:true});
      assert.equal(await p.inputValue("#scrub"), "40");
      assert.equal(await p.getAttribute("#scrub","max"), "65");
      // Seek the 3D timeline directly. The side-by-side movie uses the original
      // decoded source frames, independent of the browser's video seek latency.
      await p.uncheck("#optSync");
      for(let i=0;i<66;i++){
        await p.evaluate(frame => {
          scrub.value=String(frame);
          scrub.dispatchEvent(new Event("input"));
        },i);
        await p.evaluate(() => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
        assert.equal(parseInt(await p.innerText("#frameLabel"),10), i+1);
        await p.screenshot({clip,path:proof("Frames/"+String(i).padStart(3,"0")+".png")});
      }
      console.log("PASS 66 synchronized viewer frames");
    }
    console.log("PASS library import before motion, select, apply");
    await p.click("#dlFbx");
    await p.selectOption("#motionExportFormat", "retarget_fbx");
    await p.uncheck("#optimizeKeyframes");
    await p.check("#fbxWithSkin");
    const downloaded = p.waitForEvent("download", {timeout:45000});
    await p.click("#fbxConfirm");
    await (await downloaded).saveAs(proof("Retarget.fbx"));
    assert.ok(fs.statSync(proof("Retarget.fbx")).size > 100000);
    console.log("PASS current character FBX export");
    await p.reload({waitUntil:"domcontentloaded"});
    await p.waitForSelector("#retargetCurrent");
    await p.click("#bodyImport");
    await p.waitForFunction(name => pmxStatus.textContent.includes(name) && !pmxApply.disabled, JSON.parse(process.env.UI05_PICK).name);
    await applied();
    assert.equal((await (await p.request.get(origin+"/api/character-library")).json()).models.length, 1);
    await p.click("#bodyLibrary");
    await p.click("#pmxRestore");
    await p.waitForSelector("#retargetCurrent", {state:"hidden"});
    await p.setViewportSize({width:1180,height:720});
    await shot("Compact");
    for (const mode of ["flHands","flLidar"]) {
      await p.click("#"+mode);
      assert.ok(!(await p.isVisible("#bodyImport")));
    }
    await p.click("#flBody");
    assert.ok(await p.isVisible("#bodyImport"));
    assert.deepEqual(errors,[]);
    console.log("PASS reopen, direct import, deduplication, restore, mode isolation");
  } catch(e) {
    await shot("Failure");
    console.error(await p.locator("#bodyCharacter,#pmxStatus,#pmxError,#motionExportError").allTextContents());
    throw e;
  } finally { await browser.close(); }
})().catch(e=>{ console.error(e); process.exitCode=1; });
