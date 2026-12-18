/** node review.mjs shots.json review.json. CPU-only, no renderer or network. */
import {readFileSync, writeFileSync} from 'node:fs'
import {resolve, dirname} from 'node:path'
import {comparison,orient} from './registration.mjs'
import {borders,traceHair} from './contours.mjs'

const read=file=>JSON.parse(readFileSync(file,'utf8').replace(/^\ufeff/,''))
function contours(path, includePaths, config={}){
  const {width:W,height:H,rows}=read(path)
  if(!Number.isInteger(W)||W<2||!Number.isInteger(H)||H<96||rows.length!==H)
    throw new Error('Invalid ID pass size')
  const data={W,H,rows:rows.map(runs=>{
    if(!runs.length||runs[0][0]!==0)throw new Error('Start each scanline at x=0')
    return runs.map(([x,k],i)=>{
      if(!Number.isInteger(x)||x<0||x>=W||!Number.isInteger(k)||k<0||k>3||(i&&x<=runs[i-1][0]))
        throw new Error('Expect increasing [x,class] runs with class=0..3')
      return (x<<2)|k
    })
  })}
  const {units=956,limit=15}=config
  if(!Number.isFinite(limit)||limit<0)throw Error('Invalid bend limit')
  const edges=borders(data,units,config).map(rows=>{
    const peak=rows[0]??null
    const short=rows.sort((a,b)=>b.kink-a.kink)[0]??null
    return {samples:rows.length,peak,short,review:peak ? peak.bend>limit : null}
  })
  return {width:W,height:H,units,limit,left:edges[0],right:edges[1],paths:includePaths?traceHair(data):undefined}
}

// Group a single direction of turn. Report a return of pigment after the
// first complete occlusion, retaining the actual angular sampling.
function exposure(records){
  const sides=new Map()
  for(const r of records){
    if(r.sweep==null)continue
    if(!Number.isFinite(r.angle)||!Number.isInteger(r.iris_px)||r.iris_px<0)
      throw new Error('A sweep needs angle and observed iris_px')
    if(!sides.has(r.sweep))sides.set(r.sweep,[])
    sides.get(r.sweep).push(r)
  }
  return [...sides].map(([name,items])=>{
    if(new Set(items.map(v=>Math.sign(v.angle)).filter(Boolean)).size>1)
      throw Error("Keep the two directions in separate sweeps")
    items.sort((a,b)=>Math.abs(a.angle)-Math.abs(b.angle))
    let seen=false,hidden=null,last=null
    const returned=[]
    for(const s of items){
      if(last!=null && Math.abs(last)===Math.abs(s.angle))throw new Error('Duplicate angle in '+name)
      if(last!=null && last*s.angle<0)throw new Error('Separate opposite turns')
      last=s.angle
      if(s.iris_px>0){
        if(hidden!=null)returned.push({id:s.id,angle:s.angle,px:s.iris_px})
        seen=true
      }else if(seen&&hidden==null)hidden=s.angle
    }
    return {name,count:items.length,seen,hidden,returned}
  })
}

const [file,out]=process.argv.slice(2)
if(!file||!out)throw new Error('node review.mjs shots.json review.json')
const job=read(file)
if(!job.shots?.length)throw new Error('shots[] required')
const ids=new Set()
const shots=job.shots.map(row=>{
  if(!row.id||ids.has(row.id))throw new Error('Shot IDs must be unique')
  ids.add(row.id)
  const item={id:row.id}
  if(row.ref||row.raw){
    if(!row.ref?.eyes || !row.raw?.centres || !Number.isFinite(row.raw.yaw))
      throw new Error('Supply ref.eyes, raw.centres, raw.yaw')
    item.fit=comparison(orient(row.ref),row.raw,row.registration??job.registration)
    item.mirrored=Boolean(row.ref.mirror)
  }
  if(row.mask)item.contour=contours(resolve(dirname(file),row.mask),job.paths,row.border||job.border)
  if(!item.fit&&!item.contour&&!row.sweep)throw new Error('No readings on '+row.id)
  return item
})
writeFileSync(out, JSON.stringify({shots,sweeps:exposure(job.shots)},null,2)+'\n',{flag:'wx'})
