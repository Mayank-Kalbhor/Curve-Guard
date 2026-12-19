import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
const page=await browser.newPage({viewport:{width:1440,height:960}})
page.setDefaultTimeout(15000)
page.on('pageerror',e=>console.error(e))
await page.goto(process.env.CURVE_URL||'http://127.0.0.1:5173')
const click=name=>page.getByRole('button',{name,exact:true}).click()
await page.getByText(/ONCOMING VEHICLE —/).waitFor()
await page.screenshot({path:'.runtime/demo.png',fullPage:true})
await click('Play')
await page.waitForTimeout(500)
await click('Pause')
assert.ok(+await page.getByLabel('Timeline').inputValue()>0)
await click('Reset')
await page.getByLabel('Scenario',{exact:true}).selectOption('4')
await page.getByText(/DEAD END AHEAD/).waitFor()
await page.setViewportSize({width:390,height:844})
await page.screenshot({path:'.runtime/mobile.png',fullPage:true})
for(const name of ['Live Demo','Test Results','About System','AI Video Analysis']){
 await click(name)
 await page.waitForTimeout(500)
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name)
}
await page.getByLabel('Camera',{exact:true}).selectOption('camera02')
await page.locator('video').evaluate(v=>{v.muted=true;return v.play()})
await page.waitForTimeout(500)
assert(await page.locator('video').evaluate(v=>v.currentTime>0))
await page.setViewportSize({width:1440,height:960})
await page.screenshot({path:'.runtime/analysis.png'})
await click('New inference')
await page.getByText('Start analysis').waitFor()
if(process.env.CURVE_INFERENCE){
 await page.getByRole('spinbutton').fill('6')
 await click('Start analysis')
 await page.getByText('Road ROI · calibrated estimates',{exact:false}).waitFor({timeout:300000})
 await page.locator('video').evaluate(v=>{v.muted=true;return v.play()})
 await page.waitForTimeout(500)
 assert(await page.locator('video').evaluate(v=>v.currentTime>0))
 await page.screenshot({path:'.runtime/inference.png'})
}
console.log('Browser checks passed')
}finally{await browser.close()}
