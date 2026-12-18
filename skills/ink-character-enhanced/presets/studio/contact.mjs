// Coordinates passed to the two contact fields are centimetres, +Y up.
import * as T from 'three'
import {ease as smooth} from './linework.mjs'
const {max}=Math, mix=(a,b,t)=>a+(b-a)*t, unit=.000565

// Both signs of an orthographic contact depth field, built in one pass.
// Samples round to float at exactly the same two places as project().
export function depthRaster(w,h,k,unit) {
 const {max,min,floor,ceil,abs}=Math
 const verts=new WeakMap()
 const pair=()=>[new Float32Array(w*h),new Float32Array(w*h)]
 function raster(list,remap,result){
    const [back,front]=result
    back.fill(0);front.fill(0)
    result.left=result.right=0
    for(const m of list){
       const {attributes,index}=m.geometry,p=attributes.position.array,ix=index.array
       const a=remap.get(m).elements
       if(!verts.has(m))verts.set(m,new Float32Array(p.length))
       const q=verts.get(m)
       for(let i=0;i<p.length;i+=3){
          const x=p[i]/unit*unit,y=(310-(310-p[i+1]/unit))*unit,z=p[i+2]/unit*unit
          const d=1/(a[3]*x+a[7]*y+a[11]*z+a[15])
          q[i]=.5*w+(a[0]*x+a[4]*y+a[8]*z+a[12])*d*k
          q[i+1]=(124-(a[1]*x+a[5]*y+a[9]*z+a[13])*d)*k
          q[i+2]=(a[2]*x+a[6]*y+a[10]*z+a[14])*d
           // Height of the shoulder ledge, rather than the neck or arm.
           // Project with a rounded area centred under the ear.
           const u=(q[i]-.5*w)/k,r=abs(u)-9.42
           const yoke=124-q[i+1]/k-.52*r*r-.148*(q[i+2]+1.26)**2
           if(u>0)result.left=max(result.left,yoke)
           else result.right=max(result.right,yoke)
       }
       for(let j=0;j<ix.length;j+=3){
          const i=ix[j]*3,b=ix[j+1]*3,c=ix[j+2]*3
          const x=q[i],y=q[i+1],z=q[i+2]
          const bottom=min(h-1,floor(max(y,q[b+1],q[c+1]))),top=max(0,ceil(min(y,q[b+1],q[c+1])))
          const left=max(0,ceil(min(x,q[b],q[c]))),right=min(w-1,floor(max(x,q[b],q[c])))
          if(top>bottom||left>right)continue
          const u=q[b]-x,v=q[b+1]-y,s=q[c]-x,t=q[c+1]-y,area=u*t-s*v
          if(abs(area)<.00001)continue
          const m=q[b+2]-z,n=q[c+2]-z
          for(let py=top;py<=bottom;py++){
             const sy=(py-y)*s,uy=(py-y)*u,row=py*w
             for(let px=left;px<=right;px++){
                const A=((px-x)*t-sy)/area
                if(A<-.0001)continue
                const B=(uy-(px-x)*v)/area
                if(B<-.0001||A+B>1.0001)continue
                const height=z+A*m+B*n,loc=row+px
                if(height>front[loc])front[loc]=height
                if(-height>back[loc])back[loc]=-height
             }
          }
       }
    }
    return result
 }
 return {pair,raster}
}

// Upper envelope of the quadratic supports from the real shirt, cuffs
// and arms. For each row all candidates have the same x curvature,
// so their order after any crossing can never reverse. Retain the
// continuous centres and evaluate the original formula at pixel centres.
export function shoulderField(W,H,K,count,front=false){
 const {abs,sqrt,ceil,max,min}=Math, fall=front?.058:.026,across=front?.068:.039
 // Bucket by x to submit candidates to each row's stack in order.
 const scale=16,head=new Int32Array(W*scale+2),next=new Int32Array(count)
 const U=new Float64Array(count),V=U.slice(),Z=U.slice(),R=U.slice()
 // Bucket supports by vertical extent in four-row tiles. Entries in
 // each tile stay in the original x order for the envelope stack.
 const tile=4, buckets=Math.ceil(H/tile)
 const sorted=new Int32Array(count*buckets),ends=new Uint32Array(buckets)
 const breaks=U.slice(),height=U.slice(),centres=U.slice()
 let size=0
 function start(){
    head.fill(-1)
    size=0
 }
 function add(x,y,z){
    const h=front?.147+z:.182-z
    if(h<=0||y<68)return
    const u=W/2+x*K,v=(126-y)*K,r=sqrt(h/fall)
    if(u+r<0||u-r>W-1||v-r>H-1||v+r<0)return
    if(size>=count)throw Error("Rebuild shoulder field after topology changes")
    const i=size++,k=max(0,min(head.length-1,1+Math.floor(u*scale)))
    U[i]=u;V[i]=v;Z[i]=h;R[i]=r
    let j=head[k],prior=-1
    while(j>=0&&U[j]<u){prior=j;j=next[j]}
    next[i]=j
    if(prior<0)head[k]=i
    else next[prior]=i
 }
 function project(points,transform){
    const a=points.array,e=transform.elements
    for(let i=0;i<a.length;i+=3){
       const x=a[i],y=a[i+1],z=a[i+2]
       const w=1/(e[3]*x+e[7]*y+e[11]*z+e[15])
       add((e[0]*x+e[4]*y+e[8]*z+e[12])*w,(e[1]*x+e[5]*y+e[9]*z+e[13])*w,(e[2]*x+e[6]*y+e[10]*z+e[14])*w)
    }
 }
 function finish(out){
    ends.fill(0)
    for(let i=0;i<head.length;i++)for(let j=head[i];j>=0;j=next[j]){
       const first=max(0,Math.floor((V[j]-R[j])/tile))
       const last=min(buckets-1,Math.floor((V[j]+R[j])/tile))
       for(let k=first;k<=last;k++)sorted[k*count+ends[k]++]=j
    }
    for(let y=0;y<H;y++){
       let end=-1
       const bucket=(y/tile)|0,offsetY=bucket*count,n=offsetY+ends[bucket]
       for(let j=offsetY;j<n;j++){
          const k=sorted[j],dv=V[k]-y
          if(abs(dv)>R[k])continue
          const h=Z[k]-fall*dv*dv,u=U[k]
          if(end>=0&&centres[end]===u){
             if(height[end]>=h)continue
             --end
          }
          let start=0
          while(end>=0){
             const p=centres[end]
             const meet=.5*(u+p)+(height[end]-h)/(2*across*(u-p))
             if(meet>breaks[end]){start=meet;break}
             end--
          }
          if(start>=W)continue
          end++
          breaks[end]=start
          centres[end]=u
          height[end]=h
       }
       const offset=y*W
       for(let j=0;j<=end;j++){
          const limit=j===end?W:ceil(breaks[j+1]),u=centres[j],h=height[j]
          for(let x=ceil(breaks[j]);x<limit;x++)out[offset+x]=max(0,h-across*(u-x)*(u-x))
       }
    }
 }
 return {start,project,finish}
}

// Separable maximum of finite equal-curvature parabolas. Over a line
// the winning index is monotone, including the two truncated endpoints.
// Calculate each intersection once, then evaluate the original height
// at integer sample positions. Keep a Float32 boundary between passes.
export function boundedSpread(width,height,radius,kx,ky,floorValue){
 const centres=new Int32Array(Math.max(width,height)),start=centres.slice()
 const {min,max,ceil}=Math
 function along(input,output,n,lines,stride,step,c){
   for(let line=0,base=0;line<lines;line++,base+=step){
      let end=-1
      for(let x=0;x<n;x++){
         const h=input[base+x*stride]
         if(h<=floorValue)continue
         let begin=max(0,x-radius)
         while(end>=0){
            const j=centres[end]
            // A truncated older candidate expires at j+radius+1.
            const meet=ceil(.5*(x+j)+(input[base+j*stride]-h)/(2*c*(x-j)))
            begin=max(0,x-radius,min(j+radius+1,meet))
            if(begin>start[end])break
            end--
         }
         if(end<0)begin=max(0,x-radius)
         if(begin>=n)continue
         start[++end]=begin;centres[end]=x
      }
      let at=0
      for(let t=0;t<=end;t++){
         const j=centres[t],v=input[base+j*stride]
         const stop=min(j+radius+1,t===end?n:start[t+1])
         while(at<start[t]){output[base+at*stride]=floorValue;at++}
         while(at<stop){
            output[base+at*stride]=max(floorValue,v-c*(j-at)**2)
            at++
         }
      }
      while(at<n){output[base+at*stride]=floorValue;at++}
   }
 }
 return (input,tmp,output)=>{
    along(input,tmp,width,height,1,width,kx)
    along(tmp,output,height,width,width,1,ky)
 }
}
function softenField(field,line,w,h,n=1) {
  for(let r=0;r<n;r++){
     for(let j=0;j<h;j++)for(let i=0;i<w;i++){
        const k=i+j*w,f=i<2||i+2>=w
        line[k]=f?field[k]:(field[k-2]+field[k+2]+4*(field[k-1]+field[k+1])+6*field[k])*.0625
     }
     for(let j=0;j<h;j++)for(let i=0;i<w;i++){
        const k=i+j*w,f=j<2||j+2>=h
        field[k]=f?line[k]:(line[k-2*w]+line[k+2*w]+4*(line[k-w]+line[k+w])+6*line[k])*.0625
     }
  }
}
export function cheekContact(face,head,finger,isPad){
 const surface=face.geometry.attributes.position
 const room=new T.BufferAttribute(new Float32Array(surface.count),1)
 face.geometry.setAttribute('handRoom',room)
 const map=new T.Matrix4(),previous=new T.Matrix4(),v=new T.Vector3()
 const {position,drawing}=finger.geometry.attributes
 const pads=[]
 for(let i=0;i<position.count;i++)if(isPad?isPad(i):drawing.getY(i)>=2.7)pads.push(i)
 if(!pads.length)throw Error("Select the supporting pads and palm")
 const x=new Float32Array(pads.length),y=x.slice(),z=x.slice()
 let load=-1
 return (press,palm)=>{
   if(!press)return
   let dirty=press!==load
   for(let i=0;i<16;i++)dirty||=Math.abs(previous.elements[i]-palm.elements[i])>1e-5
   if(!dirty)return
   load=press
   previous.copy(palm)
   map.copy(head.matrixWorld).invert().multiply(finger.matrixWorld)
   const box=new T.Box3()
   for(let j=0;j<pads.length;j++){
     v.fromBufferAttribute(position,pads[j]).applyMatrix4(map)
     x[j]=v.x;y[j]=v.y;z[j]=v.z
     box.expandByPoint(v)
   }
   const reach=.024
   box.expandByScalar(reach)
   for(let j=0;j<surface.count;j++){
     v.fromBufferAttribute(surface,j)
     let nearest=reach*reach
     if(box.containsPoint(v))for(let i=0;i<pads.length;i++){
        const a=v.x-x[i],b=v.y-y[i],r=a*a+b*b
        if(r>=nearest)continue
        const c=v.z-z[i]
        nearest=Math.min(nearest,r+c*c)
     }
     room.setX(j,Math.sqrt(nearest))
   }
   room.needsUpdate=true
 }
}
// The width adjustment redistributes the rim. Re-check the actual
// shoulder field in the garment frame, sharing clearance over the full
// width and smoothing along the fall, including its attached ink strands.
export function collarClearance(net,select=l=>l.s>=0&&!l.rear&&l.id!=='Part'){
 const groups=new Map()
 for(const l of net){
   if(!select(l))continue
   if(!groups.has(l.id))groups.set(l.id,[])
   groups.get(l.id).push(l.cache)
 }
 const need=new Float32Array(50),edge=need.slice()
 return (surface,frame,inverse)=>{
    const a=frame.elements,b=inverse.elements
    for(const locks of groups.values()){
       need.fill(0)
       let hit=false
       for(const {array:p} of locks)for(let k=0;k<p.length;k+=3){
          const x=p[k],y=p[k+1],z=p[k+2],v=a[1]*x+a[5]*y+a[9]*z+a[13]
          if(v>121||v<82)continue
          const u=a[0]*x+a[4]*y+a[8]*z+a[12]
          const f=surface.depth(1,u,v)
          if(f<=0)continue
          const h=a[2]*x+a[6]*y+a[10]*z+a[14],q=f+.283-h
          if(q<=0||h<-.8)continue
          const d=q*Math.min(1,f*f*5.6)
          const j=Math.floor(v)-78
          need[j]=Math.max(d,need[j]);need[j+1]=Math.max(d,need[j+1])
          hit=true
       }
       if(!hit)continue
       for(let i=0;i<50;i++){
          let s=0
          for(let j=Math.max(0,i-13);j<Math.min(50,i+14);j++){
             const t=(i-j)/13
             s=Math.max(s,need[j]*(1-t*t)**3)
          }
          edge[i]=s
       }
       for(const {array:p} of locks)for(let k=0;k<p.length;k+=3){
          const v=a[1]*p[k]+a[5]*p[k+1]+a[9]*p[k+2]+a[13]-78
          if(v<0||v>=49)continue
          const i=v|0,w=v-i,q=edge[i]*(1-w)+edge[i+1]*w
          p[k]+=q*b[8];p[k+1]+=q*b[9];p[k+2]+=q*b[10]
       }
    }
 }
}

// Use evaluated, tightly packed, indexed geometry. The caller supplies the
// world-to-garment matrix, including the conversion from metres to cm.
export function collarField(layers,shoulders=[],forearms=[]){
 const w=228,h=257,k=5,remap=new Map(),inv=new T.Matrix4()
 for (const o of [...layers,...shoulders,...forearms]){
   const p=o.geometry?.attributes.position
   if(!o.geometry?.index||p?.isInterleavedBufferAttribute||p?.itemSize!==3||remap.has(o))
     throw Error("Supply disjoint indexed garment meshes with packed XYZ")
   remap.set(o,new T.Matrix4())
 }
 const {raster,pair}=depthRaster(w,h,k,unit)
 const ground=pair(),arms=pair()
 function draw(list,result){
   for(let o of list){
      if(!remap.has(o))remap.set(o,new T.Matrix4())
      remap.get(o).copy(inv).multiply(o.matrixWorld)
   }
   return raster(list,remap,result)
 }
 // Smooth support over the back is shared in physical XY space by ALL
 // layers. A strip-wide max offset can invert the near and far layers
 // when a shoulder only catches the inner hair.
 // The supporting grid was fitted to conservative cell maxima.
 // Preserve those maxima at its knots. Interpolate the field only
 // at the moving hair vertices, not a second time at the grid build.
 function knot(side,x,y){
    const u=Math.round(w*.5+x*k),v=Math.round((124-y)*k)
    if(u<=0||u>=w-1||v<=0||v>=h-1)return 0
    return probe(u+w*v,ground[side],arms[side])
 }
 const W=104,H=126,K=2.25,R=20
 const pad=new Float32Array(W*H),tmp=pad.slice(),zBack=pad.slice(),zCrest=pad.slice()
 const count=[...remap.keys()].reduce((n,o)=>n+o.geometry.attributes.position.count,0)
 const envelope=shoulderField(W,H,K,count)
 const support=shoulderField(W,H,K,count,true),zFront=pad.slice()
 const spreadCrest=boundedSpread(W,H,10,.154,.149,0)
 function update(worldToCm,{armsAtBack=false,between=false}={}){
   inv.copy(worldToCm)
   draw(layers,ground);draw(shoulders,arms)
   zBack.fill(0);envelope.start()
   zFront.fill(0);support.start()
   for(const list of [layers,shoulders,armsAtBack?forearms:[]]){
      for(const o of list){
         const transform=remap.get(o).copy(inv).multiply(o.matrixWorld)
         envelope.project(o.geometry.attributes.position,transform)
         if(list!==forearms)support.project(o.geometry.attributes.position,transform)
      }
   }
   envelope.finish(zBack);support.finish(zFront)
   softenField(zBack,tmp,W,H,2)
   if(between){
      for(let j=0;j<H;j++)for(let i=0;i<W;i++)pad[j*W+i]=knot(1,(i-W/2)/K,126-j/K)
      spreadCrest(pad,tmp,zCrest)
      softenField(zCrest,tmp,W,H,1)
   }
 }
 function back(x,y,field=zBack){
   let u=x*K+.5*W,v=(126-y)*K
   if(u<0||v<0||u>=W-1||v>=H-1)return 0
   let i=u|0,j=v|0,n=j*W+i
   // A turning head can sweep the nape through the top of
   // the field. Unload before the sampling domain ends.
   return smooth(125.9,118.6,y)*mix(mix(field[n],field[n+1],u-i),mix(field[n+W],field[n+W+1],u-i),v-j)
 }
 // Use a continuous contact surface. Rounding the sample to the
 // nearest 2 mm cell made the entire lock jump on a slow shoulder roll.
 function probe(j,a,b){
   return max(a[j],a[j-1],a[j+1],a[j-w],a[j+w],b[j],b[j-1],b[j+1],b[j+w],b[j-w],b[j-w+1],b[j-w-1],b[j+w+1],b[j+w-1])
 }
 function depth(side,x,y){
   const u=w*.5+x*k,v=(124-y)*k
   if(u<1||u>=w-2||v<1||v>=h-2)return 0
   const i=u|0,m=v|0,j=i+w*m
   const a=ground[side],b=arms[side]
   return mix(mix(probe(j,a,b),probe(j+1,a,b),u-i),mix(probe(j+w,a,b),probe(j+w+1,a,b),u-i),v-m)
 }
 function crest(x,y){
   const u=x*K+.5*W,v=(126-y)*K
   if(u<0||v<0||u>=W-1||v>=H-1)return 0
   const i=u|0,j=v|0,n=j*W+i
   return mix(mix(zCrest[n],zCrest[n+1],u-i),mix(zCrest[n+W],zCrest[n+W+1],u-i),v-j)
 }
 return {update,depth,back,crest,front:(x,y)=>back(x,y,zFront)}
}
