// Independent view controls on a neutral head. Relative angles are in
// head space, so a turned/tilted pose and an orbit use the same support.
// The expressive motion is layered above this. There are no sprites,
// photographs, pre-rendered views or camera cuts in this correction.

import {ease} from './linework.mjs'
import * as T from 'three'
// yaw° : far socket centre & half-width factor, depth, lip return,
//        near orbital factor, cheek fullness, lower jaw return
export const templeFit=`
float templeTurn(float angle){
 return smoothstep(6.,24.,angle)*(1.-smoothstep(31.,46.5,angle));
}
float templeArc(float y,float x,float z,float angle){
 float arc=exp(-pow(abs(y-256.)/74.,2.));
 float f=smoothstep(21.,42.,angle);
 float bed=smoothstep(62.-9.*f,132.-12.*f,-x)*smoothstep(27.,84.,z);
 // Roll the brow into the temple before turning under the outer eye.
 float brow=exp(-pow(abs(y-228.)/48.,2.));
 return templeTurn(angle)*((17.2+2.81*smoothstep(13.,31.,angle))*arc+5.73*brow)*bed;
}
`

const guides=[
 [ 0,85,1,0,0,1,0,0],
 [12,81.9,.978,1.1,4.6,.998,.51,.7],
 [23,74.1,.862,4.32,10.87,.968,2.84,1.7],
 [34,65.4,.717,7.03,14.08,.954,5.38,3.12],
 [44,60.1,.621,7.54,16.37,.943,6.36,3.48],
 [51,57.7,.547,6.31,16.36,.947,7.15,3.21],
 [60,56.69,.493,2.16,14.9,.96,5.75,2.22],
 [69,54.34,.47,0,9.1,.977,3.14,1.14],
 [78,56.1,.471,0,2.7,.998,.65,.25],
 [85,56.1,.471,0,0,1,0,0],
 [90,56.1,.471,0,0,1,0,0]
]
// Cubic Hermite intervals with limited tangents, C1 across all targets.
function sample(q,i,t){
 const a=guides[Math.max(0,q-1)],b=guides[q],c=guides[q+1],d=guides[Math.min(q+2,guides.length-1)]
 const D=c[0]-b[0],f=(t-b[0])/D,w=1-f
 const slope=(l,m,n)=>(m[i]-l[i])*(n[i]-m[i])<=0?0:(n[i]-l[i])/(n[0]-l[0])
 return b[i]*w*w*(1+2*f)+c[i]*f*f*(1+2*w)+w*f*D*(w*slope(a,b,c)-f*slope(b,c,d))
}
export function viewStudy(angle,pitch=0,distance=1000,strength=1,lookDown=0,slope=0){
 const direction=Math.sign(angle)||1
 const yaw=Math.min(Math.abs(angle),90)
 const near=ease(2.8,.7,distance)
 const t=Math.min(90,yaw+near*.54*Math.sin(yaw*Math.PI/90))
 let q=0
 while(q<guides.length-2&&guides[q+1][0]<t)q++
 const read=(i,zero=0)=>zero+(sample(q,i,t)-zero)*strength
 const tilt=T.MathUtils.clamp(pitch*Math.PI/180,-.59,.59)
 const scale=ease(90,70,Math.abs(angle))
 const turn=ease(9,42,t)*ease(74,51,t)*strength
 const relax=1.-.777*ease(.26,.766,lookDown)
 const relief=turn*ease(0,26,pitch)*relax
 const orbit=new T.Vector4(read(1,85),read(2,1),read(5,1),direction)
 const form=new T.Vector4(read(3),read(4)*(1.+near*.099)+relief*17.23,read(6),read(7))
 const balance=new T.Vector4(2.67*relief+.81*turn,relief,turn,.000565/Math.max(.32,distance))
 const tiltFit=new T.Vector4(tilt*strength*scale,near*strength*scale,Math.sin(yaw*Math.PI/180),Math.cos(yaw*Math.PI/180))
 const optics=new T.Vector4(slope,1.,turn*(.38+.62*ease(-12,24,pitch))*(.23+.77*relax),t*strength)
 return {orbit,form,tiltFit,balance,optics}
}
export function ridgeX(x,s,angle){
 const a=angle.orbit
 if(!a)return x
 return s===a.w?85+angle.balance.x+(x-85)*a.z:a.x+(x-85)*a.y
}
export const corrective=templeFit+`
uniform vec4 orbit,form,tiltFit,balance,optics;
float rowY(vec3 raw){
 float y=310.-raw.y/.000565;
 float d=smoothstep(40.,153.,raw.z/.000565)*18.1;
 float h=y+d*smoothstep(343.,503.,y);
 return y+d*smoothstep(343.,521.,h);
}
vec3 shapedPoint(vec3 raw){
 if(optics.y<.5)return raw;
 vec3 p=raw/.000565;
 float y=rowY(raw),a=abs(p.x),side=orbit.w;
 float inside=smoothstep(74.,157.,p.z);
 float farSide=1.-smoothstep(-26.,6.,side*p.x);
 float muzzle=smoothstep(378.,425.,y)*(1.-smoothstep(449.,493.,y));
 float jaw=smoothstep(412.,457.,y)*(1.-smoothstep(468.,507.,y));
 // Lift the temporal plane behind the far eye, without inflating the
 // near eyeball. The outer orbital rim rolls around the cheek.
 // Keep the connected arc from the temple through to the cheek,
 // with the greatest support BEHIND the outer part of the moving lid.
 float phase=smoothstep(.40,.89,tiltFit.z);
 float lane=farSide*smoothstep(15.,96.,p.z)*(1.-smoothstep(151.,178.,a));
 float orbitEdge=smoothstep(58.-14.*phase,116.-33.*phase,a);
 float guard=mix(.018,1.,orbitEdge);
 // The far canthus settles into its socket. Let the nose take over at the tangent.
 guard*=1.-.38*smoothstep(.71,.9,tiltFit.z);
 float high=smoothstep(114.,206.,y)*(1.-smoothstep(214.,309.,y));
 float belt=smoothstep(215.,290.,y)*(1.-smoothstep(303.,404.,y));
 float behind=smoothstep(45.,85.,a);
 float roundHigh=high*form.x*(.329-.09*phase)*(.18+.82*behind);
 float roundEye=belt*form.x*guard*2.246;
 float cheek=smoothstep(303.,385.,y)*(1.-smoothstep(368.,472.,y));
 float mid=smoothstep(15.,86.-13.*phase,a)*inside;
 float flesh=cheek*form.z*mid*1.323;
 float turn=smoothstep(361.,422.,y)*(1.-smoothstep(407.,484.,y))*smoothstep(16.,54.,a)*(1.-smoothstep(70.,119.,a))*inside;
 float bottom=form.w*turn*.984;
 float pad=lane*(roundHigh+roundEye+flesh+bottom);
 float nasolabial=smoothstep(372.,392.,y)*(1.-smoothstep(428.,486.,y))*farSide*smoothstep(19.,54.,a)*(1.-smoothstep(87.,121.,a))*inside;
 pad+=.273*form.w*nasolabial;
 pad-=.56*form.z*farSide*smoothstep(300.,377.,y)*(1.-smoothstep(393.,431.,y))*smoothstep(.58,.90,tiltFit.z)*smoothstep(10.,49.,a)*inside;
 pad+=.317*form.z*lane*smoothstep(58.,104.,a)*smoothstep(230.,303.,y)*(1.-smoothstep(324.,403.,y));
 p.x-=side*pad*tiltFit.w;
 p.z+=pad*tiltFit.z;
 // The lip corners have depth in the rest cage. Keep them on the
 // turning muzzle through the middle view, fading at either endpoint.
 // A shallow change of bridge depth avoids slicing the far iris
 // when the head tilts away and the camera sees the underside of the nose.
 float narrow=smoothstep(.24,.66,tiltFit.z)*(1.-smoothstep(.75,.922,tiltFit.z))*inside;
 float pitch=clamp(-tiltFit.x*3.,0.,1.);
 float slope=smoothstep(218.,297.,y)*(1.-smoothstep(357.,420.,y))*(1.-smoothstep(5.,43.,a));
 float floorNose=smoothstep(326.,358.,y)*(1.-smoothstep(364.,423.,y))*(1.-smoothstep(3.,27.,a));
 p.z-=narrow*(slope*(2.58+1.21*tiltFit.y)+floorNose*(9.15*pitch+1.74*tiltFit.y));
 p.x+=side*narrow*slope*5.73*(.46+.43*pitch);
 float lips=muzzle*(1.-smoothstep(19.,67.,a))*inside*(1.-smoothstep(6.,52.,-p.x*side));
 p.x+=side*(form.y*.278*lips+form.w*.271*jaw*smoothstep(41.,94.,p.z));
 p.z-=form.y*.058*lips;
 float philtrum=smoothstep(377.,413.,y)*(1.-smoothstep(454.,490.,y))*smoothstep(0.,36.,a)*(1.-smoothstep(51.,90.,a))*inside;
 p.z+=form.z*.37*philtrum*farSide;
 float base=smoothstep(438.,486.,y)*inside;
 p.z-=base*(3.4*tiltFit.y+9.57*max(0.,-tiltFit.x));
 p.y+=base*(2.1*tiltFit.y-4.71*tiltFit.x);
 // The turning cheek meets the end of the lower lid. The bony rim
 // at brow height and the soft return to the lips are separate arcs.
 float yaw=optics.w,t=tiltFit.x,fa=tiltFit.z,cs=tiltFit.w;
 float X=side*raw.x/.000565;
 float temple=smoothstep(38.,117.,raw.z/.000565)*smoothstep(45.,92.,-X);
 float curve=smoothstep(12.,37.,yaw)*(1.-smoothstep(38.,54.,yaw));
 float late=smoothstep(44.,57.,yaw)*(1.-smoothstep(61.,74.,yaw));
 float highBend=smoothstep(134.,212.,y)*(1.-smoothstep(224.,302.,y));
 float eyeBend=smoothstep(224.,298.,y)*(1.-smoothstep(310.,362.,y));
 float turnEye=.27*highBend*(curve+.6*late)-eyeBend*(3.08*curve-.71*late);
 float cheekLife=smoothstep(302.,392.,y)*(1.-smoothstep(389.,476.,y));
 float heightDiff=smoothstep(.024,.341,abs(t));
 float cheekBend=(10.64-8.77*heightDiff+5.19*smoothstep(48.,61.,yaw)*(1.-.93*heightDiff))*smoothstep(9.,56.,yaw)*(1.-smoothstep(55.,70.,yaw));
 float corner=smoothstep(36.,93.,raw.z/.000565)*smoothstep(30.,91.,-X);
 float cheekArc=smoothstep(123.,175.,p.z)*smoothstep(11.,78.,-X);
 float support=corner*cheekLife*cheekBend;
 float travel=temple*turnEye+support;
 // The rim draws in a little above the rounded part of the cheek.
 // One broad inflection spans the outer eye. surface and lid use the
 // same section, preserving the margin outside the far lid.
 float glance=smoothstep(4.,23.,yaw)*(1.-smoothstep(31.,50.,yaw));
 float orbitScoop=exp(-pow(abs(y-306.)/53.,2.));
 float cheekTurn=exp(-pow(abs(y-388.)/57.,2.));
 travel+=glance*corner*(-3.02*orbitScoop+4.41*cheekTurn);
 // A turning surface behind the far canthus. The cheek follows
 // one continuous S curve into the jaw. The offset only acts on
 // the upper side of the far plane, not the near contour or profile.
 float threeQuarter=templeTurn(yaw);
 float pivot=smoothstep(21.,42.,yaw);
 float rimZ=raw.z/.000565;
 float lidRim=exp(-pow(abs(y-354.)/37.8,2.));
 float crossArc=exp(-pow(abs(y-397.)/32.,2.));
 float cheekLand=smoothstep(83.-12.*pivot,122.-19.*pivot,-X)*smoothstep(51.,98.,rimZ);
 float quarterView=1.-smoothstep(.012,.27,abs(t));
 float rimWeight=smoothstep(13.,31.,yaw);
 travel+=templeArc(y,X,rimZ,yaw)+threeQuarter*cheekLand*(-(8.28+2.96*rimWeight)*lidRim+.52*crossArc);
 float smileEdge=smoothstep(83.,123.,rimZ)*smoothstep(366.,397.,y)*(1.-smoothstep(415.,462.,y));
 travel-=threeQuarter*(1.81+2.5*quarterView)*smileEdge*smoothstep(31.,95.,-X);
 travel+=threeQuarter*4.9*smoothstep(434.,482.,y)*smoothstep(66.,139.,rimZ)*(1.-smoothstep(-.05,.088,t));
 float arch=exp(-pow(abs(y-470.)/43.,2.))*smoothstep(79.,154.,rimZ);
 float turnOut=threeQuarter*smoothstep(16.,27.,yaw);
 travel-=turnOut*(.65+.35*quarterView)*arch*smoothstep(-49.,89.,-X)*8.28;
 p.y+=1.8*turnOut*smoothstep(413.,481.,y)*smoothstep(65.,142.,rimZ);
 float arrival=late+.82*curve;
 float socket=smoothstep(169.,279.,y)*(1.-smoothstep(337.,383.,y));
 travel+=.38*socket*late*temple;
 travel+=2.24*arrival*heightDiff*temple*socket;
 travel-=2.42*late*smoothstep(351.,395.,y)*(1.-smoothstep(420.,478.,y))*cheekArc*heightDiff;
 // The silhouette turns through the frontal eminence, the orbit and
 // the upper cheek. Fade out before the profile and the two-eye front.
 float broadTurn=smoothstep(31.9,45.,yaw)*(1.-smoothstep(56.,71.,yaw));
 float outerPlane=smoothstep(20.,82.,-X)*smoothstep(61.,119.,rimZ);
 float browRound=exp(-pow(abs(y-222.)/73.,2.));
 float rimReturn=exp(-pow(abs(y-308.)/51.,2.));
 float narrowJaw=exp(-pow(abs(y-419.)/49.,2.));
 float softCorner=smoothstep(68.,111.,-X)*smoothstep(81.,123.,rimZ)*rimReturn;
 travel+=broadTurn*outerPlane*(7.94*browRound-3.25*rimReturn+3.15*cheekTurn-(2.63+3.73*quarterView)*narrowJaw);
 travel+=broadTurn*softCorner*2.54;
 float slide=smoothstep(339.,372.,y)*(1.-smoothstep(384.,427.,y))*(1.-smoothstep(4.,22.,a))*inside;
 p.z+=slide*(1.97*curve+1.44*late);
 // Retain the shorter front pose, smoothly releasing towards the jaw angle.
 float lowerFront=(1.-smoothstep(1.,23.,yaw))*smoothstep(400.,504.,y);
 p.x*=1.-lowerFront*(.049+.044*smoothstep(432.,504.,y));
 p+=travel*vec3(-side*cs,0.,fa);
 p.y-=smoothstep(42.,142.,p.z)*smoothstep(343.,506.,y)*(2.85+6.52*smoothstep(3.,34.,yaw)+12.28*smoothstep(48.,77.,yaw)-heightDiff*3.42*arrival);
 // On the observation side the elevated camera foreshortens the upper lid.
 float hinged=smoothstep(88.,157.,p.z)*smoothstep(107.,239.,y)*(1.-smoothstep(340.,437.,y));
 float tiltOrbit=smoothstep(18.,45.,yaw)*(1.-smoothstep(52.,74.,yaw))*hinged;
 float lift=smoothstep(21.,54.,a)*(1.-smoothstep(107.,142.,a));
 float away=1.-smoothstep(-35.,14.,X);
 // Under-chin views lift the outer edge of the far socket and leave the
 // narrow nasal accent below the opening. Reverse smoothly overhead.
 float seeUnder=1.-smoothstep(-.38,-.01,t);
 float seeOver=smoothstep(.065,.36,t);
 float underBridge=smoothstep(291.,359.,y)*(1.-smoothstep(362.,423.,y))*(1.-smoothstep(5.,33.,a));
 p.y+=tiltOrbit*underBridge*(2.4*seeOver-2.84*seeUnder);
 p.y+=lift*t*tiltOrbit*(11.3-(35.1+6.1*seeUnder)*away);
 p.z+=tiltOrbit*away*lift*(2.56*seeUnder+1.47*seeOver);
 p.x-=side*lift*tiltOrbit*(.95*seeUnder+1.18*seeOver)*away;
 
 float k=smoothstep(17.,52.,X)*(1.-smoothstep(109.,153.,X))*tiltOrbit;
 float depthErr=raw.z/.000565-184.;
 p.y+=k*t*(.88*depthErr*cs+.795*(X-83.)*fa);
 p.x+=side*k*(X-84.)*(.036+.063*balance.y);
 // Relative perspective of the upper face and its rim. A long lens
 // preserves negative space between lid and nose in close conversation.
 vec3 toLens=vec3(side*fa*cos(t),sin(t),cs*cos(t));
 float depth=dot(p,toLens);
 float weight=smoothstep(19.,49.,yaw)*(1.-smoothstep(62.,82.,yaw))*tiltFit.y;
 float lensRegion=smoothstep(-12.,124.,raw.z/.000565)*smoothstep(78.,230.,y);
 float anchor=213.*cs-14.*sin(t);
 p+=(p-depth*toLens)*weight*lensRegion*(anchor-depth)*balance.w/max(.67,1.-anchor*balance.w)*(.701-.289*heightDiff);
 return p*.000565;
}`
