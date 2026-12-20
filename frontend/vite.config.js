import tailwind from '@tailwindcss/vite'
import {open} from 'node:fs/promises'

// Serve only the local demo recording. Keep uploads and the rest of .runtime private.
function sampleRoute(server){
 server.middlewares.use('/egm-preview.mp4',async(req,res,next)=>{
  if(!['GET','HEAD'].includes(req.method))return next()
  let file
  try{
   file=await open(new URL('../.runtime/egm.mp4',import.meta.url),'r')
   const {size}=await file.stat()
   const range=/^bytes=(\d+)-(\d*)$/.exec(req.headers.range||'')
   const start=range?Number(range[1]):0
   const end=range?.[2]?Math.min(Number(range[2]),size-1):size-1
   if(start>end){
    res.writeHead(416,{'Content-Range':'bytes */'+size}).end()
    return
   }
   if(range)res.setHeader('Content-Range',`bytes ${start}-${end}/${size}`)
   res.writeHead(range?206:200,{'Content-Type':'video/mp4','Accept-Ranges':'bytes','Content-Length':end-start+1,'Cache-Control':'private, no-store'})
   if(req.method==='HEAD')return res.end()
   const stream=file.createReadStream({start,end})
   file=null
   res.on('close',()=>stream.destroy())
   stream.on('error',()=>res.destroy()).pipe(res)
  }catch(e){
   if(e.code==='ENOENT')res.writeHead(404).end()
   else next(e)
  }finally{await file?.close()}
 })
}
export default {plugins:[tailwind(),{name:'local-cctv-sample',configureServer:sampleRoute,configurePreviewServer:sampleRoute}],server:{proxy:{'/api':process.env.CURVE_API||'http://127.0.0.1:8000'}}}
