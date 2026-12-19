import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const page=await browser.newPage({viewport:{width:1440,height:1080}})
 page.setDefaultTimeout(180000)
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.goto(process.env.CURVE_URL||'http://127.0.0.1:5173')
 await page.getByRole('button',{name:'Emergency SOS'}).click()
 await page.getByText('Create test incident').click()
 await page.getByLabel('Analysis input').selectOption('egm')
 await page.getByRole('button',{name:'Analyze video'}).click()
 await page.getByText('Close setup',{exact:true}).waitFor({state:'hidden'})
 await page.getByText('View evidence').click()
 await page.locator('video').filter({visible:true}).evaluate(v=>{v.muted=true;return v.play()})
 await page.getByText('Response history').click()
 await page.screenshot({path:'.runtime/recorded.png',fullPage:true})
 assert.deepEqual(errors,[])
 console.log('Recorded CCTV analysis and evidence playback passed')
}finally{await browser.close()}
