// Runtime eye geometry on the historical drawing coordinates.
// Supply your own two closed Bezier paths and a depth sampler from the subdivided head.
const {max,min,sqrt,abs,sin,cos,PI}=Math
const mix=(a,b,t)=>a+(b-a)*t
const sat=x=>min(1,max(0,x))
function ease(a,b,x){const t=sat((x-a)/(b-a));return t*t*(3-2*t)}
function cubic(p,t){
 const segments=(p.length-2)/6,k=Math.min(segments-1,Math.floor(segments*t)),off=k*6
 const z=segments*t-k,w=1-z
 const value=i=>p[off+i]*w*w*w+3*w*z*(w*p[off+2+i]+z*p[off+4+i])+z*z*z*p[off+6+i]
 return [value(0),value(1)]
}

export function eyeSampler(drawing) {
 for(const name of ['aperture','profile-aperture']){
   const p=drawing[name]
   if(!Array.isArray(p)||p.length<14||(p.length-2)%12||!p.every(Number.isFinite)||
       p[0]!==p.at(-2)||p[1]!==p.at(-1))
     throw new Error(name+' must be a closed cubic loop with equal segment counts per half')
 }
// Split each loop into two curves, oriented tear duct to temple.
function boundary(name,n){
 let v=drawing[name]
 return Array.from({length:n+1},(_,j)=>{
   const t=j/n
   return [...cubic(v,t*.5),...cubic(v,1.-t*.5)]
 })
}
function tabulate(curve){
 const q=new Float32Array(1025)
 let k=0
 for(let j=0;j<=1024;j++){
    const x=42+88*j/1024
    while(k<curve.length-2&&curve[k+1][0]<x)k++
    const [u,f]=curve[k],[v,g]=curve[k+1]
    q[j]=mix(f,g,sat((x-u)/max(.0001,v-u)))
 }
 return x=>{
   const p=sat((x-42)/88)*1024,i=min(1023,p|0)
   return mix(q[i],q[i+1],p-i)
 }
}
const arc=boundary('aperture',512),highAt=tabulate(arc),lowAt=tabulate(arc.map(p=>p.slice(2)))
const rearArc=boundary('profile-aperture',512),topSide=tabulate(rearArc),bottomSide=tabulate(rearArc.map(p=>p.slice(2)))
 return function pose(sign, a={}, getZ, ridgeX=x=>x, pixel=.000565){
  if(abs(sign)!==1 || typeof getZ!=='function')throw new Error('supply sign (+1 or -1) and depth sampler')
 const {sl=0,s=.36,q=0,b=0,shut=0,joy=0,gx=0,gy=0,slope=0,side=0}=a
 const near=max(0,side*sign),far=max(0,-side*sign),turn=abs(side)
 const happy=ease(.36,1,s),wink=sat(shut),lightness=sign*q
 const intent=sat(a.intent||0),concern=sat(a.worry||0)
 // Keep the straight relaxed blink. In a full laugh the lifted cheek
 // presses the eye shut earlier, with a more pronounced tapered margin.
 const laugh=ease(.16,.927,joy)*ease(.39,.94,shut)
 const read=ease(.27,.78,gy),edge=ease(.66,.977,near)
 const tender=ease(.55,.936,turn),lowLook=ease(.4,.83,turn)*read
 const meeting=ease(.3,.6,far)*(1.-ease(.65,.826,far))
 const farThird=ease(.54,.83,far)
 // Let the lifted cheek compress the near opening in a toothy smile.
 // Use the signed head angle so it changes sides smoothly through zero.
 const smileLean=sign*sat(a.tooth||0)*side/Math.hypot(.113,side)*(1.-ease(.20,.475,turn))
 const wide=a.fixedOrbit?.863:.964+.036*far-.094*ease(.21,.62,near)+.091*ease(.76,1,near)-.068*smileLean
 const mapX=x=>ridgeX(88.47+2.44*far+4.42*farThird-(a.fixedOrbit?4.64:0.)-2.56*(1.-ease(.16,.731,turn))+(x-85.-wink*edge*9.51*ease(66.,131.,x))*wide-1.52*far-3.32*tender-1.41*lowLook,sign,a)
 // In a three-quarter view the near opening stays rounder than a
 // perspective projection of the front contour. Lift the upper margin
 // a little more than the lower, retaining both canthi and the spacing
 // of the pupils. A squint or a downward look takes precedence.
 const openArc=ease(.014,.36,turn)*(1.-ease(.46,.859,turn))
 const room=(1.-.71*ease(.10,.53,sl))*(1.-.43*read)
 const heightGain=(.039*(1.-ease(.48,.875,turn))+(.042+.077*ease(.03,.364,near))*openArc)*room+(a.openness||0)+.07*smileLean
 const liftLid=heightGain*42.56
 // The medial opening is wider. Its apex sits toward the nose and
 // the temporal margin wraps down over the globe, including the tip.
 // Gradually transfer to the narrower arched profile on a turn.
 const written=(1.-ease(.34,.88,turn))*(1.-.39*ease(.018,.41,turn))*(1.-.26*ease(.46,.97,wink))
 const topAt=x=>mix(topSide(x),highAt(x),written)
 const bottomAt=x=>mix(bottomSide(x),lowAt(x),written)
 const listen=(1.-.84*wink)*(1.-.74*read)*(1.-.53*tender)
 const top=202.85+intent*4.56-liftLid+.83*(1.-written)+.65*far+sl*20.4-2.38*lightness+listen*(.54*sign+.62*happy)+2.77*happy+4.67*tender+1.47*ease(.27,.821,turn)*(1.-edge)
 const low=202.45+heightGain*34.77-.69*far-5.65*happy-3.41*max(0,sl)-.27*lightness-2.01*tender
 const blinking=x=>{
    const f=sat((x-42.)/88.)
    const d=2.*mix(f,f*f*(.88+.12*f),.84*edge)-1.
    // Smile and ordinary blink have different crests.
    return mix(336.84-10.31*d*d-(.852+5.64*edge)*d-.47*d*d*d,318.16+(12.84-5.64*edge)*d*d+(3.01-1.1*edge)*d-1.45*d*d*d-2.31*lightness,joy)
 }
 // Narrow openings need a softer turn at the temple. Carry the bend
 // into the outer thirds instead of reversing the arcs at the pupil.
 const narrow=ease(0.065,0.182,sl)*ease(.09,.45,far)
 function topY(x,y=topAt(x)){
   const d=(x-86.)/44.
   return mix(y+top-intent*(11.6*d-2.)+(low-top)*d*d*.31*(1.-0.48*narrow*(1.-d*d))-3.88*d*mix(ease(-.04,.39,d),.5+.5*d,0.96*narrow)*far+2.49*d*tender,blinking(x),wink)
 }
 function lowY(x){
   const d=(x-86.)/44.
   const meet=far*d*d*(-2.32+(d<0?2.32:-1.56)*d**6)
   return mix(bottomAt(x)+low+meet+(top-low)*d*d*.69*(1.-0.47*narrow*(1.-d*d))+2.49*d*tender,blinking(x),wink)
 }
  const xyz=(u,row,pad)=>{
    const x=sign*mapX(u)
    let y=row,z=getZ(x,y)
    if(slope){
      const reference=186+20*ease(271,241,row)
      for(let k=0;k<2;k++){y=row-slope*(z-reference);z=getZ(x,y)}
    }
    if(!Number.isFinite(z))throw new RangeError('No depth at eye position')
    return [x*pixel,(310.-y)*pixel,(z+pad)*pixel]
  }
 const reachDome=ease(.21,.79,far)
 function dome(x,y){
   const p=(x-76.)/45.,v=(y-319.)/39.
   return .385+2.01*max(0,1.-p*p-v*v)*(1.-wink)*(1.-.69*reachDome)
 }
  function patch({disc=null,pad=0,tilt=0,n=48,m=16}={}){
    if(!Number.isInteger(n)||!Number.isInteger(m)||n<1||m<1)throw new RangeError('Grid resolution')
    if(disc && (disc.length!==4||!disc.every(Number.isFinite)||disc[2]<=0||disc[3]<=0))throw new RangeError('Disc dimensions')
    const positions=[], index=[], uv=[]
    const [cx,cy,rx,ry]=disc||[86,0,44,0]
    const lo=max(42,min(130,cx-rx)),hi=max(42,min(130,cx+rx))
    for(let i=0;i<=n;i++){
      const x=mix(lo,hi,.5-.5*cos(i*PI/n))
      const along=y=>disc?max(42,min(130,x+tilt*(y-cy))):x
      let upper=topY(x),under=lowY(x)
      if(disc){
        const r=(x-cx)/rx,h=sqrt(max(0,1-r*r))*ry
        upper=cy-h;under=cy+h
      for(let k=0;k<3;k++){
         const p=along(upper),q=along(under)
         upper=min(max(topY(p),cy-h),lowY(p))
         under=min(max(topY(q),cy+h),lowY(q))
      }
      }
      if(wink===1)upper=under=blinking(along((upper+under)*.5))
      else if(under<upper)upper=under
      for(let j=0;j<=m;j++){
        const y=mix(upper,under,j/m),D=along(y)
        positions.push(...xyz(D,y,dome(D,y)+pad))
        uv.push(...(disc?[.5+(x-cx)/(2*rx),.5+(y-cy)/(2*ry)]:[i/n,j/m]))
        if(i===n||j===m)continue
        const id=i*(m+1)+j, next=id+m+1
        if(sign>0)index.push(id,id+1,next+1,id,next+1,next)
        else index.push(id,next+1,id+1,id,next,next+1)
      }
    }
    return {positions:new Float32Array(positions),uv:new Float32Array(uv),index}
  }
  return {patch, topY, lowY, blinking, mapX}
 }
}
