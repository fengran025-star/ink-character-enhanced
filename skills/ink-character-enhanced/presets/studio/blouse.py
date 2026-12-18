"""Build editable uniform panels from three .net drawings, in cm."""
import argparse, math, sys
from pathlib import Path
import bpy, bmesh

def eased(a,b,x):
    t=min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3.-2.*t)

def row_data(line):
    coords=list(map(float,line.split()))
    if len(coords)<6 or len(coords)%3 or not all(map(math.isfinite,coords)):
        raise ValueError('Each row needs at least two finite X Y Z triples in cm')
    return list(zip(coords[::3],coords[1::3],coords[2::3]))

def readnet(name):
    lines=(src/name).read_text(encoding='utf-8-sig').splitlines()
    return [row_data(line) for s in lines if (line:=s.partition('#')[0].strip())]

def group(n):
    col=bpy.data.collections.new(n)
    C.children.link(col)
    return col
scale=0.000565
def toB(x,y,u):
    return (scale*x,scale*(u-1100)*1.045,scale*(310-y))
def toD(v):
    return (v[0]/scale,310-v[2]/scale,1100+v[1]/(1.045*scale))
def rgb(code):
    c=[int(code[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(e/12.92 if e<=.04045 else ((e+.055)/1.055)**2.4 for e in c)+(1,)
def solid(name,color):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m=bpy.data.materials.new(name)
    m.diffuse_color=rgb(color)
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.clear()
    em=nt.nodes.new('ShaderNodeEmission')
    em.inputs[0].default_value=m.diffuse_color
    o=nt.nodes.new('ShaderNodeOutputMaterial')
    o.location=(210,0)
    nt.links.new(em.outputs[0],o.inputs['Surface'])
    return m
def make(name,verts,polys,col,mt,sub=0,fix=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([toB(*v) for v in verts],[],polys)
    if fix:
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        # Closed locks with a nearly collapsed end can leave the parity
        # heuristic undecided. Test the enclosed signed volume after
        # fixing the local winding. Open scalp and surface are untouched.
        if name.startswith('Study.') and all(e.is_manifold for e in bm.edges):
            if bm.calc_volume(signed=True) < 0.:
                bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    col.objects.link(obj)
    if mt: mesh.materials.append(mt)
    for f in mesh.polygons: f.use_smooth=True
    if sub:
        mod=obj.modifiers.new("Catmull-Clark / working cage",'SUBSURF')
        mod.levels=sub
        mod.render_levels=sub
        mod.uv_smooth='NONE'
    return obj

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError('Start in a fresh background Blender session')
parser=argparse.ArgumentParser()
parser.add_argument('directory',type=Path)
parser.add_argument('edit',type=Path)
parser.add_argument('glb',type=Path)
parser.add_argument('--full',action='store_true')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
src=args.directory.resolve()
for out,suffix in [(args.edit,'.blend'),(args.glb,'.glb')]:
    if out.exists() or out.suffix.lower()!=suffix or not out.parent.is_dir():
        raise ValueError('Use a new file in an existing directory: '+str(out))
bpy.ops.wm.read_factory_settings(use_empty=True)
C=bpy.context.scene.collection
costume=group("06   Cotton  |  June uniform")
dyes={'Blouse':'fffaf5','Canvas':'f9eeeb','Navy':'394266','Back':'394266','Scarf':'bb4b3f','Silk':'c24e3c','surface':'ffd3af','Sleeve':'fcf4eb','Clasp':'465169'}
def sew(name,fabric,symmetry,rows):
    if len(rows)<2 or len({len(row)for row in rows})!=1 or symmetry not in range(5):
        raise ValueError('Check rectangular panel and symmetry: '+name)
    if name=='Shirt':
        rows=[[(x*.847,78.12+(y-80)*.891,z*.845) for x,y,z in row] for row in rows]
    for sign in ([-1,1] if symmetry in (2,4) else [1]):
        def adjust(p):
            x,y,z=p
            if name=='Folds':
                tip=max(0.,min(1.,(91.-y)/11.))**1.61
                x=x*(1.-.367*tip)-.54*tip
                y=98.45+(y-98.45)*.709
                z+=.058*tip
            if symmetry==4 and sign<0:
                y+=.063*(99.-y)
                x-=.076+(96-y)*.028
                z+=.045*(97-y)-.28
            if name!='Armhole':
                # Shoulder seam and neck opening redrawn together. Do not
                # compress the waist or reduce the armhole to a cylinder.
                shoulder=eased(94,114,y)
                border=eased(2.34,11.51,abs(x))
                centre=eased(124,116,y)*eased(99.6,112,y)
                inset=eased(102,113,y)
                z*=1.-.083*eased(79,101,y)*eased(125,117,y)
                if name=='Throat':
                    x*=.964
                    z*=.963
                elif name in ('Folds','Tie','Knot'):
                    x*=.906
                    if name=='Folds':
                        z-=.29*tip
                        y+=.51*tip
                else:
                    x*=1.-shoulder*(.036+.099*border)
                y-=centre*(.78+.662*border)
                if name=='Shirt':
                    # Cotton folds travel towards the near arm; vary them
                    # slightly from one side to the other in the flat pattern.
                    x*=1.-.036*eased(87.,103.,y)
                    q=eased(111.,98.,y)
                    z+=q*eased(1.,6.,z)*(.186*math.cos(.942*x+.08*y)+.34*math.exp(-((x-7.42+.12*(y-91.))**2)/1.52))
                    y+=.231*math.sin(x*.59+.4*z)*eased(92.,78.,y)
            # Curve the opening up around the nape. Both sides of each
            # seam move on the same field, anchored at the outer yoke
            # and the knot. The back of the neck stays under the skull.
            if name in ('Shirt','Throat','Yoke','Flap','Insert'):
                rise=eased(101.85,110.9,y)*eased(123.9,115.75,y)
                reach=eased(11.99,2.45,abs(x))
                front=eased(-.63,6.7,z)
                high=rise*(1.38*reach+1.79*front*reach)
                # Let the bib follow the shirt rather than hanging a
                # centimetre out from the surface. Keep free space at the
                # shoulder for the wrist and loose hair to pass.
                depth=eased(1.89,6.02,z)*eased(101.75,108.4,y)*eased(115.48,111.93,y)
                z-=depth*eased(12.,5.23,abs(x))*(.73+.51*eased(1.4,4.9,abs(x)))
                if name=='Throat':
                    # Maintain a slim isthmus, with a shallow anterior
                    # arc at the hyoid. Let the nape widen into the jaw.
                    spring=eased(114.,116.95,y)*eased(122.,119.45,y)
                    x*=1.-spring*.061
                    x*=1.+.114*eased(119.23,122.6,y)
                    z+=.54*eased(118.23,122.5,y)*eased(-2.5,2.52,z)
                    z-=.052*spring*eased(-1.4,2.1,z)
                # A gentle concave arc on the front edge of the bib.
                if name=='Insert':
                    high+=(.25*(x/4.2)**2-.16)*eased(107.,111.58,y)
                    z-=(.385*eased(1.9,3.56,abs(x))+.032)*eased(104.9,111.57,y)
                y+=high
            return (sign*x,y,z)
        ax=[[adjust(p) for p in row] for row in rows]
        if symmetry in (1,3):
            ax=[[(-x,y,z) for x,y,z in row[:0:-1]]+row for row in ax]
        seq=[p for row in ax for p in row]
        length=len(ax[0])
        faces=[]
        for j in range(len(ax)-1):
            for k in range(length-1):
                a=length*j+k
                faceidx=[a,a+length,a+length+1,a+1]
                if (sign<0)^(fabric=='Back'):faceidx.reverse()
                faces.append(faceidx)
        nm='Summer.'+name+('.R' if sign<0 else '.L' if symmetry in (2,4) else '')
        new=make(nm,[(x*.01/scale,310-y*.01/scale,1100-z*.01/(1.045*scale)) for x,y,z in seq],faces,costume,solid('Summer.'+fabric,dyes[fabric]),2)
        new['piece']=name
        new['dye']=fabric
        mesh=new.data
        uv=mesh.uv_layers.new(name="Pattern")
        for loop in mesh.loops:
            i=loop.vertex_index
            uv.data[loop.index].uv=(float(i%length)/(length-1),1.-float(i//length)/(len(ax)-1))
        if name in ('Shirt','Throat','Knot','Armhole'):
            bm=bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000012)
            bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
            bm.to_mesh(mesh)
            bm.free()
            if name=='Armhole':
                new.modifiers[0].uv_smooth='SMOOTH_ALL'
            if name=='Knot':
                new.modifiers[0].levels=3
                new.modifiers[0].render_levels=3
        else:
            crease=mesh.attributes.new(name="crease_vert",type="FLOAT",domain='POINT')
            for i in (0,length-1,len(mesh.vertices)-1,len(mesh.vertices)-length):
                crease.data[i].value=1
        if fabric in ('Navy','Back','Silk','Scarf','Sleeve'):
            layer=new.modifiers.new("Folded edge","SOLIDIFY")
            layer.offset=0.
            layer.thickness=.00086 if fabric in ('Silk','Scarf') else .0015
            layer.use_quality_normals=True
    return new
sew('Shirt','Blouse',1,readnet('summer.net'))
rows=[]
for ln in (src/'seams.net').read_text(encoding="utf-8-sig").splitlines():
    ln=ln.partition('#')[0].strip()
    if not ln:continue
    if ln.startswith('>'):
        if rows:sew(name,fabric,symmetry,rows)
        _,name,fabric,sym=ln.split()
        rows=[]
        symmetry=int(sym)
        continue
    rows.append(row_data(ln))
if rows:sew(name,fabric,symmetry,rows)
sew('Armhole','Sleeve',0,readnet('sleeve.net'))
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(args.edit.resolve()),compress=True,copy=True)
for obj in costume.objects:
    obj.select_set(True)
    if not args.full:
        m=obj.modifiers[0]
        m.levels=m.render_levels=max(1,m.levels-1)
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=str(args.glb.resolve()),use_selection=True,export_format='GLB',export_apply=True,
    export_yup=True,export_materials='EXPORT',export_cameras=False,export_lights=False,
    export_animations=False,export_extras=True,export_texcoords=True)
for obj in costume.objects:obj.select_set(False)
