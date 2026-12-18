import * as T from 'three'
import {templeFit} from './view-fit.mjs'
export function comb(){
 const W=2048,H=1536,tiles=8,breadth=W/tiles
 const page=document.createElement('canvas')
 page.width=W;page.height=H
 let c=page.getContext('2d')
 c.lineCap='round';c.lineJoin='round'
 let seed=15642138
 const random=()=>((seed=Math.imul(1664525,seed)+1013904223)>>>0)/4294967296
 function feather(x,y,len,w,delta,bow,color){
    let u=x+delta
    c.beginPath();c.moveTo(x,y)
    c.bezierCurveTo(x+delta*.28+bow-w,y+len*.32,u+bow-.4*w,y+len*.73,u,y+len)
    c.bezierCurveTo(u+bow+.49*w,y+len*.73,x+delta*.28+bow+.78*w,y+len*.32,x,y)
    c.closePath();c.fillStyle=color;c.fill()
 }
 c.fillStyle='rgb(128,128,128)';c.fillRect(0,0,W,H)
 for(let j=0;j<tiles;j++){
    c.save();c.translate(j*breadth,0);c.beginPath();c.rect(0,0,breadth,H);c.clip()
    // Brush masses; some lines fork into a much shorter secondary mark.
    for(let k=0;k<19;k++){
       const x=random()*breadth,y=(random()-.29)*H,len=(.28+random()*.86)*H
       const turn=(random()-.5)*36,bow=(random()-.5)*35
       let w=2+random()*24
       let col=k%3?'rgba(57,54,54,.22)':'rgba(213,200,185,.28)'
       feather(x,y,len,w,turn,bow,col)
       if(k%4===1)feather(x-w*.54,y+17,len*.63,1.44,turn*.69,bow,'rgba(49,42,36,.4)')
    }
    for(let k=0;k<174;k++){
       let x=breadth*random(),y=H*(random()-.36),l=H*(.21+random()*.75)
       let w=.46+random()*1.84,dx=5*(random()-.5)
       feather(x,y,l,w,dx,(random()-.5)*8,k%3===2?'rgba(42,34,25,.28)':'rgba(210,193,173,.27)')
    }
    // A few fine calligraphic edges instead of identical outlines.
    const dark='rgba(8,10,17,.62)',light='rgba(255,231,203,.48)'
    let x=40+random()*108
    feather(x+1,-111,874,2.42,11,-19,dark)
    feather(x-2,-114,840,1.92,10,-19,light)
    feather(x+53,579,956,3,-67,45,dark)
    feather(x+55,556,799,1.24,-58,46,light)
    feather(8+random()*18,143,1243,1.63,0,14,dark)
    feather(114+random()*103,217,939,2.54,3,-13,dark)
    c.restore()
 }
 const map=new T.CanvasTexture(page);map.anisotropy=4
 return map
}
export const vertexShader=templeFit+`
attribute vec3 bind;
varying vec3 point,n,vN,grip,rolled;
varying float travel,surfaceView;
varying vec2 guide;
#ifdef GROUP_SILK
 attribute vec3 fibreData;
 attribute vec4 dyeData,mapData;
 attribute vec2 inkData;
 flat varying vec3 fibreValues;
 flat varying vec4 dyeValues,mapValues;
 #define kind fibreData.x
 #define joinInk inkData.y
 #ifdef DRAW_SHELL
   #define edge inkData.x
 #else
   #define edge 0.
 #endif
#else
 uniform float edge,kind,joinInk;
#endif
uniform vec4 orbit,tiltFit,optics;
uniform float press;
uniform mat4 palm;
void main(){
 #ifdef GROUP_SILK
   fibreValues=fibreData;
   dyeValues=dyeData;
   mapValues=mapData;
 #endif
 rolled=position;
 point=bind/.000565;
 travel=length(bind-position)/.000565;
 n=normal;
 grip=(palm*vec4(position,1.)).xyz;
 guide=uv;
 vN=normalize(normalMatrix*normal);
 vec3 fan=normalize(vec3(point.x,.84*max(0.,point.y-114.),point.z));
 surfaceView=normalize(normalMatrix*fan).z;
 float width=kind>.5?mix(.61,1.,smoothstep(.023,.39,uv.y)):1.;
 // The outer outline follows the volume as a whole. The returning
 // ends between the scalp and the temple have no independent contour
 // until they actually reach the silhouette. Keep the face rim intact.
 float fall=310.-point.y;
 float tucked=joinInk*smoothstep(94.,177.,fall)*(1.-smoothstep(315.,459.,fall));
 float visible=1.-smoothstep(-.02,.37,surfaceView);
 width*=1.-tucked*(1.-visible);
 // Keep the outer drawing at grazing incidence. Over the crown, an
 // inverted hull from an internal lock should not cut through the sheen.
 float top=(1.-smoothstep(138.,280.,fall))*(1.-smoothstep(37.,156.,point.z));
 width*=1.-.97*top*smoothstep(.06,.48,surfaceView);
 vec3 p=position/.000565+normal*edge*width;
 // The embedded temple roots follow the sculpt. Hair supported by
 // the palm releases that offset progressively across the section.
 // Compute the radius before ink expansion so the strokes stay joined.
 float y=310.-point.y;
 float linked=(1.-smoothstep(219.,310.,y))*smoothstep(94.,180.,y)*optics.y;
 float lateral=orbit.w;
 float support=templeArc(y,lateral*point.x,point.z,optics.w);
 p+=vec3(-lateral*tiltFit.w,0.,tiltFit.z)*support*linked*(.81*(1.-press*smoothstep(206.,244.,length(position.xz)/.000565)));
 gl_Position=projectionMatrix*modelViewMatrix*vec4(p*.000565,1.);
}`
const base=`
varying vec3 point,n,vN,grip,rolled;
varying float travel,surfaceView;
varying vec2 guide;
uniform float warm,lightAmt;
#ifdef GROUP_SILK
 flat varying vec3 fibreValues;
 flat varying vec4 dyeValues,mapValues;
 #define kind fibreValues.x
 #define tone fibreValues.y
 #define seed fibreValues.z
 #define bundle dyeValues.x
 #define freeLock dyeValues.y
 #define forelock dyeValues.z
 #define sliding dyeValues.w
 #define uvFrame mapValues
#else
 uniform float kind,tone,seed,bundle,freeLock,forelock,sliding;
 uniform vec4 uvFrame;
#endif
uniform vec3 sun,eyePos;
uniform sampler2D brush,pressMap,occlusion;
uniform float press;
float ss(float a,float b,float x){float t=clamp((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t);}
vec3 rgb(float r,float g,float b){return vec3(r,g,b)/255.;}
vec3 evening(vec3 c){return c*mix(vec3(.99,1.,1.),vec3(1.073,.877,.846),warm)*lightAmt;}
`
const frag=base+`
// One band around the volume. Filaments glint in local coordinates along
// its curve, with soft coverage when they get narrower than a pixel.
float grainKey(float cell){
  float v=fract(cell*.1031);
  v*=v+33.33;
  v*=v+v;
  return fract(v);
}
float silkCatch(float u,float dy,float reach){
  float row=floor(u);
  float len=grainKey(row+133.);
  float size=grainKey(row+57.);
  float weight=ss(.22,.71,grainKey(row-41.));
  float y=(dy+4.5*(size-.5))/(5.6+9.41*len*len);
  float taper=max(0.,1.-y*y);
  float h=(.084+.144*size*size)*taper;
  float x=abs(fract(u)-.5+.398*(len-.5)+.028*y);
  float aa=clamp(reach*.53,.034,.33);
  float stroke=ss(h+aa,h-aa,x)*ss(1.,.54,abs(y));
  return stroke*weight*min(1.,h/max(.023,aa))*ss(.94,.215,reach);
}
void main(){
 float x=point.x,y=310.-point.y,z=point.z,ax=abs(x);
 vec3 N=normalize(n),ao=texture2D(occlusion,uvFrame.xy+uvFrame.zw*guide).rgb;
 // Release occlusion gradually when the moving section separates
 // from its neighbours. The dynamic wrist contact is evaluated below.
 ao*=1.-.67*ss(6.,49.,travel)*ss(300.,401.,y);
 ao*=1.-freeLock*.91*ss(226.,324.,y);
 // The exposed lengths over the blouse used to carry the rest-pose
 // shadow of individual tips. Keep contact on the underside, never a
 // row of frozen silhouettes when the hanging front sheet flexes.
 float longFront=ss(373.,537.,y)*ss(879.,706.,y)*ss(4.,87.,z);
 float face=ss(-41.,128.,z);
 float aft=ss(-69.,-167.,z);
 float high=ss(348.,62.,y);
 vec3 radial=normalize(vec3(x,.84*max(0.,196.-y),z));
 float outFacing=dot(N,radial);
 // Moving outer locks can uncover the return of their neighbour.
 // Match the light at these short overlaps with a rounded envelope.
 float outerLength=longFront*ss(-.24,.56,outFacing);
 ao*=1.-.845*outerLength;
 float overlap=ss(184.,308.,y)*ss(542.,395.,y)*ss(84.,162.,ax)*ss(-196.,-93.,z)*ss(171.,77.,z);
 outFacing=mix(outFacing,.67,.458*overlap);
 float fold=ss(.49,-.48,outFacing);
 // Where an outside lock has slipped out from under another one, its
 // baked, head-at-rest contact shadow cannot travel with it. Keep the
 // deep colour on the underside and at the scalp; let the outward
 // surface take the same light as its neighbours throughout a turn.
 float looseSpan=sliding*ss(122.,245.,y)*ss(532.,381.,y);
 float unwrapped=ss(-.478,.453,outFacing+ss(.18,6.9,travel)*.29);
 ao*=1.-looseSpan*(.729+.242*unwrapped);
 // The turned-out face of the ear lock is no longer shaded by its
 // former cover. Treat the exposed lip as a continuation of the crown.
 float tuckedReturn=(1.-step(.25,abs(kind-3.)))*ss(80.,164.,-x)*ss(-163.,-45.,z);
 float fillet=tuckedReturn*press*ss(226.,299.,y)*ss(601.,381.,y);
 ao*=1.-.92*fillet;
 // At the transition from the crown into the falling sides, the root
 // occlusion baked inside a lock should fade when the surface opens.
 float bridge=ss(105.,194.,y)*ss(438.,326.,y)*ss(77.,161.,ax)*ss(-72.,46.,z);
 // Around the hand the forelock opens wider. A common light envelope
 // should continue around that side of the part as it clears the return.
 float turn=ss(92.,167.,-x)*ss(112.,217.,y)*ss(526.,368.,y)*ss(-106.,-7.,z);
 bridge=max(bridge,turn);
 // A shared ambient envelope over loose rear ribbons. Keep shadows
 // at the hairline and at real gaps. At a return in the middle of a
 // sheet, damp the fine occlusion and rim light of embedded fragments.
 float arcBack=ss(-18.,-99.,z)*ss(148.,271.,y)*ss(767.,551.,y);
 float arcSide=ss(62.,150.,-x)*ss(-42.,31.,z)*ss(233.,353.,y)*ss(637.,442.,y);
 float cover=ss(.12,.67,surfaceView)*max(arcBack,arcSide);
 ao*=1.-.357*cover;
 ao*=1.-.85*bridge;
 float cap=ss(238.,80.,y)*ss(113.,-14.,z)*ss(.0,.59,surfaceView);
 ao*=1.-.485*cap;
 float u=guide.x,v=guide.y;
 if(kind<.5)u=abs(u-.5)*1.574;
 float sheet=clamp((u-.005)*1.266,.0,1.);
 float section=ss(.0,.18,sheet)*ss(1.,.88,sheet);
 float seedA=floor(seed*7.99);
 float surface=ss(.43,.84,abs(u-.4)*2.);
 float skirt=ss(.79,.804,u);
 float fine=step(4.9,kind);
 float sampleU=kind<.5?fract(sheet*4.):sheet;
 vec2 coord=vec2((seedA+.006+.988*sampleU)*.125,.001+.998*v);
 vec3 fibres=texture2D(brush,coord).rgb-.502;
 float hairline=clamp(.22-fibres.r*1.56,0.,1.);
 float key=dot(radial,sun);
 float roll=dot(N,sun);
 float light=ss(-.76,.79,.54*key+.46*roll);
 float silhouette=clamp(normalize(vN).z,0.,1.);
 float openSky=(1.-.76*ao.g)*(1.-.56*ao.r);
 float density=clamp(1.39*ao.r+.93*ao.g+1.13*ao.b,0.,1.);
 float co=sin(6.283*(sheet+.015+.04*sin(v*8.14+seed*6.28)));
 // The warm ground, cool inner mass, and transmitted amber on the edges
 // are separate pigment layers, with very little white in the highlights.
 vec3 c=mix(rgb(109.,66.,50.),rgb(141.,92.,65.),high);
 c+=vec3(.075,.056,.041)*(light-.42);
 c+=vec3(.064,.051,.036)*(tone-.075);
 c+=vec3(.039,.024,.019)*(ss(-.6,.82,outFacing)-.5);
 c-=vec3(.037,.028,.018)*ss(.4,-.55,key);
 c-=vec3(.041,.028,.017)*ss(194.,453.,y)*ss(774.,397.,y);
 c+=vec3(.019,.014,.012)*ss(462.,732.,y);
 c-=vec3(.043,.03,.022)*(surface+.13*co)*ss(43.,226.,y);
 c+=vec3(.053,.029,.014)*sin((sheet*.786+.14)*3.14159)*ss(463.,735.,y)*(1.-skirt);
 c+=vec3(.007,.004,.002)*fine;
 c+=vec3(.037,.021,.012)*(seed-.5)*ss(77.,406.,y);
 c-=vec3(.099,.053,.038)*ss(.048,.003,1.-sheet)*ss(.72,.26,abs(v-.54))*(1.-.41*fine);
 c=mix(c,rgb(81.,46.,36.)+.033*light,fold*.61);
 c-=vec3(.096,.064,.044)*ao.r+vec3(.132,.081,.051)*ao.g+vec3(.079,.048,.026)*ao.b;
 float streak=fibres.r*.095+fibres.g*.09;
 float edgeInk=ss(.048,.0,sheet)*(1.-skirt)*ss(.036,.23,v)*ss(.99,.79,v);
 float relief=mix(.23,.93,ss(46.,319.,y))*(1.-.47*fine);
 c-=vec3(.065,.044,.026)*edgeInk*relief;
 float grain=ss(.56,.921,sheet)*ss(.972,.854,sheet)*(1.-skirt);
 c+=vec3(.019,.013,.009)*grain*ss(128.,495.,y);
 c+=vec3(1.,.662,.433)*streak*(1.-.45*fine)*(1.-.43*density);
 // Swept strand direction on the rounded crown, shared by the separate
 // locks. The half-vector controls luminous width and centre of the
 // reflected window. A soft, pigmented second lobe keeps the outline
 // legible in shadow. The high-frequency shapes stay in rest coordinates.
 float angle=atan(z,ax+.01);
 float arc=(1.5707963-angle)*174.;
 float sx=sign(x);
 float facing=ss(-.11,.79,surfaceView);
 float swept=mix(.084,.704,ss(-80.,183.,z));
 vec3 circum=normalize(vec3(sx*z+.0001,0.,-ax));
 vec3 tangent0=vec3(0.,-1.,0.)+swept*circum;
 vec3 hairT=normalize(tangent0-radial*dot(radial,tangent0));
 vec3 V=normalize(eyePos-point*.000565);
 vec3 H=normalize(.68*sun+V+.82*radial+vec3(0.,.26,0.));
 float along=dot(H,hairT);
 float anis=pow(max(0.,1.-along*along),4.1);
 float lineY=143.7+7.32*sin(angle*1.63-.61)+7.4*face+2.6*key;
 float deviation=clamp(along,-.67,.67)*17.5+3.7*(facing-.5);
 float offset=y-lineY-deviation;
 float arcFlow=arc-swept*(y-lineY);
 float halo=1.+.056*sin(.055*arcFlow+sx)+.048*sin(.128*arcFlow-1.43*sx);
 float glintWidth=18.34+2.53*sin(1.31*angle+.22)+4.15*(1.-anis);
 float d=(offset+2.27*fibres.g)/glintWidth;
 float sheen=.724*exp(-d*d*.81)+.276*exp(-d*d*4.82);
 float field=ss(-.24,.54,outFacing)*ss(.13,.73,openSky);
 field=mix(field,1.,.67*cap*ss(-.28,.35,outFacing));
 float keyRibbon=(.733+.215*light)*(.562+.438*facing)*halo*(1.-.35*aft)*(.771+.327*anis);
 // Broad, uneven clusters split into sharp strokes with tapered ends.
 float beam=arcFlow/10.96+.15*sin(arcFlow*.128)+sx*16.25;
 float slope=max(fwidth(beam),.001);
 float cluster=.088+.912*ss(-.53,.684,sin(.059*arcFlow+sx+.21)+.52*sin(.123*arcFlow));
 float line=silkCatch(beam,offset,slope);
 float echo=silkCatch(beam*1.65-6.42,offset+1.4,slope*1.65);
 float flakes=(.76*line+.33*echo+.216*line*echo);
 float glisten=flakes*cluster*ss(.066,.58,facing)*ss(75.,146.,arc)*ss(483.,373.,arc);
 vec3 pearl=vec3(.192,.147,.097)*sheen+vec3(.406,.337,.256)*glisten*(.759+.312*anis);
 float drift=exp(-pow(abs((offset-13.81)/28.21),2.));
 pearl+=vec3(.038,.022,.008)*drift*ss(-.42,.71,light);
 pearl*=field*keyRibbon;
 c+=pearl;
 float warmTop=ss(196.,25.,y)*ss(-155.,6.,z);
 c+=vec3(.035,.028,.021)*warmTop*(.4+.6*light);
 c+=vec3(.034,.022,.012)*ss(196.,76.,y)*ss(34.,92.,ax)*light;
 // Part and temple. The part disappears before reaching the rear.
 float part=ss(102.,54.,y)*ss(-110.,74.,z);
 float seam=abs(x+(1.22+2.21*ss(123.,31.,y))*ss(-139.,173.,z));
 c-=vec3(.069,.042,.031)*ss(5.2,.37,seam)*part;
 c-=vec3(.021,.014,.011)*ss(22.,.94,seam)*part;
 c+=vec3(.061,.038,.029)*ss(12.,0.,abs(seam-10.5))*part*(1.-density);
 // The short strands of the hairline share the warm local bounce
 // from the forehead. Keep the darker return where they meet surface.
 if(kind<.5){
    float root=ss(118.,199.,z)*ss(236.,142.,y)*ss(.142,.002,u);
    vec3 reflected=rgb(112.,65.,46.)+vec3(.095,.063,.033)*light;
    reflected+=vec3(.55,.33,.28)*streak;
    c=mix(c,reflected,root*(.43+.29*ss(-.7,.41,outFacing)));
 }
 // Sunlight through the fine outer hair. Restrict the rim to the
 // exposed silhouette, not every boundary where two locks cross.
 float outermost=mix(.17,1.,ss(.79,.25,abs(surfaceView)));
 float glow=ss(-.14,.823,key)*openSky*ss(-.36,.39,outFacing)*outermost*(1.-.59*cover);
 float edge=ss(.52,.014,silhouette);
 float trans=ss(.06,.8,roll)*.37+.63;
 c+=vec3(.24,.177,.111)*edge*glow*trans;
 c+=vec3(.298,.245,.178)*ss(.218,-.028,silhouette)*glow;
 c+=vec3(.092,.056,.037)*ss(.83,.053,silhouette)*ss(-.45,.64,key)*openSky*.73*outermost;
 c+=vec3(.053,.026,.011)*fine*glow*light;
 c+=vec3(.022,.014,.011)*field*ss(.39,.09,abs(sheet-.26));
 // Broad warm and cool planes across the actual rounded sections.
 // The reflected sky follows the surface roll, not the UV border.
 float exposed=ss(264.,413.,y);
 float mass=forelock*exposed*.681;
 float dotKey=dot(normalize(vN),normalize(vec3(-.56,.22,.74)));
 float accent=ss(.52,.971,dotKey);
 float through=ss(.68,.03,silhouette)*(.59+.41*light);
 c=mix(c,c*vec3(1.027,1.018,1.01),mass);
 c+=mass*(vec3(.094,.065,.042)*accent+vec3(.128,.084,.056)*through
      -vec3(.046,.026,.018)*ss(.08,-.48,dotKey));
 if(bundle>0.){
     float line=guide.x*bundle;
     float arc=floor(line);
     float uLine=fract(line);
     float shin=sin(18.42*seed+4.7*arc);
     float facing=ss(-.8,1.,roll);
     vec3 strand=mix(rgb(91.,48.,36.),rgb(143.,85.,52.),.26+.38*facing+.26*high);
     strand+=vec3(.112,.083,.063)*shin;
     strand+=vec3(.111,.077,.049)*tone;
     strand+=vec3(.136,.091,.064)*pow(facing,2.1)*(.48+.52*light);
     strand+=vec3(.093,.061,.031)*sheen*keyRibbon;
     strand-=vec3(.083,.052,.036)*density;
     strand+=vec3(.205,.163,.117)*glow*ss(.3,.02,silhouette);
     c=mix(c,strand, .55);
 }
 // A diffuse skylight return on the unoccluded lengths. Keep
 // the back of the hanging hair cooler than the forehead and crown.
 float daylight=1.-ss(.072,.126,warm);
 float skyPlane=(1.-.73*aft)*(1.-.42*fold)*(.87+.13*ss(.16,.68,openSky));
 float reach=skyPlane*ss(.18,.36,c.r)*(1.-ss(.66,.92,c.r));
 float amount=ss(756.,246.,y);
 vec3 outdoor=mix(vec3(.041,.042,.011),vec3(.108,.098,.042),amount);
 vec3 indoors=mix(vec3(-.016,.003,.001),vec3(-.008,.024,.016),amount);
 c+=mix(indoors,outdoor,daylight)*reach;
 c+=vec3(-.014,.007,.008)*ss(216.,467.,y)*aft;
 // Broad colour rides over the whole fall. The local sections retain
 // their curvature in the reflected light and in the taper. A covered
 // edge does not get a second dark contour just for being a separate lock.
 float atSide=ss(48.,139.,ax)*ss(-214.,-84.,z);
 float crownSky=ss(370.,-25.,y);
 float planeSun=ss(-.79,.89,key);
 float middle=ss(64.,226.,y)*ss(778.,550.,y);
 vec3 plane=mix(rgb(130.,84.,59.),rgb(141.,97.,72.),crownSky);
 plane+=vec3(.074,.051,.032)*(planeSun-.46);
 plane+=vec3(.045,.036,.019)*(light-.48);
 plane+=vec3(.021,.017,.014)*(tone-.12);
 plane+=vec3(.024,.016,.009)*ss(500.,782.,y);
 float cheekSpan=ss(184.,80.,z)*ss(-171.,-26.,z);
 float underneath=ss(370.,473.,y)*ss(212.,128.,ax);
 float inside=ss(128.,38.,ax)*ss(-180.,-101.,z)*ss(295.,461.,y);
 float inner=max(inside,cheekSpan*max(underneath,ss(0.,-.77,outFacing)*.42));
 float underFringe=ss(85.,159.,z)*ss(54.,169.,y)*ss(319.,228.,y)*ss(.38,-.42,outFacing);
 float inShadow=ss(.25,.865,density)*ss(.32,-.61,outFacing);
 float turnShade=max(inner,max(.56*underFringe,.73*inShadow));
 plane-=vec3(.147,.093,.068)*turnShade*(1.-.425*overlap);
 float apron=ss(76.,125.,z)*ss(259.,453.,y);
 plane+=vec3(.034,.018,.012)*apron;
 float edgeFold=ss(183.,140.,ax)*ss(97.,15.,z)*ss(-137.,-39.,z);
 plane-=vec3(.073,.046,.032)*ss(226.,397.,y)*edgeFold*(1.-.413*overlap);
 plane-=vec3(.046,.031,.024)*ss(268.,462.,y)*ss(691.,516.,y);
 plane-=vec3(.078,.054,.041)*ss(149.,292.,y)*ss(.63,.08,openSky)*(.5+.5*fold);
 plane+=vec3(.084,.054,.038)*streak;
 plane+=pearl;
 plane+=vec3(.171,.131,.098)*glow*edge;
 plane+=vec3(.29,.228,.177)*ss(.204,-.023,silhouette)*glow;
 plane+=mix(vec3(-.01,.016,.008),vec3(.039,.04,.014),daylight)*skyPlane;
 plane-=vec3(.058,.039,.023)*ss(6.,.5,seam)*part;
 // A few tapered, drawn breaks at the turn of the temple. All in
 // root space so each shape travels with the local hair in the wind.
 float inkZone=ss(45.,126.,ax)*ss(-189.,-56.,z)*ss(219.,113.,z);
 float sideShift=y-324.;
 float valley=z-12.-.011*sideShift-.00029*sideShift*sideShift;
 float forkY=y-311.-8.*sx;
 float layerEdge=ss(-2.7,4.8, .72*forkY-abs(valley+.026*forkY));
 float hollow=ss(212.,132.,ax);
 float fork=inkZone*ss(-8.,59.,forkY)*ss(517.,414.,y);
 // Retain the light on the outside of the apron.
 plane-=vec3(.067,.049,.034)*layerEdge*fork*hollow;
 float flute=z-(38.+.0019*(y-306.)*(y-306.)+.042*sideShift);
 float nibWidth=1.13*ss(185.,300.,y)*ss(448.,334.,y);
 float taper=ss(nibWidth+1.56,nibWidth-.61,abs(flute));
 // Carry the fine line down the flowing section, away from the seam.
 plane-=vec3(.073,.052,.036)*taper*nibWidth*ss(151.,189.,ax)*ss(221.,326.,y);
 float merge=clamp(.331+.281*atSide+.144*middle-.186*ss(510.,791.,y),.216,.801);
 plane+=fillet*vec3(.017,.012,.007);
 // Match the broader plane of the adjoining sheet at exposed roots.
 vec3 edgeTone=mix(rgb(126.,80.,55.),rgb(142.,96.,70.),crownSky);
 edgeTone+=vec3(.081,.051,.036)*(planeSun-.5)+pearl+vec3(.443,.311,.149)*streak;
 edgeTone+=mix(vec3(-.01,.016,.008),vec3(.039,.04,.014),daylight)*skyPlane;
 plane=mix(plane,edgeTone,.52*bridge+.207*turn);
 c=mix(c,plane,max(mix(merge,.91,fillet),.873*bridge));
 c=mix(c,edgeTone,.566*cap);
 vec3 backRoll=edgeTone-vec3(.046,.035,.031)*ss(195.,410.,y);
 c=mix(c,backRoll,cover*(.27+.15*arcSide)*ss(-.61,.13,outFacing));
 // Style the exposed temple as a single sweep even as its underside
 // rolls around the hand. Preserve the contact shadow and inner cavity.
 float combed=press*ss(93.,146.,-x)*ss(-151.,-67.,z)*ss(174.,94.,z)
      *ss(203.,328.,y)*ss(694.,541.,y)*ss(-.43,.39,outFacing);
 vec3 sideTone=mix(rgb(109.,67.,49.),rgb(130.,86.,61.),ss(649.,281.,y));
 sideTone+=vec3(.054,.032,.021)*(planeSun-.46)+.68*pearl+vec3(.092,.065,.032)*streak;
 sideTone+=mix(vec3(-.014,.015,.004),vec3(.036,.037,.013),daylight)*skyPlane;
 c=mix(c,sideTone,.37*combed);
 float rootTurn=press*ss(93.,158.,-x)*ss(119.,188.,y)*ss(450.,316.,y)*ss(-137.,-53.,z)*ss(144.,41.,z);
 vec3 upperArc=mix(plane,edgeTone,.62)+vec3(.016,.009,.004)*ss(308.,196.,y);
 c=mix(c,upperArc,.68*rootTurn);
 vec3 satin=plane+vec3(.034,.023,.012)*streak;
 c=mix(c,satin,.408*outerLength);
 // A lock pressed against the cheek can slide past the crown by
 // several centimetres. Evaluate the diffuse return at the posed
 // position on both sides of this lip. Keep the UV grain on each lock.
 vec3 bridgePoint=rolled*1000.;
 float landing=press*ss(84.,116.,-bridgePoint.x)*ss(-55.,-18.,bridgePoint.z)*
              ss(72.,23.,bridgePoint.z)*ss(73.,46.,bridgePoint.y)*ss(-48.,12.,bridgePoint.y);
 float shoulderLight=ss(-.78,.89,dot(normalize(vec3(-125.,bridgePoint.y,bridgePoint.z)),sun));
 vec3 rollTone=mix(rgb(126.,82.,57.),rgb(140.,94.,67.),ss(-34.,51.,bridgePoint.y));
 rollTone+=vec3(.069,.045,.027)*(shoulderLight-.5)+vec3(.407,.276,.15)*streak+pearl;
 rollTone+=mix(vec3(-.01,.016,.008),vec3(.039,.04,.014),daylight);
 c=mix(c,rollTone,landing*.885);
 if(press>.001&&grip.z<8.&&grip.z> -1.){
    vec2 st=(grip.xy+vec2(8.,3.))/vec2(16.,22.);
    if(min(st.x,st.y)>.003&&max(st.x,st.y)<.997){
       vec3 depth=texture2D(pressMap,st,1.8).rgb;
       float gap=grip.z-(depth.r*255./18.-8.);
       float taper=ss(.013,.13,min(min(st.x,1.-st.x),min(st.y,1.-st.y)));
       float occlusion=ss(1.65,-.23,gap)*ss(-1.,.47,grip.z)*taper;
       c*=1.-press*occlusion*(.12+.149*depth.g);
    }
 }

 gl_FragColor=vec4(evening(max(c,rgb(53.,30.,24.))),1.);
}`
const outline=base+`void main(){
 float key=dot(normalize(n),sun);
 vec3 c=mix(rgb(89.,43.,30.),rgb(156.,78.,42.),ss(.11,.93,key));
 gl_FragColor=vec4(evening(c),1.);
}`
export function packedMaterial(uniforms,ink){
 return new T.ShaderMaterial({vertexShader,fragmentShader:ink?outline:frag,uniforms,
    defines:ink?{GROUP_SILK:1,DRAW_SHELL:1}:{GROUP_SILK:1},side:ink?T.BackSide:T.FrontSide})
}
export function silk(uniform){
 const brush={value:comb()}
 return item=>{
   const id=item.carrier||item.id
   const loose=item.loose??['Free cheek fall','Inner temple fall','Air thread','Temple light','Fine split','Loose inner tip','Outside filament'].includes(id)
   const slide=item.slide??['Part','Slip at the cheek','Hand side fall','Ear wisp','Skimming','At the root','Fold','Tuck','Under the rim','Loose side','Under ear','Fall at temple','Light at temple','Loose edge','Sea air','Sweep'].includes(id)
   const tucked=item.tucked??['At the root','Fold','Tuck','Under ear','Hand side fall','Inner temple fall','Free cheek fall','Return','Sea air','Sweep'].includes(id)
   const u={...uniform,brush,joinInk:{value:tucked?1:0},sliding:{value:slide?1:0},freeLock:{value:loose?1:0},forelock:{value:loose?1:item.front>.62?.624:.233},bundle:{value:item.filaments||0},kind:{value:['Roots','Rear','Side','Under','Temple','Fine'].indexOf(item.style)},tone:{value:item.tint},seed:{value:item.seed},edge:{value:0}}
   const main=new T.ShaderMaterial({vertexShader,fragmentShader:frag,uniforms:u})
   const ink=new T.ShaderMaterial({vertexShader,uniforms:{...u,edge:{value:item.ink}},fragmentShader:outline,side:T.BackSide})
   return {main,outline:ink}
 }
}

function group(study,items,filament){
   if(!items.length)return ()=>{}
   const geometry=new T.BufferGeometry()
   const nv=items.reduce((s,o)=>s+o.geometry.attributes.position.count,0)
   const ni=items.reduce((s,o)=>s+o.geometry.index.count,0)
   const index=nv>65535?new Uint32Array(ni):new Uint16Array(ni)
   const stream=['position','normal']
   for(const name of [...stream,'uv','bind','fibreData','dyeData','mapData','inkData']){
      const width=({uv:2,inkData:2,mapData:4,dyeData:4,fibreData:3})[name]||3
      const a=new T.BufferAttribute(new Float32Array(nv*width),width)
      if(stream.includes(name))a.setUsage(T.DynamicDrawUsage)
      geometry.setAttribute(name,a)
   }
   const {fibreData,dyeData,mapData,inkData}=geometry.attributes
   const track=[]
   let v0=0,i0=0
   for(const o of items){
      if(o.parent!==study.root||!o.matrix.equals(new T.Matrix4()))throw Error('Expected local lock '+o.name)
      const g=o.geometry,u=study.shaders.get(o).main.uniforms
      const n=g.attributes.position.count,r=u.uvFrame.value
      for(let j=0;j<g.index.count;j++)index[i0++]=v0+g.index.array[j]
      for(const key of ['position','normal','uv','bind']){
         const attr=g.getAttribute(key),merged=geometry.getAttribute(key)
         if(attr.isInterleavedBufferAttribute||attr.itemSize!==merged.itemSize||attr.count!==n)throw Error(key+' layout')
         const view=merged.array.subarray(v0*attr.itemSize,(v0+n)*attr.itemSize)
         view.set(attr.array)
         attr.array=view
      }
      for(let j=v0;j<v0+n;j++){
         mapData.setXYZW(j,r.x,r.y,r.z,r.w)
         fibreData.setXYZ(j,u.kind.value,u.tone.value,u.seed.value)
         dyeData.setXYZW(j,u.bundle.value,u.freeLock.value,u.forelock.value,u.sliding.value)
         inkData.setXY(j,o.userData.ink,u.joinInk.value)
      }
      track.push({o,g,p:g.attributes.position,n:g.attributes.normal,version:-1,nversion:-1})
      v0+=n
   }
   geometry.setIndex(new T.BufferAttribute(index,1))
   const base=study.shaders.get(items[0]).main.uniforms
   const mesh=new T.Mesh(geometry,packedMaterial(base,false))
   mesh.name=filament?'Silk highlights':'Chestnut locks'
   mesh.userData.batch=filament?'filaments':'hair'
   mesh.frustumCulled=false
   const hull=filament?null:new T.Mesh(geometry,packedMaterial(base,true))
   if(hull){
      hull.name='Ink';hull.frustumCulled=false;hull.userData.noShadow=true
      hull.userData.batch='hair'
      mesh.add(hull)
   }
   study.root.add(mesh)
   return (paint={})=>{
      const use=!(paint.wire||paint.net||paint.clay||paint.nohair)
      mesh.visible=use
      if(!use)return
      if(hull)hull.visible=!paint.noline
      let pos=false,norm=false
      for(const t of track){
         t.o.visible=false
         if(t.version!==t.p.version){pos=true;t.version=t.p.version}
         if(t.nversion!==t.n.version){norm=true;t.nversion=t.n.version}
      }
      if(pos)geometry.attributes.position.needsUpdate=true
      if(norm)geometry.attributes.normal.needsUpdate=true
   }
}
export function combineHair(study){
   const locks=study.items.filter(o=>o.userData.style)
   const update=[false,true].map(f=>group(study,locks.filter(o=>!o.userData.ink===f),f))
   return paint=>{for(const fn of update)fn(paint)}
}
