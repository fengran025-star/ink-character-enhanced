"""Rebuild geometric visibility only for the objects evaluated during capture."""
from hashlib import sha256
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from guide import digest,capture_digest as stamp
from camera_match import valid_clip


def fingerprint(world,triangles):
    h=sha256()
    for data,dtype in ((world,"<f8"),(triangles,"<i4")):
        a=np.asarray(data,dtype=dtype,order="C")
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def trees(scene,deps,row,model,cache):
    scope=row.get("scope")
    if (not scope or not model or row.get("model_sha256")!=model or
            row.get("frame")!=scene.frame_current or scene.frame_subframe or
            row.get("pose_controls") or not valid_clip(row.get("clip_from_world")) or
            not row.get("capture_hash") or row["capture_hash"]!=stamp(row)):
        raise ValueError("Unknown capture state. Recapture the saved frame with 0.2.1 and no temporary keys.")
    records=scope["geometry"]
    if not records or set(records)!=set(scope["ids"]):
        raise ValueError("Incomplete capture scope")
    key=digest([model,row["frame"],records])
    if key in cache:
        return cache[key]
    result={}
    for name in sorted(records):
        src=scene.objects.get(name)
        if not src or not src.visible_get() or src.hide_render:
            raise ValueError(name+": missing or hidden since capture")
        obj=src.evaluated_get(deps)
        mesh=obj.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
        if mesh is None:
            raise ValueError(name+": no evaluated surface")
        try:
            mesh.calc_loop_triangles()
            xyz=np.empty(3*len(mesh.vertices),dtype=np.float32)
            mesh.vertices.foreach_get("co",xyz)
            m=np.asarray(obj.matrix_world,dtype=float)
            world=xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]
            tri=np.empty(3*len(mesh.loop_triangles),dtype=np.int32)
            mesh.loop_triangles.foreach_get("vertices",tri)
            tri=tri.reshape(-1,3)
            if not len(tri) or fingerprint(world,tri)!=records[name]:
                raise ValueError(name+": evaluated geometry changed or cannot be reproduced")
            result[name]=BVHTree.FromPolygons(world.tolist(),tri.tolist(),all_triangles=True)
        finally:
            obj.to_mesh_clear()
    cache[key]=result
    return result


def nearest(group,origin,direction,distance):
    start,ray=Vector(origin),Vector(direction)
    hit=None
    for name,tree in group.items():
        point,normal,_,length=tree.ray_cast(start,ray,distance)
        if length is None:
            continue
        if hit is not None and abs(length-hit[0])<1.e-7:
            hit=(min(hit[0],length),None,None,None)
        elif hit is None or length<hit[0]:
            hit=(length,name,point,normal)
    return hit
