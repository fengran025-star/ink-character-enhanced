"""Project registered frame curves onto the first visible surface in a saved .blend.
The default writes a proposal. --copy creates editable curves, never touches the input.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from guide import read,local,hashed
from pins import matrix
from scope import trees,nearest


def project(group,inverse,uv,target,mm,offset):
    x,y=uv
    if not (0<=x<=1 and 0<=y<=1):
        return None,"outside"
    def world(z):
        p=inverse@np.array((2*x-1,1-2*y,z,1.))
        return Vector(p[:3]/p[3])
    origin=world(-1)
    end=world(1)
    ray=end-origin
    hit=nearest(group,origin,ray.normalized(),ray.length)
    if hit is None or hit[1]!=target:
        return None,"hidden_or_miss"
    q,normal=hit[2:]
    if normal.dot(ray)>0:
        normal=-normal
    return list(q+normal.normalized()*(offset/mm)),"visible"


def create(stage,record,radius,color):
    data=bpy.data.curves.new(record["id"],"CURVE")
    data.dimensions="3D"
    data.bevel_depth=radius
    data.bevel_resolution=3
    data.use_fill_caps=True
    stroke=data.splines.new("POLY")
    stroke.points.add(len(record["points"])-1)
    for point,co in zip(stroke.points,record["points"]):
        point.co=(*co,1.)
    stroke.use_cyclic_u=record["closed"]
    data.materials.append(color)
    stage.collection.objects.link(bpy.data.objects.new(record["id"],data))


def main(s):
    if not bpy.app.background or not bpy.data.filepath:
        raise ValueError("Use the exact saved .blend and a background process")
    scene=bpy.context.scene
    if scene.get("ink.relative"):
        raise ValueError("Choose a physical scale before offsetting in millimetres")
    mm=1000.*scene.unit_settings.scale_length
    if not (0<s.radius<=s.max_step and abs(s.lift)<=s.max_step<1.e5):
        raise ValueError("Check physical radius, lift and maximum distance")
    if s.report.exists() or (s.copy and (s.copy.exists() or s.copy.suffix.lower()!=".blend")):
        raise ValueError("Choose new destinations")
    job=read(s.job)
    v,=[v for v in job["views"]if v["id"]==s.view]
    h=hashed(Path(bpy.data.filepath))
    if h!=v.get("model_sha256",job.get("mesh_sha256")) or v.get("pose_controls"):
        raise ValueError("Capture this saved scene and frame without temporary pose overrides")
    if scene.frame_current!=v["frame"] or scene.frame_subframe:
        raise ValueError("Saved frame mismatch")
    if hashed(local(s.job.resolve().parent,v["image"]))!=v["sha256"]["image"]:
        raise ValueError("Changed frame image")
    design=read(s.curves)
    if design["schema"]!="ink-curves-1":
        raise ValueError("Use the general SVG output or an aligned frame drawing")
    w,hgt=design["view_box"][2:]
    if abs(w/hgt-v["size"][0]/v["size"][1])>1.e-5:
        raise ValueError("Register to the complete captured frame, including padding")
    if design.get("frame_sha256",v["sha256"]["image"])!=v["sha256"]["image"]:
        raise ValueError("This drawing was made on a different image")
    deps=bpy.context.evaluated_depsgraph_get()
    group=trees(scene,deps,v,h,{})
    if s.target not in group:
        raise ValueError("Target was excluded from capture")
    inverse=np.linalg.inv(matrix(scene,deps,v)[0])
    items=[]
    for path in design["paths"]:
        if s.only and path["id"] not in s.only:
            continue
        if len(path["uv"])<(3 if path["closed"] else 2):
            raise ValueError("Not enough curve samples")
        points=[]
        gaps=[]
        for j,uv in enumerate(path["uv"]):
            pt,status=project(group,inverse,uv,s.target,mm,s.lift)
            points.append(pt)
            if pt is None:
                gaps.append([j,status])
        count=len(points) if path["closed"] else len(points)-1
        for j in range(count):
            a,b=points[j],points[(j+1)%len(points)]
            if a and b and (Vector(a)-Vector(b)).length*mm>s.max_step:
                gaps.append([j,"jump"])
        items.append(dict(id=path["id"],closed=path["closed"],points=points,gaps=gaps))
    if not items or (s.only and set(s.only)!={p["id"]for p in items}):
        raise ValueError("Check path IDs")
    record=dict(source=h,view=s.view,drawing=hashed(s.curves),target=s.target,
                lift_mm=s.lift,radius_mm=s.radius,max_step_mm=s.max_step,paths=items)
    with s.report.open("x",encoding="utf-8") as f:
        json.dump(record,f,ensure_ascii=False,indent=2,allow_nan=False)
    if s.copy:
        if any(r["gaps"] for r in items):
            raise ValueError("Review missing segments or increase sampling. No copy was made.")
        from build import material
        shade=material(s.color,unique=True)
        for row in items:
            create(scene,row,s.radius/mm,shade)
        if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(s.copy.resolve()),copy=True):
            raise RuntimeError("Save failed")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path)
    p.add_argument("view")
    p.add_argument("target")
    p.add_argument("curves",type=Path)
    p.add_argument("report",type=Path)
    for option in ("radius","lift","max-step"):
        p.add_argument("--"+option,required=True,type=float)
    p.add_argument("--only",nargs="+")
    p.add_argument("--copy",type=Path)
    p.add_argument("--color",default="#432F3A")
    main(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
