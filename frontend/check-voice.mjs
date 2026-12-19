import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 // No settings writes to the operator database. No calls or analyses permitted.
 await page.route('**/api/accidents/analyze',r=>r.abort())
 await page.route('**/api/voice/settings',r=>r.fulfill({json:{ready:false}}))
 await page.route('**/api/voice/save',r=>{
  const config=r.request().postDataJSON()
  assert.equal(config.contacts.length,2)
  assert(config.consent)
  return r.fulfill({json:{config,revision:'fixture',ready:false,targets:config.contacts.map(c=>({role:c.role,last:c.phone.slice(-4)})),preview:'Test message'}})
 })
 await page.goto(process.env.CURVE_URL||'http://127.0.0.1:5173')
 const click=name=>page.getByRole('button',{name,exact:true}).click()
 await click('AI Video Analysis')
 await click('Accident Detection')
 await page.getByText(/Test phone setup/).click()
 await page.getByText(/To connect Twilio/).waitFor()
 await page.getByLabel('Test location or landmark').fill('Example bend')
 await page.getByLabel('Police test phone',{exact:true}).fill('+12025550101')
 await page.getByLabel('Hospital test phone',{exact:true}).fill('+12025550102')
 await page.getByLabel(/All recipients/).check()
 await click('Save test contacts')
 await page.getByText('Test message',{exact:true}).waitFor()
 assert(await page.getByLabel(/Call both verified/).isDisabled())
 await page.setViewportSize({width:390,height:844})
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 assert.deepEqual(errors,[])
 console.log('Contact settings, consent, missing-provider interlock and mobile layout passed')
}finally{await browser.close()}

