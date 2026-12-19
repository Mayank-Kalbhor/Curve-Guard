import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const p=await browser.newPage({viewport:{width:1440,height:1060}})
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 const click=name=>p.getByRole('button',{name,exact:true}).click()
 await p.goto(process.env.CURVE_URL||'http://127.0.0.1:5173')
 await click('Infrastructure Monitoring')
 await p.getByLabel('Device scenario').selectOption('camera disconnected')
 await click('Run device simulation')
 await p.getByRole('heading',{name:'Camera disconnected'}).waitFor()
 await p.getByText('Radar took over').waitFor()
 await p.screenshot({path:'.runtime/monitor.png',fullPage:true})
 await p.getByRole('button',{name:/^Offline/}).click()
 assert.equal(await p.locator('.device-line .health:not(.tone2)').count(),0)
 await p.locator('.device-line summary').first().click()
 await p.getByText('Last heartbeat',{exact:true}).first().waitFor()
 await p.setViewportSize({width:390,height:844})
 await p.getByText('Maintenance history',{exact:true}).click()
 await click('Add device')
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 await click('Close form')
 await click('Restore demo')
 await p.getByText(/Last simulation · camera primary/).waitFor()
 await p.screenshot({path:'.runtime/monitor-mobile.png',fullPage:true})
 assert.deepEqual(errors,[])
 console.log('Device filters, details, history, registration form, mobile layout, failover and recovery passed')
}finally{await browser.close()}

