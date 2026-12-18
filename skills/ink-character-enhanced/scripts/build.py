"""Create a new, editable Z-up Blender file from rings or custom path sweeps.

Run only in a clean background process. There is no built-in character template.
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from transport import unit, add, sub, scale, carry, perpendicular, turn, cross, sections


def number(v):
    return type(v) in (int,float) and math.isfinite(v)


def valid(v,n):
    return isinstance(v,(tuple,list)) and len(v)==n and all(number(x) for x in v)


def profile(cfg):
    if "profile" in cfg:
        points=cfg["profile"]
        if (not 3<=len(points)<=512 or any(not valid(r,2) for r in points)
                or len(set(map(tuple,points)))!=len(points)):
            raise ValueError("Provide unique counterclockwise profile points without a repeated end")
        area=sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(points,points[1:]+points[:1]))
        if area<=0:
            raise ValueError("Profile order must be counterclockwise")
        return points
    n=cfg.get("sides",24)
    power=cfg.get("power",2.)
    if type(n) is not int or not 4<=n<=512 or not number(power) or not 1<=power<=16:
        raise ValueError("Specify 4 to 512 sides and a power in [1,16]")
    def shape(x):
        return math.copysign(abs(x)**(2/power),x) if abs(x)>1e-12 else 0.
    return [(shape(math.cos(math.tau*i/n)),shape(math.sin(math.tau*i/n))) for i in range(n)]


def sweep(cfg):
    """Use rotation-minimizing frames or full authored directions. Radii are half-extents."""
    shape=profile(cfg)
    out=[]
    if "rows" in cfg:
        flow=sections({"name":cfg["id"],"flow":{"strength":0},**cfg})
        if flow["flags"]:
            print("Review section twist",cfg["id"],flow["flags"])
        for r,f in zip(cfg["rows"],flow["frames"]):
            out.append([add(r[:3],add(scale(f["width_axis"],a),scale(f["normal"],b*r[-1]))) for a,b in shape])
        return out
    pts=cfg["path"]
    widths=cfg["radii"]
    n=len(pts)
    twist=cfg.get("roll_deg",[0.]*n)
    if (n<2 or not all(valid(p,3) for p in pts) or not valid(cfg["initial"],3)
            or len(widths)!=n or not valid(twist,n)
            or any(not valid(r,2) or min(r)<=0 for r in widths)):
        raise ValueError("Each path point needs positive radii, and the first point needs a width direction")
    steps=[unit(sub(b,a)) for a,b in zip(pts,pts[1:])]
    tangents=[steps[0]]+[unit(add(a,b)) for a,b in zip(steps,steps[1:])]+[steps[-1]]
    frame=unit(perpendicular(cfg["initial"],tangents[0]))
    for i,(p,t,(w,h),angle) in enumerate(zip(pts,tangents,widths,twist)):
        if i:
            frame=carry(frame,tangents[i-1],t,sub(p,pts[i-1]))
        u=turn(frame,t,math.radians(angle))
        v=cross(t,u)
        out.append([add(p,add(scale(u,w*x),scale(v,h*y))) for x,y in shape])
    return out


def material(value,unique=False):
    if not re.fullmatch(r"#[A-Fa-f0-9]{6}",value):
        raise ValueError("Use #RRGGBB for a preview material")
    label="Ink "+value
    old=bpy.data.materials.get(label)
    if old and not unique:
        return old
    mat=bpy.data.materials.new(label)
    linear=[]
    for i in (1,3,5):
        c=int(value[i:i+2],16)/255
        linear.append(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4)
    mat.use_nodes=True
    mat.diffuse_color=(*linear,1.)
    shader=next(n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value=mat.diffuse_color
    shader.inputs["Roughness"].default_value=.68
    return mat


def mesh(spec,rows,factor):
    name=spec["id"]
    origin=spec.get("origin",[0,0,0])
    if (not name or len(name.encode())>63 or name in bpy.data.objects
            or not valid(origin,3) or not 2<=len(rows)<=4096):
        raise ValueError("Check unique name, origin and row count")
    n=len(rows[0])
    if not 3<=n<=512 or any(len(r)!=n or not all(valid(p,3) for p in r) for r in rows):
        raise ValueError("Each ring must have the same number of finite XYZ points")
    caps=spec.get("caps","both")
    level=spec.get("subdiv",0)
    if caps not in ("first","last","both","none") or type(level) is not int or not 0<=level<=3:
        raise ValueError("Check cap mode and subdivision level")
    if n*len(rows)*4**level>4000000:
        raise ValueError("Reduce the edit cage or its subdivision level")
    vertices=[scale(p,factor) for row in rows for p in row]
    faces=[]
    for j in range(len(rows)-1):
        for i in range(n):
            a=j*n+i
            b=j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    if caps in ("first","both"):
        faces.append(list(range(n))[::-1])
    if caps in ("last","both"):
        faces.append(list(range(len(vertices)-n,len(vertices))))
    geo=bpy.data.meshes.new(name)
    geo.from_pydata(vertices,[],faces)
    if geo.validate():
        raise ValueError(name+": invalid mesh, inspect repeated points or faces")
    bm=bmesh.new()
    try:
        bm.from_mesh(geo)
        if any(e.calc_length()<1.e-10 for e in bm.edges) or any(f.calc_area()<=1.e-18 for f in bm.faces):
            raise ValueError(name+": empty edge or face")
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        if spec.get("flip"):
            bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(geo)
    finally:
        bm.free()
    geo.update()
    uv=geo.uv_layers.new(name="InkUV")
    for face in geo.polygons:
        indices=list(face.vertices)
        cap=len({v//n for v in indices})==1
        edge={v%n for v in indices}
        seam=(n-1) in edge and 0 in edge
        face.use_smooth=not cap
        for loop,v in zip(face.loop_indices,indices):
            x=v%n
            if cap:
                alpha=math.tau*x/n
                pos=(.25+.5*(v//n>0)+.092*math.cos(alpha),.9+.092*math.sin(alpha))
            else:
                pos=(1. if seam and x==0 else x/n, .79*(v//n)/(len(rows)-1))
            uv.uv[loop].vector=pos
    obj=bpy.data.objects.new(name,geo)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=scale(origin,factor)
    for j in range(len(rows)):
        group=obj.vertex_groups.new(name=f"ring.{j:04d}")
        group.add(list(range(j*n,(j+1)*n)),1.,"REPLACE")
    if level:
        mod=obj.modifiers.new("Preview","SUBSURF")
        mod.levels=mod.render_levels=level
    geo.materials.append(material(spec.get("color","#A8A8A8")))
    obj["ink.sides"]=n
    obj["ink.rings"]=len(rows)
    return obj



def details(parent,rows,spec,factor):
    # Evaluate the actual parent limit surface. Use fractional (ring, column) controls
    # only as seeds. The surface samples use parent-local coordinates, never screen depth.
    bpy.context.view_layer.update()
    tree=BVHTree.FromObject(parent,bpy.context.evaluated_depsgraph_get())
    m,n=len(rows),len(rows[0])
    for cfg in spec["fibres"]:
        steps=cfg.get("steps",40)
        span=cfg["range"]
        col=cfg["u"]
        r=cfg["radius"]
        lift=cfg["lift"]
        limit=cfg["snap"]
        if (not valid(span,2) or not 0<=span[0]<span[1]<=1 or not valid(col,3) or
                not all(number(v) for v in (r,lift,limit)) or min(r,limit)<=0 or
                type(steps) is not int or not 4<=steps<=512):
            raise ValueError("Check fibre range, three fractional columns, radius, lift, snap and steps")
        pts=[]
        widths=[]
        initial=None
        last=None
        for j in range(steps+1):
            t=j/steps
            v=(span[0]*(1-t)+span[1]*t)*(m-1)
            u=(col[0]*(1-t)**2+2*col[1]*(1-t)*t+col[2]*t*t)*n
            a,b=min(m-2,int(v)),math.floor(u)
            def seed(i):
                return Vector(rows[i][b%n]).lerp(Vector(rows[i][(b+1)%n]),u-b)
            source=seed(a).lerp(seed(a+1),v-a)
            pos,normal,_,distance=tree.find_nearest(source*factor,limit*factor)
            if pos is None or distance>limit*factor or (last is not None and normal.dot(last)<0):
                raise ValueError(cfg["id"]+": lost the support surface, adjust seed points or snap distance")
            if not j:
                initial=list(normal)
            last=normal
            taper=max(0.,math.sin(t*math.pi))**.62
            pts.append(list(pos/factor+normal*(lift*taper)))
            width=r*(.055+.945*taper)
            widths.append([width,width])
        subpart=dict(id=cfg["id"],origin=spec.get("origin",[0,0,0]),
                     color=cfg.get("color",spec.get("color","#A8A8A8")),path=pts,
                     radii=widths,initial=initial,sides=cfg.get("sides",6))
        child=mesh(subpart,sweep(subpart),factor)
        child["ink.support"]=parent.name
        yield child


def network(spec,factor,palette):
    """Build a shared, explicitly indexed patch network. No implicit welding."""
    ident=spec["id"]
    net=spec["net"]
    points,faces,shades=net["points"],net["faces"],net["shades"]
    if (not ident or len(ident.encode())>63 or ident in bpy.data.objects or not points or
            not all(valid(p,3) for p in points) or len(faces)!=len(shades) or not faces):
        raise ValueError("Check named network and one shade per face")
    degree={}
    used=set()
    for face in faces:
        if (len(face)<3 or len(set(face))!=len(face)
                or not all(type(i) is int and 0<=i<len(points) for i in face)):
            raise ValueError(ident+": invalid patch face")
        used.update(face)
        for i,j in zip(face,face[1:]+face[:1]):
            edge=min(i,j),max(i,j)
            degree[edge]=degree.get(edge,0)+1
    if len(used)!=len(points) or any(k>2 or k==1 and net["closed"] for k in degree.values()):
        raise ValueError(ident+": incomplete or multiply connected seam")
    geo=bpy.data.meshes.new(ident)
    geo.from_pydata([scale(p,factor) for p in points],[],faces)
    if geo.validate() or len(geo.polygons)!=len(faces):
        raise ValueError(ident+": invalid topology")
    slots={s:i for i,s in enumerate(dict.fromkeys(shades))}
    for key in slots:
        geo.materials.append(material(palette[key]))
    for face,shade in zip(geo.polygons,shades):
        face.material_index=slots[shade]
        face.use_smooth=True
    edit=bmesh.new()
    try:
        edit.from_mesh(geo)
        if any(e.calc_length()<=1.e-10 for e in edit.edges) or any(f.calc_area()<=1.e-18 for f in edit.faces):
            raise ValueError(ident+": collapsed support loop")
        bmesh.ops.recalc_face_normals(edit,faces=list(edit.faces))
        edit.to_mesh(geo)
    finally:
        edit.free()
    geo.update()
    obj=bpy.data.objects.new(ident,geo)
    bpy.context.scene.collection.objects.link(obj)
    for label,indices in net["zones"].items():
        if not indices or any(type(i) is not int or not 0<=i<len(points) for i in indices):
            raise ValueError("Invalid selection region "+label)
        obj.vertex_groups.new(name=label).add(indices,1.,"REPLACE")
    return obj


def main(args):
    if not bpy.app.background or bpy.data.filepath or bpy.data.is_dirty:
        raise ValueError("Use a fresh background process with --factory-startup and no project open")
    for dest,ext in ((args.out,".blend"),(args.glb,".glb")):
        if dest and (dest.suffix.lower()!=ext or dest.exists() or not dest.parent.is_dir()):
            raise ValueError("Use a new file in an existing directory with suffix "+ext)
    job=json.loads(args.spec.read_text(encoding="utf-8-sig"))
    mm=job.get("unit_mm")
    if mm is not None and (not number(mm) or mm<=0):
        raise ValueError("unit_mm should be positive when known")
    if not job["parts"] or (args.glb and mm is None):
        raise ValueError("Provide at least one part and establish scale before GLB export")
    factor=mm/1000 if mm is not None else 1.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="NONE" if mm is None else "METRIC"
    scene["ink.relative"]=mm is None
    scene["ink.source_scale"]=mm or 0.
    created=[]
    for cfg in job["parts"]:
        if sum(k in cfg for k in ("rings","path","rows","net"))!=1:
            raise ValueError("Choose a single representation per part")
        if "net" in cfg:
            created.append(network(cfg,factor,job["palette"]))
            continue
        rows=cfg["rings"] if "rings" in cfg else sweep(cfg)
        parent=mesh(cfg,rows,factor)
        created.append(parent)
        if cfg.get("fibres"):
            created.extend(details(parent,rows,cfg,factor))
    bpy.context.view_layer.update()
    for obj in created:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=created[0]
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve()),copy=True):
        raise RuntimeError("Could not save a new Blender document")
    if args.glb:
        ok=bpy.ops.export_scene.gltf(filepath=str(args.glb.resolve()),export_format="GLB",
                                     use_selection=True,export_apply=True)
        if "FINISHED" not in ok:
            raise RuntimeError("Blender file saved. GLB export failed.")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--glb",type=Path)
    main(ap.parse_args(sys.argv[sys.argv.index("--")+1:]))
