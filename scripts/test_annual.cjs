// Run with a local offline server and Playwright. Set XLS_SAMPLE to test an Excel copy.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
(async()=>{
 const browser = await chromium.launch({channel: process.env.CHANNEL || "chrome", headless:true});
 try {
  for (const width of [390,1280]) {
   const page = await browser.newPage({viewport:{width,height:840}});
   const errors = [];
   page.on("pageerror",e=>errors.push(e.message));
   page.setDefaultTimeout(6000);
   await page.goto((process.env.TEST_URL||"http://127.0.0.1:8054")+"/");
   assert(await page.locator(".annual-link").isVisible());
   await page.goto(new URL("/annual.html", page.url()).href);
   for (const file of [null,path.resolve(__dirname,"../web/annual-sample.csv"),process.env.XLS_SAMPLE]) {
    if(file===undefined) continue;
    if(file) await page.setInputFiles("#file",file);
    else await page.click("#demo");
    await page.waitForSelector(".hero");
    assert.match(await page.innerText(".hero"),/遇见 7 种鸟/);
    assert.match(await page.innerText(".hero"),/9 天/);
    assert.equal(await page.locator(".chart i").count(),12);
    assert.equal(await page.locator(".list div").count(),7);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    if(process.env.PREVIEW && !file) await page.screenshot({path:process.env.PREVIEW+width+".png",fullPage:true});
    await page.click("summary");
    await page.check("#places input");
    assert.match(await page.innerText(".hero"),/遇见 8 种鸟/);
    await page.selectOption("#years","2025");
    assert.match(await page.innerText(".hero"),/遇见 1 种鸟/);
    await page.click("#clear");
    assert.equal(await page.locator(".hero").count(),0);
   }
   assert.deepEqual(errors,[]);
   await page.close();
   console.log(width,"OK");
  }
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
