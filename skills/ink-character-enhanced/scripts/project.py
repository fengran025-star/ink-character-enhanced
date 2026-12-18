"""Bind the original mark names to known vertices and cameras, without rendering."""
import argparse
import json
from pathlib import Path
import sys

import bpy

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from guide import read, local, hashed
from pins import matrix, positive, project
from scope import nearest,trees


def visibility(group,target,cam,world,mm,tolerance):
    clip=cam[0]@np.r_[world,1.]
    ndc=clip[:2]/clip[3]
    if np.any(np.abs(ndc)>1):
        return "outside"
    near=np.linalg.solve(cam[0],np.r_[ndc,-1.,1.])
    origin=near[:3]/near[3]
    ray=world-origin
    length=np.linalg.norm(ray)
    if length<1.e-8:
        return "behind"
    hit=nearest(group,origin,ray/length,length+tolerance/mm)
    if not hit:
        return "no_hit"
    if hit[1]!=target:
        return "occluded" if (length-hit[0])*mm>tolerance else "ambiguous"
    return "occluded" if (length-hit[0])*mm>tolerance else "surface"


def attach(job, cfg, folder):
    if not bpy.data.filepath or not bpy.app.background:
        raise ValueError("Use a saved scene and a background session")
    scene=bpy.context.scene
    if scene.get("ink.relative"):
        raise ValueError("Confirm scale before binding with millimetre tolerances")
    graph=bpy.context.evaluated_depsgraph_get()
    if scene.render.use_border or scene.render.pixel_aspect_x!=scene.render.pixel_aspect_y:
        raise ValueError("Use square pixels and no crop")
    if scene.frame_current!=cfg["frame"] or scene.frame_subframe:
        raise ValueError("Saved frame differs")
    mesh=scene.objects[cfg["object"]]
    if mesh.type!="MESH" or mesh.constraints or any(m.show_viewport or m.show_render for m in mesh.modifiers):
        raise ValueError("Bind on the unmodified neutral cage")
    if mesh.data.shape_keys and any(abs(k.value)>1.e-7 for k in list(mesh.data.shape_keys.key_blocks)[1:]):
        raise ValueError("Disable all shape contributions")
    job["mesh_sha256"]=hashed(Path(bpy.data.filepath))
    pins={p["name"]:p["vertex"] for p in cfg["pins"]}
    if len(pins)!=len(cfg["pins"]):
        raise ValueError("Give each pin a unique name")
    mapping={**cfg.get("landmarks",{}),**pins}
    if any(not isinstance(i,int) or not 0<=i<len(mesh.data.vertices) for i in mapping.values()):
        raise ValueError("Bad vertex index")
    cache={}
    # Image-space validation marks stay independent. Only bind fit and edit labels.
    for view in job["views"]:
        if view.get("pose")!=cfg["pose"] or view.get("frame")!=cfg["frame"]:
            continue
        if not view.get("marks"):
            continue
        if view.get("model_sha256",job["mesh_sha256"])!=job["mesh_sha256"]:
            raise ValueError("The saved view is from another model revision")
        group=trees(scene,graph,view,job["mesh_sha256"],cache)
        if mesh.name not in group:
            raise ValueError(view["id"]+": edit target was excluded from capture")
        cam=matrix(scene,graph,view)
        for k in ("image","reference"):
            current=hashed(local(folder,view[k]))
            if view.setdefault("sha256",{}).get(k,current)!=current:
                raise ValueError(view["id"]+": image bytes changed")
            view["sha256"][k]=current
        for name,mark in view.get("marks",{}).items():
            if name not in mapping or mark["role"]=="check":
                continue
            if name in pins and mark["role"]!="edit":
                raise ValueError(name+": mark edits separately from anchors")
            if mark.get("shot") is None and mark.get("observed") is None:
                mark["binding"]={"status":"unobserved"}
                continue
            vertex=mapping[name]
            world=np.asarray(mesh.matrix_world@mesh.data.vertices[vertex].co,dtype=float)
            image,_=project(world,cam)
            status=visibility(group,mesh.name,cam,world,scene.unit_settings.scale_length*1000,
                              positive(cfg,"occlusion_mm",.4))
            observed=mark.get("observed",mark.get("shot"))
            if status=="surface" and observed is not None:
                if np.linalg.norm(image-observed)>positive(cfg,"snap_px",2.5):
                    status="manual_mismatch"
            mark["binding"]={"status":status,"object":mesh.name,"capture_hash":view["capture_hash"],"vertex":vertex,"projected_px":image.round(4).tolist()}
            if observed is not None:
                mark["observed"]=observed
            mark["shot"]=image.round(4).tolist() if status=="surface" else None
    return job


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ("config","input","out"):
        ap.add_argument(k,type=Path)
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.input.resolve().parent!=args.out.resolve().parent or args.out.suffix.lower()!=".json":
        raise ValueError("Write a new JSON file next to the input")
    result=attach(read(args.input),read(args.config),args.input.resolve().parent)
    with args.out.open("x",encoding="utf-8") as s:
        json.dump(result,s,ensure_ascii=False,indent=2,allow_nan=False)
