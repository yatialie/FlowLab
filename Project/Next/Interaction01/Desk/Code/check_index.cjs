// Synthetic fixtures only. Never launch the UE or desktop entry points.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL,fileURLToPath} = require('node:url');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const [root,out,preview,final] = process.argv.slice(2).map(file=>fs.realpathSync(file));
const tests = fs.realpathSync(path.resolve(__dirname,'../../../../../Results/Interaction01/Desk/Test'));
assert.equal(path.dirname(root),tests);
assert.equal(path.dirname(out),tests);
assert(path.basename(root).startsWith('Index-') && path.basename(out).startsWith('IndexCheck-'));
const inside = file => fs.realpathSync(file).startsWith(root+path.sep);
assert(inside(preview) && inside(final));
const sizes = [[1440,900],[1366,768],[1024,768],[390,844]];

(async()=>{
  const context = await chromium.launchPersistentContext(path.join(root,'Chrome'),{
    headless:true, executablePath:process.env.CHROME_PATH, acceptDownloads:false,
    args:['--disable-gpu','--disable-background-networking','--disable-sync','--no-first-run'],
    serviceWorkers:'block',locale:'zh-CN'
  });
  const errors=[],layouts=[];
  try{
    await context.route('**/*',route=>{
      const url = new URL(route.request().url());
      if(url.protocol==='file:' && !/\.(cmd|bat)$/i.test(url.pathname) && inside(fileURLToPath(url))) return route.continue();
      errors.push('出现越界请求');
      return route.abort();
    });
    const page = context.pages()[0] || await context.newPage();
    page.on('pageerror',err=>errors.push(err.message));
    page.on('console',msg=>{if(msg.type()==='error') errors.push(msg.text())});
    page.setDefaultTimeout(8000);
    for(const index of [preview,final]){
      await page.goto(pathToFileURL(index).href);
      await page.waitForFunction(()=>document.querySelector('#total').textContent.includes('5 / 5'));
      const links=await page.locator('a').evaluateAll(all=>all.map(link=>link.href));
      assert(links.length>5);
      for(const href of links){
        const target=fileURLToPath(href);
        assert(inside(target) && fs.statSync(target).isFile());
        assert(!/\.(cmd|bat|exe)$/i.test(target));
      }
      await page.locator('.location').first().click();
      assert.match(await page.locator('#file').inputValue(),/诊断-持握等待-[0-9a-f]+\.cmd$/);
      assert(inside(await page.locator('#file').inputValue()));
      assert.match(await page.locator('#instruction').textContent(),/仅供诊断/);
      await page.keyboard.press('Escape');
      assert(!await page.locator('dialog').isVisible());
    }
    await page.reload();
    await page.waitForFunction(()=>document.querySelector('#total').textContent.includes('5 / 5'));
    for(const [width,height] of sizes){
      await page.setViewportSize({width,height});
      const metrics=await page.evaluate(()=>{
        const doc=document.documentElement;
        const buttons=[...document.querySelectorAll('a,main button,input')].filter(x=>x.offsetWidth);
        const overflow=buttons.filter(x=>{
          const r=x.getBoundingClientRect();return r.left<0 || r.right>doc.clientWidth+1;
        }).map(x=>x.textContent);
        return {width:doc.clientWidth,extra:doc.scrollWidth-doc.clientWidth,
          end:document.querySelector('table').getBoundingClientRect().bottom,overflow};
      });
      layouts.push(metrics);
      assert(metrics.extra<=1 && !metrics.overflow.length,JSON.stringify(metrics));
      if(width>=1366)assert(metrics.end<=height,JSON.stringify(metrics));
      await page.screenshot({path:path.join(out,'Index-'+width+'.png'),fullPage:true});
    }
    await page.setViewportSize({width:1366,height:768});
    const count=()=>page.locator('tbody tr:visible').count();
    await page.locator('[data-filter="1"]').click();
    assert.equal(await count(),3);
    await page.locator('#problems').click();
    assert.equal(await count(),2);
    await page.locator('#query').fill('积木');
    assert.equal(await count(),1);
    await page.locator('#query').fill('none');
    assert.equal(await count(),0);
    await page.locator('#reset').click();
    assert.equal(await count(),5);
    for(const [selector,extension] of [['a.review','html'],['a.input','mp4'],['a.play','mp4']]){
      const [next]=await Promise.all([page.waitForEvent('popup'),page.locator(selector).first().click()]);
      await next.waitForLoadState('domcontentloaded');
      assert(next.url().endsWith('.'+extension));
      if(extension==='html')assert.equal(await next.title(),'Review fixture');
      else await next.waitForFunction(()=>document.querySelector('video')?.readyState>=2);
      await next.close();
    }
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(out,'Browser.json'), JSON.stringify({layouts,errors,synthetic:true},null,2),{flag:'wx'});
    console.log('隔离浏览器通过', JSON.stringify(layouts));
  }finally{await context.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
