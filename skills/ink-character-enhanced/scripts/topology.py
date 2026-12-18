"""Read-only Blender audit. Inspect authored loops separately from evaluated geometry."""
from collections import Counter, defaultdict
import argparse
import json
import math
from pathlib import Path
import sys
import bpy
import numpy as np


def adjacency(geo):
    neighbours=defaultdict(set)
    count=Counter()
    sectors=defaultdict(set)
    for e in geo.edges:
        i,j=e.vertices
        neighbours[i].add(j)
        neighbours[j].add(i)
        count[tuple(sorted((i,j)))]=0
    for poly in geo.polygons:
        p=list(poly.vertices)
        for j,v in enumerate(p):
            a,b=p[j-1],p[(j+1)%len(p)]
            count[tuple(sorted((v,b)))]+=1
            sectors[v].add(frozenset((a,b)))
    return neighbours,count,sectors


def trace(group, ids, graph):
    neighbours,count,sectors=graph
    out={"name":group,"points":len(ids)}
    if len(ids)<3:
        return dict(out, cycle=False, reason="too_few_points")
    local={i:neighbours[i] & ids for i in ids}
    visited=set()
    stack=[min(ids)]
    while stack:
        i=stack.pop()
        if i not in visited:
            visited.add(i)
            stack.extend(local[i]-visited)
    wrong=sorted(i for i in ids if len(local[i])!=2)
    corners=sorted(i for i in ids if len(neighbours[i])==4 and frozenset(local[i]) in sectors[i])
    poles=sorted(i for i in ids if len(neighbours[i])!=4)
    exposed=sorted((i,j) for i in ids for j in local[i] if i<j and count[(i,j)]!=2)
    return dict(out, cycle=not wrong and len(visited)==len(ids), reachable=len(visited),
                branching_or_end=wrong[:12], poles=poles[:12], turns_at_four_valence=corners[:12],
                boundary_or_nonmanifold=exposed[:12],
                strict_loop=not (wrong or corners or poles or exposed) and len(visited)==len(ids))


def stats(mesh, matrix, mm, graph=None):
    mesh.calc_loop_triangles()
    coords=[matrix@v.co for v in mesh.vertices]
    if not all(math.isfinite(x) for p in coords for x in p):
        raise ValueError("Non-finite mesh coordinates")
    graph = graph or adjacency(mesh)
    counts = graph[1]
    tri=mesh.loop_triangles
    worst=(0,None)
    zero=[]
    for index,face in enumerate(tri):
        a,b,c=(coords[j] for j in face.vertices)
        lengths=((b-a).length_squared,(c-b).length_squared,(c-a).length_squared)
        area2=(b-a).cross(c-a).length
        if area2*mm*mm < 1.e-8:
            zero.append(index)
        else:
            quality=max(lengths)/area2
            if quality>worst[0]:
                worst=(quality,index)
    return dict(vertices=len(coords),triangles=len(tri),faces=len(mesh.polygons),
                quads=sum(len(p.vertices)==4 for p in mesh.polygons),
                seam_edges=sum(e.use_seam for e in mesh.edges),
                loose=sum(c==0 for c in counts.values()),boundary=sum(c==1 for c in counts.values()),
                overfull=sum(c>2 for c in counts.values()),zero_count=len(zero),
                zero_sample=zero[:8],stretch=round(worst[0],4),worst_triangle=worst[1])


def binding(ob,rule,issues):
    # Weight sums apply only to the groups of deform bones of this modifier.
    modifier=ob.modifiers.get(rule["modifier"])
    if modifier is None or modifier.type!="ARMATURE" or modifier.object is None:
        issues.append("missing_armature:"+rule["modifier"])
        return {"status":"unknown"}
    if (not modifier.show_viewport or modifier.use_bone_envelopes or not modifier.use_vertex_groups
            or modifier.vertex_group or modifier.use_multi_modifier):
        issues.append("inspect_influence_mode")
        return {"status":"manual"}
    names={b.name for b in modifier.object.data.bones if b.use_deform}
    ids={g.index for g in ob.vertex_groups if g.name in names}
    tol=rule.get("tolerance",.002)
    allowed=rule.get("max_influences")
    if (not 0<=tol<1 or (allowed is not None and (type(allowed) is not int or allowed<1))):
        raise ValueError("Check binding limits")
    region=ob.vertex_groups[rule["region"]].index if rule.get("region") else None
    issues_by_kind={"unweighted":[],"sum_offset":[],"influences":[]}
    size=0
    for vert in ob.data.vertices:
        if region is not None and not any(g.group==region and g.weight>0 for g in vert.groups):
            continue
        size+=1
        w=[g.weight for g in vert.groups if g.group in ids and g.weight>1.e-7]
        if not w:
            issues_by_kind["unweighted"].append(vert.index)
        elif abs(sum(w)-1)>tol:
            issues_by_kind["sum_offset"].append(vert.index)
        if allowed is not None and len(w)>allowed:
            issues_by_kind["influences"].append(vert.index)
    if not size:
        issues.append("no_vertices_in_binding_region")
    for k,values in issues_by_kind.items():
        if values:
            issues.append(k+"="+str(len(values)))
    return {"status":"observed" if size else "unknown","deform_groups":len(ids),"vertices":size,
            "preserve_volume":bool(modifier.use_deform_preserve_volume),
            "samples":{k:v[:16] for k,v in issues_by_kind.items()}}


def lengths(ob,deps):
    live=ob.evaluated_get(deps)
    mesh=live.to_mesh()
    try:
        edges=np.empty(2*len(mesh.edges),dtype=np.int32)
        xyz=np.empty(3*len(mesh.vertices),dtype=np.float32)
        mesh.edges.foreach_get("vertices",edges)
        mesh.vertices.foreach_get("co",xyz)
        coords=xyz.reshape((-1,3)).astype(float)@np.asarray(live.matrix_world)[:3,:3].T
        if not np.isfinite(coords).all() or not edges.size:
            raise ValueError("No measurable evaluated edges")
        rows=edges.reshape((-1,2))
        size=np.linalg.norm(coords[rows[:,1]]-coords[rows[:,0]],axis=1)
        return rows,size,len(coords)
    finally:
        live.to_mesh_clear()


def deformation(scene,ob,cfg,issues):
    frames=cfg["frames"]
    if len(frames)<2 or any(type(k) is not int for k in frames) or len(set(frames))!=len(frames):
        raise ValueError("Use a baseline frame followed by distinct poses")
    a,b=cfg["ratio"]
    if not 0<a<1<b or not math.isfinite(b):
        raise ValueError("Set positive target-specific lower and upper ratios around 1")
    original=scene.frame_current,scene.frame_subframe
    rows=[]
    try:
        scene.frame_set(frames[0])
        edges,rest,n=lengths(ob,bpy.context.evaluated_depsgraph_get())
        good=rest>1.e-10
        if not good.all():
            issues.append("degenerate_rest_edge")
        if not good.any():
            raise ValueError("No measurable baseline edges")
        for f in frames[1:]:
            scene.frame_set(f)
            current,live,count=lengths(ob,bpy.context.evaluated_depsgraph_get())
            if n!=count or not np.array_equal(current,edges):
                issues.append("changed_edge_order:"+str(f))
                rows.append(dict(frame=f,status="unknown"))
                continue
            ratio=live[good]/rest[good]
            indices=np.flatnonzero(good)
            low,high=int(np.argmin(ratio)),int(np.argmax(ratio))
            outside=(ratio<a)|(ratio>b)
            if outside.any():
                issues.append(f"inspect_strain:{f}={int(outside.sum())}")
            rows.append(dict(frame=f,status="observed",outside=int(outside.sum()),
                             minimum=float(ratio[low]),compressed=edges[indices[low]].tolist(),
                             maximum=float(ratio[high]),extended=edges[indices[high]].tolist()))
    finally:
        scene.frame_set(original[0],subframe=original[1])
    return dict(rest=frames[0],frames=rows)


def audit(job):
    scene=bpy.context.scene
    mm=1000*scene.unit_settings.scale_length
    report=[]
    for spec in job["objects"]:
        ob=scene.objects[spec["name"]]
        if ob.type!='MESH':
            raise ValueError("Choose mesh objects")
        deps=bpy.context.evaluated_depsgraph_get()
        graph=adjacency(ob.data)
        control=stats(ob.data,ob.matrix_world,mm,graph)
        loops=[]
        issues=[]
        for name in spec.get("loops",[]):
            g=ob.vertex_groups.get(name)
            if g is None:
                issues.append("group_missing:"+name)
                continue
            ids={v.index for v in ob.data.vertices if any(seg.group==g.index and seg.weight>.5 for seg in v.groups)}
            item=trace(name,ids,graph)
            loops.append(item)
            if not item["cycle"]:
                issues.append("broken_cycle:"+name)
            elif spec.get("strict") and not item["strict_loop"]:
                issues.append("inspect_poles_and_turns:"+name)
        evaluated=ob.evaluated_get(deps)
        mesh=evaluated.to_mesh()
        try:
            final=stats(mesh,evaluated.matrix_world,mm)
        finally:
            evaluated.to_mesh_clear()
        for label,data in [("control",control),("evaluated",final)]:
            for key in ["overfull","loose","zero_count"]:
                if data[key]:
                    issues.append(label+":"+key+"="+str(data[key]))
            if spec.get("closed") and data["boundary"]:
                issues.append(label+":open_edges="+str(data["boundary"]))
            if data["stretch"]>spec.get("max_stretch",float("inf")):
                issues.append(label+":thin_triangle="+str(data["worst_triangle"]))
        if final["triangles"]>spec.get("budget",float("inf")):
            issues.append("triangle_budget")
        entry=dict(object=ob.name,control=control,evaluated=final,loops=loops,issues=issues)
        if spec.get("binding"):
            entry["binding"]=binding(ob,spec["binding"],issues)
        if spec.get("deformation"):
            entry["deformation"]=deformation(scene,ob,spec["deformation"],issues)
        report.append(entry)
    return {"frame":scene.frame_current,"objects":report}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec",type=Path)
    ap.add_argument("out",type=Path)
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    result=audit(json.loads(args.spec.read_text(encoding="utf-8-sig")))
    with args.out.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2,allow_nan=False)
