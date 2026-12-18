// Topological contour of the visible hair, in pixels of the capture.
// Traverse actual class transitions clockwise with hair on the right.
// Do not fill holes in the mask or join the two sides of an occluder.
export function traceHair({W,H,rows},tolerance=.83){
 const type=['outer','', 'fringe','cloth']
 const bitmap=new Uint8Array(W*H)
 for(let y=0;y<H;y++){
    const seq=rows[y]
    for(let j=0;j<seq.length;j++){
       const a=seq[j]>>2,b=j===seq.length-1?W:seq[j+1]>>2
       bitmap.fill(seq[j]&3,y*W+a,y*W+b)
    }
 }
 const width=W+1,arcs={outer:[],fringe:[],cloth:[]}
 const edge=(code,a,b)=>{if(code!==1)arcs[type[code]].push([a,b])}
 for(let y=0;y<H;y++){
    for(let x=0;x<W;x++){
       const j=x+y*W
       if(bitmap[j]!==1)continue
       const k=x+y*width
       if(y)edge(bitmap[j-W],k,k+1)
       if(x<W-1)edge(bitmap[j+1],k+1,k+1+width)
       if(y<H-1)edge(bitmap[j+W],k+width+1,k+width)
       if(x)edge(bitmap[j-1],k+width,k)
    }
 }
 const out={}
 for(const [kind,edges] of Object.entries(arcs)){
    const to=new Map(),has=new Set()
    for(let [a,b]of edges){
       if(!to.has(a))to.set(a,[])
       to.get(a).push(b)
       has.add(b)
    }
    const lines=[]
    const join=start=>{
       if(!to.get(start)?.length)return
       const path=[]
       let p=start
       do{
          path.push([p%width,Math.floor(p/width)])
          const options=to.get(p)
          if(!options||!options.length)break
          p=options.pop()
       }while(p!==start)
       if(p===start)path.push(path[0])
       if(path.length>=Math.max(5,W*.007))lines.push(simplify(path,tolerance))
    }
    for(const [a]of edges)if(!has.has(a))join(a)
    for(const [a]of edges)join(a)
    out[kind]=lines
 }
 return out
}
// At most a sub-pixel deviation from the depth contour. Keep the original
// sampling at endpoints and at every real turn in the silhouette.
export function simplify(pts,tolerance){
 if(pts.length<3)return pts
 const keep=new Uint8Array(pts.length)
 const work=[[0,pts.length-1]]
 keep[0]=keep[pts.length-1]=1
 while(work.length){
    const [a,b]=work.pop(),[ax,ay]=pts[a],[bx,by]=pts[b]
    const dx=bx-ax,dy=by-ay,dd=dx*dx+dy*dy
    let max=tolerance*tolerance,far=0
    for(let i=a+1;i<b;i++){
       const x=pts[i][0]-ax,y=pts[i][1]-ay
       const u=dd?Math.min(1,Math.max(0,(x*dx+y*dy)/dd)):0
       const d=(x-dx*u)**2+(y-dy*u)**2
       if(d>max){far=i;max=d}
    }
    if(!far)continue
    keep[far]=1;work.push([a,far],[far,b])
 }
 return pts.filter((p,i)=>keep[i])
}
// Evaluate signed departures from a chord of a fixed length in the image.
// Higher curvature at the root or at the cut ends is often intentional.
// Report the location to inspect, never use it as a command to deform.
export function turnsOnPath(path,span=41){
 const s=[0]
 for(let i=1;i<path.length;i++){
   const [x,y]=path[i-1],[u,v]=path[i]
   s.push(s.at(-1)+Math.hypot(u-x,v-y))
 }
 const results=[]
 function sample(t){
    let a=0,b=s.length-1
    while(b-a>1){
       const j=(a+b)>>1
       if(s[j]<t)a=j
       else b=j
    }
    const f=(t-s[a])/(s[b]-s[a])
    return path[a].map((v,i)=>v+(path[b][i]-v)*f)
 }
 for(let i=1;i<path.length-1;i++){
    const t=s[i]
    if(t<span||t>s.at(-1)-span)continue
    const [x,y]=path[i]
    const measure=d=>{
       let [a,b]=sample(t-d),[u,v]=sample(t+d)
       const len=Math.max(1,Math.hypot(u-a,v-b))
       return ((x-a)*(v-b)-(y-b)*(u-a))/len
    }
    results.push({x,y,bend:measure(span),tight:measure(span*.45),at:t})
 }
 return results
}

// Evaluate the main hair surface, ignoring wisps narrower than 1.8 units
// and the separated ends. Use the same angular scale for every capture.
// The table returns locations to inspect, not a likeness score.
export function borders({W,H,rows},units=956,opts={}){
 if(!(Number.isFinite(units)&&units>0))throw Error("Positive contour scale required")
 const {span=47,from=0,to=units,minWidth=1.8,step=4}=opts
 if(![span,from,to,minWidth,step].every(Number.isFinite)||span<=0||from<0||to<=from||minWidth<0||step<=0)
    throw Error("Check contour bounds, step and sampling span")
 const scale=H/units,table=[Array(H),Array(H)]
 let top=H
 for(let i=0;i<H;i++){
    const a=rows[i]
    for(let j=0;j<a.length;j++){
       const x=a[j]>>2,x2=j===a.length-1?W:a[j+1]>>2,kind=a[j]&3
       if(x2-x<minWidth*scale||!kind)continue
       if(kind===1){top=Math.min(top,i);table[0][i]=x}
       break
    }
    for(let j=a.length-1;j>=0;j--){
       const x=a[j]>>2,x2=j===a.length-1?W:a[j+1]>>2,kind=a[j]&3
       if(x2-x<minWidth*scale||!kind)continue
       if(kind===1){top=Math.min(top,i);table[1][i]=x2}
       break
    }
 }
 const dist=Math.max(2,Math.round(span*scale))
 return table.map((q,side)=>{
   const out=[]
   const smooth=q.map((x,i)=>{
       const t=q.slice(i-2,i+3).filter(a=>Number.isFinite(a))
       return t.length===5?t.sort((a,b)=>a-b)[2]:null
   })
   for(let i=Math.max(dist+2,top+Math.round(from*scale));i<Math.min(H-dist-2,top+to*scale);i++){
      let ok=true
      for(let j=i-dist;j<=i+dist;j++){
          if(!Number.isFinite(smooth[j])||(j>i-dist&&Math.abs(smooth[j]-smooth[j-1])>Math.max(1,step*scale))){ok=false;break}
      }
      if(!ok)continue
      function sag(r){
         const a=smooth[i-r],b=smooth[i+r]
         return (side?-1:1)*(smooth[i]-(a+b)/2)*2*r/Math.hypot(b-a,2*r)/scale
      }
      const bend=sag(dist),tight=sag(Math.max(1,Math.round(dist*.45)))
      out.push({x:smooth[i],y:i,z:Math.round((i-top)/scale),bend:+bend.toFixed(2),tight:+tight.toFixed(2),kink:+(tight-bend*.2025).toFixed(2)})
   }
   return out.sort((a,b)=>b.bend-a.bend)
 })
}
