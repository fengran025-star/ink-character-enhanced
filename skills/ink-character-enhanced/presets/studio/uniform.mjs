// Standalone parts of the school uniform. Measurements use cm unless specified.
const {cos, sin} = Math, TAU = Math.PI*2
const mix = (a,b,x)=>a+(b-a)*x
const smooth = (a,b,x)=>{x=Math.max(0,Math.min(1,(x-a)/(b-a)));return x*x*(3-2*x)}

export function guideNormals(g){
 const base=g
 const a=base.attributes.position.array,attr=base.attributes.normal
 const n=attr.array,T=base.index.array
 n.fill(0)
 for(let i=0;i<T.length;i+=3){
    const A=T[i]*3,B=T[i+1]*3,C=T[i+2]*3
    const u=a[C]-a[B],v=a[C+1]-a[B+1],w=a[C+2]-a[B+2]
    const l=a[A]-a[B],m=a[A+1]-a[B+1],p=a[A+2]-a[B+2]
    const x=v*p-w*m,y=w*l-u*p,z=u*m-v*l
    n[A]+=x;n[A+1]+=y;n[A+2]+=z
    n[B]+=x;n[B+1]+=y;n[B+2]+=z
    n[C]+=x;n[C+1]+=y;n[C+2]+=z
 }
 for(let i=0;i<n.length;i+=3){
    const x=n[i],y=n[i+1],z=n[i+2]
    const k=1/(Math.sqrt(x*x+y*y+z*z)||1)
    n[i]=x*k;n[i+1]=y*k;n[i+2]=z*k
 }
 attr.needsUpdate=true
}

// A set-in sleeve with two separate texture charts. Both layers follow
// the same shoulder and elbow. The only open side is turned back at the
// cuff, where the dark facing meets the striped outer cloth.
const around=34,width=around+1
// Axial position, radius in centimetres. The last three rings turn the
// hem, leaving the skirt of the cuff free of shading from its underside.
const profile=[
 [-3.56,.62],[-3.32,1.45],[-2.84,2.19],[-2.18,2.86],[-1.42,3.32],
 [-.51,3.62],[.61,3.75],[2.04,3.82],[3.78,3.87],[5.66,3.90],
 [7.51,3.94],[9.34,4.0],[11.03,4.046],[12.65,4.09],[14.37,4.13],
 [15.41,4.17],[15.57,4.14]]
const last=profile.length-1,layer=1+profile.length*width
export function sleevePattern(T,panel,side){
 if(side!==1 && side!==-1)throw new RangeError("Use side = 1 or -1")
 const V=()=>new T.Vector3()
 const geometry=panel.geometry=new T.BufferGeometry()
 const ids=[],tex=[],bind=[],samples=[],joins=[]
 function tri(a,b,c,inner){if(inner)ids.push(a,c,b);else ids.push(a,b,c)}
 function connect(a,b,inner){
    for(let k=0;k<around;k++){
       tri(a+k,b+k,a+k+1,inner)
       tri(a+k+1,b+k,b+k+1,inner)
    }
 }
 for(const inner of [0,1]){
    const pole=layer*inner
    bind.push(0,.03625-.0014*inner,0);tex.push(.5,inner)
    samples.push([0,0,-3.625+.14*inner,0,0,0,0])
    for(let j=0;j<=last;j++){
       const [d,r]=profile[j],a=pole+1+j*width
       const chart=.492*(d+3.625)/19.195
       const nose=smooth(0,-3.65,d)
       for(let k=0;k<=around;k++){
          const theta=(k%around)*TAU/around
          const x=Math.sin(theta),z=Math.cos(theta)
          const rad=r-inner*(.112-.06*nose)
          const axial=d+inner*(.14*nose-.047*smooth(15.3,15.57,d))
          const fold=(.091*Math.sin(3*theta-.148*d)+.055*Math.cos(5*theta+.083*d))*
              smooth(-2.8,4,d)*smooth(14.8,11.,d)
          const bias=.106*Math.sin(2*theta+.19)*smooth(1.,9.,d)
          const pleat=smooth(-.34,-.98,x)*smooth(.6,5.6,d)*smooth(12.31,8.64,d)
          // Tension runs diagonally away from the underarm and dies out
          // before the binding. Both sides have the same creases.
          const a1=d-4.18-.81*z*r+.09*x*r
          const a2=d-7.06-.44*z*r
          const pinch=smooth(-.55,.73,x)*smooth(-.88,-.08,z)
          const ridge=pinch*(-.202*Math.exp(-a1*a1/1.37)+.123*Math.exp(-((a1-1.64)**2)/2.04)
               -.087*Math.exp(-a2*a2/.95))
          samples.push([x,z,axial+bias,rad,fold,pleat,ridge])
          bind.push(.01*x*r,-.01*d,.01*z*r)
          tex.push(k/around,inner?1-chart:chart)
          if(!j&&k<around)tri(pole,a+k,a+k+1,inner)
       }
       joins.push([a,a+around])
       if(j)connect(a-width,a,inner)
    }
 }
 connect(layer-width,2*layer-width,false)
 const dst=new T.Float32BufferAttribute(bind,3).setUsage(T.DynamicDrawUsage)
 geometry.setAttribute('position',dst)
 geometry.setAttribute('normal',new T.Float32BufferAttribute(new Float32Array(dst.count*3),3))
 geometry.setAttribute('tailor',dst.clone())
 geometry.setAttribute('uv',new T.Float32BufferAttribute(tex,2))
 geometry.setIndex(ids)
 const axis=V(),up=V(),reach=V(),pt=V(),cap=V(),plane=V(),normal=V()
 const sample=samples
 return (elbow,wrist,base,rotation,visible=true)=>{
    const length=elbow.length()
    axis.copy(elbow).normalize()
    up.copy(axis).negate()
    reach.copy(wrist).sub(elbow).normalize()
    const bend=up.dot(reach)
    plane.copy(up).addScaledVector(reach,-bend).normalize()
    const flex=smooth(.13,.47,bend)
    const rise=base.y-109.72
    const forward=smooth(.15,.79,axis.z)
    const lift=smooth(.35,.92,side*axis.x)
    const short=smooth(.31,.88,bend)
    const lengthScale=(1.-.14*short-.016*forward)*length/22.06
    cap.set(side*(-.67+.19*forward),-.43-.94*rise+.22*lift,-.21-.79*base.z)
    for(let i=0;i<dst.count;i++){
       const [x,z,d,r,f,a,ridge]=sample[i]
       const dr=f*1.52+ridge*(.52+.61*forward)+a*(.046+.096*forward)*Math.cos(1.37*d-1.22*z)
       const radius=r*(1.-.04*forward*smooth(1.,11.,d))+dr
       const along=d*(1+(lengthScale-1)*smooth(.1,8.41,d))+.19*x*smooth(4.,12.,d)
       pt.set(x*radius*side,-along,z*radius*1.035)
       pt.applyQuaternion(rotation)
       const seat=smooth(13.61,-1.08,d)
       pt.addScaledVector(cap,seat)
       const onto=pt.x*side+base.x*side,h=pt.y+base.y,depth=pt.z+base.z
       const sweep=forward*smooth(100.,106.,h)
       // Leave the sailor collar above the cap and turn the front of
       // the armhole just outside its white binding as the arm reaches.
       const crown=smooth(109.5,112.4,h)*smooth(13.09,10.13,onto)
       pt.y-=(.718*sweep+.352*lift)*crown*smooth(5.8,1.84,depth)
       const opening=smooth(.18,3.61,depth)*smooth(8.84,5.88,depth)*smooth(13.73,9.77,d)
       pt.x+=side*1.74*sweep*opening*Math.exp(-((onto-8.14)**2)/7.74)
       const slack=smooth(-.1,7.13,d)*smooth(15.9,11.46,d)
       pt.y-=slack*(.086+.173*forward)
       // Sweeping the cuff towards a bent elbow shortens the near side
       // as a whole. Contact falls off towards the opposite, hanging edge.
       if(flex&&d>2.){
          const gap=plane.dot(pt)-plane.dot(elbow)
          const lack=2.96-gap
          const feed=.5*(lack+Math.hypot(lack,.85))*smooth(2.,11.1,d)*flex
          pt.addScaledVector(up,feed/(.42+up.dot(plane)))
          pt.addScaledVector(plane,.42*feed/(.42+up.dot(plane)))
       }
       dst.setXYZ(i,pt.x*.01*side,pt.y*.01,pt.z*.01)
    }
    dst.needsUpdate=true
    if(!visible)return
    guideNormals(geometry)
    const n=geometry.attributes.normal
    for(const [i,j] of joins){
       normal.set(n.getX(i)+n.getX(j),n.getY(i)+n.getY(j),n.getZ(i)+n.getZ(j)).normalize()
       n.setXYZ(i,normal.x,normal.y,normal.z);n.setXYZ(j,normal.x,normal.y,normal.z)
    }
 }
}

const N=16,S=9,W=N*S,H=20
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
export function seatedPattern(T, seat, control=guides, hemY=36.62) {
 const V=(...args)=>new T.Vector3(...args)
 if(![seat.z,seat.depth,seat.round,seat.top,hemY].every(Number.isFinite) ||
    seat.depth<=0 || seat.round<0 || seat.top*100-seat.round*100<=hemY ||
    control.length<4 || control.some(r=>r.length!==7 || !r.every(Number.isFinite)))
   throw new RangeError("Check seat dimensions and seven values per station")
 const path=control[0].map((_,i)=>new T.CatmullRomCurve3(control.map(v=>V(v[i],0,0)),false,'catmullrom',.4))
const section=Array.from({length:H+1},(_,k)=>path.map(c=>c.getPoint(k/H).x))
// Rear stations run over the rounded lip, then descend in world Y.
// Parameterise from the supporting furniture so both seats and the
// exported classroom use the same pattern without a baked knee tuck.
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
      p[5]=mix(top-bend,hemY,fall)
      p[6]=edge+.34+.32*fall*fall
   }
 }
 return points
}
export const pleat=Array.from({length:W+1},(_,j)=>{
    const a=(j%W)/W*TAU
    const f=cos(a),x=sin(a),q=(j%S)/S
    const rise=.91*q-.53*smooth(.73,.996,q)-.31*(1-smooth(.0,.17,q))-.242
    return {a,f,x,side:smooth(-.49,.49,x),rise}
})
