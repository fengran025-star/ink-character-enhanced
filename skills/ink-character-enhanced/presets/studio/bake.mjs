// Browser module, for already evaluated THREE.Mesh snapshots. Use a dedicated renderer.
import * as T from 'three'
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js'
const {min,max,ceil}=Math
export const expressions=['calm','read','look','tease','gasp','laugh','talk','tender']
function boxes(style,objects){
 const res=(style==='Chestnut')?4096:style==='Portrait'?3072:3072
 const result=[]
 const place=(o,x,y,w,h)=>result.push({o,rect:[x+9,y+9,w-18,h-18].map(k=>k/res)})
 if(style==='Portrait'){
   for(let o of objects){
     if(o.userData.anatomy==='face')place(o,0,0,res,res)
     else place(o,o.userData.ear>0?0:1536,2416,1536,656)
   }
 }else if(style==='Chestnut'){
   // Each of the closed tresses has its own chart. Only the roots
   // require an unlit liner. All ends carry their real painted colour.
   const roots=objects.find(o=>o.userData.style==='Roots')
   const list=objects.filter(o=>o!==roots)
   place(roots,0,0,2080,1016)
   let weight=m=>({Rear:123,Side:107,Fine:54,Under:77,Temple:81})[m.userData.style]||100
   const rows=[[],[],[],[]],capacity=[2016,4096,4096,4096],used=[0,0,0,0]
   for(let o of list.sort((a,b)=>weight(b)-weight(a))){
     let j=0
     for(let i=1;i<4;i++)if(used[i]/capacity[i]<used[j]/capacity[j])j=i
     rows[j].push(o);used[j]+=weight(o)
   }
   rows.forEach((row,j)=>{
      let usedWidth=0,start=4096-capacity[j]
      for(let o of row){
         usedWidth+=weight(o)
         let end=4096-capacity[j]+Math.round(capacity[j]*usedWidth/used[j])
         place(o,start,j*1024,end-start,1024)
         start=end
      }
   })
 }else{
    objects.forEach((o,j)=>{
       if(o.name==='Uniform.Pleats'){
          if(j>14)throw Error('cloth atlas overflow')
          place(o,(j-12)*768,2304,(16-j)*768,768)
          result.at(-1).rect[2]/=16;result.at(-1).rect[3]/=1.1
       }else place(o,j%4*768,Math.floor(j/4)*768,768,768)
    })
 }
 return {res,result}
}
export async function bake(gpu,cam,style,objects){
 if(!objects.length||!['Portrait','Chestnut','Uniform'].includes(style))throw Error("Choose a nonempty Portrait, Chestnut or Uniform set")
 if(style==='Portrait' && objects.filter(o=>o.userData.anatomy==='face').length!==1)throw Error("Tag the portrait mesh")
 if(style==='Chestnut' && objects.filter(o=>o.userData.style==='Roots').length!==1)throw Error("Select one Roots mesh")
 if(style==='Uniform' && (objects.length>16||objects.some((o,i)=>o.name==='Uniform.Pleats'&&(i<12||i!==objects.length-1))))throw Error("Pleats must be the last chart at index 12 to 14")
 if(gpu.getPixelRatio()!==1)throw Error("Use a dedicated renderer at pixel ratio 1")
 for(const o of objects){
   if(!o.geometry?.attributes.uv||!o.material?.isShaderMaterial)throw Error("Need shader and UVs for "+o.name)
   o.updateWorldMatrix(true,false)
 }
 const {res,result}=boxes(style,objects)
 const pass=new T.Scene(),mats=[]
 let rt=new T.WebGLRenderTarget(res,res,{depthBuffer:false,samples:2,minFilter:T.NearestFilter,magFilter:T.NearestFilter})
 for(let {o,rect}of result){
    let orig=o.material,vert=orig.vertexShader.trim()
    let pos=vert.lastIndexOf('}')
    vert='uniform vec4 atlas;\n'+vert.slice(0,pos)+'vec2 xy=atlas.xy+atlas.zw*uv;gl_Position=vec4(2.*xy.x-1.,1.-2.*xy.y,0.,1.);}'
    if(style==='Chestnut')vert=vert.replace('vN=normalize(normalMatrix*normal);','vN=vec3(0.,0.,1.);')
    if(style==='Portrait')vert=vert.replace('vView=normalize(normalMatrix*normal);','vView=vec3(0.,0.,1.);')
    let fragmentShader=orig.fragmentShader

    const m=new T.ShaderMaterial({vertexColors:orig.vertexColors,uniforms:{...orig.uniforms,atlas:{value:new T.Vector4(...rect)}},vertexShader:vert,
       fragmentShader:o.name==='Uniform.Pleats'?orig.fragmentShader.replaceAll('gl_FrontFacing','true'):fragmentShader,side:o.userData.style==='Roots'?T.FrontSide:T.DoubleSide,depthTest:false,depthWrite:false})
    m.defaultAttributeValues={...orig.defaultAttributeValues}
    mats.push(m)
    const po=new T.Mesh(o.geometry,m);po.matrixAutoUpdate=false;po.matrix.copy(o.matrixWorld)
    po.frustumCulled=false
    pass.add(po)
 }
 gpu.setSize(res,res)
 gpu.setClearColor(0x000000,0)
 gpu.setRenderTarget(rt);gpu.render(pass,cam)
 // Pad each chart so bilinear sampling does not introduce dark borders.
 const studio=new T.Scene(),melt=new T.ShaderMaterial({
   uniforms:{page:{value:rt.texture},unit:{value:1/res}},
   vertexShader:'varying vec2 xy;void main(){xy=uv;gl_Position=vec4(position.xy,0.,1.);}',
   fragmentShader:`varying vec2 xy;uniform float unit;uniform sampler2D page;
     void main(){
        vec4 base=texture2D(page,xy);
        if(base.a>.89){gl_FragColor=vec4(base.rgb/base.a,1.);return;}
        vec4 acc=vec4(0.);
        for(int i=1;i<9;i++){
          float r=unit*float(i);
          for(int j=0;j<8;++j){
             float a=float(j)*.785398;
             vec4 v=texture2D(page,xy+r*vec2(cos(a),sin(a)));
             if(v.a>.1)acc+=v;
          }
          if(acc.a>.11)break;
        }
        vec3 col=acc.a>.1?acc.rgb/acc.a:vec3(.334,.213,.181);
        gl_FragColor=vec4(mix(col,base.rgb/max(.01,base.a),base.a),1.);
     }`
 })
 let poly=new T.PlaneGeometry(2,2)
 studio.add(new T.Mesh(poly,melt))
 gpu.setRenderTarget(null)
 gpu.render(studio,new T.Camera())
 const png=gpu.domElement.toDataURL('image/png')

 rt.dispose();mats.forEach(k=>k.dispose());poly.dispose();melt.dispose()

 return {png,result}
}
// Some panel shaders use procedural
// material coordinates. Read each vertex in the actual fragment shader,
// then store as linear RGB so standard glTF viewers show the same kit.
export function bakePoints(gpu,cam,o) {
 const orig=o.material,g=o.geometry.clone(),n=g.attributes.position.count
 const size=Math.ceil(Math.sqrt(n))
 const vert=orig.vertexShader.trim()
 const gl=vert.slice(0,vert.lastIndexOf('}'))+
    'int j=gl_VertexID;vec2 xy=(vec2(j%'+size+', j/'+size+')+.5)/'+size+'.;gl_Position=vec4(2.*xy-1.,0.,1.);gl_PointSize=1.;}'
 const mat=new T.ShaderMaterial({vertexShader:gl,fragmentShader:o.userData.fadeWidth===true?orig.fragmentShader.replace('fwidth(d)','0.06'):orig.fragmentShader,
    uniforms:orig.uniforms,defines:{...orig.defines},vertexColors:orig.vertexColors,depthWrite:false,depthTest:false})
 mat.defaultAttributeValues={...orig.defaultAttributeValues}
 g.setIndex(null)
 const pass=new T.Scene(),item=new T.Points(g,mat)
 item.matrixAutoUpdate=false;item.matrix.copy(o.matrixWorld);item.frustumCulled=false
 pass.add(item)
 const rt=new T.WebGLRenderTarget(size,size,{depthBuffer:false,minFilter:T.NearestFilter,magFilter:T.NearestFilter})
 const out=new Uint8Array(size*size*4)
 gpu.setRenderTarget(rt);gpu.render(pass,cam)
 gpu.readRenderTargetPixels(rt,0,0,size,size,out)
 gpu.setRenderTarget(null);rt.dispose();mat.dispose();g.dispose()
 const col=new T.Color(),result=new Float32Array(n*3)
 for(let i=0;i<n;i++){
    const j=i*4
    if(!out[j+3])throw Error('Missing surface sample at '+i)
    col.setRGB(out[j]/255,out[j+1]/255,out[j+2]/255,T.SRGBColorSpace)
    col.toArray(result,3*i)
 }
 return new T.BufferAttribute(result,3)
}
// The dressing mask and adaptive hair rails retain dormant vertices in
// the live editor. Pack only referenced attributes in static snapshots.
function packUsed(geo){
 const p=geo.attributes.position,ix=geo.index
 if(Object.keys(geo.morphAttributes??{}).length||Object.values(geo.attributes).some(a=>a.isInterleavedBufferAttribute))throw Error("Pack a static, deinterleaved snapshot")
 if(!ix)return geo
 const map=new Int32Array(p.count).fill(-1)
 for(const k of ix.array)map[k]=1
 let count=0
 for(let k=0;k<p.count;k++)if(map[k]>=0)map[k]=count++
 if(count===p.count)return geo
 if(count>65535)throw Error("Split this chart before packing 16-bit indices")
 for(const [key,src] of Object.entries(geo.attributes)){
   const stride=src.itemSize,dst=new src.array.constructor(count*stride)
   for(let k=0;k<p.count;k++)if(map[k]>=0)for(let j=0;j<stride;j++)dst[map[k]*stride+j]=src.array[k*stride+j]
   geo.setAttribute(key,new T.BufferAttribute(dst,stride,src.normalized))
 }
 geo.setIndex(new T.BufferAttribute(Uint16Array.from(ix.array,k=>map[k]),1))
 geo.boundingBox=null;geo.boundingSphere=null
 return geo
}
export function portableMesh(o,material,rect,name,dye=null){
 let geo=o.geometry.clone()
 for(let key of Object.keys(geo.attributes))if(!['position','normal','uv','color'].includes(key))geo.deleteAttribute(key)
 if(rect){
   const uv=geo.attributes.uv
   for(let i=0;i<uv.count;i++)uv.setXY(i,rect[0]+rect[2]*uv.getX(i),rect[1]+rect[3]*uv.getY(i))
   geo.deleteAttribute('color')
 }else if(dye){
   geo.setAttribute('color',dye);geo.deleteAttribute('uv')
 }else{
   let color=geo.attributes.color
   const rgb=new T.Color(),N=new T.Vector3(),nm=new T.Matrix3().getNormalMatrix(o.matrixWorld)
   for(let i=0;i<color.count;i++){
     rgb.setRGB(color.getX(i),color.getY(i),color.getZ(i),T.SRGBColorSpace)
     if(geo.attributes.normal&&!o.userData.eye&&name.indexOf('Lash')!==0){
       N.fromBufferAttribute(geo.attributes.normal,i).applyMatrix3(nm).normalize()
       const f=Math.min(1,Math.max(0,(N.y*.67+N.z*.55-N.x*.39)*.486+.58))
       const cloth=geo.attributes.clothDistance?.getX(i)??0
       const warm=name.startsWith('Leg')||name.startsWith('Hand')
       rgb.r*=warm?(.951+.061*f)*(1-cloth*.28):.577+.481*f
       rgb.g*=warm?(.659+.319*f)*(1-cloth*.51):.613+.418*f
       rgb.b*=warm?(.626+.324*f)*(1-cloth*.54):.778+.295*f
     }
     color.setXYZ(i,rgb.r,rgb.g,rgb.b)
   }
   geo.deleteAttribute('uv')
 }
 if(o.userData.eye&&!geo.attributes.normal)geo.computeVertexNormals()
 let item=new T.Mesh(packUsed(geo),material)
 item.name=name
 o.matrixWorld.decompose(item.position,item.quaternion,item.scale)
 item.updateMatrix()
 return item
}
export function silhouette(o,role){
 const paint=o.userData.piece
 const face=o.userData.anatomy==='face',ear=o.userData.anatomy==='ear'
 const surface=face||ear||role==='Hand'||role==='Leg'||role==='Foundation'
 if(o.name==='Uniform.Pleats'||o.userData.style||role==='Lash'||role==='Desk'||role==='Pleats'||paint&&!['Shirt','Throat','Armhole','Knot'].includes(paint))return null
 const g=o.geometry,ps=g.attributes.position,n=g.attributes.normal
 const verts=new Float32Array(ps.count*3),v=new T.Vector3(),w=new T.Vector3()
 const scl=o.matrixWorld.getMaxScaleOnAxis()
 let width=face?.00056:ear?.00032:surface?.00042:.00059
 for(let j=0;j<ps.count;++j){
   v.fromBufferAttribute(ps,j);w.fromBufferAttribute(n,j)
   let amount=width/scl
   if(role==='Foundation'&&g.attributes.panel.getW(j)>4.45&&g.attributes.drawing){
      amount*=1-T.MathUtils.smoothstep(g.attributes.drawing.getY(j),123.2,126.84)
   }
   if(face){
      const ss=T.MathUtils.smoothstep
      const x=Math.abs(v.x*102.1),y=v.y*100.5+13.13,z=v.z*99.3-1.21
      const join=(1-ss(x,3.68,6.27))*(1-ss(z,5.38,8.78))*ss(y,2.98,4.12)*(1-ss(y,9.66,12.79))
      amount*=1-1.41*join
   }
   if(face&&Math.abs(v.x)<.017&&v.z>.094&&v.y>-.059&&v.y<.004)amount*=.46
   if(face&&g.attributes.uv.getY(j)>.745&&v.z<.03)amount*=.035
   v.addScaledVector(w,amount).toArray(verts,j*3)
 }
 const idx=g.index?g.index.array.slice():Uint32Array.from({length:ps.count},(_,i)=>i)
 for(let i=0;i<idx.length;i+=3){let k=idx[i];idx[i]=idx[i+1];idx[i+1]=k}
 const geo=new T.BufferGeometry()
 geo.setAttribute('position',new T.BufferAttribute(verts,3));geo.setIndex(new T.BufferAttribute(idx,1))
 const material=new T.MeshBasicMaterial({color:face?0x643931:surface?0xa36a52:paint?0x6b5352:0x372c3b,side:T.FrontSide})
 const line=new T.Mesh(packUsed(geo),material)
 line.name='Ink.'+(role||o.userData.name||o.name)
 o.matrixWorld.decompose(line.position,line.quaternion,line.scale)
 return line
}

export async function atlasMeshes(gpu,cam,style,objects){
 const {png,result}=await bake(gpu,cam,style,objects)
 const map=await new T.TextureLoader().loadAsync(png)
    map.flipY=false;map.colorSpace=T.SRGBColorSpace
    if(style==='Portrait'){map.anisotropy=12;map.minFilter=T.LinearFilter;map.generateMipmaps=false}
    let m=new T.MeshBasicMaterial({map,side:T.DoubleSide})
 return {png,map,material:m,meshes:result.map(({o,rect})=>portableMesh(o,m,rect,o.name))}
}

export async function outGLB(root){
 return new GLTFExporter().parseAsync(root,{binary:true,onlyVisible:true,maxTextureSize:4096})
}

export function eyePass(d){
 const count=d.irises.pair[0].positions.count
 const packed=new Float32Array(count*2*6)
 let k=0
 for(let {positions,colors}of d.irises.pair)for(let i=0;i<count;i++){
    for(const attrib of [positions,colors]){
       packed[k++]=attrib.getX(i);packed[k++]=attrib.getY(i);packed[k++]=attrib.getZ(i)
    }
 }
 return {bytes:new Uint8Array(packed.buffer),
   eyes:{count,parts:d.irises.pair[0].mesh.userData.parts,order:['R','L']}}
}

// write(name,Uint8Array) is a local file adapter supplied by the caller.
// takePortrait returns PNG bytes from the matching pose if supplied.
export async function actingBoard(d,write,takePortrait){
 let eyes
 try{
  for (const tag of expressions){
   d.set({pose:tag})
   const stamp=eyePass(d)
   if(eyes&&JSON.stringify(eyes)!==JSON.stringify(stamp.eyes))throw Error('Topology changed '+tag)
   eyes=stamp.eyes
   await write('orbit-'+tag+'.bin',stamp.bytes)
   if(takePortrait){
    const png=await takePortrait(tag)
    await write(tag==='calm'?'Portrait.png':'Portrait-'+tag+'.png',png)
   }
  }
  await write('eyes.json',new TextEncoder().encode(JSON.stringify(eyes,null,2)+'\n'))
 }finally{d.set({pose:'calm'})}
}
