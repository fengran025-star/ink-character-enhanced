// Caller supplies the final web colours and the separate ID pass (RGBA8).
// ID pass: red = lock, green = part. Canvas input starts at the top by default.
export function lightProbe(w,h,color,labels,{bottomUp=false}={}){
 if(!Number.isSafeInteger(w)||!Number.isSafeInteger(h)||w<=0||h<=0||[color,labels].some(p=>
    p?.length!==4*w*h||p?.BYTES_PER_ELEMENT!==1))throw Error("Provide matching RGBA8 buffers")
 const id=new Uint8Array(w*h),part=id.slice(),gray=id.slice(),bins=new Uint32Array(256)
 const swatches=[[238,236,231],[43,181,184],[168,96,179],[229,172,71],[181,135,112],[39,76,99],[176,183,189]]
 const stroke=[[0,0,0],[2,120,125],[146,52,146],[173,99,12]]
 let low,high,med
 function sample(){
   bins.fill(0)
   let n=0
   for(let j=0;j<h;j++)for(let i=0;i<w;i++){
      const k=(bottomUp?h-1-j:j)*w+i,r=k*4,q=j*w+i
      const t=id[q]=labels[r]
      part[q]=labels[r+1]
      const y=gray[q]=Math.round(.2126*color[r]+.7152*color[r+1]+.0722*color[r+2])
      if(t){bins[y]++;n++}
   }
   function percentile(p){
     let b=0
     for(let i=0;i<256;i++){b+=bins[i];if(b>n*p)return i}
     return 0
   }
   low=percentile(.05);high=percentile(.95);med=percentile(.5)
   return n?{n,low,high,med}:{n,low:null,high:null,med:null}
 }
 function paint(mode='stretch',limit0=54,limit1=144,edge=false,contour=false){
    const a=new Uint8ClampedArray(w*h*4)
    const scale=255/Math.max(1,limit1-limit0)
    for(let q=0;q<w*h;q++){
       const key=id[q],y=gray[q],k=q*4
       const b=part[q]
       if(contour&&b>=1&&b<=3){
          // A one-sided internal stroke. No line crosses the hand, air
          // or a lock. A colour change marks the boundary of the neck.
          const x=q%w,rad=w>=728?2:1
          if((x>=rad&&part[q-rad]!==b)||(x<w-rad&&part[q+rad]!==b)||
             (q>=w*rad&&part[q-w*rad]!==b)||(q<a.length/4-w*rad&&part[q+w*rad]!==b)){
             const c=stroke[b];a[k]=c[0];a[k+1]=c[1];a[k+2]=c[2];a[k+3]=255;continue
          }
       }
       if(mode==='parts'){
          const c=swatches[b]||swatches[0]
          a[k]=c[0];a[k+1]=c[1];a[k+2]=c[2];a[k+3]=255;continue
       }
       if(!key){a[k]=238;a[k+1]=236;a[k+2]=231;a[k+3]=255;continue}
       let t=(y-limit0)*scale
       if(mode==='raw')t=y
       if(mode==='steps')t=Math.round(Math.min(255,Math.max(0,t))/51)*46+12
       if(mode==='locks'){
          // Same colours as the offline depth-ID plates used in the review.
          a[k]=key;a[k+1]=(key*93+72)%236+14;a[k+2]=(key*51+91)%179+45
       }else if(edge&&((q%w&&id[q-1]&&id[q-1]!==key)||(q>=w&&id[q-w]&&id[q-w]!==key))){
          a[k]=10;a[k+1]=170;a[k+2]=164
       }else{a[k]=a[k+1]=a[k+2]=t}
       a[k+3]=255
    }
    return a
 }
 const stats=sample()
 return {paint,stats,gray,id,part}
}

export function direction(head,camera){
 const v=head.worldToLocal(camera.getWorldPosition(camera.position.clone()))
 if(!v.lengthSq())return null
 return [Math.atan2(v.x,v.z)*180/Math.PI,Math.asin(v.y/v.length())*180/Math.PI]
}
