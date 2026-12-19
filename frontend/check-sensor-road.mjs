import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const p=await browser.newPage({viewport:{width:1440,height:1050}})
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 await p.goto(process.env.CURVE_URL||'http://127.0.0.1:5173')
 const click=name=>p.getByRole('button',{name,exact:true}).click()
 await click('Collision Prevention')
 const timeline=p.getByLabel('Timeline',{exact:true})
 await timeline.waitFor()
 await click('Sensors')
 await p.getByText('Radar speed').first().waitFor()
 await timeline.fill('70')
 await p.getByText('IR entry speed · 36 km/h').first().waitFor()
 assert.equal(await p.getByText(/Test phone setup/).count(),0)
 await p.screenshot({path:'.runtime/sensor-road.png',fullPage:true})
 const selector=p.getByLabel('Scenario',{exact:true})
 const options=await selector.locator('option').allTextContents()
 assert(options.includes('Sensor failure'))
 for(const label of options.slice(1)){
  const response=p.waitForResponse(r=>r.url().includes('sensor=true'))
  await selector.selectOption({label})
  assert((await response).ok(),label)
  await timeline.waitFor()
 }
 await p.setViewportSize({width:390,height:844})
 await selector.selectOption('12')
 await p.getByText('Approaching sensors').waitFor()
 await timeline.fill('130')
 await p.getByRole('heading',{name:'Collision prevented'}).waitFor()
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 await click('Camera')
 await p.getByText('Approaching cameras').waitFor()
 assert.equal(await selector.inputValue(),'12')
 assert.deepEqual(errors,[])
 console.log('Sensor scenarios, source switching, braking and mobile layout passed')
}finally{await browser.close()}

