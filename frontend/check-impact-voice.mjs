import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const p=await browser.newPage()
 const calls=[]
 await p.route('**/api/voice/**',r=>r.fulfill({json:r.request().url().endsWith('history')?[]:{
  config:{contacts:[],location:'Test bend',language:'en-IN',consent:true},ready:true,connected:true,targets:[],revision:'fixture'
 }}))
 await p.route('**/api/collision/impact/*',r=>{
  calls.push(r.request().postDataJSON())
  return r.fulfill({json:{id:'test',voice_status:'Test call requests submitted'}})
 })
 await p.goto(process.env.CURVE_URL||'http://127.0.0.1:5173')
 await p.getByText('Registered locations',{exact:true}).waitFor()
 assert.equal(await p.getByText('System architecture',{exact:true}).count(),0)
 const click=name=>p.getByRole('button',{name,exact:true}).click()
 await click('Collision Prevention')
 const arm=p.getByLabel(/Call both verified/)
 await arm.check()
 await p.getByLabel('Timeline',{exact:true}).fill('160')
 assert.equal(await arm.isChecked(),false)
 assert.equal(calls.length,0)
 await click('Reset')
 await arm.check()
 await p.getByLabel('Playback speed').selectOption('2')
 await click('Play with calls')
 await p.waitForTimeout(3000)
 assert.equal(calls.length,0)
 await p.getByText('Test call requests submitted',{exact:true}).waitFor()
 assert.deepEqual(calls,[{voice_revision:'fixture'}])
 console.log('Overview, seek disarm and impact-only request passed')
}finally{await browser.close()}

