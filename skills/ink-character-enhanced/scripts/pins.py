"""Fit limited, mask-constrained Blender shape keys from independently calibrated views.

This is not a reconstruction from uncalibrated illustrations. All input cameras
must already correspond to the same pose and the same editable mesh.
"""
import argparse
import heapq
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from guide import digest, hashed, local, read, verify_report
from scope import trees


def positive(cfg, key, default):
    number=float(cfg.get(key,default))
    if not math.isfinite(number) or number<=0:
        raise ValueError(key+" must be positive and finite")
    return number


def matrix(scene, deps, view):
    if "clip_from_world" in view:
        w,h=view["size"]
        m=np.asarray(view["clip_from_world"],dtype=float)
        if (m.shape!=(4,4) or not np.isfinite(m).all() or w<=0 or h<=0 or
                np.linalg.matrix_rank(m)!=4 or view.get("pose_controls") or view.get("clipped")):
            raise ValueError("Recheck camera matrix, neutral pose and framing")
        return m,np.array([w/2,-h/2])
    cam=scene.objects[view["camera"]].evaluated_get(deps)
    if cam.type!='CAMERA' or cam.data.type not in {"ORTHO","PERSP"}:
        raise ValueError("Use a named orthographic or perspective camera")
    w,h=view["size"]
    if w<=0 or h<=0:
        raise ValueError("Invalid camera dimensions")
    projection=cam.calc_matrix_camera(deps,x=w,y=h)
    return np.array(projection @ cam.matrix_world.normalized().inverted()),np.array([w/2,-h/2])


def project(p, camera):
    m,scale=camera
    clip=m[:,:3]@p+m[:,3]
    if clip[3] <= 1e-8 or abs(clip[2])>clip[3]+1.e-5:
        raise ValueError("Pin outside the camera depth interval")
    xy=clip[:2]/clip[3]
    pixels=xy*scale+abs(scale)
    jacobian=(m[:2,:3]-np.outer(xy,m[3,:3]))*scale[:,None]/clip[3]
    return pixels,jacobian


def solve_pin(name,point,views,scene,graph,mm,cfg):
    equations,errors,sources=[],[],[]
    max_snap=positive(cfg,"snap_px",2.5)
    for view in views:
        fit=view.get("fit",{})
        mark=fit.get("measurements",{}).get(name)
        if mark is None or mark["role"]!="edit" or view.get("pose")!=cfg["pose"]:
            continue
        if fit["status"]!="measured" or not view.get("camera") or view.get("frame")!=scene.frame_current:
            raise ValueError(name+": require measured marks at active frame with a named camera")
        if not (view.get("image_hash") and view.get("hashes",{}).get("reference")):
            raise ValueError(name+": missing image or reference digest")
        if view.get("pose")!=cfg["pose"]:
            raise ValueError(name+": pose mismatch")
        camera=matrix(scene,graph,view)
        actual,J=project(point,camera)
        if np.linalg.norm(actual-mark["shot"])>max_snap:
            raise ValueError(name+": selected vertex is not under the observed point")
        desired=np.array(mark["target"])-actual
        # Residuals are measured in pixels of this camera. Balance distinct resolutions.
        weight=math.sqrt(mark["confidence"])/max(view["size"])
        equations.append(J*weight/mm)
        errors.append(weight*desired)
        sources.append((view["id"],view["camera"],camera,actual,desired))
    if len({row[1] for row in sources})<2:
        raise ValueError(name+": at least two distinct cameras required")
    J=np.vstack(equations)
    target=np.concatenate(errors)
    singular=np.linalg.svd(J,compute_uv=False)
    if singular[-1]<1.e-10 or singular[0]/singular[-1]>positive(cfg,"max_condition",12):
        raise ValueError(name+": depth is underconstrained, choose another angle")
    # Regularise in the same units as the strongest constrained direction.
    damping=positive(cfg,"ridge",.004)*singular[0]**2
    raw=np.linalg.solve(J.T@J+np.eye(3)*damping,J.T@target)
    cap=positive(cfg,"max_mm",1.2)
    if np.linalg.norm(raw)>4*cap:
        raise ValueError(name+": correction too large for a local pass")
    delta=raw*min(1,cap/max(1.e-12,np.linalg.norm(raw)))
    evidence=[]
    for label,_,cam,old,d in sources:
        pred=project(point+delta/mm,cam)[0]-old
        before,after=np.linalg.norm(d),np.linalg.norm(d-pred)
        if after>before+positive(cfg,"worse_px",.45):
            raise ValueError(name+": contradictory reprojection at "+label)
        evidence.append({"id":label,"before_px":round(float(before),4),"predicted_px":round(float(after),4)})
    if sum(e["predicted_px"] for e in evidence)>=sum(e["before_px"] for e in evidence):
        raise ValueError(name+": no joint improvement")
    return delta,{"name":name,"delta_mm":delta.round(5).tolist(),"condition":round(float(singular[0]/singular[-1]),3),
                  "projection_only":evidence}


def weights(obj, name):
    group=obj.vertex_groups[name]
    return np.array([max((g.weight for g in v.groups if g.group==group.index),default=0)
                     for v in obj.data.vertices],dtype=float)


def spread(obj,points,mm,mask,pins):
    # Propagate only on connected, allowed edges. No path across eyelids or gaps.
    adjacency=[[] for _ in points]
    for edge in obj.data.edges:
        a,b=edge.vertices
        if min(mask[a],mask[b])<=0:
            continue
        cost=float(np.linalg.norm(points[a]-points[b]))*mm
        adjacency[a].append((b,cost))
        adjacency[b].append((a,cost))
    values=np.zeros_like(points,dtype=float)
    mass=np.zeros(len(points))
    fixed={k for k,_,_ in pins}
    for i,radius,delta in pins:
        stack,dist=[(0.,i)],{i:0.}
        while stack:
            cost,j=heapq.heappop(stack)
            if cost>dist[j] or (j!=i and j in fixed):
                continue
            t=min(1,cost/radius)
            w=(1.-t)**3*(1.+3.*t)
            values[j]+=w*delta
            mass[j]+=w
            for k,length in adjacency[j]:
                step=cost+length
                if step<min(radius,dist.get(k,math.inf)):
                    dist[k]=step
                    heapq.heappush(stack,(step,k))
    return values*(mask/np.maximum(1,mass))[:,None]/mm


def geometry_guard(mesh,old,new,cfg):
    mesh.calc_loop_triangles()
    indices=np.array([t.vertices[:] for t in mesh.loop_triangles],dtype=int)
    if not indices.size:
        raise ValueError("No surface triangles")
    moved=np.linalg.norm(new-old,axis=1)>1e-12
    selected=indices[moved[indices].any(axis=1)]
    if not len(selected):
        raise ValueError("No change within the mask")
    def areas(p):
        a,b,c=p[selected].transpose(1,0,2)
        return np.cross(b-a,c-a)
    a,b=areas(old),areas(new)
    x,y=np.linalg.norm(a,axis=1),np.linalg.norm(b,axis=1)
    if (x<1e-14).any() or (y<1e-14).any():
        raise ValueError("Degenerate triangle in the edit area")
    cosines=(a*b).sum(axis=1)/(x*y)
    min_area=float((y/x).min())
    turn=math.degrees(math.acos(float(np.clip(cosines.min(),-1,1))))
    if not np.isfinite(new).all():
        raise ValueError("Non-finite deformation")
    def lengths(p):
        tri=p[selected]
        return np.linalg.norm(tri-np.roll(tri,1,axis=1),axis=2)
    ratios=lengths(new)/lengths(old)
    edge_limit=positive(cfg,"edge_limit",1.5)
    growth=float((y/x).max())
    if (edge_limit<1 or not np.isfinite(ratios).all() or ratios.max()>edge_limit
            or ratios.min()<1/edge_limit or growth>positive(cfg,"area_limit",1.8)):
        raise ValueError("Excess local stretch or compression. Reduce the displacement or widen the transition.")
    if turn>min(80.,positive(cfg,"max_turn",32)) or min_area<positive(cfg,"area_floor",.55):
        raise ValueError("Excess normal change or area collapse. Reduce the edit or adjust its mask.")
    return {"moved":int(moved.sum()),"triangles":len(selected),"max_normal_deg":round(turn,4),
            "min_area_ratio":round(min_area,4),"max_area_ratio":round(growth,4),
            "edge_ratio":[round(float(ratios.min()),4),round(float(ratios.max()),4)]}


def fit(cfg, job, report, folder):
    verify_report(report)
    if report["schema"]!="ink-review-2" or digest(job)!=report["source_hash"]:
        raise ValueError("Report does not match job")
    if report["decision"] in {"hold","revert","unchanged","change_method"}:
        raise ValueError("Resolve review decision before fitting")
    if any(e["priority"]<=1 or e["code"]=="hold" for e in report["events"]):
        raise ValueError("Resolve measurement or visibility issues before fitting")
    if report.get("views_hash")!=digest(report["views"]):
        raise ValueError("Regenerate the report from unmodified measurements")
    if not bpy.app.background or not bpy.data.filepath:
        raise ValueError("Use a saved scene in background mode")
    source=cfg.get("source_sha256",job.get("mesh_sha256"))
    if source!=hashed(Path(bpy.data.filepath)):
        raise ValueError("Blend revision changed")
    original={s["id"]:s for s in job["views"]}
    for v in report["views"]:
        if v.get("model_sha256",source)!=source:
            raise ValueError("Re-capture the current Blender file before fitting")
        for key,h in v["hashes"].items():
            if h!=hashed(local(folder,original[v["id"]][key])):
                raise ValueError(v["id"]+": evidence file changed")
    for role,h in report["reports"].items():
        if h!=hashed(local(folder,job["reports"][role])):
            raise ValueError(role+": QA report changed")
    scene=bpy.context.scene
    if scene.render.use_border or scene.render.pixel_aspect_x!=scene.render.pixel_aspect_y:
        raise ValueError("Match uncropped, square-pixel camera images")
    deps=bpy.context.evaluated_depsgraph_get()
    obj=scene.objects[cfg["object"]]
    if obj.type!='MESH' or obj.data.users!=1 or obj.library or obj.data.library:
        raise ValueError("Use a local, single-user mesh")
    if obj.constraints or any(m.show_viewport or m.show_render for m in obj.modifiers):
        raise ValueError("Use the neutral editable cage without active modifiers or constraints")
    if scene.frame_subframe!=0 or cfg["frame"]!=scene.frame_current:
        raise ValueError("Load the saved neutral frame")
    mesh=obj.data
    if mesh.shape_keys:
        keys=mesh.shape_keys
        if not keys.use_relative or any(abs(k.value)>1.e-7 for k in list(keys.key_blocks)[1:]):
            raise ValueError("Require a neutral basis with relative keys at zero")
        if cfg["key"] in keys.key_blocks:
            raise ValueError("Shape name already exists")
    if scene.get("ink.relative"):
        raise ValueError("Confirm physical scale before fitting in millimetres")
    mm=scene.unit_settings.scale_length*1000
    world=np.array(obj.matrix_world)
    local_points=np.array([v.co[:] for v in mesh.vertices],dtype=float)
    points=local_points@world[:3,:3].T+world[:3,3]
    mask=weights(obj,cfg["mask"])
    protected=np.zeros(len(mask),dtype=bool)
    for name in cfg.get("keep",[]):
        protected|=weights(obj,name)>0
    rings=cfg.get("keep_rings",0)
    if type(rings) is not int or not 0<=rings<=8:
        raise ValueError("keep_rings must be 0..8")
    for _ in range(rings):
        prior=protected.copy()
        for edge in mesh.edges:
            a,b=edge.vertices
            if prior[a] or prior[b]:
                protected[a]=protected[b]=True
    mask[protected]=0.
    cache={}
    verified=set()
    if len(set(pin["name"] for pin in cfg["pins"]))!=len(cfg["pins"]):
        raise ValueError("Use unique pin labels")
    moves,report_points=[],[]
    if not cfg["pins"] or not cfg["key"].strip() or len(cfg["key"].encode())>62:
        raise ValueError("Supply pins and a new, short shape key name")
    for spec in cfg["pins"]:
        i=spec["vertex"]
        if not isinstance(i,int) or not 0<=i<len(mask) or mask[i]<.999 or any(x[0]==i for x in moves):
            raise ValueError("Each pin needs a distinct editable vertex with full weight")
        for view in job["views"]:
            mark=view.get("marks",{}).get(spec["name"],{})
            if view.get("pose")!=cfg["pose"] or view.get("frame")!=cfg["frame"]:
                continue
            if mark.get("shot") is not None:
                binding=mark.get("binding",{})
                if view["id"] not in verified:
                    group=trees(scene,deps,view,source,cache)
                    if obj.name not in group:
                        raise ValueError("Edit object absent from capture")
                    verified.add(view["id"])
                if (binding.get("status")!="surface" or binding.get("vertex")!=i or
                        binding.get("object")!=obj.name or binding.get("capture_hash")!=view.get("capture_hash")):
                    raise ValueError("Run project.py to bind every observed pin to the visible surface")
        delta,record=solve_pin(spec["name"],points[i],report["views"],scene,deps,mm,cfg)
        moves.append((i,positive(spec,"radius_mm",8),delta))
        report_points.append(record)
    shift=spread(obj,points,mm,mask,moves)
    new=points+shift
    limits=geometry_guard(mesh,points,new,cfg)
    limits.update(locked=int(protected.sum()),max_shift_mm=float(np.linalg.norm(shift,axis=1).max()*mm))
    if protected.any() and np.any(shift[protected]):
        raise ValueError("Protected vertices moved")
    limits["review_other_views"]=sorted(set(original)-verified)
    limits["requires_visual_review"]="Recheck unfit views, contacts and folds. Local triangle checks cannot exclude intersections."
    coords=local_points+shift@np.linalg.inv(world[:3,:3]).T
    if not np.isfinite(coords).all():
        raise ValueError("Non-finite shape values")
    return obj,coords,{"pins":report_points,"geometry":limits,"revision":job["revision"],
                       "source_sha256":source}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("pin_file","job","report","proposal"):
        ap.add_argument(key,type=Path)
    ap.add_argument("--copy",type=Path,help="Write a new blend with an inactive shape key")
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.proposal.exists() or args.proposal.suffix.lower()!=".json":
        raise ValueError("Choose an unused JSON output")
    if args.copy and (args.copy.exists() or args.copy.suffix.lower()!=".blend" or not args.copy.parent.is_dir()):
        raise ValueError("Choose a new blend name in an existing folder")
    cfg=read(args.pin_file)
    obj,coords,result=fit(cfg,read(args.job),read(args.report),args.job.resolve().parent)
    result["saved_key"]=None
    if args.copy:
        if not obj.data.shape_keys:
            obj.shape_key_add(name="Basis",from_mix=False)
        key=obj.shape_key_add(name=cfg["key"],from_mix=False)
        key.data.foreach_set("co",np.ascontiguousarray(coords,dtype=np.float32).ravel())
        key.value=0.
        obj.data.update()
        if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(args.copy.resolve()),copy=True,check_existing=True):
            raise RuntimeError("Failed to save new blend")
        result["saved_key"]=key.name
    with args.proposal.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)


if __name__=="__main__":
    main()
