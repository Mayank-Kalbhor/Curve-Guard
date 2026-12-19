import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const page=await browser.newPage({viewport:{width:1440,height:1020}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.goto(process.env.CURVE_URL||'http://127.0.0.1:5173')
 const click=name=>page.getByRole('button',{name,exact:true}).click()
 await page.getByText('Blind-corner response').waitFor()
 await page.screenshot({path:'.runtime/overview.png',fullPage:true})
 if(await page.getByRole('button',{name:'Start guided demo'}).count())await click('Start guided demo')
 await page.getByText(/HIGH risk/).waitFor()
 await page.reload()
 await page.getByText("PENDING VERIFICATION",{exact:true}).waitFor()
 await page.screenshot({path:'.runtime/guided.png',fullPage:true})
 await page.setViewportSize({width:390,height:844})
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 for(const action of ['Verify synthetic incident','Generate simulated SOS','Acknowledge SOS','Simulate response','Resolve incident'])await click(action)
 await page.getByText('RESOLVED',{exact:true}).waitFor()
 await page.screenshot({path:'.runtime/control-mobile.png',fullPage:true})
 assert.deepEqual(errors,[])
 console.log('Guided replay, reload, operator actions, resolution and mobile layout passed')
}finally{await browser.close()}
