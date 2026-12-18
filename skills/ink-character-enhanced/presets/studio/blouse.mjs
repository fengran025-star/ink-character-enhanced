// Host supplies local GLB bytes and light/depth uniforms. Coordinates in cm under spine.
import * as T from 'three'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
import {env} from './dress.mjs'
export const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z), P=a=>a.isVector3?a:V(...a)
export const rgb=c=>{if(Array.isArray(c))return c;if(typeof c==='string')c=parseInt(c.replace('#',''),16);return[(c>>16&255)/255,(c>>8&255)/255,(c&255)/255]}
export const col=c=>V(...rgb(c))
export function mesh(parent,geo,mat,x=0,y=0,z=0){
 let obj=new T.Mesh(geo,mat);obj.position.set(x,y,z);parent.add(obj);return obj
}
export const shader=(vertexShader,fragmentShader,uniforms={},extra={})=>new T.ShaderMaterial({vertexShader,fragmentShader,uniforms,...extra})
export const uni=value=>({value})
export const daylight=`
 uniform vec3 light;
 uniform float warmth;
 uniform sampler2D shadowTex;
 uniform mat4 sunMatrix;
 uniform float texel;
 float illum(vec3 world){
   vec3 s=(sunMatrix*vec4(world,1.)).xyz*.5+.5;
   if(max(abs(s.x-.5),abs(s.y-.5))>.493)return .73;
   vec2 dp=vec2(texel*1.52,0.);
   float f=.0;
   for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
     vec2 uv=s.xy+dp.xy*float(i)+dp.yx*float(j);
     f+=step(s.z-.00037,textureLod(shadowTex,uv,.0).x)/9.;
   }
   return f;
 }`
export function outline(parent,geo,r=.04,c=0x4b2a38,material=null){
 let m=material||shader(`
 uniform float bold;
 void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position+normal*bold,1.);}
 `,`uniform vec3 ink;void main(){gl_FragColor=vec4(ink,1.);}`,{bold:uni(r),ink:uni(col(c))},{side:T.BackSide})
 return mesh(parent,geo,m)
}
const vert=`
attribute vec3 tailor;
uniform float dye;
varying vec3 worldPoint,localPoint,n;
varying vec2 tex;
void main(){
  n=normalize(mat3(modelMatrix)*normal); tex=uv;
  localPoint=((dye==7.||dye==.0)?tailor:position)*100.;
  vec4 w=modelMatrix*vec4(position,1.);
  worldPoint=w.xyz;
  gl_Position=projectionMatrix*viewMatrix*w;
}`
const frag=daylight+`
varying vec3 worldPoint,localPoint,n;
varying vec2 tex;
uniform float dye;
uniform sampler2D castTex;uniform mat4 personMatrix;
float ss(float a,float b,float x){float f=clamp((x-a)/(b-a),0.,1.);return f*f*(3.-2.*f);}
float stroke(float d,float w){float f=clamp(fwidth(d)*.5,.013,.8);return 1.-smoothstep(w-f,w+f,abs(d));}
vec3 c(float r,float g,float b){return vec3(r,g,b)/255.;}
void main(){
 vec3 N=normalize(n);
 vec3 eye=normalize(cameraPosition-worldPoint);
 if(dot(N,eye)<0.)N=-N;
 float sun=illum(worldPoint);
 float nv=dot(N,eye);
 float lt=dot(light,N)*.69+N.y*.36;
 float bright=.61*ss(-.44,.31,lt)+.39*ss(-1.,1.,lt);
 vec3 contact=(personMatrix*vec4(worldPoint+N*.0016,1.)).xyz*.5+.5;
 float shade=0.;
 for(int i=0;i<5;++i){
    float a=float(i)*2.4;
    shade+=ss(.00091,.003,contact.z-textureLod(castTex,contact.xy+vec2(sin(a),cos(a))*.0015,0.).r)*.2;
 }
 shade=shade*ss(.47,.43,max(abs(contact.x-.5),abs(contact.y-.5)));
 float y=localPoint.y,x=abs(localPoint.x),z=localPoint.z;
 vec3 col;
 if(dye>7.5){
    float band=ss(.61,.685,abs(y-99.19));
    col=mix(c(47.,44.,60.),c(72.,68.,81.),bright);
    col=mix(col,c(255.,252.,235.),band);
    col*=1.-.13*shade;
 }else if(dye>6.5){
    // One facing, two outside bindings. Distance from the turned edge
    // is measured in the flat pattern and follows the sleeve everywhere.
    float hem=15.57+y;
    float lining=ss(.494,.506,tex.y);
    vec3 cotton=mix(c(224.,199.,186.),c(255.,249.,239.),bright);
    vec3 navy=mix(c(42.,38.,54.),c(80.,79.,99.),bright);
    float arm=ss(-1.31,-3.63,localPoint.x);
    float top=ss(6.6,2.31,-y);
    float under=arm*ss(.26,3.14,-y)*ss(13.62,7.8,-y);
    float across=-y-4.18-.81*z+.09*localPoint.x;
    float fall=-y-7.06-.44*z;
    float fold=ss(1.27,.06,abs(y+6.64-.68*z));
    float lift=ss(.85,.01,abs(y+5.72-.63*z));
    cotton-=vec3(.062,.086,.106)*(fold-.53*lift)*under;
    cotton*=1.-.082*under-.042*arm*top;
    float pull=ss(-2.65,2.28,localPoint.x)*ss(-3.54,-.46,z)*ss(1.,4.,-y)*ss(11.3,8.1,-y);
    float press=ss(1.85,.02,abs(across))-.38*ss(1.62,.04,abs(across-1.53));
    float release=ss(1.32,0.,abs(fall))-.23*ss(1.5,.01,abs(fall-1.29));
    cotton-=vec3(.044,.065,.078)*pull*(press+.45*release);
    float armhole=-y-1.71+1.25*localPoint.x-.21*z;
    float shoulder=ss(5.7,1.63,-y);
    float seamInk=(.051*stroke(armhole,.041)+.048*ss(.81,0.,abs(armhole+.31)));
    cotton*=1.-shoulder*seamInk;
    float stripe=1.-stroke(hem-2.045,.759);
    float cuff=ss(4.15,4.06,hem);
    vec3 trim=mix(cotton,navy,stripe);
    col=mix(cotton,trim,cuff);
    float seam=stroke(hem-4.34,.024)+stroke(hem-.24,.019);
    col*=1.-.063*seam-.145*shade;
    col+=vec3(.019,.017,.015)*stroke(hem-3.88,.086);
    float turn=ss(.158,.018,hem);
    col*=1.-.155*turn-.057*ss(.46,.06,nv);
    vec3 inside=mix(c(88.,69.,73.),c(177.,149.,136.),.32+.3*bright);
    inside=mix(inside,navy*.719,ss(4.34,4.18,hem));
    inside*=1.-.18*ss(2.6,8.,hem)-.128*shade;
    col=mix(col,inside,lining);
 }else if(dye<1.5){
    vec3 white=mix(c(241.,225.,215.),c(255.,249.,238.),bright);
    float shadow=ss(-.24,-.44,lt);
    col=mix(white,c(207.,181.,165.),shadow*.42);
    col=mix(col,c(164.,131.,115.),shade*.31);
    if(dye>.5){
       col=mix(col,c(253.,249.,246.),.627);
       col*=1.-.113*ss(1.14,4.67,x);
       float bib=y-.032*x*x;
       float stripe=stroke(bib-111.63,.674);
       col=mix(col,mix(c(52.,51.,66.),c(76.,78.,99.),bright),stripe);
       col*=1.-.179*stroke(bib-114.51,.056);
       col*=1.-.064*ss(113.45,115.1,y);
    }else{
       float seam=stroke(y-80.06-.048*x,.036);
       float ax=x-8.75-.054*(99.-y);
       float gather=ss(87.,103.,y)*ss(113.,101.,y);
       float top=ss(.3,2.,z);
       float flap=smoothstep(98.,101.,y)*(1.-top);
       float fold=ss(2.,0.,abs(ax-.12*(y-101.)+.22*sin(.72*y)));
       float side=ss(6.,13.8,x);
       float crease=ss(1.9,.02,abs(ax+1.25-.168*(y-102.)));
       float dart=stroke(ax,.027)*ss(98.,91.,y);
       col*=1.-.126*seam-.073*dart-.064*side;
       col+=vec3(.011,.015,.014)*stroke(y-80.18-.048*x,.054);
       col*=1.-.148*gather*(.5+.5*top)*(.47*crease+.9*fold)-.099*flap;
       col*=1.-.09*ss(5.4,2.3,abs(x-1.92))*ss(80.,95.,y)*top;
       col+=vec3(.013,.017,.015)*gather*ss(1.13,.05,abs(ax-.16*(y-101.)+1.4));
    }
 }else if(dye<3.5){
    float line;
    if(dye==2.)line=stroke(tex.x-.748,.07)*ss(.013,.16,tex.y);
    else line=max(stroke(abs(tex.x-.5)-mix(.374,.389,ss(.031,.51,tex.y)),.0278)*ss(.783,.756,tex.y),stroke(tex.y-.75,.053)*ss(.413,.403,abs(tex.x-.5)));
    col=mix(c(46.,44.,54.),c(77.,77.,95.),bright);
    col+=vec3(.025,.016,.02)*ss(.42,.05,nv);
    col=mix(col,mix(c(246.,221.,202.),c(255.,244.,231.),bright),line);
    col*=1.-.165*shade-.128*ss(.098,.0,min(tex.x,1.-tex.x));
    // A narrow pressed edge catches the light alongside the facing.
    float weave=ss(.958,.983,tex.x)*ss(1.,.995,tex.x);
    float dart=ss(.218,.02,abs(tex.x-.32))*ss(.52,.16,tex.y);
    col+=vec3(.014,.012,.015)*weave-vec3(.022,.021,.017)*dart;
 }else{
    col=mix(c(158.,55.,39.),c(217.,91.,65.),ss(-.51,.06,lt));
    float crease=ss(.87,.63,nv);
    col=mix(col,c(119.,43.,41.),.21*crease+.24*shade);
    if(dye==5.){
       float strip=tex.x-(.51-.18*tex.y);
       col*=1.-ss(.21,.02,abs(strip))*ss(.75,.036,tex.y)*.176;
       col+=vec3(.028,.041,.014)*ss(.298,.015,abs(strip-.28));
       col*=.921+.081*ss(.018,.19,min(tex.x,1.-tex.x));
       float crease=tex.x-.34+.184*tex.y;
       float gather=ss(.8,.22,tex.y);
       col*=1.-.11*ss(.159,.015,abs(crease))*gather-.069*ss(.957,.995,tex.x);
       col+=vec3(.044,.027,.018)*ss(.21,.031,abs(crease-.198))*gather;
    }else col*=1.-.16*ss(.37,.0,tex.x)-.18*ss(.29,.0,abs(tex.x-.426))*(1.-tex.y);
 }
 col*=mix(vec3(.984,.962,.978),vec3(1.),sun);
 col+=vec3(.093,.068,.031)*ss(.26,.0,nv)*sun*ss(-.5,.4,lt);
 vec3 result=mix(col,col*vec3(1.036,.87,.811)+vec3(.019,.02,.05),warmth);
 gl_FragColor=vec4(result,1.);
}`
const names=['Blouse','Canvas','Navy','Back','Scarf','Silk','surface','Sleeve','Clasp']
export async function dress(spine,garment,light){
 for(const k of ['shadowTex','sunMatrix','texel','castTex','personMatrix'])
   if(!light?.[k]?.value)throw Error("Supply a light uniform for "+k)
 const {scene}=await new GLTFLoader().parseAsync(garment,'')
 scene.scale.setScalar(100)
 scene.position.y=0
 spine.add(scene)
 const tie=new T.Group()
 tie.position.set(0,.984,.103)
 const cloth=[]
 scene.traverse(n=>{if(n.isMesh)cloth.push(n)})
 scene.add(tie)
 const mats=names.map((_,i)=>new T.ShaderMaterial({uniforms:{...env,...light,dye:{value:i}},side:T.DoubleSide,vertexShader:vert,fragmentShader:frag}))
 for(let o of cloth){
   const {dye,piece}=o.userData
   if(piece==='Throat'){o.removeFromParent();continue}
   const index=names.indexOf(dye)
   if(index<0)throw new Error('missing panel '+o.name)
   o.material=mats[index]
   if(['Shirt','Knot'].includes(piece))outline(o,o.geometry,.00058,[0x765956,0x57454b,0x2c2c43,0x262b44,0x702e29,0x6a2b28,0x9e5e43,0x303546][index])
   if(piece==='Armhole'){
      scene.remove(o)
      tie.sleeve=o
   }
   if(piece==='Folds'){
     tie.add(o);o.position.sub(tie.position)
   }
 }

 tie.school=scene
 tie.use=plain=>{scene.visible=!plain}
 return tie
}
