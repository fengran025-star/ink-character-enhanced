// Original portrait palette and shared jaw lighting. Reader supplies the evaluated head and its UV chart.
import * as T from 'three'
import {corrective} from './view-fit.mjs'
export const complexionPigment=`
vec3 surfacePigment(float peach,float warmth0){
   vec3 c=mix(vec3(254.,218.,199.)/255.,vec3(253.,216.,191.)/255.,peach);
   return c+vec3(-.075,-.024,.012)*smoothstep(.069,.128,warmth0);
}
vec3 complexionLight(vec3 c,float warmth0){
   return c*mix(vec3(.99,1.,1.),vec3(1.03,.856,.83),warmth0);
}
`
export const jawPalette=`
vec3 jawLight(vec3 p,float warmth0,vec3 sunDir){
   float w=clamp(warmth0,0.,1.);
   float rear=1.-smoothstep(-3.8,2.9,p.z);
   float arch=.068*min(28.,p.x*p.x)+1.14*rear;
   float height=p.y-arch+.87*smoothstep(2.47,4.93,p.z);
   vec3 normal=normalize(vec3(p.x,.04,p.z+.95));
   float light=smoothstep(-.93,.87,dot(normal,normalize(sunDir)));
   float shade=.19*smoothstep(-3.6,2.24,height)+.81*smoothstep(-.87,5.02,height);
   shade+=.126*(1.-light)*(1.-shade);
   vec3 open=surfacePigment(.43,.76*w)+vec3(-.003,.006,.031);
   vec3 contact=vec3(215.,164.,146.)/255.+vec3(.044,.055,.052)*light;
   return complexionLight(mix(open,contact,shade),.76*w);
}
`
const vertex=corrective+`
varying vec3 vP,vN,vView;varying vec2 faceUV;varying vec3 vMuzzle;
uniform float border,side,press;
attribute float handRoom;
uniform vec3 articulation;
void main(){
 faceUV=uv;
 vP=position/.000565;
 vN=normal;
 vec3 p=shapedPoint(position);
 float y=rowY(position),x=abs(vP.x);
 float lips=smoothstep(422.,448.,y);
 float chin=1.-smoothstep(0.,139.,x);
 float front=smoothstep(35.,159.,vP.z);
 // Move the chin with the spoken vowel and keep the lip break readable.
 p.y-=articulation.x*lips*chin*.00322;
 p.z-=front*exp(-x*x/314.)*articulation.x*.0039*(1.-smoothstep(0.,16.,abs(434.-y)));
 p.z-=articulation.x*smoothstep(421.,458.,y)*front*.00093;
 p.y+=articulation.y*exp(-((x-56.)*(x-56.))/1521.-((y-395.)*(y-395.))/1369.)*.00077;
 // Preserve the cheek contact even when the far profile expands.
 // Limit the vertex travel near the supporting hand, not the camera.
 if(press>0.&&handRoom<.024){
    vec3 delta=p-position;
    float limit=.00010+.91*max(0.,handRoom-.00195);
    float u=length(delta)/limit;
    float hold=(1.-smoothstep(.012,.024,handRoom))*press;
    p=mix(p,position+delta*inversesqrt(sqrt(1.+u*u*u*u)),hold);
 }
 vMuzzle=p/.000565;
 float profile=smoothstep(.716,.824,abs(side));
 float nose=front*(1.-smoothstep(11.,32.,x))*smoothstep(275.,328.,y)*(1.-smoothstep(391.,421.,y));
 float shell=smoothstep(.746,.779,uv.y)*smoothstep(108.,122.,x)*(1.-smoothstep(44.,77.,vP.z));
 // The rolled ear meets the rear surface along a single shared rim.
 float fold=(1.-smoothstep(58.,83.,length(vec2(vP.z+28.,vP.y+25.)*.79)))*smoothstep(66.,96.,x);
 shell=max(shell,fold);
 // Fade only the buried outline under the jaw, in head space.
 // At the neck the rear skull and the cheek would otherwise each
 // contribute a stroke to the same boundary.
 vec3 joint=p*vec3(102.1,100.5,99.3)+vec3(0.,13.13,-1.21);
 float join=(1.-smoothstep(3.68,6.27,abs(joint.x)))*(1.-smoothstep(5.38,8.78,joint.z));
 join*=smoothstep(2.98,4.12,joint.y)*(1.-smoothstep(9.66,12.79,joint.y));
 p+=normal*border*.000565*(1.-nose*(1.-profile))*(1.-shell)*(1.-1.41*join);
 vec4 pos=modelViewMatrix*vec4(p,1.);
 vView=normalize(normalMatrix*normal);
 gl_Position=projectionMatrix*pos;
 // On the far side of the nose, place the outline behind the other
 // cheek in depth. Retain the real silhouette where it meets air.
 if(border>0.){
    float bias=(1.-smoothstep(50.,96.,x))*front*smoothstep(130.,213.,y)*(1.-smoothstep(397.,452.,y));
    vec4 test=projectionMatrix*(pos-vec4(0.,0.,bias*mix(.111,.00145,smoothstep(.716,.845,abs(side))*smoothstep(333.,362.,y)*(1.-smoothstep(384.,408.,y))*(1.-smoothstep(19.,29.,x))),0.));
    gl_Position.z=test.z*gl_Position.w/test.w;
 }
}
`
const pre=complexionPigment+`
varying vec3 vP,vN,vView;varying vec2 faceUV;varying vec3 vMuzzle;
uniform float surfaceStudy,side,warm,lightAmt,slope,tear;
uniform sampler2D occlusion;
uniform vec4 uvFrame;
vec3 field(){return texture2D(occlusion,uvFrame.xy+uvFrame.zw*faceUV).rgb;}
vec3 rgb(float r,float g,float b){return vec3(r,g,b)/255.;}
float ss(float a,float b,float x){float t=clamp((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t);}
float glow(vec2 p,vec2 c,vec2 d){vec2 uv=(p-c)/d;return exp(-dot(uv,uv));}
vec3 over(vec3 bg,vec4 fg){return bg*(1.-fg.a)+fg.rgb;}
vec3 evening(vec3 c){
 return complexionLight(c,warm)*lightAmt;
}
`
const face=pre+jawPalette+`
uniform sampler2D lipInk,earInk;
uniform vec2 lipMotion;
uniform vec4 orbit,form,balance,browSignals,leftLid,rightLid;
uniform vec3 sun,articulation;
void main(){
 float x=vP.x,y=310.-vP.y,z=vP.z;
 float dy=ss(40.,153.,z)*18.1;
 y+=dy*ss(343.,521.,y+dy*ss(343.,503.,y));
 float a=abs(x),av=abs(side);
 vec2 q=vec2(a,y);
 vec3 n=normalize(vN);
 float front=ss(79.,112.,z);
 vec3 c=surfacePigment(.29*ss(265.,464.,y)+.17,warm);
 // The hairline, sockets and lower jaw turn away from the skylight at
 // different rates. The central plane stays clear for the expression.
 vec3 ao=field()*(1.-surfaceStudy);
 c-=vec3(.107,.167,.184)*ao.g+vec3(.101,.129,.136)*ao.r+vec3(.058,.096,.121)*ao.b;
 c+=vec3(.009,.021,.031)*front;
 float frame=ss(98.,148.,a)*ss(65.,176.,y);
 float rimShade=ss(.71,.19,vView.z)*ss(118.,170.,a+max(0.,y-423.)*1.53);
 float blink=smoothstep(.13,.87,browSignals.x);
 float orbital=glow(q,vec2(86.,275.+18.*browSignals.y),vec2(58.,22.))*(1.-blink*.76);
 float jaw=ss(411.,470.,y)*ss(.046,-.88,n.y);
 float underPart=(1.-surfaceStudy)*ss(114.,56.,y-a*a*.0038)*ss(32.,74.,z);
 float edgeDark=.39*frame+.79*orbital+.516*jaw+.524*rimShade+1.18*underPart;
 edgeDark+=.54*ss(88.,19.,z)*ss(192.,274.,y)*ss(460.,399.,y);
 edgeDark+=.26*ss(354.,445.,y)*ss(.05,-.58,n.y)*front;
 c-=vec3(.029,.078,.052)*edgeDark;
 // The soft occlusion above the lid belongs to the eye socket.
 float outerSide=ss(-.07,.19,-side*sign(x));
 float eyeX=mix(85.,orbit.x,outerSide);
 float eyeW=mix(orbit.z,orbit.y,outerSide);
 float radius=(a-eyeX)/(46.*eyeW);
 float frontal=1.-ss(.27,.836,av);
 float eyelid=270.6+15.11*radius*radius+frontal*(1.48+9.61*radius)+articulation.y*1.62+18.8*browSignals.y-2.7*sign(x)*browSignals.z;
 float atLid=ss(1.17,.8,abs(radius))*front*ss(218.,270.,y)*ss(331.,285.,y);
 c-=vec3(.016,.041,.034)*atLid*(1.-blink)*exp(-pow(abs(y-eyelid)/5.27,2.));
 vec2 browTurn=vec2((a-eyeX)/eyeW,y-eyelid);
 c-=vec3(.062,.061,.053)*front*(1.-blink)*glow(browTurn,vec2(-36.9,-1.06),vec2(5.14,2.96));
 c+=vec3(.024,.022,.017)*glow(q,vec2(0.,242.),vec2(85.,142.))*front;
 float keyLight=ss(-.45,.38,dot(n,normalize(sun)));
 float edgeLight=ss(.7,.05,vView.z)*ss(.17,.77,dot(n,sun)+.22);
 c+=vec3(.013,.009,.006)*keyLight+vec3(.066,.101,.077)*edgeLight*ss(25.,99.,a);
 float t=ss(119.,162.,a)*ss(223.,323.,y)*ss(435.,362.,y);
 c-=vec3(.014,.06,.042)*(t+ss(84.,-14.,z)*.83);
 // The under-eye wash grows from the actual orbital margin. Its
 // upper edge follows the lid on a blink, the softer pigment stays a
 // little lower on the cheek. The slanted marks remain on the surface.
 vec4 lid=x>0.?leftLid:rightLid;
 float flush=clamp(articulation.z,0.,1.26);
 float laugh=browSignals.w;
 float room=.63+.37*lid.w;
 float outward=(a-lid.x)/room;
 float drop=310.-vP.y-lid.y-.56*lid.z*outward;
 float buoy=ss(.31,.98,flush);
 float warmthSide=clamp(.93+.078*sign(x)*browSignals.z+.062*keyLight,.86,1.12);
 vec2 cheekLocal=vec2(outward,drop);
 float upper=ss(-7.7,6.35,drop);
 float baseWash=glow(cheekLocal,vec2(1.4,18.+2.*blink),vec2(37.+5.*buoy,20.+4.1*buoy));
 float softWash=glow(cheekLocal,vec2(-3.24,25.9),vec2(56.,36.+7.*buoy));
 float upperWash=glow(cheekLocal,vec2(9.8,11.3),vec2(25.,14.6));
 float cheek=front*warmthSide*(.293+.622*flush+.217*laugh)
          *((.54*baseWash+.207*upperWash)*upper+.31*softWash);
 c-=vec3(.022,.138,.121)*cheek;
 float pointLight=glow(cheekLocal,vec2(17.8,6.4),vec2(3.49,2.31));
 c+=vec3(.061,.129,.152)*pointLight*front*(.73+.27*buoy);
 // A watery lower lid comes first, before a tear travels.
 if(tear>.001){
    float edgeDrop=drop+outward*.078+.0063*outward*outward;
    float cup=glow(vec2(outward,edgeDrop),vec2(3.,1.42),vec2(23.25,2.3));
    float aDrop=sign(x)>0.?6.84:3.4;
    vec2 dropLocal=vec2(outward-.16*drop,drop);
    float bead=glow(dropLocal,vec2(9.,aDrop),vec2(4.21,3.84));
    float spark=glow(dropLocal,vec2(10.27,aDrop-1.29),vec2(1.93,1.68));
    c=mix(c,rgb(246.,250.,255.),tear*front*ss(-1.,2.,drop)*min(.83,bead*.62+cup*.74));
    c+=tear*front*vec3(.174,.249,.261)*spark;
 }
 float tick=outward+.374*(drop-19.)*sign(x);
 float first=glow(vec2(tick,drop),vec2(-8.,18.47),vec2(.93,5.12));
 float next=glow(vec2(tick,drop),vec2(-1.32,21.1),vec2(.88,6.31));
 float last=glow(vec2(tick,drop),vec2(6.1,19.5),vec2(.71,4.77));
 c-=vec3(.033,.092,.08)*front*(.24+.64*buoy+.13*laugh)*(first+next+last);
 c-=vec3(.043,.089,.071)*front*.42*glow(q,vec2(124.,240.),vec2(20.,58.));
 float neck=ss(-.77,-.89,n.y)*ss(418.,492.,y);
 // Softer occlusion rolls underneath the chin, aligned to the
 // mastoid insertion. This also shades the junction at a low view.
 float jawFloor=ss(-.42,-.941,n.y)*ss(428.,481.,y);
 float meet=ss(144.,39.,z)*ss(86.,43.,a);
 c=mix(c,rgb(218.,158.,132.),neck*.127+jawFloor*(.128+.59*meet));
 // The turn of the tip and the soft, short plane under it pick up
 // opposite accents. The right and left profiles use one nasal ridge.
 vec2 xy=vec2(x,y);float ax=x*sign(side);
 float bridge=glow(q,vec2(5.,346.),vec2(21.,47.));
 float bulb=glow(q,vec2(2.,374.),vec2(24.,15.));
 float philtrum=glow(q,vec2(8.,386.),vec2(18.,9.5));
 c+=front*(vec3(.017,.026,.021)*bridge-.54*vec3(.02,.072,.077)*bulb-vec3(.01,.022,.03)*philtrum);
 c-=front*vec3(.022,.056,.05)*glow(q,vec2(27.,332.),vec2(15.,28.))*ss(-.2,.55,-n.y+.3)*.92;
 float dotTip=glow(vec2(x+.39*(y-374.),y),vec2(0.,374.),vec2(2.69,3.67));
 float nick=glow(vec2(ax-1.42*(y-388.),y),vec2(12.,388.),vec2(2.27,.82));
 float turn=ss(.48,.719,av),fall=ss(.816,.687,av);
 float stem=(y-372.)/17.;
 float drawX=mix(.45,2.38,turn)+1.36*stem*stem-.7*stem;
 float ridge=glow(vec2(ax-drawX,y),vec2(0.,375.),vec2(1.09,12.11));
 float light=glow(vec2(ax-drawX,y),vec2(-2.1,368.),vec2(1.46,12.05));
 c-=vec3(.392,.322,.278)*front*(dotTip*(1.-.95*turn)+.51*ridge*fall*turn+.29*nick*turn);
 c+=vec3(.071,.158,.152)*front*(.59*light*turn*ss(.88,.69,av)+glow(xy,vec2(-1.85,376.),vec2(1.15,1.48))*(1.-turn));
 c+=vec3(.025,.076,.069)*front*glow(q,vec2(31.,376.),vec2(14.,19.))*ss(.41,.89,av);
 // Peach under the lower lip and soft reflected sky on the chin
 c-=front*vec3(.02,.046,.038)*glow(q,vec2(2.,449.),vec2(20.,6.))*.58;
 c+=front*vec3(.027,.055,.045)*glow(q,vec2(2.,443.+14.*articulation.x),vec2(5.4,1.22));
 c+=front*vec3(.012,.032,.024)*glow(q,vec2(4.,474.),vec2(40.,20.));
 if(z>109.&&a<117.&&y>396.&&y<485.){
    float adj=ss(.85,1.,av);
    // As the head turns, the front-to-back dimension of the curved
    // muzzle comes into view. Measure along that arc using both head
    // coordinates. The brush remains clipped to the real surface.
    float rollM=ss(.08,.52,articulation.x);
    float baseInk=mix(1.,.61,adj)*x-(.817+.21*ss(.63,.837,av))*form.y*sign(side);
    float tilt=sqrt(max(0.,1.-av*av));
    float turnInk=ss(mix(.755,.596,lipMotion.y),mix(.922,.848,lipMotion.y),av)*rollM;
    float spoken=(1.-browSignals.w)*ss(.838,.986,av)*ss(.19,.59,articulation.x);
    float depth=197.18-.73*browSignals.w+.111*(435.-y)-5.2*spoken;
    float along=tilt*x+side*(depth-mix(z,vMuzzle.z,.675*lipMotion.y));
    float plane=along/(.448+.483*tilt*tilt-.024*browSignals.w+.049*ss(.88,.952,av)+.126*spoken);
    float written=mix(baseInk,plane,turnInk);
    float mouthY=y+adj*.187*articulation.x*(y-435.)+turnInk*(.033+.082*browSignals.w)*written*sign(side)+slope*(z-224.)*.87;
    // Bend the ink along the local tangent of the articulated jaw.
    // The visible depth of the lip changes rapidly below the philtrum.
    // A linear UV chart alone stretches the far corner on a high view.
    float pressed=ss(.076,.384,articulation.x)*(1.-.77*browSignals.w);
    float middle=ss(.023,.43,av)*ss(mix(.884,.853,lipMotion.y),mix(.686,.594,lipMotion.y),av)*pressed;
    float centre=sign(side)*form.y*.815;
    float azimuth=tilt*x+side*(221.-vMuzzle.z);
    float follow=azimuth/(.972-.262*av*av)-centre;
    written=mix(written,follow,middle*.834);
    float lift=side*(x-centre)*slope*1.25;
    mouthY+=middle*(lift+.33*slope*(vMuzzle.z-221.));
    // Past the corner of the cheek the camera sees the thickness
    // of the lip, not its full frontal span. Offset the two corners
    // in height together with the slope of the actual view.
    float returnLip=ss(.491,.945,av)*ss(.098,.512,articulation.x);
    float speech=lipMotion.y*returnLip;
    float incline=clamp(lipMotion.x,-.348,.394);
    float ridge=side*x-32.8;
    mouthY+=returnLip*((.37+(.589+.253*ss(.89,.997,av))*lipMotion.y)*ridge*incline+(z-210.)*.14*tilt*incline);
    written*=1.+.214*speech;
    float cut=ss(.999,.969,av)+ss(4.,13.,a)+adj*rollM*.973;
    vec4 art=texture2D(lipInk,vec2((written+95.)/190.,(mouthY-396.)/91.));
    c=over(c,art*min(1.,cut));
 }
 // The temporal pinnaRadius lives in the lower quarter of the portrait
 // chart. Use the same surface and sky, shading only the internal folds.
 if(faceUV.y>.747&&a>98.&&z<79.){
   float pinnaRadius=length(vec2((abs(faceUV.x-.5)-.25)/.236,(faceUV.y-.874)/.117));
   float rim=ss(.84,.531,pinnaRadius)*ss(.275,.519,pinnaRadius);
   float blend=ss(.794,.634,pinnaRadius);
   float drawZ=(z+28.)/.754-25.;
   float drawY=310.-(vP.y-4.1)/.808;
   vec2 sideUV=vec2((35.-(drawZ+30.)/.932+29.)/130.,(79.+(drawY-342.6)/.938)/160.);
   vec4 ear=texture2D(earInk,sideUV);
   float earFold=ss(21.,-1.,z);
   c+=rim*earFold*vec3(.021,.044,.032)*(.286+.62*ss(-.29,.51,dot(n,sun)));
   c=over(c,ear*(blend*.41*earFold));
   float edge=ss(.705,.544,pinnaRadius)*ss(.368,.544,pinnaRadius);
   float turn=ss(-.17,.57,dot(n,normalize(sun)));
   c+=vec3(.015,.035,.028)*turn*edge;
   c-=vec3(.031,.047,.038)*ss(.8,.69,pinnaRadius)*(1.-turn)*ss(24.,-16.,z);
 }
 // Work from the same reference as the collar. This lies under
 // the jaw, so no surface normal seam or hard cap is visible on a tilt.
 vec3 neckP=vMuzzle*vec3(.0576865,.0567825,.0561045)+vec3(0.,13.13,-1.21);
 float radiusJaw=length((neckP.xz+vec2(0.,.87))/vec2(3.24,4.22));
 float unionTone=ss(1.878,1.319,radiusJaw)*ss(7.655,6.38,neckP.y)*ss(399.,423.,310.-vP.y);
 // Around the nape the underside turns up much earlier than at the chin.
 // Blend the shared tone in three dimensions all the way around the neck.
 float back=ss(77.,-8.,vP.z)*ss(-14.,-71.,vP.y);
 float collar=ss(2.48,1.41,radiusJaw)*ss(10.56,7.4,neckP.y)*ss(110.,35.,vP.z);
 unionTone=max(unionTone,max(back,collar));
 // With the hair hidden in the topology study, omit scalp shadows
 // and the back projection of the cheek wash. Keep the pinna pigment.
 float scalp=surfaceStudy*max(ss(112.,-15.,z),ss(207.,93.,y))*(1.-ss(76.,20.,length(vec2(z+28.,y-336.)))*ss(102.,148.,a));
 vec3 scalpLight=surfacePigment(.30,warm)-vec3(.041,.089,.116)*ss(.736,-.84,dot(n,normalize(sun)));
 c=mix(c,scalpLight,scalp);
 // The curved plane just behind the chin rolls into the same
 // shadow as the neck. Keep the forward face of the chin clear.
 float plane=ss(-.24,-.92,n.y)*ss(439.,484.,y)*ss(11.22,6.34,neckP.z);
 unionTone=max(unionTone,plane);
 c=mix(c,jawLight(neckP,warm/.76,sun)/evening(vec3(1.)),unionTone);
 gl_FragColor=vec4(evening(c),1.);
}`
export function facepaint(brush,uniform){
 const shader=(fragmentShader,props={})=>new T.ShaderMaterial({vertexShader:vertex,fragmentShader,uniforms:{...uniform,border:{value:0},earInk:{value:brush.ears.t},lipInk:{value:brush.mouth.t}},...props})
 return {
  main:shader(face),outline:shader(pre+'void main(){float y=310.-vP.y;if(faceUV.y>.746&&abs(vP.x)>105.&&vP.z<50.)discard;float bridge=(1.-ss(18.,36.,abs(vP.x)))*ss(308.,343.,y)*ss(419.,394.,y)*ss(.934,.801,abs(side));gl_FragColor=vec4(evening(mix(rgb(160.,91.,64.),rgb(194.,135.,102.),bridge*.79)),1.);}',{side:T.BackSide,uniforms:{...uniform,border:{value:1.11}}})
 }
}
