// Uses the legacy drawing coordinate system. A head at any other scale needs a new fit.
import * as T from 'three'
import {sat,ease,irisMaster,poses,brushes} from './linework.mjs'
import {ridgeX,corrective,viewStudy} from './view-fit.mjs'
import {facepaint} from './paint.mjs'

export function studyMaterial(isPanel,scale=1.){
 return new T.ShaderMaterial({
    side:T.DoubleSide,
    vertexShader:`
      ${isPanel?'attribute vec4 panel;':''}
      varying float cloth;
      varying vec3 n,v;
      void main(){
        vec4 p=modelViewMatrix*vec4(position,1.);
        n=normalMatrix*normal; v=-p.xyz;
        cloth=${isPanel?'smoothstep(-.055,.04,panel.x)':'1.'};
        gl_Position=projectionMatrix*p;
      }`,
    fragmentShader:`
      varying float cloth; varying vec3 n,v;
      void main(){
        vec3 N=normalize(n)*(gl_FrontFacing?1.:-1.);
        vec3 V=normalize(v);
        float a=dot(N,normalize(vec3(-.63,.64,.51)));
        float b=dot(N,normalize(vec3(.93,.2,-.38)));
        float rim=pow(1.-clamp(dot(N,V),0.,1.),3.);
        float shade=.625+.273*a+.069*min(1.,2.*max(0.,a))+.19*max(0.,b)+rim*.056;
        float band=mix(1.,.837,cloth)*${scale.toFixed(3)};
        gl_FragColor=vec4(vec3(shade*band)+vec3(-.013,.007,.014),1.);
      }`
 })
}
export const pixel=.000565
const {min,max,ceil,floor}=Math
export function project(items,W,H,capture) {
 const buf=new Float32Array(W*H)
 for(let o of items){
   const {attributes,index}=o.geometry,p=attributes.position,idx=index.array
   const points=new Float32Array(p.count*3)
   for(let i=0;i<p.count;i++){
     let x=p.getX(i)/pixel,y=310-p.getY(i)/pixel,z=p.getZ(i)/pixel
     capture(points,3*i,x,y,z)
   }
   for(let j=0;j<idx.length;j+=3){
     let k=idx[j]*3,l=idx[j+1]*3,m=idx[j+2]*3
     let x=points[k],y=points[k+1],h=points[k+2]
     let x1=points[l],y1=points[l+1],h1=points[l+2]
     let x2=points[m],y2=points[m+1],h2=points[m+2]
     let bottom=min(H-1,floor(max(y,y1,y2))),top=max(0,ceil(min(y,y1,y2)))
     let left=max(0,ceil(min(x,x1,x2))),right=min(W-1,floor(max(x,x1,x2)))
     if(left>right||top>bottom||max(h,h1,h2)<=0)continue
     x1-=x;x2-=x;y1-=y;y2-=y;h1-=h;h2-=h
     let area=x1*y2-x2*y1
     if(Math.abs(area)<.00001)continue
     for(let v=top;v<=bottom;v++)for(let u=left;u<=right;u++){
         let a=((u-x)*y2-(v-y)*x2)/area,b=((v-y)*x1-(u-x)*y1)/area
         if(a>=-.0001&&b>=-.0001&&a+b<=1.0001){
           const z=h+a*h1+b*h2
           let at=u+v*W
           if(z>buf[at])buf[at]=z
         }
     }
   }
 }
 return buf
}
export function faceContact(head){
 const n=720
 const z=project([head],n,556,(p,k,x,y,z)=>{p[k]=(x+180)*2;p[k+1]=(y-165)*2;p[k+2]=z})
 return (x,y)=>{
   let a=(x+180)*2,b=(y-165)*2,i=floor(a)+floor(b)*n
   a-=floor(a);b-=floor(b)
   return (z[i]*(1-a)+z[i+1]*a)*(1-b)+(z[i+n]*(1-a)+z[i+n+1]*a)*b
 }
}

function eyeRig(drawing,root,sampleDepth,signs) {
 const required=['aperture','brow','upper','lower','crease','profile-aperture','profile-upper','profile-crease']
 for (const key of required) {
   const p=drawing[key]
   if(!Array.isArray(p)||p.length!==(key==='lower'?14:26)||!p.every(Number.isFinite))
     throw Error('Check orbital drawing '+key)
 }
 if (!Array.isArray(drawing.iris)||drawing.iris.length!==6||!drawing.iris.every(p=>
    Array.isArray(p)&&p.length===4&&p.every(Number.isFinite)&&p[2]>0&&p[3]>0))
   throw Error('Provide six iris ellipse controls')
 const {max,min,sqrt,abs,sin,cos,PI}=Math
 const mix=(a,b,t)=>a+(b-a)*t
 function rgb(n){return [(n>>16)/255,((n>>8)&255)/255,(n&255)/255]}
 const blend=(a,b,t)=>[mix(a[0],b[0],t),mix(a[1],b[1],t),mix(a[2],b[2],t)]
 function colourRamp(stops){
  const list=stops.map(([v,c])=>[v,rgb(c)])
  return t=>{
    for(let j=1;j<list.length;j++){
       const [a,u]=list[j-1],[b,v]=list[j]
       if(t<=b)return blend(u,v,sat((t-a)/(b-a)))
    }
    return list[list.length-1][1]
  }
 }
 function cubic(p,t){
  const segments=(p.length-2)/6,k=Math.min(segments-1,Math.floor(segments*t)),off=k*6
  const z=segments*t-k,w=1-z
  const value=i=>p[off+i]*w*w*w+3*w*z*(w*p[off+2+i]+z*p[off+4+i])+z*z*z*p[off+6+i]
  return [value(0),value(1)]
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
 const bows=boundary('brow',44),folds=boundary('crease',54),rims=boundary('upper',84),lower=boundary('lower',32)
 const sideRims=boundary('profile-upper',84),sideFolds=boundary('profile-crease',54)
 const whites=colourRamp([[0,0xb5a2a3],[.14,0xf1edef],[.39,0xfcf9f8],[1,0xfffcfa]])
 // Original ink wash from the approved nine crops, evaluated on a
 // moving iris surface. Retain the pigment on export via vertex colours.
 let W,H,palette,irisTex
 function prepareIris(){
  if(irisTex)return
  const wash=irisMaster()
  W=wash.width;H=wash.height
  palette=wash.getContext('2d').getImageData(0,0,W,H).data
  irisTex=new T.CanvasTexture(wash)
  irisTex.flipY=false;irisTex.anisotropy=6
 }
 function washColor(u,v){
  const k=4*(Math.min(W-1,Math.floor(u*W))+W*Math.min(H-1,Math.floor(v*H)))
  return [palette[k]/255,palette[k+1]/255,palette[k+2]/255]
 }
 const eyeRing=rgb(0x372b2a),pupil=rgb(0x302629),reflection=rgb(0xfffffd),ghost=rgb(0xe9cbac)
 const brow=rgb(0x715146),crease=rgb(0x9f7c69),inner=rgb(0x69504b),outer=rgb(0x362c2d),bottom=rgb(0x946957)
 // Constant topology. Wide grids carry the curved globe; the thinner
 // bands follow the surface. Each strip is independently editable in Blender.
 const layout=[
  ['Sclera',48,9],['Limbus',40,3],['Iris',40,11],['Pupil',22,5],['Window',16,4],['Bounce',10,3],
  ['Waterline',32,1],['Upper',72,6],['Fold',54,2],['Brow',44,3],['Tail',12,6],['FringeA',8,1],['FringeB',8,1]
 ]
 function surface(sign,shade){
  const index=[],ranges={}
  let count=0
  for(const [name,n,m] of layout){
    const start=index.length
    for(let i=0;i<n;i++)for(let j=0;j<m;j++){
       // The corneal rim has an actual opening. Only the upper and lower
       // strips are drawn. Its two inner rails are exact copies of the
       // iris boundary, including during clipped or half-closed poses.
       if(name==='Limbus'&&j===1)continue
       const a=count+i*(m+1)+j,b=a+m+1
       if(sign>0)index.push(a,a+1,b+1,a,b+1,b)
       else index.push(a,b+1,a+1,a,b,b+1)
    }
    ranges[name]={offset:count,count:(n+1)*(m+1),n,m,start,length:index.length-start}
    count+=(n+1)*(m+1)
  }
  const g=new T.BufferGeometry()
  const attribute=()=>new T.BufferAttribute(new Float32Array(count*3),3).setUsage(T.DynamicDrawUsage)
  const positions=attribute(),colors=attribute()
  g.setIndex(index);g.setAttribute('position',positions);g.setAttribute('color',colors)
  g.setAttribute('eyeUV',new T.BufferAttribute(new Float32Array(count*2).fill(-1),2).setUsage(T.DynamicDrawUsage))
  let mesh=new T.Mesh(g,shade)
  mesh.name='Orbit.'+(sign>0?'L':'R')
  mesh.userData.eye=sign
  mesh.userData.parts=ranges
  mesh.userData.noShadow=true
  mesh.frustumCulled=false
  return {mesh,positions,colors,ranges}
 }
 function eyes(root,getZ,uniforms){
  prepareIris()
  const mat=new T.ShaderMaterial({side:T.DoubleSide,vertexColors:true,uniforms:{...uniforms,irisTex:{value:irisTex}},
    vertexShader:corrective+`
       attribute vec2 eyeUV; varying vec2 tea; varying vec3 ink;
       void main(){
         tea=eyeUV;ink=color;
         gl_Position=projectionMatrix*modelViewMatrix*vec4(shapedPoint(position),1.);
       }`,
    fragmentShader:`
       varying vec3 ink; varying vec2 tea; uniform sampler2D irisTex;
       uniform float warm,lightAmt;
       void main(){vec3 pigment=ink;if(tea.x>=0.)pigment=texture2D(irisTex,tea).rgb;gl_FragColor=vec4(pigment*lightAmt*mix(vec3(1.),vec3(1.021,.907,.891),warm),1.);}
    `
  })
  const clay=studyMaterial(false,1.03)
  const wire=new T.MeshBasicMaterial({color:0x4c3127,wireframe:true})
  const pair=[surface(-1,mat),surface(1,mat)]
  for(const {mesh}of pair)root.add(mesh)
  let key=''
  function update(a){
     const v=[a.s,a.q,a.sl,a.b,a.gx,a.gy,a.vergence,a.shut,a.joy,a.back,a.slope,a.side,a.orbit.x,a.orbit.y,a.orbit.z,a.orbit.w,a.balance.x,a.worry,a.tooth,a.glance,a.irisH,a.irisW,a.catchSide,a.intent,a.openness,a.pitch,a.clay,a.wire,a.fixedOrbit].map(k=>Math.round((k||0)*1000)).join()
     if(key===v)return
     key=v
     for(const e of pair){
        e.mesh.material=a.clay?clay:a.wire?wire:mat
        setEye(e,a,getZ)
        // Measure the actual lower margin AFTER the pose, blink and fit.
        // The cheek wash uses this anchor in the same space as the surface.
        const g=e.ranges.Sclera,P=e.positions,sign=e.mesh.userData.eye
        const lid=sign>0?uniforms.leftLid.value:uniforms.rightLid.value
        const row=i=>g.offset+(g.m+1)*i+g.m
        // The drawing uses a 64-interval eye. Sample it at the same
        // fractions when the vertex budget changes.
        const anchor=(i,axis)=>{
           const u=i*g.n/64,k=Math.floor(u)
           const read=j=>axis?P.getY(row(j)):P.getX(row(j))
           return mix(read(k),read(Math.min(k+1,g.n)),u-k)
        }
        const x=i=>anchor(i,0)*sign/pixel
        const y=i=>310-anchor(i,1)/pixel
        const roll=(y(43)-y(33))/Math.max(1.,x(43)-x(33))
        lid.set(x(38),y(38),Math.max(-.43,Math.min(.43,roll)),Math.max(.49,Math.min(1.06,(x(44)-x(20))/46.)))
        if(a.clay)e.mesh.geometry.computeVertexNormals()
     }
  }
  return {update,pair,dispose(){
     pair.forEach(o=>{root.remove(o.mesh);o.mesh.geometry.dispose()})
     mat.dispose();wire.dispose();clay.dispose();irisTex.dispose()
  }}
 }
 function setEye({positions,colors,ranges,mesh},a,getZ){
  const sign=mesh.userData.eye,tex=mesh.geometry.attributes.eyeUV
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
  // At the margins of the corneal patch use the exact subdivided surface.
  // The raised centre and the surface have the same head-space motion.
  function place(i,u,row,pad,tone,arch=0,under=false){
    const X=under?u:mapX(u)
    const x=sign*X
    let y=row,z=getZ(x,y)
    if(slope){
       const reference=186+20*ease(271,241,row)
       for(let k=0;k<2;k++){y=row-slope*(z-reference);z=getZ(x,y)}
    }
    positions.setXYZ(i,x*pixel,(310.-y)*pixel,(z+pad+arch)*pixel)
    colors.setXYZ(i,tone[0],tone[1],tone[2])
  }
  const reachDome=ease(.21,.79,far)
  function dome(x,y){
    const p=(x-76.)/45.,v=(y-319.)/39.
    return .385+2.01*max(0,1.-p*p-v*v)*(1.-wink)*(1.-.69*reachDome)
  }
  const globe=ranges.Sclera
  for(let i=0;i<=globe.n;i++){
     const t=.5-.5*cos(i*PI/globe.n)
     const x=mix(42,130,t),ty=topY(x),by=wink===1?ty:lowY(x)
     const start=globe.offset+i*(globe.m+1)
     for(let j=0;j<=globe.m;j++){
        const frac=j/globe.m,v=mix(ty,by,frac)
        place(start+j,x,v,dome(x,v),whites(frac))
     }
  }
  // Both eyes aim at the same target. A single window is reflected on
  // the same screen side of the two corneas, not mirrored with the lids.
  const iris=drawing.iris
  const reach=ease(.3,.74,far)
  // The raised cheek on a broad grin should leave the lower edge
  // of the iris above the waterline, with both pupils tracking together.
  const gleam=sat(a.tooth||0)*(1.-ease(.29,.693,turn))*(1.-wink)
  const roundView=1.-ease(.57,.916,turn)
  const upward=ease(.03,.63,-gy)*(1.-.71*read)
  const notice=ease(.009,.19,a.openness||0)
  const H=mix(1.,a.irisH??(.943-.103*upward-.047*notice-.084*intent+.057*read),roundView*(1.-gleam))
  const W=mix(1.,a.irisW??(.978-.044*upward-.021*notice-.051*intent+.022*read),roundView*(1.-gleam))
  // A glance recruits more of the horizontal rotation of the eyes.
  // Keep the two pupils coupled; the foreshortened temporal margin
  // gains apparent width as the gaze turns towards it.
  const glance=sat(a.glance||0)*sat(sign*gx)*edge
  const X=iris[0][0]-1.58+28.78*glance+sign*gleam*2.53-1.42*far*gleam-2.62*written+.86*near+(sign*gx-(a.vergence||0))*18.2*(1.-.77*edge-.46*reach-.17*ease(.12,.549,near)*(1.-edge))+(10.66+5.24*a.balance.y-7.37*ease(.14,.57,far)*ease(.79,.57,far)-6.93*farThird)*reach+1.11*near+(2.46+3.46*a.balance.y)*ease(.39,.754,near)*(1.-edge)+14.22*a.back*ease(.19,.54,near)
  const Y=203.72-3.56*gleam-1.79*upward*roundView*(1.-gleam)-3.8*heightGain-6.16*intent+.18*far+iris[0][1]+gy*13.21+sl*5.01-3.16*happy+.31*far+1.93*near-1.4*read
  const xx=a.fixedOrbit?1.02:W*(1.+glance*0.221)*(.965+.0235*gleam-.016*smileLean-.086*written+.16*heightGain+.031*meeting-.015*far-.105*farThird+.028*ease(.29,.75,near)*(1.-.8*lowLook)*(1.-edge)-.246*edge+.049*reach+.129*a.back*ease(.19,.54,near))
  const yy=H*(1.004-.117*far-.031*max(0,-sl))*(1.+.82*heightGain-.107*gleam-.031*smileLean)
  const innerX=iris[1][2]*xx,innerY=iris[1][3]*yy
  // Tuck the axis of the cornea under the arch. Solve intersections
  // again after shear, keeping every limbal vertex inside the moving lid.
  const slopeIris=-(.121+.121*a.balance.y)*ease(.21,.712,near)*(1.-edge)
                -.121*edge-.142*reach
  // Each circular patch is clipped against the eyelids as geometry.
  // Collapsing concealed rows preserves topology for the animation keys.
  function disc(label,cx,cy,rx,ry,pad,tone){
    const {offset,n,m}=ranges[label]
    const lo=max(42,min(130,cx-rx)),hi=max(42,min(130,cx+rx))
    for(let i=0;i<=n;i++){
       const x=mix(lo,hi,.5-.5*cos(i*PI/n))
       const r=(x-cx)/rx,h=sqrt(max(0,1-r*r))*ry
       let upper=cy-h,under=cy+h
       const along=y=>max(42,min(130,x+slopeIris*(y-Y)))
       for(let k=0;k<3;k++){
          const p=along(upper),q=along(under)
          upper=min(max(topY(p),cy-h),lowY(p))
          under=min(max(topY(q),cy+h),lowY(q))
       }
       // At full closure, independent fixed-point solves on the tilted iris
       // can miss each other by a fraction of a pixel. Make each column
       // coincide exactly on the seam, preserving the open-eye topology.
       if(wink===1)upper=under=blinking(along((upper+under)*.5))
       else if(under<upper)upper=under
       const first=offset+i*(m+1)
       if(label==='Limbus'){
          const inner=ranges.Iris,from=inner.offset+i*(inner.m+1)
          const a=along(upper),b=along(under)
          place(first,a,upper,dome(a,upper)+pad,eyeRing)
          place(first+3,b,under,dome(b,under)+pad,eyeRing)
          for(let k=0;k<2;k++){
             const id=from+k*inner.m
             positions.setXYZ(first+1+k,positions.getX(id),positions.getY(id),positions.getZ(id))
             colors.setXYZ(first+1+k,...eyeRing)
          }
          continue
       }
       for(let j=0;j<=m;j++){
         const y=mix(upper,under,j/m)
         let color=tone
         if(label==='Iris'){
             const u=(x-X)/innerX,v=(y-Y)/innerY
             const lu=.5+u*27.07/72.,lv=.5+v*35.73/88.
             tex.setXY(first+j,lu,lv);color=washColor(lu,lv)
         }
         const D=along(y)
         place(first+j,D,y,dome(D,y)+pad,color)
       }
    }
  }
  disc('Iris',X,Y,innerX,innerY,.521,null)
  disc('Limbus',X,Y,iris[0][2]*xx,iris[0][3]*yy,.332,eyeRing)
  disc('Pupil',X-.2*xx,Y+.2*yy,iris[3][2]*xx/Math.sqrt(W)*(1.015+.104*gleam-.065*ease(.06,.29,far)-.097*ease(.581,.724,far)-.19*ease(.805,.909,far)),iris[3][3]*yy/Math.sqrt(H)*1.011,.728,pupil)
  const windowSide=(a.catchSide||1)*sign
  const glint=mix(windowSide*(-17.65+5.74*reach-4.18*meeting-2.1*ease(.682,.784,far)*ease(.897,.816,far)),1.85+5.27*a.back,edge)
  disc('Window',X+glint*xx,Y-(18.47-2.24*gleam+2.26*far-.87*gy)*yy,(8.39-.35*gleam-2.56*edge-2.65*farThird-.42*meeting)*xx/Math.sqrt(W),(8.27+.65*gleam-1.89*far)*yy/Math.sqrt(H),.944,reflection)
  disc('Bounce',X+sign*4.78*xx,Y+21.69*yy,iris[5][2]*xx*.953,iris[5][3]*yy*.934,.797,ghost)
  const {Waterline:down,Upper:up,Fold:lid,Brow:line,Tail:tail}=ranges
  for(let i=0;i<=down.n;i++){
     const [x,y,p,r]=lower[i]
     for(let j=0;j<=down.m;j++){
        const u=j/down.m,X=mix(x,p,.5),f=i/down.n
        const weight=(1.-wink)*sin(f*PI)**.71
        const y0=lowY(X)
        const y1=y0+(u-.36)*(.984+.49*f)*weight
        place(down.offset+i*(down.m+1)+j,X,y1,dome(X,y0)+.71*weight,bottom)
     }
  }
  // Cross-section of the upper rim returns into the socket. Unlike
  // a floating stroke, it still has a connected underside in profile.
  const courses=up.n+tail.n
  for(let i=0;i<=courses;i++){
     const f=i/courses
     const side=sideRims[i],front=rims[i]
     const x=mix(side[0],front[0],written),y=topAt(x)
     const X=mix(side[2],front[2],written),Y=mix(side[3],front[3],written),h=topY(x,y)
     const peak=sin(f*PI)**.64
     const width=.957+.05*far-.44*wink+.03*ease(.45,.88,f)*(1.-wink)
     for(let j=0;j<=up.m;j++){
        const angle=2*PI*j/up.m
        const v=.5-.5*cos(angle)
        const widthX=mix(x,X,(1.-wink)*v)+wink*edge*2.31*(1-f)**2
        const under=mix(f,f*f*(1.16-.16*f),.95*edge)
        const w=mix((5.71+.46*near)*sin(PI*under)**.72,(8.72+.68*near+.35*far)*sin(under*PI)**.85*(.82+.32*under),laugh)
        const H=h+v*mix((Y-y)*width,-w,wink)
        let depth=1.025+peak*(1.84+3.36*sin(angle))*(1.-.76*wink)
        depth*=a.fixedOrbit?.601:1.-.54*far
        if(j===up.m)depth=-.15
        const tint=blend(outer,inner,(.7-.53*laugh)*ease(.287,0.,f))
        // The outer end is an uninterrupted continuation of this rim.
        // Keep separate rig groups for the editor, with coincident
        // last/first sections along all eleven cross-section samples.
        const index=i<=up.n?up.offset+i*(up.m+1)+j:tail.offset+(i-up.n)*(tail.m+1)+j
        place(index,widthX,H,depth,tint,dome(widthX,h)-.36)
        if(i===up.n){
          positions.setXYZ(tail.offset+j,positions.getX(index),positions.getY(index),positions.getZ(index))
          colors.setXYZ(tail.offset+j,...tint)
        }
     }
  }
  for(let [strip,hx,z1,up] of [[ranges.FringeA,51.,10.,-1.05],[ranges.FringeB,56.3,11.13,-2.27]]){
    const H=topY(hx)-2.23*(1.-wink),s=.714*(1.-wink)*ease(.747,.984,near)
    for(let j=0;j<=strip.n;j++){
      const t=j/strip.n
      for(let i=0;i<=strip.m;i++){
         const q=(i-1)*(1.-t*t)*s
         const px=hx-t*s*3.24+q*.58,py=H+(up*t-1.14*sin(t*PI))*s+q*.91
         // Collapse the open lash on the rim, move it with the blink,
         // then grow a short, fine flick on the outside of the smile.
         const outerSide=strip===ranges.FringeA
         const settle=ease(.39,.945,wink)
         const tip=settle*(.43+.57*joy)*(1.-.73*far)*(1.-.44*edge)
         const anchor=outerSide?122.7:118.9
         const u=mix(px,anchor+tip*t*(outerSide?10.7:8.1),ease(.39,.73,wink))
         const hi=topY(anchor)-(outerSide?1.81:3.16)-(outerSide?.84:2.19)*t+1.25*t*(1.-t)
         const v=mix(py,hi+(i-1)*tip*(1-t**1.56)*(outerSide?.97:.68),ease(.39,.73,wink))
         place(strip.offset+j*(strip.m+1)+i,u,v,1.67+s*(2.26+z1*t),outer)
      }
    }
  }
  for(let i=0;i<=lid.n;i++){
     const [x,y,X,Y]=sideFolds[i].map((v,k)=>mix(v,folds[i][k],written))
     for(let j=0;j<=lid.m;j++){
        const v=j/lid.m,x1=mix(x,X,v)
        const y1=mix(y,Y,v)+top-intent*(11.6*(x1-86.)/44.-2.)+.81*sl-3.37*tender+-.43-.15*far
        const dy=wink*(301+19*((x1-87.)/48.)**2-y1)
        const r=1.-ease(.33,.84,wink)
        // The short, warm crease sits above the closed lash. Its ends
        // taper off before reaching either corner of the eye.
        const f=i/lid.n,shortX=84.+(mix(x,X,.5)-84.)*.734
        const a1=blinking(shortX)-9.97-4.03*laugh+(v-.5)*1.24*sin(f*PI)**.62+1.28*(f-.5)
        const w=ease(.47,.99,wink)
        const pad=mix(.753+.49*sin(v*PI)-(1-r)*6.87,.84+.12*sin(v*PI),w)
        place(lid.offset+i*(lid.m+1)+j,mix(x1,shortX,w),mix(y1+dy,a1,w),pad,blend(crease,rgb(0xb17a61),w))
     }
  }
  // The small lift begins on one brow as she watches for a response.
  // Tails relax independently. In a broad laugh the cheeks take over.
  const quietBrow=(1.-.88*laugh)*(1.-.43*wink)*(1.-.81*read)
  const liftBrow=quietBrow*sign*(1.78+3.6*sat(q+.11*happy))
  const move=-.87-3.29*(1.-tender)+2.55*sl-17.6*b-5.23*lightness-1.24*joy-1.22*far+14.5*concern
  const rise=.033*lightness+.006*happy+.283*concern+.059*joy
  // The projected temple has less room than a flat front drawing.
  // Shorten the two ends about different pivots. As the head turns,
  // the brow crest stays above the pupil, with space before the fringe.
  const returnArc=ease(.03,.72,near)
  const lateral=ease(.535,.992,near)
  const insideLift=4.12+.53*returnArc+24.46*lateral
  const upView=ease(.8,18.9,Math.max(0.,a.pitch||0))
  // Keep the tail separate when a raised brow approaches a tilted lock.
  const templeSpace=1.6+2.53*upView+2.38*sat(2.64*b+.26*q)
  const taper=13.75+4.53*returnArc+4.35*ease(.061,.324,near)*(1.-lateral)+12.59*lateral-4.17*ease(.53,.79,near)*(1.-lateral)+templeSpace*ease(.11,.63,near)
      +lateral*(.79+2.72*upView)
  const widthLoss=insideLift+taper
  // As the gaze goes sideways the medial end relaxes outward.
  // Leave the fine outer tip in the clear under the descending part.
  const observe=ease(.23,1.12,abs(gx))*quietBrow*(1.-intent)*(1.-concern)
  const release=ease(.102,.41,turn)*(1.-ease(.54,.79,turn))*observe
  for(let i=0;i<=line.n;i++){
     const [x,y,X,Y]=bows[i]
     const f=i/line.n
     for(let j=0;j<=line.m;j++){
        const v=.5+(j/line.m-.5)*(.81-.103*laugh+.037*sign*quietBrow-.134*ease(.5,1,f)+.114*intent)
        const u1=mix(x,X,v)
        const a1=89+(u1-86)*(.942+.062*tender)+insideLift-widthLoss*sat((u1-32.)/103.)
        const across=ease(.21,.56,far)*(1.-ease(.59,.808,far))
        const atTemple=sat(((x+X)*.5-32.)/103.)
        const wrap=ease(.23,.561,near)*(1.-ease(.65,.808,near))
        // Let the root lead a glance and keep the thinner end above the eye.
        const U=(7.35-4.91*atTemple)*glance+intent*(7.6*far-6.82*near)*(1.-edge)+mix(a1,ridgeX(a1,sign,a),.843)+release*(10.17-8.33*atTemple**2)+wrap*(5.74-3.93*atTemple)*(1.-.72*intent)-4.53*ease(.32,.77,far)+1.02*meeting+3.49*far
                        +across*(.89-1.53*atTemple)-6.24*ease(.421,.633,far)*ease(.862,.68,far)*atTemple
        const relax=wink*(1.-joy)
        const crown=sin(f*PI)**1.16*(3.16+2.16*near)
        const drift=-liftBrow*(1.-.74*f)+quietBrow*(1.42*sign*sin(PI*f)+.78*(f-.5))+.97*happy*ease(.64,1,f)
        const baseY=mix(y,Y,v)
        // The reference path has unequal cubic spans. A scowl is a
        // nearly straight diagonal in physical space, not in curve time.
        const medial=sat(((x+X)*.5-32.)/103.)
        const gather=intent*(87.58-49.87*medial-2.34*sin(PI*medial)-(y+Y)*.5)+.17*concern*sin(f*PI)
        const V=196.75+release*(7.68*far-3.22*near)+across*(11.42-10.09*atTemple-4.73*atTemple**5+.61*sin(PI*atTemple))*(1.-.75*intent)+gather+drift+baseY-(7.7+1.16*wink+2.74*happy)*lateral*ease(.33,1,f)+(28.-baseY)*(.052*returnArc+.174*lateral)-relax*(1.-.672*lateral)*(crown+2.13*(f-.45))-4.82*laugh*near*sin(f*PI)**1.09+move+(a1-84)*rise+(.108*ease(.27,.8,far))*(30.-mix(y,Y,v))
        place(line.offset+i*(line.m+1)+j,U,V,.514+.64*sin(v*PI)*sin(f*PI),brow,0,true)
     }
  }
  // Open surfaces meet on identical vertices at full closure. Do not
  // submit their zero-area triangles to the rasterizer during a blink.
  const start=wink===1?ranges.Waterline.start:0
  mesh.geometry.setDrawRange(start,mesh.geometry.index.count-start)
  positions.needsUpdate=colors.needsUpdate=tex.needsUpdate=true
 }
 return eyes(root,sampleDepth,signs)
}

// face is a detached, evaluated, indexed Three.js mesh in head-local coordinates.
// Occlusion is supplied by the caller; no artwork or actor files are read here.
export function mountFace(face,drawing,{occlusion,rect=[0,0,1,1],density=3,dynamic=false}={}){
 if(!face?.isMesh||!face.geometry.index||!['position','normal','uv'].every(k=>face.geometry.hasAttribute(k)))
   throw Error('Use an indexed head with position, normal and uv')
 if(!occlusion?.isTexture||rect.length!==4||!rect.every(Number.isFinite))
   throw Error('Supply the occlusion texture and UV rectangle [x,y,w,h]')
 const root=face,old=face.material,brush=brushes(density,dynamic)
 const uniform={surfaceStudy:{value:0},eyePos:{value:new T.Vector3()},lipMotion:{value:new T.Vector2()},
   leftLid:{value:new T.Vector4(103,354,-.11,1)},rightLid:{value:new T.Vector4(103,354,-.11,1)},
   tear:{value:0},browSignals:{value:new T.Vector4()},optics:{value:new T.Vector4()},balance:{value:new T.Vector4()},orbit:{value:new T.Vector4()},form:{value:new T.Vector4()},tiltFit:{value:new T.Vector4()},occlusion:{value:occlusion},palm:{value:new T.Matrix4()},press:{value:0},pressMap:{value:null},side:{value:0},slope:{value:0},sun:{value:new T.Vector3()},warm:{value:0},lightAmt:{value:1},sway:{value:new T.Vector3()},articulation:{value:new T.Vector3()},relax:{value:0}}
 const irises=eyeRig(drawing,root,faceContact(face),uniform)
 const {main,outline}=facepaint(brush,uniform)
 main.uniforms.uvFrame={value:new T.Vector4(...rect)}
 const hull=new T.Mesh(face.geometry,outline)
 hull.name='Ink';hull.userData.noShadow=true
 const clay=studyMaterial(false,1.195)
 const wire=new T.MeshBasicMaterial({color:0x846d54,wireframe:true})
 face.add(hull)
 function set(cfg={}){
    if(cfg.pose && !Object.hasOwn(poses,cfg.pose))throw Error('Unknown pose '+cfg.pose)
    if(cfg.press && !face.geometry.hasAttribute('handRoom'))throw Error('Supply handRoom before enabling palm contact')
    uniform.press.value=cfg.press??0
    uniform.surfaceStudy.value=cfg.nohair?1:0
    const angle=cfg.angle||0
    const side=Math.sin(angle*Math.PI/180)
    const back=T.MathUtils.smoothstep(Math.abs(angle),78,122)
    const slope=T.MathUtils.clamp((cfg.pitch||0)*Math.PI/180,-.57,.57)*.719*T.MathUtils.smoothstep(Math.cos(angle*Math.PI/180),.36,.91)
    uniform.slope.value=slope
    const elev=(cfg.pitch||0)*Math.PI/180
    uniform.eyePos.value.setFromSphericalCoords(cfg.range||1.78,Math.PI*.5-elev,angle*Math.PI/180)
    const shape=viewStudy(angle,cfg.pitch,cfg.range,cfg.correct,cfg.gy??poses[cfg.pose]?.gy??0,slope)
    for(let key of ['orbit','form','tiltFit','balance','optics'])uniform[key].value.copy(shape[key])
    const a={back,slope,...shape,...poses[cfg.pose||'calm'],...cfg,side}
    uniform.optics.value.y=cfg.fixedOrbit?0:1
    uniform.browSignals.value.set(a.shut||0,a.sl||0,a.q||0,a.joy||0)
    uniform.tear.value=a.tear||0
    uniform.side.value=side;uniform.warm.value=cfg.warm??0
    uniform.lightAmt.value=cfg.fill??1
    uniform.sun.value.copy(cfg.sun||new T.Vector3(-.61,.55,.34))
    uniform.sway.value.fromArray(cfg.wind||[0,0,0])
    uniform.articulation.value.set(Math.min(1,(a.o||0)+(a.speech||0)*.71),a.s,a.flush??Math.max(0,a.s))
    uniform.lipMotion.value.set(Math.sin((cfg.pitch||0)*Math.PI/180),a.lilt||0)
    brush.animate(a);irises.update(a)
    face.material=cfg.clay?clay:cfg.wire?wire:main
    hull.visible=!(cfg.clay||cfg.wire||cfg.noline)
    return a
 }
 function dispose(){
   face.remove(hull);face.material=old
   irises.dispose()
   for(const obj of [main,outline,clay,wire,brush.mouth.t,brush.ears.t])obj.dispose()
 }
 set()
 return {set,dispose,uniform,brush,irises,hull}
}
