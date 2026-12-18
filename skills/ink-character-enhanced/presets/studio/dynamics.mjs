// 120 Hz in centimetres. Each input guide holds root-first section centres.
// Call pose(t) for the moving rest cage. Playback does not drive the solver.
const unit=2*Math.PI/16
export function slowWave(t,speed,phase=0){
 const f=Math.round(speed/unit)*unit
 return Math.sin(f*(t-1.59)+speed*1.59+phase)
}
const {min,max,sqrt,exp,sin,cos,abs,hypot,ceil,floor}=Math
const rate=120,dt=1/rate,gravity=981
const smooth=(a,b,t)=>{let v=min(1,max(0,(t-a)/(b-a)));return v*v*(3-2*v)}
const mix=(a,b,t)=>a+(b-a)*t
// A soft rest-curvature term couples neighbouring sections. The root has
// zero inverse mass and each segment is projected back to its rest length.
function tick(g,state,cfg,t,stillAir){
 const {pos:p,old,rest:r}=state, {count:n,seg,points:P,base:b,rear,seed,s,move}=g
 const room=cfg.desk
 // When studying a held pose, only an explicitly requested steady
 // breeze is applied during the initial gravity settling iterations.
 const w=stillAir?(cfg.holdWind||0):((cfg.breeze||0)+(room?.13:.55)*(slowWave(t,1.71)+.58*slowWave(t,3.57,.63)+.28*slowWave(t,4.61,Math.PI*.5)))
 const airX=w*(room?9:13.4)*(1.+.16*seed)
 const airZ=-.236*abs(airX)
 const lightness=(.9+move*.17)*(.94+.12*seed)
 const drag=(rear?5.68:7.61)/lightness,keep=exp(-dt*drag)
 for(let j=1;j<=n;j++){
   const {k,shape}=P[j],q=j/n
   const aero=lightness*(.76+.24*q)
   const flutter=stillAir?0:slowWave(t,2.86,seed*5.18-.77*q)
   const dx=airX*aero+flutter*abs(w)*1.7
   const dz=airZ*(rear?1:.52)+abs(w)*(.7+.84*flutter)*s
   const cohesion=g.loose?(1.-g.free)*(62.+1190.*(1.-q)**3):0.
   const pin=(shape+cohesion)/(lightness*lightness)
   const x=p[k],y=p[k+1],z=p[k+2]
   p[k]+=keep*(x-old[k])+(dx*drag+(r[k]-x)*pin)*dt*dt
   p[k+1]+=keep*(y-old[k+1])+(-gravity+(r[k+1]-y)*pin)*dt*dt
   p[k+2]+=keep*(z-old[k+2])+(dz*drag+(r[k+2]-z)*pin)*dt*dt
   old[k]=x;old[k+1]=y;old[k+2]=z
 }
 p[b]=r[b];p[b+1]=r[b+1];p[b+2]=r[b+2]
 for(let j=1;j<n;j++){
    const k=b+j*3
    const kappa=g.loose?mix(.108-.042*j/n,.012+.019*g.radius+.052*smooth(.43,1,j/n),g.free):.093-.047*(j/n)
    for(let a=k;a<k+3;a++){
       const bend=(p[a-3]-r[a-3])+2*(r[a]-p[a])+(p[a+3]-r[a+3])
       p[a]+=kappa*bend
    }
 }
 // A forward and a backward pass avoid accumulating stretch at one end.
 for(let c=0;c<7;c++){
   for(let i=1;i<=n;i++){
      const j=(c%2?n+1-i:i),k=b+j*3
      const dx=p[k]-p[k-3],dy=p[k+1]-p[k-2],dz=p[k+2]-p[k-1]
      const w1=P[j].inv,w0=c===6?0:P[j-1].inv
      const e=(1-seg[j]/sqrt(dx*dx+dy*dy+dz*dz+1e-12))/(w0+w1)
      const a=e*w1,h=e*w0
      p[k-3]+=h*dx;p[k-2]+=h*dy;p[k-1]+=h*dz
      p[k]-=a*dx;p[k+1]-=a*dy;p[k+2]-=a*dz
      // Resolve the final few centres against the desk while iterating.
      // At contact the free length is conserved along the surface.
      if(cfg.desk&&g.loose&&cfg.surface){
        const table=cfg.surface(p[k],p[k+2])
        if(p[k+1]<table){
           const dy=table-p[k-2]
           if(c===6&&abs(dy)<seg[j]){
              const tx=p[k]-p[k-3],tz=p[k+2]-p[k-1]
              const m=sqrt(max(0,seg[j]*seg[j]-dy*dy))/max(1e-9,hypot(tx,tz))
              p[k]=p[k-3]+m*tx;p[k+2]=p[k-1]+m*tz
           }
           p[k+1]=table
        }
      }
   }
 }
}

// In the released section, enforce the volume of neighbouring clumps.
// Project the closest segment, avoiding a false point contact when two
// guides have different rest lengths. Tangential sliding stays free.
function separate(a,b,p){
 const release=min(a.free,b.free)
 if(release<.001)return
 for(let i=1;i<=a.count;i++){
    const k=a.base+3*i
    let m=-1,u=0,d2=25,dx=0,dy=0,dz=0
    for(let j=b.base;j<b.base+3*b.count;j+=3){
       const x=p[k]-p[j],y=p[k+1]-p[j+1],z=p[k+2]-p[j+2]
       const vx=p[j+3]-p[j],vy=p[j+4]-p[j+1],vz=p[j+5]-p[j+2]
       let f=(x*vx+y*vy+z*vz)/(vx*vx+vy*vy+vz*vz+1.e-9)
       if(f<0&&j===b.base||f>1&&j===b.base+b.count*3-3)continue
       f=min(1,max(0,f))
       const ax=x-vx*f,ay=y-vy*f,az=z-vz*f,d=ax*ax+ay*ay+az*az
       if(d<d2){m=j;u=f;d2=d;dx=ax;dy=ay;dz=az}
    }
    if(m<0||d2<.000001)continue
    const s=i/a.count,t=((m-b.base)/3+u)/b.count
    const gap=(a.radius*(1.-.71*smooth(.43,1.,s))+b.radius*(1.-.71*smooth(.43,1.,t)))*(.46+.21*smooth(.14,.56,s))
    if(d2>=gap*gap)continue
    const w=release*.019*smooth(0.,.2,s)*(gap/sqrt(d2)-1.)
    p[k]+=w*dx;p[k+1]+=w*dy;p[k+2]+=w*dz
    if(m>b.base){p[m]-=dx*w*(1-u);p[m+1]-=dy*w*(1-u);p[m+2]-=dz*w*(1-u)}
    p[m+3]-=dx*w*u;p[m+4]-=dy*w*u;p[m+5]-=dz*w*u
 }
}
function tighten(g,p){
 for(let j=1;j<=g.count;j++){
   const i=g.base+3*j
   const x=p[i]-p[i-3],y=p[i+1]-p[i-2],z=p[i+2]-p[i-1]
   const l=g.seg[j]/sqrt(x*x+y*y+z*z+1.e-12)
   p[i]=p[i-3]+x*l;p[i+1]=p[i-2]+y*l;p[i+2]=p[i-1]+z*l
 }
}
function solve(g,state,A,dst,offset,measure){
   const {pos,rest}=state
   const limit=g.rear?10.8:g.freeFace?1.26:g.loose?24.:4.81
   for(let j=0;j<=g.count;j++){
      const k=g.base+j*3
      const x=pos[k]-rest[k],y=pos[k+1]-rest[k+1],z=pos[k+2]-rest[k+2]
      // Protect neighbours at abrupt head turns. The displacement
      // correction is isotropic; no preferred side or camera angle.
      const a=(x*x+y*y+z*z)/(limit*limit)
      const gain=1/sqrt(sqrt(1.+a*a))
      dst[offset+k]=(x*A[0]+y*A[3]+z*A[6])*gain
      dst[offset+k+1]=(x*A[1]+y*A[4]+z*A[7])*gain
      dst[offset+k+2]=(x*A[2]+y*A[5]+z*A[8])*gain
      if(measure&&j){
         const l=hypot(pos[k]-pos[k-3],pos[k+1]-pos[k-2],pos[k+2]-pos[k-1])
         measure.maxStretch=max(measure.maxStretch,abs(l-g.seg[j])/g.seg[j])
      }
   }
}
export function classDesk(x,z){
  if(z<=15.23||abs(x)>=33.15)return -Infinity
  return 72.33+2.41*smooth(24.8,25.55,z)*smooth(19.61,19.02,abs(x))
}

export function bakeGuides(guides, pose, {walk=false,seconds=16}={}){
  if(!guides.length || !Number.isFinite(seconds) || seconds<=0)throw new Error('Invalid guide set or duration')
  let total=0
  const list=guides.map(input=>{
    const {centres,rear=false,freeFace=false,radius=0,seed=0,side:s=1,move=1}=input
    const count=centres.length-1,base=total,loose=radius>0
    if(count<1||abs(s)!==1||!centres.every(c=>c.length===3&&c.every(Number.isFinite)))
      throw new Error('Use CM centres, a sign and at least two points')
    const seg=[0]
    total+=centres.length*3
    const points=centres.map((v,j)=>{
      if(j){
        const length=hypot(...v.map((x,i)=>x-centres[j-1][i]))
        if(length<1e-7)throw new Error('Coincident rest points')
        seg.push(length)
      }
      return {k:base+j*3,inv:j?min(1,.54+j*.28):0,
        shape:(loose?.235:rear?77:104)+(loose?8.94:rear?948:1256)*(1.-j/count)**3}
    })
    return {count,base,points,seg,rear,freeFace,loose,radius,seed,s,move}
  })
 const loose=list.filter(g=>g.loose),pairs=[]
 for(let i=0;i<loose.length;i++)for(let j=0;j<i;j++){
    if(loose[i].s===loose[j].s)pairs.push([loose[i],loose[j]])
 }
  const fresh=()=>new Float64Array(total)
  const st={pos:fresh(),old:fresh(),rest:fresh()}
  const steps=Math.round(seconds*rate), frames=new Float32Array((steps+1)*total)
  const stats={maxStretch:0}
  const first=walk?-153:-250
  for(let j=first;j<=steps;j++){
    const t=j/rate,cfg=pose(t)
    if(cfg.rest.length!==total||!cfg.rest.every(Number.isFinite))throw new Error('Invalid packed moving rest at '+t)
    st.rest.set(cfg.rest)
    const A=cfg.A??[1,0,0,0,1,0,0,0,1]
    for(const g of list)g.free=smooth(.091,.298,-g.s*(cfg.normalY||0)-.16*(cfg.forwardY||0))
    if(j===first){st.pos.set(st.rest);st.old.set(st.rest)}
    for(const g of list)tick(g,st,cfg,t,cfg.stillAir)
    for(const pair of pairs){
       separate(pair[0],pair[1],st.pos)
       separate(pair[1],pair[0],st.pos)
    }
    for(const g of loose)tighten(g,st.pos)
    if(j>=0)for(const g of list)solve(g,st,A,frames,j*total,stats)
  }
  return {frames,rate,stride:total,stats,offsets:list.map(g=>g.base),
    sample(t,out=new Float32Array(total)){
      const q=min(steps,max(0,t*rate)), i=floor(q), j=min(steps,i+1)
      for(let k=0;k<total;k++)out[k]=mix(frames[i*total+k],frames[j*total+k],q-i)
      return out
    }
  }
}
