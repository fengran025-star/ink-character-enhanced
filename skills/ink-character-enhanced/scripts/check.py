"""Read evaluated Blender meshes. Report self/pair hits, visible seams and relative motion."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def evaluated(name, deps, groups=None):
    obj = bpy.context.scene.objects[name].evaluated_get(deps)
    if obj.type != 'MESH':
        raise TypeError(name+" must resolve to a mesh")
    geo = obj.to_mesh()
    try:
        geo.calc_loop_triangles()
        if not geo.loop_triangles:
            raise ValueError(name+" has no triangles")
        xyz = np.empty(len(geo.vertices)*3, dtype=np.float32)
        geo.vertices.foreach_get("co", xyz)
        mat = np.array(obj.matrix_world)
        world = xyz.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
        ids = np.empty(len(geo.loop_triangles)*3, dtype=np.int32)
        geo.loop_triangles.foreach_get("vertices", ids)
        tri = ids.reshape(-1, 3)
        tree = BVHTree.FromPolygons(world.tolist(), tri.tolist(), all_triangles=True)
        if groups is not None:
            indices={obj.vertex_groups[label].index:label for label in groups}
            for vert in geo.vertices:
                for weight in vert.groups:
                    if weight.group in indices and weight.weight>.5:
                        groups[indices[weight.group]].append(vert.index)
        return tree, world, tri, hashlib.sha256(ids.tobytes()).hexdigest()
    finally:
        obj.to_mesh_clear()


def segment(a,b):
    points=[]
    for A,B in [(a,b),(b,a)]:
        p=B[:,0]; e=B[:,1]-p; f=B[:,2]-p
        N=np.cross(e,f)
        delta=A-p[:,None,:]
        d=np.einsum('ij,ikj->ik',N,delta)
        d2=np.roll(d,-1,1)
        t=d/np.where(np.abs(d-d2)>1e-9,d-d2,1.)
        Q=A+(np.roll(A,-1,1)-A)*t[:,:,None]
        inside=(d*d2<=0.)&(np.abs(d-d2)>1.e-9)
        for i in range(3):
           y=B[:,i];z=B[:,(i+1)%3]-y
           inside&=np.einsum('ij,ikj->ik',np.cross(N,z),Q-y[:,None,:])>=-1.e-6
        points.append(np.where(inside[:,:,None],Q,np.nan))
    P=np.concatenate(points,axis=1)
    ok=np.isfinite(P[:,:,0])
    take=ok.sum(1)>=2
    if not take.any():return np.empty((0,2,3))
    a,b=ok.argmax(1),5-ok[:,::-1].argmax(1)
    L=np.arange(len(P))
    return np.stack([P[L,a],P[L,b]],axis=1)[take]


def read_pass(file, deps, settings):
    data = json.loads(file.read_text(encoding="utf-8-sig"))
    W, H = data["width"], data["height"]
    if not all(type(v) is int and 3<=v<=32768 for v in (W,H)) or W*H>64000000:
        raise ValueError("Check ID pass dimensions")
    img = np.empty((H, W), dtype=np.int32)
    if len(data["rows"]) != H:
        raise ValueError("Missing scanlines")
    for y, runs in enumerate(data["rows"]):
        if not runs or runs[0][0] != 0:
            raise ValueError("Runs must start at x=0")
        for (x, c), (end, _) in zip(runs, runs[1:]+[[W, 0]]):
            if not (type(c) is int and 0<=c<=2147483647 and type(x) is int and type(end) is int and 0 <= x < end <= W):
                raise ValueError("Invalid run")
            img[y, x:end] = c
    scene=bpy.context.scene
    if data.get("ids") and any(data["ids"].get(k)!=v for k,v in settings.get("ids",{}).items()):
        raise ValueError("IDs differ from the recorded mask")
    if data.get("model_sha256") and data["model_sha256"]!=settings.get("_source"):
        raise ValueError("Run the check against the exact captured file")
    if data.get("pose_controls"):
        raise ValueError("Capture this expression as a saved animation frame before using scene ray checks")
    if "clip_from_world" in data:
        if data.get("frame")!=scene.frame_current:
            raise ValueError("View frame mismatched")
        clip=np.asarray(data["clip_from_world"],dtype=float)
        if clip.shape!=(4,4) or not np.isfinite(clip).all():
            raise ValueError("Projection matrix must be a finite 4x4 array")
    else:
        camera=scene.camera
        if not camera or camera.data.type not in {"PERSP","ORTHO"}:
            raise ValueError("An orthographic or perspective camera is required")
        if scene.render.use_border or scene.render.pixel_aspect_x!=scene.render.pixel_aspect_y:
            raise ValueError("Use uncropped frames with square pixels")
        cam=camera.evaluated_get(deps)
        projection=cam.calc_matrix_camera(deps,x=W,y=H)
        clip=np.array(projection @ cam.matrix_world.normalized().inverted())
    return img,clip,np.linalg.inv(clip),deps,settings,("clip_from_world" in data)


def depth_test(points, ids, mm):
    _,clip,inverse,deps,options,_=ids
    budget=options.get("ray_budget",768)
    slack=float(options.get("depth_slack_mm",.2))
    if type(budget) is not int or not 1<=budget<=100000 or not math.isfinite(slack) or slack<0:
        raise ValueError("Check ray_budget and depth_slack_mm")
    count=len(points)
    seen=hidden=unknown=0
    indices=np.linspace(0,count-1,min(budget,count),dtype=int)
    for idx in indices:
        p=points[idx]
        c=clip@np.r_[p,1.]
        start=inverse@np.array((c[0]/c[3],c[1]/c[3],-1.,1.))
        if abs(start[3])<1.e-10:
            unknown+=1
            continue
        origin=start[:3]/start[3]
        vec=p-origin
        distance=float(np.linalg.norm(vec))
        if distance<1.e-9:
            unknown+=1
            continue
        hit,loc,*_=bpy.context.scene.ray_cast(deps,Vector(origin),Vector(vec/distance),
                                               distance=distance+slack/mm+1e-7)
        if not hit:
            unknown+=1
            continue
        gap=(distance-float(np.linalg.norm(np.array(loc)-origin)))*mm
        if gap>slack:
            hidden+=1
        elif gap>=-slack-1.e-4:
            seen+=1
        else:
            unknown+=1
    state="surface" if seen else ("obscured" if count and hidden==count else "uncertain")
    return dict(state=state,candidates=count,sampled=len(indices),surface=seen,
                obscured=hidden,unknown=unknown,unsampled=count-len(indices),slack_mm=slack)



def projected(P, ids, a, b, rect, mm):
    img, clip = ids[:2]
    H, W = img.shape
    x0, y0, x1, y1 = rect or (0, 0, W, H)
    if not (0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H):
        raise ValueError("Invalid ROI")
    if not len(P):
        return None
    proj = P @ clip[:, :3].T + clip[:, 3]
    # Segments crossing the eye plane have no usable full projection.
    keep=(proj[:, :, 3] > 1e-8).all(axis=1)
    proj,P=proj[keep],P[keep]
    if not len(proj):
        return None
    u = (proj[:, :, :2]/proj[:, :, 3:]*[.5, -.5]+.5)*[W, H]
    length = np.linalg.norm(u[:, 1]-u[:, 0], axis=1)
    steps = np.ceil(length/.66).astype(int).clip(1, 1000)
    j = np.repeat(np.arange(len(u)), steps)
    s = ((np.arange(len(j))-np.repeat(steps.cumsum()-steps, steps)+.5)/steps[j])[:, None]
    xy = (1.-s)*u[j, 0]+s*u[j, 1]
    X, Y = xy.astype(int).T
    ok = (X >= x0+1) & (X < x1-1) & (Y >= y0+1) & (Y < y1-1)
    X, Y = X.clip(1, W-2), Y.clip(1, H-2)
    def present(k):
        return np.any([img[Y+l, X+h] == k for l in (-1, 0, 1) for h in (-1, 0, 1)], axis=0)
    z=(proj[:,:,2]/proj[:,:,3])
    depth=(1.-s[:,0])*z[j,0]+s[:,0]*z[j,1]
    yes = ok & (np.abs(depth)<=1.) & present(a) & present(b)
    amount = float((length/steps)[j[yes]].sum())
    # Correct screen interpolation for perspective before comparing ray depth.
    q=j[yes]
    v=s[yes,0]
    t=v*proj[q,0,3]/((1.-v)*proj[q,1,3]+v*proj[q,0,3])
    points=P[q,0]+(P[q,1]-P[q,0])*t[:,None]
    rays=depth_test(points,ids,mm) if len(q) else None
    return {"px":round(amount,2),"depth":rays,
            "review":amount>=.62 and rays is not None and rays["state"]!="obscured",
            "box": [int(X[yes].min()), int(Y[yes].min()), int(X[yes].max()),
                    int(Y[yes].max())] if yes.any() else None}


def crossings(left, right, mm, ids, numbers, roi):
    tree, pts, tri, _ = left
    other, xyz, idx, _ = right
    hits = tree.overlap(other)
    if tree is other:
        hits = [(i, j) for i, j in hits if i < j and not set(tri[i]).intersection(tri[j])]
    result = {"pairs": len(hits), "segments": 0, "visible": None}
    if not hits:
        return result
    i, j = np.asarray(hits).T
    segments = segment(pts[tri[i]]*mm, xyz[idx[j]]*mm)
    result["segments"] = len(segments)
    result["sample_triangles"] = hits[:6]
    if len(segments):
        result["bounds_mm"] = [a(segments, axis=(0, 1)).round(3).tolist() for a in (np.min, np.max)]
        if tree is not other and ids is not None:
            result["visible"] = projected(segments/mm, ids, *numbers, roi, mm)
    return result


def motion(history, mesh, transform, mm):
    _, vertices, _, signature = mesh
    T = np.asarray(transform)
    current = (vertices @ T[:3, :3].T + T[:3, 3])*mm
    if history and (history[-1][0] != signature or history[-1][1].shape != current.shape):
        raise ValueError("Motion requires stable vertex and triangle indices")
    result = None
    if len(history) == 2:
        older, previous = history[0][1], history[1][1]
        delta = current-previous
        step = np.linalg.norm(delta, axis=1)
        second = np.linalg.norm(delta-previous+older, axis=1)
        i = int(np.argmax(second))
        result = dict(vertex=i, second_mm=round(float(second[i]), 5),
                      rms_mm=round(float(np.sqrt(np.mean(second**2))), 5),
                      step_mm=round(float(step.max()), 5))
        history.pop(0)
    history.append((signature, current))
    return result


def gap_samples(spec,cache,groups,mm):
    # Nearest surface distance is unsigned. Actual penetration needs triangle checks.
    obj=spec["object"]
    supports=spec["supports"]
    if (not supports or obj in supports or len(set(supports))!=len(supports)
            or not spec["groups"] or len(set(spec["groups"]))!=len(spec["groups"])):
        raise ValueError("Use unique support objects and region groups")
    target=spec.get("gap_mm")
    if target is not None and (len(target)!=2 or not all(map(math.isfinite,target)) or
                               not 0<=target[0]<=target[1]):
        raise ValueError("Supply a measured distance interval in mm")
    rows=[]
    for group in spec["groups"]:
        indices=groups[obj][group]
        nearest=[]
        for i in indices:
            point=cache[obj][1][i]
            best=None
            for name in supports:
                loc,normal,triangle,distance=cache[name][0].find_nearest(Vector(point))
                if loc is not None and (best is None or distance*mm<best[0]):
                    best=(distance*mm,name,i,triangle)
            if best:
                nearest.append(best)
        if not nearest:
            rows.append(dict(group=group,status="unknown"))
            continue
        low,name,i,tri=min(nearest)
        state=("measured" if target is None else "near" if low<target[0] else
               "away" if low>target[1] else "inside_band")
        rows.append(dict(group=group,status=state,vertex=i,support=name,triangle=tri,
                         samples=len(nearest),min_mm=round(low,4),
                         median_mm=round(float(np.median([n[0] for n in nearest])),4)))
    return {"object":obj,"regions":rows,"requested_mm":target}


def inspect(job, folder):
    scene = bpy.context.scene
    if scene.get("ink.relative"):
        raise ValueError("Calibrate physical scale before checking millimetres")
    mm = float(job.get("mm_per_unit", 1000*scene.unit_settings.scale_length))
    if not math.isfinite(mm) or mm <= 0:
        raise ValueError("mm_per_unit must be positive")
    pairs = job.get("pairs", [])
    tracks = job.get("track", [])
    contacts=job.get("contacts",[])
    regions={}
    for spec in contacts:
        regions.setdefault(spec["object"],set()).update(spec["groups"])
    names=sorted({n for pair in pairs for n in pair}.union(tracks,regions,
                 {support for spec in contacts for support in spec["supports"]}))
    if not names:
        raise ValueError("Choose at least one mesh")
    frames = job.get("frames", [scene.frame_current])
    if not frames or any(not isinstance(f, int) for f in frames):
        raise ValueError("frames must contain integer scene frame numbers")
    if tracks and (not job.get("anchor") or any(b-a != 1 for a,b in zip(frames, frames[1:]))):
        raise ValueError("Motion requires an anchor object and consecutive frames")
    passes = job.get("passes", {})
    lookup = job.get("ids", {})
    if passes:
        values = [lookup[n] for n in {v for pair in pairs for v in pair}]
        if len(values) != len(set(values)) or any(v <= 0 for v in values):
            raise ValueError("Mask IDs must be unique positive integers")
    history = {n: [] for n in tracks}
    output = {"fps": scene.render.fps/scene.render.fps_base, "mm_per_unit": mm, "frames": []}
    original = (scene.frame_current, scene.frame_subframe)
    try:
        for frame in frames:
            scene.frame_set(frame)
            deps = bpy.context.evaluated_depsgraph_get()
            groups={name:{key:[] for key in labels} for name,labels in regions.items()}
            cache={name:evaluated(name,deps,groups.get(name)) for name in names}
            summary = {"frame": frame, "meshes": {k: {"triangles": len(m[2]), "indices": m[3]}
                                                 for k, m in cache.items()}, "checks": [], "motion": {}}
            summary["contacts"]=[gap_samples(c,cache,groups,mm) for c in contacts]
            file = passes.get(str(frame))
            if file and not (folder/file).resolve().is_relative_to(folder):
                raise ValueError("Keep the ID pass inside the session")
            ids = read_pass(folder/file, deps, job) if file else None
            if ids is not None:
                with (folder/file).open("rb") as stream:
                    raw=stream.read()
                summary["mask_sha256"]=hashlib.sha256(raw).hexdigest()
                if ids[5]:
                    summary["projection"]=ids[1].tolist()
            for a, b in pairs:
                row = crossings(cache[a], cache[b], mm, ids, (lookup.get(a), lookup.get(b)), job.get("roi"))
                summary["checks"].append(dict(a=a, b=b, **row))
            if tracks:
                anchor = scene.objects[job["anchor"]].evaluated_get(deps)
                matrix = anchor.matrix_world.inverted()
                for name in tracks:
                    summary["motion"][name] = motion(history[name], cache[name], matrix, mm)
            output["frames"].append(summary)
    finally:
        scene.frame_set(original[0], subframe=original[1])
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--model",type=Path,help="Optional trusted model in a fresh background process")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.out.exists():
        raise FileExistsError(args.out)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from guide import hashed
    cfg=json.loads(args.spec.read_text(encoding="utf-8-sig"))
    if args.model:
        from studio import opened
        opened(args.model.resolve())
    model=args.model or (Path(bpy.data.filepath) if bpy.data.filepath else None)
    cfg["_source"]=hashed(model) if model else None
    result=inspect(cfg,args.spec.resolve().parent)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
