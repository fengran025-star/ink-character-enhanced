// Three.js garment modules. Units are cm on the pattern, metres on the shared chair.
import * as T from 'three'
import {guideNormals} from './uniform.mjs'
import {slowWave} from './dynamics.mjs'
const PI=Math.PI, TAU=PI*2, {sin,cos,abs,pow,sqrt,max,min,atan2}=Math
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z), P=a=>a.isVector3?a:V(...a)
const clamp=(x,lo=0,hi=1)=>max(lo,min(x,hi)),mix=(a,b,t)=>a+(b-a)*t
const smooth=(a,b,x)=>{x=clamp((x-a)/(b-a));return x*x*(3-2*x)}
const rgb=c=>{if(Array.isArray(c))return c;if(typeof c==='string')c=parseInt(c.replace('#',''),16);return[(c>>16&255)/255,(c>>8&255)/255,(c&255)/255]}
const col=c=>V(...rgb(c))
const tint=(c,f)=>rgb(c).map(v=>v*f)
const blend=(a,b,t)=>rgb(a).map((x,i)=>mix(x,rgb(b)[i],t))
const group=(p,x=0,y=0,z=0)=>{let g=new T.Group();g.position.set(x,y,z);if(p)p.add(g);return g}
function mesh(parent,geo,mat,x=0,y=0,z=0){
 let obj=new T.Mesh(geo,mat);obj.position.set(x,y,z);parent.add(obj);return obj
}
const shader=(vertexShader,fragmentShader,uniforms={},extra={})=>new T.ShaderMaterial({vertexShader,fragmentShader,uniforms,...extra})
const uni=value=>({value})
export const env={
 light:uni(V(-.62,.65,-.45).normalize()), warmth:uni(0),time:uni(0),wind:uni(.4), resolution:uni(new T.Vector2(1280,720)),
}
function outline(parent,geo,r=.04,c=0x4b2a38,material=null){
 let m=material||shader(`
 uniform float bold;
 void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position+normal*bold,1.);}
 `,`uniform vec3 ink;void main(){gl_FragColor=vec4(ink,1.);}`,{bold:uni(r),ink:uni(col(c))},{side:T.BackSide})
 return mesh(parent,geo,m)
}
export const contactNear=.1,contactFar=8
export const actorContact=`
float actorContact(vec3 p,float reach,float radius){
  vec3 centre=(personMatrix*vec4(p,1.)).xyz*.5+.5;
  float edge=max(abs(centre.x-.5),abs(centre.y-.5));
  if(edge>.49||centre.z<.01||centre.z>.99)return 0.;
  float shade=0.;
  for(int i=0;i<8;i++){
     float a=float(i)*2.4;
     vec2 uv=centre.xy+vec2(sin(a),cos(a))*radius*sqrt(float(i));
     float gap=${contactFar-contactNear}*(centre.z-textureLod(castTex,uv,0.).r);
     shade+=smoothstep(.004,.018,gap)*(1.-smoothstep(.25*reach,reach,gap))*.125;
  }
  return shade*(1.-smoothstep(.42,.49,edge));
}`
export const chair={width:.402,depth:.38,height:.034,round:.015,z:0,top:.445}

export function makeSkirt(centre,{hipHeight=76.6,seat=chair,castTex,personMatrix}={}){
 const M={hip:hipHeight},chair=seat
const N=16,S=9,W=N*S,H=20
const vert=`
varying vec3 n,pt;
varying vec2 line;
void main(){
  n=normalize(mat3(modelMatrix)*normal);
  pt=(modelMatrix*vec4(position,1.)).xyz;
  line=uv;
  gl_Position=projectionMatrix*viewMatrix*vec4(pt,1.);
}`
const frag=`
varying vec3 n,pt;
varying vec2 line;
uniform float warmth;
uniform bool seated;
uniform vec3 light;
uniform sampler2D castTex;
uniform mat4 personMatrix;
${actorContact}
float s(float a,float b,float x){float v=clamp((x-a)/(b-a),0.,1.);return v*v*(3.-2.*v);}
void main(){
  vec3 N=normalize(n)*(gl_FrontFacing?1.:-1.);
  float nv=max(dot(N,normalize(cameraPosition-pt)),0.);
  float l=dot(light,N)*.693+.423*N.y;
  float h=clamp(line.y,0.,1.);
  float q=fract(line.x);
  float crisp=1.-s(.032,.161,fwidth(line.x));
  float ink=(1.-s(.007,.034+fwidth(line.x),abs(q-.926)))*crisp;
  float turn=s(.04,.52,q)*(1.-s(.84,1.,q));
  float panel=s(.0,.21,q)*s(.975,.79,q);
  float f=.39*s(-.51,.18,l)+.42*s(-.88,.94,l)+.19*s(.3,.82,l);
  vec3 dye=mix(vec3(.171,.179,.253),vec3(.309,.314,.393),f);
  vec3 uvw=(personMatrix*vec4(pt+N*.0018,1.)).xyz*.5+.5;
  // A single-layer light map cannot see through a hand resting on the
  // tabletop. Under the desk use the sewn waist seam and fold cavities
  // for local shade. Keep the projected hand contact when standing.
  float occl=seated?s(.31,.055,h)*(.68-.15*cos(.39269908*line.x)):
                    actorContact(pt+N*.0018,.123,.00132);
  float fold=(.12+.86*s(.04,.76,h));
  dye*=1.-.148*occl-.148*s(.29,.01,h)+fold*(.091*turn-.208*(1.-panel)-.157*ink);
  dye+=vec3(.025,.027,.032)*s(.46,.055,nv);
  dye*=1.-.084*s(.985,.998,h)-.097*s(.003,.0003,abs(h-.966))-.21*s(1.,1.051,line.y);
  if(!gl_FrontFacing)dye*=.681;
  gl_FragColor=vec4(dye*mix(vec3(1.),vec3(1.064,.89,.902),warmth),1.);
}`
// One row describes the top, lateral seam and underside in the chair
// frame. The turned cloth rests on the wood behind the knees.
const guides=[
 [57.81,7.32,11.42,57.81,-.51,57.81,-8.39],
 [56.76,10.58,11.92,55.65,1.26,54.89,-9.05],
 [56.14,15.34,12.38,53.37,4.39,51.77,-9.1],
 [54.94,19.54,12.61,51.49,7.63,48.09,-8.73],
 [53.74,23.54,12.99,49.9,11.64,45.12,-5.76],
 [52.46,27.85,13.33,48.52,15.73,44.61,.11],
 [51.26,31.56,13.6,47.04,19.85,44.61,8.41],
 [49.63,35.89,13.76,45.49,24.64,44.57,15.74],
 [46.32,38.52,13.89,43.27,29.85,42.19,21.72],
 [42.96,39.57,14.05,41.08,32.57,39.41,24.82],
 [39.68,39.74,14.17,38.54,33.71,36.96,25.97]
]
const path=guides[0].map((_,i)=>new T.CatmullRomCurve3(guides.map(v=>V(v[i],0,0)),false,'catmullrom',.4))
const inner=p=>Math.sign(p)*pow(abs(p),.78)
const section=Array.from({length:H+1},(_,k)=>path.map(c=>c.getPoint(k/H).x))
// Rear stations run over the rounded lip, then descend in world Y.
// Parameterise from the supporting furniture so both seats and the
// exported classroom use the same pattern without a baked knee tuck.
function seatedSections(seat){
 const edge=100*(seat.z+seat.depth*.5),top=seat.top*100
 const bend=seat.round*100,roll=bend+.34,lead=edge-bend
 const points=section.map(v=>v.slice())
 for(let k=12;k<=H;k++){
   const p=points[k]
   const u=(k-12)/(H-12)
   p[1]-=1.57*smooth(.03,.63,u)
   p[4]-=.85*smooth(.04,.71,u)
   p[2]+=1.38*smooth(0.,1.,u)
   p[3]-=.96*smooth(.1,1.,u)
   p[4]-=.23*(33.71-edge)*smooth(0.,1.,u)
   if(k<=14){
      p[5]=top+.14
      p[6]=mix(8.41,lead,(k-12)/2)
   }else if(k<=16){
      const a=(k-14)*Math.PI/4
      p[5]=top-bend+roll*cos(a)
      p[6]=lead+roll*sin(a)
   }else{
      const fall=(k-16)/(H-16)
      p[5]=mix(top-bend,36.62,fall)
      p[6]=edge+.34+.32*fall*fall
   }
 }
 return points
}
const chairSections=seatedSections(chair)
const pleat=Array.from({length:W+1},(_,j)=>{
    const a=(j%W)/W*TAU
    const f=cos(a),x=sin(a),q=(j%S)/S
    const rise=.91*q-.53*smooth(.73,.996,q)-.31*(1-smooth(.0,.17,q))-.242
    return {a,f,x,side:smooth(-.49,.49,x),rise}
})
function skirtPanel(centre){
 const holder=group(centre)
 const g=new T.BufferGeometry()
 const a=new T.BufferAttribute(new Float32Array((H+3)*(W+1)*3),3).setUsage(T.DynamicDrawUsage)
 const uv=[],idx=[]
 for(let k=0;k<=H+2;k++)for(let j=0;j<=W;j++){
    const p=(W+1)*k+j
    uv.push(j/S,k/H)
    if(k&&j<W)idx.push(p-W-1,p,p-W,p,p+1,p-W)
 }
 g.setAttribute('position',a)
 g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(idx)
 const mat=new T.ShaderMaterial({uniforms:{...env,seated:{value:false},castTex:{value:castTex??null},personMatrix:{value:personMatrix??new T.Matrix4()}},vertexShader:vert,fragmentShader:castTex&&personMatrix?frag:frag.replace("actorContact(pt+N*.0018,.123,.00132)","0."),side:T.DoubleSide})
 const o=new T.Mesh(g,mat);o.name='Uniform.Pleats'
 holder.add(o)
 const rim=outline(holder,g,.049,0x282631);rim.name='Ink';o.frustumCulled=rim.frustumCulled=false
 const q=[V(),V()],e=[V(),V()]
 function update(legs,t,hip,desk,wind,step){
    mat.uniforms.seated.value=desk
    const stations=desk?chairSections:section
    for(let i=0;i<2;i++)q[i].set(0,-1,0).applyQuaternion(legs[i].upper.quaternion)
    let lift=max(0,.5*(q[0].z+q[1].z)),weave=slowWave(t,3.34,.73)
    let spread=.5*(q[1].x-q[0].x)
    const lifted=smooth(.102,.739,lift)
    for(let k=0;k<=H;k++){
       const u=k/H,l=u*u
       const [y0,z0,w,ys,zs,y1,z1]=stations[k]
       const length=34.46,dist=length*u-6.34
       const carry=smooth(-5.2,6.5,dist)
       const taper=smooth(0,1.02,u)
       const loose=(.26+.7*taper)
       const amount=.5*(dist+sqrt(dist*dist+7.14))
       const swing=u**1.72*wind
       const zFall=amount*mix(.999,.953,lift)
       const back=min(q[0].z,q[1].z),front=max(q[0].z,q[1].z)
       const fall=Math.max(0.,(u-.645)/.355)
       const relax=lifted*smooth(.212,1.12,u)
       const yieldFront=lifted*fall*fall
       for(let j=0;j<=W;j++){
          const {a:az,f,x,side,rise}=pleat[j]
          const fold=rise*loose,lightHem=sin(4*az+.197)*.091+sin(7*az-.6)*.079
          const id=k*(W+1)+j
          let X,Y,Z
          if(desk){
             const lead=f>=0
             const r=abs(inner(f)),b=inner(x)
             X=(w+.38*fold)*b
             Y=mix(ys,lead?y0:y1,r)+.44*fold*f*smooth(.063,.34,u)+.23*lightHem*l
             Z=mix(zs,lead?z0:z1,r)+fold*f*(.31+.41*l)
             if(!lead&&Z<100*(chair.z+chair.depth*.5))Y=max(Y,100*chair.top+.12)
             Y-=centre.position.y
          }else{
             const zD=mix(q[0].z,q[1].z,side)
             const yD=mix(-q[0].y,-q[1].y,side)
             const xShift=amount*.5*(q[0].x+q[1].x)
             const spreadEase=amount*max(0.,spread-.105)
             // Small extra release under the band, with most of the
             // fullness low in the skirt. The rear waist remains a
             // close contact surface for the relaxed hands.
             const flare=smooth(.12,1.06,u)
             const bias=smooth(-.95,-.25,f)
             const belt=1.-smooth(0.,.277,u)
             const extra=1.-smooth(.09,.765,u)
             const r=10.15+4.66*u+.52*l+.986*sin(u*Math.PI)+spreadEase*1.08
                     +(0.48+(0.91-0.48)*flare)*bias+.681*extra*bias+.88*(1.-bias)*belt
             const d=6.73+5.02*u+.51*sin(u*Math.PI)+abs(front-back)*amount*.155
                     +0.34*bias*(1.-flare)+0.62*flare*(bias+(1.-bias)*smooth(.65,1.,u))
                     +belt*(1.068-.38*bias)-.21*(1.-bias)*smooth(.12,.31,u)*smooth(.66,.47,u)
             const drift=lightHem*taper+fold
             X=x*(r+drift)+hip+xShift+swing*(.69+.13*cos(2.*az+.3))
             Y=84.34-length*u-(78-M.hip)*(1.-.78*u)+amount*(1-yD)*.969+.159*lightHem*taper+.33*l*step*step
             Z=-.52+.36*u+zFall*zD+(d+drift)*f+.239*swing*weave+.14*step*x*u
             // Keep the leading edge clear of the thigh even where an
             // advancing knee lifts a pleat above its pair.
             Z+=.82*carry*lift*f+lift*1.54*max(0,f)*smooth(1.06,.72,u)*smooth(.21,.46,u)
             // The front must roll over both knees. Behind the thigh the
             // hanging length returns to world down, under its own weight.
             // Blending by the real leg axes also works between steps.
             const forward=smooth(-.49,.89,f),backing=smooth(.63,-.49,f)
             const swingEnd=relax*(1.-forward)
             Y-=swingEnd*4.24+yieldFront*(1.78+.21*forward)
             Z-=swingEnd*4.81+yieldFront*(3.14-2.29*forward)
             Z+=forward*(1.06*relax-.27*yieldFront)
             // Both knees flexing together draw the back fabric down
             // from the pelvis, leaving clearance at the seat.
             Z-=backing*smooth(.072,.70,lift)*smooth(.10,.33,u)*smooth(.80,.35,u)*1.24
             Z+=smooth(.49,.79,lift)*smooth(.044,.19,u)*smooth(.52,.248,u)*(forward*.641-backing*.39)
             X+=lifted*x*smooth(.43,1.,u)*.392
             const ripple=sin(3.0*az-.34)*.211+sin(4.0*az+.17)*.127
             Y+=u*u*(ripple+.23*sin(2.*az-.76)*step+.23*lifted*backing)
          }
          a.setXYZ(id,X,Y,Z)
       }
    }
    const n=W+1
    for(let i=0;i<n;i++){
       const j=n*H+i,{x,f}=pleat[i]
       const X=a.getX(j),Y=a.getY(j),Z=a.getZ(j)
       a.setXYZ(j+n,X-.092*x,Y+.045,Z-.105*f)
       a.setXYZ(j+2*n,mix(X,a.getX(j-n),.391)-.158*x,mix(Y,a.getY(j-n),.391),mix(Z,a.getZ(j-n),.391)-.168*f)
    }
    a.needsUpdate=true;g.attributes.normal?guideNormals(g):g.computeVertexNormals()
    const normal=g.attributes.normal
    for(let k=0;k<=H+2;k++){
       let i=k*n
       e[0].fromBufferAttribute(normal,i).add(e[1].fromBufferAttribute(normal,i+W)).normalize()
       for(let m of [i,i+W])normal.setXYZ(m,e[0].x,e[0].y,e[0].z)
    }
 }
 return {holder,mesh:o,update,stride:W+1,rows:H}
}
 return skirtPanel(centre)
}
