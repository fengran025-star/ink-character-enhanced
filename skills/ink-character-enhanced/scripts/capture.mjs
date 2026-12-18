// Adapter for the local presentation page. Fixed pose, time and camera for all passes.
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {strict as assert} from 'node:assert'
import {join,resolve} from 'node:path'
import fs from 'node:fs'
import {createHash} from 'node:crypto'
const [page,job,out]=process.argv.slice(2)
if(!page||!job||!out)throw Error('Use: node capture.mjs viewer.html cameras.json new-directory')
const {shots,protocol='generic',angle_tolerance=.05}=JSON.parse(fs.readFileSync(job,'utf8')),seen=new Set()
assert(['generic','studio'].includes(protocol),'Select generic or studio')
assert(Number.isFinite(angle_tolerance)&&angle_tolerance>=0&&angle_tolerance<5,'Tolerance is in degrees')
assert(shots?.length && fs.statSync(page).isFile())
for (const spec of shots){
 const {key,t,deg,pitch,width,height,action}=spec
 assert(typeof key==='string'&&/^[a-zA-Z0-9_-]+$/.test(key)&&!seen.has(key.toLowerCase()))
 assert((protocol!=='studio'||typeof action==='string'&&action)&&[t,deg,pitch].every(Number.isFinite))
 assert([width,height].every(n=>Number.isInteger(n)&&n>0&&n<=8192))
 seen.add(key.toLowerCase())
}
fs.mkdirSync(out)
const browser=await chromium.launch({channel:'chrome',headless:true,
 args:['--enable-webgl','--disable-background-timer-throttling','--force-color-profile=srgb']})
try{
 const p=await browser.newPage({viewport:{width:1248,height:760},deviceScaleFactor:1,offline:true})
 const errors=[],index=[],views=[]
 p.on('pageerror',e=>errors.push(String(e)))
 p.on('console',e=>{if(e.type()==='error')errors.push(e.text().slice(0,500))})
 p.on('request',r=>{if(!/^(file|data|blob):/.test(r.url()))errors.push('Non-local request')})
 await p.goto(pathToFileURL(resolve(page)).href+'?capture=1')
 await p.waitForFunction(kind=>typeof window[kind==='studio'?'renderStudy':'inkCapture']==='function',protocol,{timeout:50000})
 for(const {key,action,...spec} of shots){
  const item={id:key,camera:spec.camera||key,group:action||key,pose:spec.pose||action||'current',time:spec.t,
    size:[spec.width,spec.height],angle:spec.deg,pitch:spec.pitch,sha256:{}}
  for(const type of ['color','wire','clay']){
   const cfg=protocol==='studio'?
       {...spec,study:{action,kit:'uniform',view:'shoulders',wire:type==='wire',clay:type!=='color'}}:
       {...spec,action,pass:type}
   const result=await p.evaluate(async ({cfg,protocol})=>{
    const shot=await (protocol==='studio'?window.renderStudy(cfg):window.inkCapture(cfg))
    const canvas=protocol==='studio'?(window.study?.film?.canvas??document.querySelector('#world')):shot?.canvas
    if(!canvas)throw Error('Expected a canvas from the selected capture adapter')
    return {pixels:canvas.toDataURL('image/png').split(',')[1],width:canvas.width,height:canvas.height,
     deg:shot?.deg,pitch:shot?.pitch,t:shot?.t,shut:shot?.face?.shut,joy:shot?.face?.joy}
   },{cfg,protocol})
   assert.deepEqual(errors,[])
   const {pixels,...observed}=result
   assert(pixels && result.width===spec.width && result.height===spec.height,'Check viewport and pixel ratio')
   const delta=Math.abs(((result.deg-spec.deg)%360+540)%360-180)
   assert(Number.isFinite(result.deg)&&Number.isFinite(result.pitch)&&delta<=angle_tolerance&&
      Math.abs(result.pitch-spec.pitch)<=angle_tolerance,key+' '+type+': returned camera differs from requested camera')
   if(protocol==='generic')assert(Number.isFinite(result.t)&&Math.abs(result.t-spec.t)<=1e-4,
      key+' '+type+': frame time missing or changed')
   const path=key+'-'+type+'.png'
   const bytes=Buffer.from(pixels,'base64'),channel=type==='color'?'image':type
   assert(bytes.length>24&&bytes.toString('hex',0,8)==='89504e470d0a1a0a','Expected a PNG')
   assert(bytes.readUInt32BE(16)===result.width&&bytes.readUInt32BE(20)===result.height,'Invalid raster size')
   fs.writeFileSync(join(out,path),bytes,{flag:'wx'})
   item[channel]=path
   item.sha256[channel]=createHash('sha256').update(bytes).digest('hex')
   index.push({path,cfg,observed})
  }
  views.push(item)
 }
 fs.writeFileSync(join(out,'job.json'),JSON.stringify({revision:out.split(/[\\/]/).filter(Boolean).at(-1),views},null,2)+'\n',{flag:'wx'})
 fs.writeFileSync(join(out,'index.json'),JSON.stringify(index,null,2)+'\n',{flag:'wx'})
}finally{await browser.close()}
