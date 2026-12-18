"""Import the historical eight-exposure portrait board into a new Blender 4.5 copy.
Use a trusted unposed head in the original drawing basis. Do not run on an existing rig.
"""
import argparse, json, math, struct, sys
from pathlib import Path

import bpy
from mathutils import Matrix

if not bpy.app.background or not bpy.data.filepath:
    raise RuntimeError("Open a saved working copy in a background Blender session")
p=argparse.ArgumentParser()
p.add_argument("maps",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--head",default="Head")
args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
maps=args.maps.resolve()
out=args.out.resolve()
if out.suffix.lower()!=".blend" or out.exists() or not out.parent.is_dir():
    raise ValueError("Provide a new .blend path in an existing folder")
scene=bpy.context.scene
face=bpy.data.objects[args.head]
if face.type!='MESH' or face.data.users!=1 or not face.data.uv_layers.active or face.data.shape_keys:
    raise ValueError("Expected a single-user portrait mesh without shape keys")
if face.animation_data or any(o.name.startswith("Eye.") for o in bpy.data.objects):
    raise ValueError("Use a clean portrait copy before rigging")
skull=face
eye_info=json.loads((maps/'eyes.json').read_text(encoding='utf-8-sig'))
if eye_info.get('order')!=['R','L'] or not 0<eye_info['count']<2**20:
    raise ValueError('Expected a pair of matching orbital grids')
def layer(name):
    folder=bpy.data.collections.new(name)
    scene.collection.children.link(folder)
    return folder

def packed(label):
    tex=bpy.data.images.load(str(maps/(label+'.png')),check_existing=False)
    tex.pack()
    tex.filepath='//maps/'+label+'.png'
    return tex
def inkcolor(hexa):
    channels=[int(hexa[i:i+2],16)/255 for i in (0,2,4)]
    return tuple((e/12.92 if e<=.04045 else ((e+.055)/1.055)**2.4) for e in channels)+(1,)
def mat(label,color):
    m=bpy.data.materials.new('Portrait | '+label)
    m.diffuse_color=inkcolor(color)
    m.use_nodes=True
    tree=m.node_tree
    nodes=tree.nodes
    nodes.clear()
    e=nodes.new('ShaderNodeEmission')
    e.inputs[0].default_value=m.diffuse_color
    e.location=(360,50)
    out=nodes.new('ShaderNodeOutputMaterial')
    out.location=(840,50)
    tree.links.new(e.outputs[0],out.inputs[0])
    return m
def input_tex(m,name,x=-430,y=80):
    n=m.node_tree.nodes.new('ShaderNodeTexImage')
    n.name=name;n.label=name
    n.image=packed(name)
    n.interpolation='Linear'
    n.location=(x,y)
    return n
def unlit(m,port):
    t=m.node_tree
    t.links.new(port,t.nodes.get('Emission').inputs[0])

def change_uv(o,rect):
    active=o.data.uv_layers.active
    xy=[tuple(d.uv) for d in active.data]
    m=o.data.uv_layers.new(name='Baked pigment')
    x,y,w,h=rect
    for i,(u,v) in enumerate(xy):
        m.data[i].uv=(x+w*u,(1-y)-h*(1-v))
    o.data.uv_layers.active=m
    m.active_render=True
    for f in o.data.polygons:f.use_smooth=True
    o.data.update()
# The neutral map and seven purpose-drawn facial poses. Constant keys avoid
# interpolating incompatible mouth or eye drawings across an exposure.
emote=mat('Face / acting board','fbc8aa')
names=['Portrait','Portrait-read','Portrait-look','Portrait-tease','Portrait-gasp','Portrait-laugh','Portrait-talk','Portrait-tender']
tags=['平静','低头','好奇','忍笑','惊讶','笑开','说话','回神']
first=input_tex(emote,names[0],-2140,440)
prev=first.outputs[0]
f=[1+24*i for i in range(len(names))]
for i,title in enumerate(tags):scene.timeline_markers.new(title,frame=f[i])
for i,name in enumerate(names[1:],1):
    tree=emote.node_tree
    n=input_tex(emote,name,-2340+342*i,-170)
    mix=tree.nodes.new('ShaderNodeMixRGB')
    mix.label=tags[i]+' · F'+str(f[i])
    mix.location=(-2110+342*i,310)
    tree.links.new(prev,mix.inputs[1]);tree.links.new(n.outputs[0],mix.inputs[2])
    for j,q in enumerate(f):
        mix.inputs[0].default_value=float(i==j)
        mix.inputs[0].keyframe_insert(data_path='default_value',frame=q)
    prev=mix.outputs[0]
unlit(emote,prev)
def constant(anim):
    if not anim or not anim.action:return
    for fc in anim.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='CONSTANT'
constant(emote.node_tree.animation_data)

for mod in face.modifiers:
    if mod.type=='SUBSURF':
        mod.levels=1
        mod.render_levels=2
face.data.materials.clear()
face.data.materials.append(emote)
# Portrait atlas dimensions and 9-pixel chart gutter from bake.mjs.
change_uv(face,[9/3072,9/3072,3054/3072,3054/3072])
face.shape_key_add(name='Basis')
openM=face.shape_key_add(name='Part lips')
def ss(a,b,k):
    q=max(0.,min(1.,(k-a)/(b-a)))
    return q*q*(3-2*q)
for j,pt in enumerate(openM.data):
    x,depth,h=pt.co
    x=abs(x/.000565);y=310-h/.000565
    mag=ss(40.,153.,-depth/.000565)*18.1
    y+=mag*ss(343.,521.,y+mag*ss(343.,503.,y))
    pt.co.z-=ss(422.,448.,y)*(1-ss(0.,139.,x))*.00464
    hollow=.0039*math.exp(-x*x/314.)*(1-ss(0.,16.,abs(434-y)))
    pt.co.y+=ss(35.,159.,-depth/.000565)*(.00093*ss(421.,458.,y)+hollow)
for amp,q in zip([0,0,0,0,.34,.96,.54,.17],f):
    openM.value=amp;openM.keyframe_insert(data_path='value',frame=q)
constant(face.data.shape_keys.animation_data)

# Same two grids as the runtime. Classic 8-key substitution helps
# editing individual parts without the topology changing on a blink.
eye_count=eye_info['count']
samples=[]
for tag in ['calm','read','look','tease','gasp','laugh','talk','tender']:
    samples.append(list(struct.iter_unpack('<6f',(maps/('orbit-'+tag+'.bin')).read_bytes())))
    if len(samples[-1])!=eye_count*2 or any(not math.isfinite(a) for p in samples[-1] for a in p):
        raise ValueError('Damaged orbital snapshot: '+tag)
def linearChannel(q):
    return q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4
def socket(v):
    return (v[0],-v[2],v[1])
tea=mat('Eyes / iris pigments and ink','5c3525')
node=tea.node_tree.nodes.new('ShaderNodeVertexColor')
node.layer_name='Wash';node.location=(-195,20)
unlit(tea,node.outputs[0])
for j,side in enumerate(eye_info['order']):
    eyeCol=layer('05'+side+'   Eye   |   '+('Left' if side=='L' else 'Right'))
    for title,dims in eye_info['parts'].items():
        name='Eye.'+title+'.'+side
        start=eye_count*j+dims['offset']
        end=start+dims['count']
        n,m=dims['n'],dims['m']
        if not 0<=dims['offset']<eye_count or end-start!=(n+1)*(m+1) or end>eye_count*(j+1) or min(n,m)<1:
            raise ValueError('Invalid eye patch: '+title)
        rest=samples[0][start:end]
        faces=[]
        for u in range(n):
            for v in range(m):
                a=u*(m+1)+v
                loop=(a,a+1,a+m+2,a+m+1)
                if side=='R':loop=loop[::-1]
                faces.append(loop)
        data=bpy.data.meshes.new(name)
        data.from_pydata([socket(p)for p in rest],[],faces)
        data.update()
        eye=bpy.data.objects.new(name,data)
        eyeCol.objects.link(eye)
        eye.parent=skull;eye.matrix_local=Matrix.Identity(4)
        eye['part']=title;eye['side']=side
        data.materials.append(tea)
        wash=data.color_attributes.new('Wash','FLOAT_COLOR','POINT')
        values=[a for p in rest for a in (*[linearChannel(t) for t in p[3:]],1.)]
        wash.data.foreach_set('color',values)
        for poly in data.polygons:poly.use_smooth=True
        eye.shape_key_add(name='Basis')
        for q in range(1,len(samples)):
            key=eye.shape_key_add(name=tags[q])
            key.data.foreach_set('co',[k for vl in samples[q][start:end] for k in socket(vl)])
            for k in range(len(f)):
                key.value=1 if k==q else 0
                key.keyframe_insert(data_path='value',frame=f[k])
        constant(data.shape_keys.animation_data)
print('Independent lid, pupil, iris and crease grids',len(eye_info['parts'])*2,'total')

scene.frame_start=f[0]
scene.frame_end=f[-1]+23
scene.frame_set(f[0])
bpy.ops.wm.save_as_mainfile(filepath=str(out),copy=True)
