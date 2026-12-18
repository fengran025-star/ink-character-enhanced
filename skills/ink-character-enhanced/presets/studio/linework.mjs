// Animation drawings measured in the face space of the head sheet.
// The two eyes are inked from their inner to outer corners. No raster input.
import * as T from 'three'
const {max,min,abs,exp,PI}=Math
export const sat=x=>min(1,max(0,x))
const lerp=(a,b,t)=>a+(b-a)*t
export function ease(a,b,t){let f=sat((t-a)/(b-a));return f*f*(3-2*f)}
function pen(c){
  function fill(color,d){c.fillStyle=color;c.fill(typeof d==='string'?new Path2D(d):d)}
  function line(color,w,d){c.strokeStyle=color;c.lineWidth=w;c.stroke(typeof d==='string'?new Path2D(d):d)}
  function spot(color,x,y,a,b,r=0){c.beginPath();c.ellipse(x,y,a,b,r,0,2*PI);c.fillStyle=color;c.fill()}
  function ramp(x,y,u,v,...stops){
    let color=c.createLinearGradient(x,y,u,v)
    for(let [t,s] of stops)color.addColorStop(t,s)
    return color
  }
  return {fill,line,spot,ramp}
}
export function paper(w,h,d,dynamic=false){
 const sheet=document.createElement('canvas')
 sheet.width=w*d;sheet.height=h*d
 // The viewer uploads each expression to WebGL. A read-friendly
 // surface avoids a GPU raster flush on the first stroke of a new mouth.
 const c=sheet.getContext('2d',{willReadFrequently:dynamic})
 const t=new T.CanvasTexture(sheet)
 t.flipY=false;t.premultiplyAlpha=true;t.anisotropy=4
 t.generateMipmaps=true;t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter
 function draw(fn){
   c.setTransform(d,0,0,d,0,0)
   c.clearRect(0,0,w,h);c.lineJoin='round';c.lineCap='round'
   c.save();fn(c);c.restore();t.needsUpdate=true
 }
 return {t,c,draw}
}
// Drawings derived from the two-dimensional close-ups and TV turn sheet.
// The crease, lash, cut of the white, iris and eyebrow move independently.
export const poses={
 calm:  {s:.38,b:0,sl:0,q:0,o:0},
 look:  {s:.05,b:.15,sl:-.12,q:.50,o:0,gx:.17},
 smile: {s:.78,b:.025,sl:.064,q:.33,o:0},
 aside: {s:.59,b:.018,sl:.11,q:.29,o:0,gx:-.43},
 talk:  {s:.64,b:.19,sl:.06,q:.18,o:.54},
 tease: {s:.89,b:.16,sl:.18,q:.54,o:0},
 read:  {s:.095,b:-.07,sl:.54,q:.11,o:0,gy:.84},
 laugh: {s:.92,b:.1,sl:.39,q:.11,o:.96,joy:1,shut:1},
 gasp:  {s:-.17,b:.91,sl:-.49,q:.1,o:.34},
 tender:{s:.51,b:-.04,sl:.15,q:.16,o:.17}
}
function lips(c,a){
 const {fill,line,ramp,spot}=pen(c)
 const {s=.3,q=0,o=0,joy=0,speech=0,side=0,tooth=0,pressLips=0,round=0,intent=0}=a
 const open=sat(o+speech*.71),f=sat(s),av=abs(side)
 const front=1.-ease(.69,.956,av), turn=ease(.18,.7,av)*(1.-ease(.78,.94,av))
 const low=1.-sat(f*3.18)
 c.save()
 const profile=ease(.78,.985,av)
 c.translate(side*1.61,433.48-1.48*f-.82*q-front*(.55+joy*4.48)-profile*open*.94)
 // A single pair of lip corners supports both the resting expression
 // and the open vowel. The inner edge rises into an arch as she laughs.
 // A small cheek pull carries the relaxed mouth with a side glance.
 // Fade toward both the front and profile. It never changes the span.
 if(a.cheekPull)c.translate(14.62*side*turn*front*a.cheekPull,0)
 if(a.stillLip){
    c.translate(0,8.96*a.stillLip)
    c.scale(1.-.466*a.stillLip,1.)
 }
 const grinOpen=ease(.14,.9,joy)
 const oval=Math.min(1,low*ease(.06,.37,open)+round*.54)
 const lilt=ease(0,.91,a.lilt||0)*ease(0,.4,open)
 const grin=ease(0,.97,tooth)*ease(0,.32,open)
 if(grin)c.translate((1.42+11.65*side/Math.hypot(.169,side)*ease(.592,.205,av))*grin*front,(-8.82+5.26*turn)*grin)
 if(lilt)c.translate((-.48+3.61*side)*lilt*front,(-10.79+1.08*turn+6.29*profile)*lilt)
 const ah=(1.-grin)*round*(1.-joy)*(1.-lilt)
 c.translate(0,-3.54*ah-1.32*grinOpen)
 const width=.682+.323*f-.285*low-.085*open+.053*joy-.091*oval
 c.scale(width*(1.-.111*turn)*(1.-.34*pressLips+.029*tooth+.224*lilt*(1.-.904*profile)+.103*ah+.265*intent+.176*round-.071*joy),1)
 const height=open*(20.86+9.36*f+9.27*grinOpen+5.37*low+9.8*profile*(1.-grinOpen))*(1.+.33*round+.091*lilt-.241*lilt*profile+.184*round*(1.-joy)+.204*grin-.021*grinOpen)
 const end=ease(.02,.92,open)
 const corner=sat(grinOpen*.953+.817*oval+.58*tooth)
 let l=1.02-14.81*f+1.45*q,r=-.38-15.81*f-2.75*q
 l=lerp(l,-5.21,grinOpen)+oval*.56
 r=lerp(r,-6.07,grinOpen)+oval*1.03
 const k=lerp(-.225,-.38,grinOpen+.28*oval)
 const center=k*height-.2+oval*.31-1.33*grinOpen
 const base=center+height
 const lip=lerp(32.26,39.,Math.min(1,corner+.14*end))-1.93*grinOpen
 const right=lerp(.324*r+.11,center*.94+.06*r,end*.62+corner*.38)
 const left=lerp(.324*l-.44,center*.98+.02*l,end*.62+corner*.38)
 const closedInk=ease(.0,.093,open)
 const close=1.-closedInk
 if(open>.002){
    // The returning curves meet on a horizontal tangent. They have an
    // exactly coincident path with the upper lip when the opening is 0.
    const spread=lip+end*(.87+corner*1.21)
    const round=14+end*8.21+oval*2.87
    // For an open laugh, the high corners turn in on a common
    // vertical tangent. The inner lip still meets the speaking shape
    // at zero weight, without sharp points on an oblique view.
    const soften=(1.-grin)*(1.-grinOpen)*ease(.02,.49,open)*(1.-oval*.45)
    const rounded=sat(grinOpen+.61*tooth+.47*oval+.32*(a.round||0)+.361*soften)
    const softness=1.-.236*grinOpen
    const L0=lerp(l,center+(.36+.09*grinOpen)*height,rounded*.84)
    const R0=lerp(r,center+(.324+.053*grinOpen)*height,rounded*.84)
    const L1=lerp(left,center+(.091+.014*grinOpen)*height,rounded)
    const R1=lerp(right,center+.063*height,rounded)
    const arch=lerp(14.,16.39,rounded)
    const L2=lerp(left+height*(.551+.124*oval),center+.781*height,rounded)
    const R2=lerp(right+height*(.58+.097*oval),center+.776*height,rounded)
    const reach=lerp(spread,39.7+2.91*grinOpen,rounded)
    // The little toothy grin has a compressed corner at the left and
    // a rolled corner at the right. Both ends turn back into the cheek.
    // Interpolate their control points so an interrupted grin still reads.
    const bite=(v,u)=>lerp(v,u,grin)
    const lt=bite(lerp(L0,center+.02*height,lilt),center+.029*height),rt=bite(lerp(R0,center+.015*height,lilt),center-.204*height)
    const peak=center+grin*height*(.046-.279*profile)
    const lipL=bite(lerp(-lip,-38.91,lilt),-40.74),lipR=bite(lerp(lip,38.69,lilt),38.26)
    const upper='M-39 '+lt+' C'+lipL+' '+bite(lerp(L1,center-.128*height,lilt),center-.321*height)+' '+bite(-arch,-21.7)+' '+peak+' 0 '+peak+
                       ' C'+bite(arch,25.2)+' '+peak+' '+lipR+' '+bite(lerp(R1,center-.13*height,lilt),center-.69*height)+' 39 '+rt
    const shape=upper+' C'+bite(lerp(reach,38.97,lilt),42.38)+' '+bite(lerp(R2,center+.485*height,lilt),center+.261*height)+' '+bite(round,20.3)+' '+bite(base,base-.036*height)+' 0 '+base+
                      ' C'+bite(-round,-26.4)+' '+bite(base,base+.053*height)+' '+bite(lerp(-reach,-38.87,lilt),-39.71)+' '+bite(lerp(L2,center+.484*height,lilt),center+.483*height)+' -39 '+lt+' Z'
    const p=new Path2D(shape)
    const warm=front*ease(.803,.072,open)
    const shade=ramp(0,center-3,0,base+1,[0,'#744042'],[.43,'#a95054'],[1,'#cb706e'])
    c.save();c.globalAlpha=closedInk;fill(shade,p)
    c.save();c.clip(p)
    c.globalAlpha=.77*warm*closedInk
    fill('#f79181',p)
    c.globalAlpha=(.84-.61*oval)*closedInk
    spot('#e78a88',1.72-2.79*lilt,base-.14,36.5-6.21*lilt,height*(.664+.23*grinOpen+.197*lilt)+.31,-.057)
    if(lilt>0){
       c.globalAlpha=.57*lilt*closedInk
       fill(ramp(17,0,38,0,[0,'#642e3c00'],[.5,'#642e3c99'],[1,'#4b2431']),'M16 -22 L46 -22 46 38 17 38 Q34 1 16 -22')
    }
    if(tooth>.001){
       c.globalAlpha=tooth*closedInk
       fill(ramp(0,center-6,0,base,[0,'#b3a6a2'],[.42,'#ece8e4'],[1,'#fff9ef']),p)
       // A small triangular shadow at the compressed corner. Resist
       // drawing literal teeth or a heavy outline around the white.
       c.globalAlpha=grin*closedInk
       c.translate(0,center)
       c.scale(1,height/14.)
       fill(ramp(-40,0,-29,0,[0,'#422a2a'],[.62,'#69403b'],[1,'#9c6963']),'M-45 -7 L-35.1 -4 Q-35.3 3.6 -30.7 11.62 L-44 9 Z')
       c.globalAlpha*=.69
       fill('#806059','M36.5 -7.6 Q36.46 -.29 30.45 .3 Q34.62 -1.4 33.97 -8 Z')
    }
    c.restore()
    c.save();c.globalAlpha=(.84-.25*warm)*closedInk
    if(grin>0){
       const accent=ramp(-40,0,40,0,[0,'#593731'],[.15,'#755650'],[.41,'#91686066'],[.52,'#91686038'],[.73,'#805b53'],[1,'#67483e'])
       c.globalAlpha*=1-grin*.86
       line('#784039',1.24*softness,p)
       c.globalAlpha=.91*closedInk*grin
       line(accent,1.48,p)
       c.globalAlpha*=.63
       line('#76544d',.91,upper)
    }else line('#784039',1.24*softness,p)
    c.restore();c.restore()
 }
 // A short left inflection followed by a longer, softer smile. Both
 // strokes follow one lip contour but have different pressure and length.
 // A turned head foreshortens the little accent until only the near
 // corner remains. No dot, seam or stroke cap on the philtrum axis.
 if(close>0){
    const hold=sat(.83*f+.58*q+.57*pressLips)
    const playful=ease(.14,.762,hold)*(1.-ease(.54,.886,av))*close
    const lead=Math.max(playful*(.968+.032*front),.76*front*ease(.28,.62,f))
    const high=lerp(l,1.08-11.14*f+q*1.3,front*.87*close)
    const tilt=lerp(r,-.33-13.95*f-2.61*q,front*.91*close)
    const middle=(-2.8-2.6*hold)*front
    const bow=-.14+.41*hold
    // The lifted, determined smile carries the longer stroke on
    // her right. Move the break with the contracting corner.
    const pivot=lerp(-20.47-.86*hold+5.41*pressLips,8.27,intent)
    const start=pivot-(2.62+6.6*pressLips+3.57*intent)*ease(.27,.94,lead),end=pivot+(3.18+7.11*pressLips+3.65*intent)*ease(.27,.94,lead)
    const contour=x=>{
      const u=x<middle?(x-middle)/(-39-middle):(x-middle)/(39-middle)
      const h=x<middle?high:tilt
      const strength=x<middle?.822-.20*lead:.637-.16*lead
      return lerp(bow,h,u*u*(strength+(1.-strength)*u*u))
    }
    const weight=x=>{
      const u=(x+39)/78
      const fade=ease(0,.015,u)**.27*ease(1,.977,u)**.32
      const corner=exp(-(((x-33.4)/11.12)**2))
      const accent=exp(-(((x+33.9)/6.6)**2))
      return (.835+.064*f+.212*corner+.143*accent-.14*lead*exp(-(((x+11)/16)**2)))*fade
    }
    // Construct both boundaries along the local normal. No round caps
    // or accumulated transparency where the two strokes meet.
    const brush=(x0,x1,pressure)=>{
       const left=[],right=[]
       const count=Math.max(22,Math.ceil(x1-x0))
       for(let i=0;i<=count;i++){
          const f=.5-.5*Math.cos(PI*i/count)
          const x=lerp(x0,x1,f),h=contour(x),dy=(contour(x+.12)-contour(x-.12))/.24
          const w=weight(x)*pressure(x)/Math.hypot(1,dy)
          left.push([x-w*dy,h+w]);right.push([x+w*dy,h-w])
       }
       const path=new Path2D()
       path.moveTo(...left[0])
       for(const p of left)path.lineTo(...p)
       for(const p of right.reverse())path.lineTo(...p)
       path.closePath();fill(wash,path)
    }
    const wash=ramp(-39,0,39,0,[0,'#834932'],[.26,'#aa6e58'],[.46,'#a96a54'],[.82,'#985545'],[1,'#7f4231'])
    c.save();c.globalAlpha=close
    // Let the smile follow the lifted cheek as the eyes turn aside.
    // Paint within the curved lip chart, even when only one corner shows.
    const aside=sat(a.glance||0)*ease(.67,.99,av)*close*sat(side*(a.gx||0))
    // Fade the receding end continuously, including the transition
    // between the two-stroke frontal smile and its single profile.
    const pressure=x=>1.-sat(1.18*aside)*ease(-15,12,-side*x)
    c.translate((.54+q*1.07)*front+45.41*aside*side,3.94*aside+4.61*intent*front)
    c.scale(1.-.547*aside,1.)
    c.scale(1.-(.073+.071*f+.10*ease(.12,.42,av)*(1.-ease(.55,.86,av))*(1.-.8*hold))*front*close,1.)
    if(lead<=.001){
       brush(-39,39,pressure)
    }else{
       const pinch=ease(.02,.36,lead)
       brush(-39,start,x=>pressure(x)*(1.-pinch*ease(start-10.5,start,x)**.89))
       brush(end,39,x=>pressure(x)*(1.-pinch*ease(end+9.51,end,x)**.83))
    }
    c.restore()
 }
 c.restore()
}
// Ear relief follows the helix mesh in side coordinates (−Z, Y).
// Painted washes only describe the inner folds. The silhouette is geometric.
function paintEar(c){
 c.translate(34,-263)
 const {line,fill,ramp,spot}=pen(c)
 const outer='M-4 327 C-2 307 18 282 41 284 C65 286 75 312 68 336 Q57 369 14 392 Q-.6 399 -11 387'
 line('#ee935539',6,outer)
 line('#ffdfba88',4.8,'M1 320 Q17 284 41 289 C65 293 71 323 61 341 Q53 359 34 372')
 const well='M3 333 C6 311 24 291 42 298 Q65 307 55 339 Q50 350 42 356 C54 327 46 319 34 311 Q24 302 13 317 Q23 318 28 323 Q33 334 25 333 C13 332 8 324 3 333'
 fill(ramp(4,311,37,341,[0,'#ab5837ab'],[.48,'#bd6842aa'],[.85,'#d77e5399'],[1,'#dc875866']),well)
 fill('#aa522f75','M13 316 C23 301 37 296 48 303 Q37 298 33 309 C30 318 23 324 13 316')
 fill('#ffd5ac7e','M9 325 Q37 343 36 323 C41 335 48 335 41 351 Q40 331 17 335')
 const bowl='M5 343 Q9 336 19 340 C34 342 43 358 26 366 L17 368 C12 368 6 382 1 375 Q-1 371 6 366 C12 362 10 353 5 350 Q3 347 5 343'
 fill(ramp(0,341,21,369,[0,'#9b472dbe'],[.5,'#cc7148ac'],[1,'#dc754690']),bowl)
 fill('#9542286e','M6 345 Q11 333 28 346 C17 343 13 352 20 363 Q9 358 6 345')
 fill('#ae583dce','M-1 333 Q5 313 20 302 Q42 288 53 306 C39 289 10 304 -1 333 M9 318 Q14 325 25 332 Q15 330 9 318 M7 344 Q7 334 20 339 Q35 342 34 356 Q30 338 14 339 Q7 338 7 344')
 fill('#9d4d34c0','M4 349 Q15 362 5 367 Q-3 379 8 374 Q15 366 23 366 C11 368 8 380 3 378 Q-1 376 1 371 C4 366 14 363 4 349')
 fill('#f6ac8377','M-11 386 Q5 384 16 378 L32 371 Q17 381 13 388 C6 395 -8 393 -11 386')
 fill('#fff5d854','M41 301 Q55 306 56 323 Q55 336 47 343 Q54 319 41 301')
}
export function brushes(density=3, dynamic=false){
 const mouth=paper(190,91,density,dynamic),ears=paper(130,160,density)
 ears.draw(paintEar)
 let prev=''
 function animate(a){
   let sign=[a.s,a.q,a.o,a.speech,a.joy,a.side,a.tooth,a.pressLips,a.round,a.lilt,a.stillLip,a.cheekPull,(a.glance||0)*(a.gx||0),a.intent].map(v=>Math.round((v||0)*121)).join()
   if(prev!==sign){prev=sign;mouth.draw(c=>{c.translate(95,-396);lips(c,a)})}
 }
 return {mouth,ears,animate}
}
export function irisMaster(){
 // Three transparent washes, dark limbal ring, radial brushwork,
 // window light and lower bounce. Draw once, project onto the orbit.
 let sheet=document.createElement('canvas')
 sheet.width=288;sheet.height=352
 let c=sheet.getContext('2d')
 c.setTransform(4,0,0,4,144,176)
 const {fill,spot,ramp,line}=pen(c)
 spot('#41261d',0,0,29.31,37.92)
 spot(ramp(0,-36,0,40,[0,'#302729'],[.39,'#3b2c29'],[.63,'#563c34'],[.9,'#63443a'],[1,'#604239']),0,0,27.07,35.73)
 let stage=c.createRadialGradient(1,28,2,0,25,27)
 stage.addColorStop(0,'#e5b59731');stage.addColorStop(.59,'#dfac792b');stage.addColorStop(1,'#fda77000')
 spot(stage,0,0,26.17,34.28)
 for(let j=0;j<83;j++){
    let t=j*6.28318/83,cx=Math.cos(t),sy=Math.sin(t),r=.67+.19*Math.sin(j*21.987)
    let light=j%3===0
    c.globalAlpha=(.5+.5*sy)*(.091+.039*Math.sin(.48*j))
    c.beginPath();c.moveTo(26.9*cx,35.33*sy);c.lineTo(26.8*cx*r,35.5*sy*r)
    c.strokeStyle=light?'#ffc18b':'#4a231f';c.lineWidth=.544+.48*(j%2);c.stroke()
 }
 c.globalAlpha=1
 spot('#e6c7b64a',.82,23.64,13.79,9.14,-.03)
 spot('#ece4e20b',0,-15.8,24.1,8.6,-.1)
 
 return sheet
}
