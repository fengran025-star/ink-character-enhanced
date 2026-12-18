// Apply once to detached evaluated geometry, before projection and before styling.
// Lift the back plane of the mandible into the cranial base. Deform
// the rest surface once for every lens and export. The per-vertex normal
// uses the inverse transpose, so UV seams remain closed and shaded alike.
export function fitMandible(geometry){
 const {position:p,normal:n}=geometry.attributes
 const u=.000565
 function fade(a,b,x){
    const v=Math.max(0,Math.min(1,(x-a)/(b-a)))
    return v*v*(3-2*v)
 }
 const raise=(x,y,z)=>(37+16*fade(25,68,Math.abs(x))*fade(52,-19,z))*fade(168,-130,z)*fade(5,-131,y)
    +16*fade(57,105,Math.abs(x))*fade(71,-5,z)*fade(-6,-77,y)
 for(let i=0;i<p.count;i++){
    const x=p.getX(i)/u,y=p.getY(i)/u,z=p.getZ(i)/u
    const v=raise(x,y,z)
    if(!v)continue
    const a=raise(x+.5,y,z)-raise(x-.5,y,z)
    const b=raise(x,y+.5,z)-raise(x,y-.5,z)
    const c=raise(x,y,z+.5)-raise(x,y,z-.5)
    const ny=n.getY(i)/(1+b),nx=n.getX(i)-a*ny,nz=n.getZ(i)-c*ny
    const h=1/Math.hypot(nx,ny,nz)
    n.setXYZ(i,nx*h,ny*h,nz*h)
    p.setY(i,(y+v)*u)
 }
 p.needsUpdate=n.needsUpdate=true
 geometry.computeBoundingSphere()
 geometry.computeBoundingBox()
}

// The occipital volume is fitted once on the actual rest mesh, shared
// between the animation and exports. The transition is spatial so that
// UV splits, including both attachments of the ear, cannot separate.
export function fitOcciput(geometry){
 const {position:p,normal:n}=geometry.attributes
 const u=.000565
 function smooth(a,b,x){
    const t=Math.min(1,Math.max(0,(x-a)/(b-a)))
    return t*t*(3-2*t)
 }
 function fit(x,y,z){
    const w=smooth(-43,-128,z)*smooth(188,111,y)
    const a=x/190,b=(y-96)/202,c=(z+24)/164
    const r=Math.hypot(a,b,c)
    const s=1+w*.89*(1/Math.max(.84,r)-1)
    // Continue the underside into the upper cervical rings. The lateral
    // ramp vanishes before the jaw hinge. No lens or pose enters this fit.
    const nape=smooth(-19,-52,z)*smooth(-107,-52,z)*smooth(-49,-95,y)*smooth(76,19,Math.abs(x))
    return [x*s,96+(y-96)*s-9.4*nape,-24+(z+24)*s]
 }
 for(let i=0;i<p.count;i++){
    const x=p.getX(i)/u,y=p.getY(i)/u,z=p.getZ(i)/u
    if(z>=-19||y>=188)continue
    const [a,b,c]=fit(x,y,z)
    const partial=(dx,dy,dz)=>{
       const high=fit(x+dx,y+dy,z+dz),low=fit(x-dx,y-dy,z-dz)
       return high.map((v,j)=>v-low[j])
    }
    const X=partial(.5,0,0),Y=partial(0,.5,0),Z=partial(0,0,.5)
    const nx=n.getX(i),ny=n.getY(i),nz=n.getZ(i)
    const normal=(r,s)=>nx*(Y[r]*Z[s]-Y[s]*Z[r])+ny*(Z[r]*X[s]-Z[s]*X[r])+nz*(X[r]*Y[s]-X[s]*Y[r])
    const i0=normal(1,2),i1=normal(2,0),i2=normal(0,1)
    const h=1/Math.hypot(i0,i1,i2)
    p.setXYZ(i,a*u,b*u,c*u)
    n.setXYZ(i,i0*h,i1*h,i2*h)
 }
 p.needsUpdate=n.needsUpdate=true
 geometry.computeBoundingBox();geometry.computeBoundingSphere()
}

// Re-form the two attached auricles in rest space. Existing loops run
// from the temple across the back of the helix and into the concha.
// Both outer UV boundaries stay at the original welded head positions.
export function fitPinna(g,sculpt){
 const {position:p,normal:n,uv}=g.attributes,unit=.000565
 const smooth=(a,b,x)=>{
   const t=Math.max(0,Math.min(1,(x-a)/(b-a)))
   return t*t*(3-2*t)
 }
 const profile=[[0,-2.6],[.068,-1.8],[.145,2.2],[.241,7.3],[.337,5.37],
     [.447,12.8],[.558,15.7],[.67,12.1],[.763,2.97],[.846,-1.25],[.918,-1.8],[1,0]]
 const brush=new Float32Array(p.count)
 for(let i=0;i<p.count;i++){
    if(uv.getY(i)<.747)continue
    const a=(uv.getX(i)-(p.getX(i)>0?.75:.25))/.236,b=(uv.getY(i)-.874)/.117
    const r=Math.hypot(a,b)
    if(r>=.947)continue
    const s=Math.sign(p.getX(i))
    const y0=sculpt[3*i+1]/unit,z0=sculpt[3*i+2]/unit
    const x=s*p.getX(i)/unit,y=p.getY(i)/unit,z=p.getZ(i)/unit
    let k=1
    while(r>profile[k][0])k++
    const [lo,d0]=profile[k-1],[hi,d1]=profile[k]
    const rim=d0+(d1-d0)*smooth(lo,hi,r)
    // Even out the rays near the closed floor of the bowl. This is
    // a regular local parameterization only in the innermost rings.
    const inner=smooth(.451,.215,r),hy=y0*.808+4.1,dd=(z0+25.)*.754-28.
    const h=hy+inner*(-22.1+62.*a-11.*b-hy)
    const depth=dd+inner*(-27.+31.5*b-17.*a-dd)
    const lift=144.2+.30*(h+27.)-.119*(depth+28.)-3.15*smooth(-24.,-66.,h)
    const lobe=smooth(-33,-65,h)
    const root=1.-smooth(1.,-19.,depth)
    const bell=(y,z,height,width)=>{
       const a=(y-h)/height,b=(z-depth)/width
       return Math.exp(-a*a-b*b)
    }
    const detail=smooth(.645,.456,r)*(
       4.81*bell(-25.,-10.,8.63,5.72) + 2.47*bell(-8.,-30.,5.42,9.16) -
       2.17*bell(-29.,-23.,8.,7.61) - 3.54*bell(.4,-34.,6.62,9.13))
    const pad=4.18*bell(-54.,-18.,13.5,13.28)
    const relief=rim*(1.-.42*root)*(1.-.23*lobe)+detail+pad
    const u=smooth(.946,.664,r)
    const v=smooth(.946,.751,r)
    p.setXYZ(i,s*(x+u*(lift+relief-x))*unit,(y+v*(h-y))*unit,(z+v*(depth-z))*unit)
    brush[i]=smooth(.947,.868,r)
 }
 // Refit only the edited normals. The painted face and neck keep
 // their own curvature and the matched normals on split UV seams.
 const prev=n.array.slice()
 g.computeVertexNormals()
 for(let i=0;i<n.count;i++){
    const k=3*i,t=brush[i]
    if(!t){n.setXYZ(i,prev[k],prev[k+1],prev[k+2]);continue}
    const x=prev[k]*(1-t)+t*n.getX(i),y=prev[k+1]*(1-t)+t*n.getY(i),z=prev[k+2]*(1-t)+t*n.getZ(i)
    const h=1./Math.hypot(x,y,z)
    n.setXYZ(i,x*h,y*h,z*h)
 }
 p.needsUpdate=n.needsUpdate=true
 g.computeBoundingBox();g.computeBoundingSphere()
}

// Round the parietal to occipital turn of the hair envelope in head
// space. All three layers, including the scalp cover and the fine fibres,
// follow this smooth warp. The tips are free to move.
// The scalp and the roots follow a single frontal dome. Warping only
// the hairline would allow forehead surface to show through the part.
export function frontalDome(geo,face=false){
 const {position:p,normal:n}=geo.attributes,u=.000565
 const step=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)}
 const field=(x,y,z)=>{
    const r=Math.abs(x)
    return step(128,197,z)*step(99,176,y)*step(275,213,y)*step(174,103,r)*
       (5.77-17.7*step(2,77,r))
 }
 for(let i=0;i<p.count;i++){
    const x=p.getX(i)/u,y=p.getY(i)/u,z=p.getZ(i)/u
    const d=field(x,y,z)
    if(!d)continue
    p.setZ(i,(z+d)*u)
    if(!face)continue
    const dz=field(x,y,z+.5)-field(x,y,z-.5),nz=n.getZ(i)/(1+dz)
    const nx=n.getX(i)-nz*(field(x+.5,y,z)-field(x-.5,y,z))
    const ny=n.getY(i)-nz*(field(x,y+.5,z)-field(x,y-.5,z))
    const k=1/Math.hypot(nx,ny,nz)
    n.setXYZ(i,nx*k,ny*k,nz*k)
 }
 p.needsUpdate=true
 if(face){n.needsUpdate=true;geo.computeBoundingBox();geo.computeBoundingSphere()}
}
export function shapeCrown(geo){
 frontalDome(geo)
 const p=geo.attributes.position,u=.000565
 const soft=(a,b,x)=>{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)}
 const sq=x=>x*x
 for(let i=0;i<p.count;i++){
    const x=p.getX(i)/u,y=p.getY(i)/u,z=p.getZ(i)/u
    if(z>=-32||y<16||y>301)continue
    const back=soft(-32,-179,z)*soft(16,65,y)*soft(301,230,y)
    const wave=Math.exp(-sq((y-158)/(82-18*soft(156,227,y))))*back
    const outer=.735+.276*Math.exp(-sq((Math.abs(x)-92)/59))
    const f=wave*outer
    p.setXYZ(i,u*x*(1+0.014*f),u*(y+6.4*f),u*(z-17.65*f))
 }
 p.needsUpdate=true
 geo.computeBoundingSphere()
}

export function fitPortrait(face,locks=[]){
 if(!face.geometry.attributes.uv||face.geometry.attributes.position.isInterleavedBufferAttribute)
   throw Error('Supply the portrait UV layer and packed position data')
 const sculpt=face.geometry.attributes.position.array.slice()
 fitMandible(face.geometry)
 fitOcciput(face.geometry)
 fitPinna(face.geometry,sculpt)
 frontalDome(face.geometry,true)
 for(const o of locks){
    shapeCrown(o.geometry)
    o.geometry.setAttribute('bind',o.geometry.attributes.position.clone())
 }
}
