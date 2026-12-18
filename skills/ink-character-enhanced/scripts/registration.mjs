export function comparison(ref,raw,options={}){
 const policy=options.profile??'equal'
 if(!['equal','studio'].includes(policy))throw Error("Unknown registration profile")
 const chosen=(key,historical)=>{
   const w=options.weights?.[key]??options.weights?.[key.replace(/\d+$/,'')]??(policy==='studio'?historical:1)
   if(!Number.isFinite(w)||w<0)throw Error("Nonnegative feature weights required")
   return w
 }
 const diff=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1])
 const mid=p=>[(p[0][0]+p[1][0])*.5,(p[0][1]+p[1][1])*.5]
 const mono=ref.eyes.length===1
 const near=raw.near??(raw.yaw>0?1:0)
 if(mono&&![0,1].includes(near))throw Error("Specify raw.near as index 0 or 1")
 const A=mono?[ref.eyes[0],ref.nose]:ref.eyes
 const B=mono?[raw.centres[near],raw.nose]:raw.centres
 const valid=p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)
  if(A.length!==2||B.length!==2||!B.every(valid)||!A.every(valid))return {loss:null,excess:null,reason:'hidden'}
  if(!diff(...A)||!diff(...B))return {loss:null,excess:null,reason:'coincident anchors'}
 const angle=p=>Math.atan2(p[1][1]-p[0][1],p[1][0]-p[0][0])
 const D=diff(...A),factor=D/diff(...B),deg=angle(A)-angle(B)
 const c=Math.cos(deg),s=Math.sin(deg)
 const map=point=>{
    if(!point)return null
    let x=(point[0]-B[0][0])*factor,y=(point[1]-B[0][1])*factor
    return [A[0][0]+x*c-y*s,A[0][1]+x*s+y*c]
 }
 const tests=[],reading={}
 function add(key,p,v,w){
   if(!valid(p)||!valid(v))return
   let q=map(v),error=diff(p,q)/D
   const weight=chosen(key,w)
   if(weight)tests.push([key,weight,error])
   reading[key]={p,q,error,weight}
 }
 const signed=mono?[near]:[0,1]
 if(!mono)add('nose',ref.nose,raw.nose,2.26)
 add('chin',ref.chin,raw.chin,2.04)
 add('mouth',ref.mouth,raw.mouth,2.01)
 add('hair',ref.hair,raw.hair,.86)
 for(let [idx,i] of signed.entries()){
   add('brow'+idx,ref.brows?.[idx],raw.brows?.[i],.44)
   add('iris'+idx,ref.iris?.[idx],raw.irises?.[i],.79)
   const lid=ref.lids?.[idx], pair=raw.lifts?.[i]
   if(!Array.isArray(lid)||lid.length!==4||!lid.every(Number.isFinite)||
      !Array.isArray(pair)||pair.length!==2||!pair.every(valid))continue
   const [x,y,x1,y1]=ref.lids[idx]
   const down=([x,y])=>mono?y:y*Math.cos(angle(A))-x*Math.sin(angle(A))
   const height=down([x1,y1])-down([x,y])
   const lift=down(map(raw.lifts[i][1]))-down(map(raw.lifts[i][0]))
   reading['eye'+idx]={height,lift,error:Math.abs(lift-height)/D}
   const w=chosen('eye'+idx,.47)
   reading['eye'+idx].weight=w
   if(w)tests.push(['eye'+idx,w,Math.abs(lift-height)/D])
 }
 if(!tests.length)return {A,B,D,factor,roll:Math.atan2(s,c)*180/Math.PI,loss:null,excess:null,reason:'no holdout'}
 const weight=tests.reduce((s,a)=>s+a[1],0)
 // Preserve the historical value and ranking. Subtract the constant noise
 // floor with a rationalized difference so tiny errors retain precision.
 const eps=options.epsilon??.024
 if(!Number.isFinite(eps)||eps<=0)throw Error("Use a positive loss floor")
 const loss=tests.reduce((s,[id,w,d])=>s+Math.hypot(d,eps)*w,0)/weight
 const excess=tests.reduce((s,[id,w,d])=>s+w*d*d/(Math.hypot(d,eps)+eps),0)/weight
 const roll=Math.atan2(s,c)*180/Math.PI
 return {A,B,D,factor,roll,loss,excess,baseline:eps,profile:policy,reading,average:tests.reduce((s,a)=>s+a[2],0)/Math.max(1,tests.length)}
}
export function orient(ref){
  if(!ref.mirror)return ref
  if(!(ref.width>0))throw new Error("Reference width required for an explicit mirror")
  const flip=p=>p?[ref.width-p[0],p[1]]:null, copy={...ref}
  for(const key of ['eyes','iris','brows'])if(ref[key])copy[key]=ref[key].map(flip).reverse()
  for(const key of ['nose','chin','mouth','hair'])if(ref[key])copy[key]=flip(ref[key])
  if(ref.lids)copy.lids=ref.lids.map(p=>p?[ref.width-p[0],p[1],ref.width-p[2],p[3]]:null).reverse()
  return copy
}
