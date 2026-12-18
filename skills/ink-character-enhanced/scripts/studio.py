"""Offline Blender turntable. Opens trusted local data only, never saves the source.
 
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/studio.py -- model.glb take01
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix,Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from camera_match import compatible
from scope import fingerprint
from guide import capture_digest as stamp
from guide import read,digest,hashed,ID
from glb import inspect
from raster import Raster,encode,geometry

DEFAULT_VIEWS=[{"id":name,"angle":a,"pitch":0.} for name,a in (
    ("front",0),("left",-35),("right",35),("profile",90),("opposite",-90),("back",180))]
TYPES={"MESH","SURFACE","CURVE","FONT"}


def save(path,data,compact=False):
    with path.open("x",encoding="utf-8") as fp:
        json.dump(data,fp,allow_nan=False,ensure_ascii=False,indent=None if compact else 2,
                  separators=(",",":") if compact else None)
        fp.write("\n")


def opened(path):
    if not bpy.app.background or bpy.data.filepath or bpy.data.is_dirty:
        raise ValueError("Use --factory-startup in a clean background process")
    if path.suffix.lower()==".glb":
        report=inspect(path)
        if report["external"]:
            raise ValueError("Repack external buffers and images into the GLB first")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        result=bpy.ops.import_scene.gltf(filepath=str(path))
    elif path.suffix.lower()==".blend":
        result=bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False,load_ui=False)
    else:
        raise ValueError("Open a trusted .blend or a self-contained .glb")
    if "FINISHED" not in result:
        raise RuntimeError("Could not open model")
    return bpy.context.scene


def inventory(scene):
    rows={}
    for o in bpy.context.view_layer.objects:
        if o.type not in TYPES:
            continue
        keys=getattr(o.data,"shape_keys",None)
        rows[o.name]={"type":o.type,"visible":o.visible_get() and not o.hide_render,
                      "slots":[s.material.name if s.material else None for s in o.material_slots],
                      "keys":[k.name for k in keys.key_blocks] if keys else [],
                      "modifiers":[m.type for m in o.modifiers if m.show_viewport]}
    return {"frame":scene.frame_current,"objects":rows,
            "relative":bool(scene.get("ink.relative",False)),
            "actions":[a.name for a in bpy.data.actions],
            "frame_range":[scene.frame_start,scene.frame_end]}


def selected(cfg,catalog,baseline,override):
    objects=catalog["objects"]
    visible={k for k,v in objects.items() if v["visible"]}
    prior=set(cfg.get("include") or [])
    before=cfg.get("known_visible")
    legacy=baseline and cfg.get("selection","legacy")=="legacy"
    if override and not legacy:
        raise ValueError("--scope is only for ambiguous legacy rigs")
    if legacy and not override and visible!=prior:
        raise ValueError("Legacy rig scope unknown. Choose --scope auto or --scope fixed. Outside old list: "+
                         repr(sorted(visible-prior))+" missing: "+repr(sorted(prior-visible)))
    mode=(override or cfg.get("selection","legacy")) if baseline else (
        "auto" if cfg.get("include") is None else "fixed")
    if mode not in {"auto","fixed","legacy"}:
        raise ValueError("Invalid selection mode")
    names=sorted(visible) if mode=="auto" else cfg.get("include")
    if not names or len(set(names))!=len(names):
        raise ValueError("Select a nonempty unique object list")
    lost=(prior if baseline else set(names))-visible
    if lost:
        raise ValueError("Captured objects removed, renamed or hidden: "+repr(sorted(lost))+
                         ". Review IDs and capture a new baseline.")
    auto_focus=cfg.get("auto_focus",cfg.get("focus") is None)
    if legacy and override=="auto" and set(cfg.get("focus",[]))==prior:
        auto_focus=True
    focus=names if auto_focus else cfg["focus"]
    if not focus or not set(focus)<=set(names):
        raise ValueError("Choose visible focus objects from include")
    tracked={k:objects[k]["slots"] for k in cfg.get("slots",{}) if k in objects}
    if legacy and tracked:
        print("Legacy rig lacks slot history. Verify mapped material labels:",tracked)
    if baseline and cfg.get("slot_layout",tracked)!=tracked:
        raise ValueError("Mapped material slots changed. Verify assignments and establish a new baseline.")
    added=sorted(set(names)-prior) if baseline else []
    delta=dict(added=added,excluded=sorted(visible-set(names)),
               hidden=sorted(set(objects)-visible),
               no_longer_visible=sorted(set(before or [])-visible),
               newly_visible=sorted(visible-set(before)) if before is not None else [])
    cfg.update(include=names,focus=focus,selection=mode,auto_focus=auto_focus,
               known_visible=sorted(visible),slot_layout=tracked)
    if any(delta.values()) or legacy:
        print("Capture scope",mode,delta)
    return names,focus,delta


def orientation(s):
    a,p=math.radians(s["angle"]),math.radians(s.get("pitch",0.))
    if not math.isfinite(a) or not -math.pi/2<=p<=math.pi/2:
        raise ValueError("Invalid camera angles")
    back=Vector((math.sin(a)*math.cos(p),-math.cos(a)*math.cos(p),math.sin(p)))
    right=Vector((math.cos(a),math.sin(a),0))
    return Matrix((right,back.cross(right),back)).transposed()


def fit(parts,focus,views,margin,size):
    # Lock one centre, one screen scale and one clip range over the complete turn.
    if not .001<=margin<=.42:
        raise ValueError("margin is a per-edge fraction of image size")
    points=np.concatenate([parts[k][0] for k in focus])
    centre=(points.max(axis=0)+points.min(axis=0))/2
    delta=points-centre
    radius=max(float(np.linalg.norm(v[0]-centre,axis=1).max()) for v in parts.values())
    extent=0.
    for v in views:
        x,y=np.max(np.abs(delta@np.asarray(orientation(v))[:,:2]),axis=0)
        extent=max(extent,x,y*size[0]/size[1])
    width=2*extent/(1-2*margin)
    if width<1.e-5 or not math.isfinite(width):
        raise ValueError("No measurable volume")
    return {"centre":centre.tolist(),"diameter":float(width),"radius":radius}


def light(stage,label,axis,power):
    data=bpy.data.lights.new(label,"SUN")
    data.energy=power
    data.angle=math.radians(22.)
    obj=bpy.data.objects.new(label,data)
    obj.rotation_euler=Vector(axis).to_track_quat("Z","Y").to_euler()
    stage.collection.objects.link(obj)


DEVICES=("auto","cpu","optix","cuda","metal","hip","oneapi")


def select_device(stage,request):
    """Use preferences of this disposable process only. Never save them."""
    if request not in DEVICES:
        raise ValueError("Unknown Cycles device")
    state={"requested":request,"selected":"CPU","warnings":[]}
    stage.cycles.device="CPU"
    if request=="cpu":
        return state
    addon=bpy.context.preferences.addons.get("cycles")
    if not addon:
        state["warnings"].append("Cycles device preferences unavailable, using CPU")
        return state
    prefs=addon.preferences
    choices=("METAL",) if sys.platform=="darwin" else ("OPTIX","CUDA","HIP","ONEAPI")
    if request!="auto":
        choices=(request.upper(),)
    for backend in choices:
        try:
            prefs.compute_device_type=backend
            if hasattr(prefs,"get_devices_for_type"):
                options=prefs.get_devices_for_type(backend)
            else:
                prefs.refresh_devices()
                options=prefs.devices
            usable=[d for d in options if d.type==backend and getattr(d,"meets_driver_requirement",True)]
            if not usable:
                continue
            chosen=usable[0].id
            for d in prefs.devices:
                d.use=(d.type==backend and d.id==chosen)
            if not any(d.use and d.type==backend for d in prefs.devices):
                continue
            stage.cycles.device="GPU"
            state.update(selected=backend)
            return state
        except (AttributeError,TypeError,ValueError,RuntimeError) as exc:
            state["warnings"].append(backend+" probe: "+type(exc).__name__)
    state["warnings"].append("No compatible "+request+" device, using CPU")
    return state


def color_pass(stage,path,device):
    stage.render.filepath=str(path)
    def render():
        out=bpy.ops.render.render(write_still=True,scene=stage.name)
        if "FINISHED" not in out or not path.is_file() or path.stat().st_size<24:
            raise RuntimeError("No complete colour pass at "+path.name)
    try:
        render()
    except RuntimeError as exc:
        if device["selected"] in {"CPU","EEVEE"}:
            raise
        # A Python exception is recoverable. Driver or process crashes require a CPU restart.
        device["warnings"].append(path.name+": "+device["selected"]+" render failed, retrying on CPU")
        print("Cycles retry:",exc,file=sys.stderr)
        stage.cycles.device="CPU"
        device["selected"]="CPU"
        render()
    return device["selected"]


def union_fit(scene,poses,names,focus,views,margin,size):
    """Conservative object bounds. No image passes or whole meshes cached in this traversal."""
    bounds={name:[] for name in names}
    for pose in poses:
        restore=set_pose(scene,pose)
        try:
            graph=bpy.context.evaluated_depsgraph_get()
            for name in names:
                obj=scene.objects[name].evaluated_get(graph)
                corners=np.asarray(obj.bound_box,dtype=float)
                if corners.shape!=(8,3) or np.all(corners==-1.) or not np.isfinite(corners).all():
                    raise ValueError(name+": missing evaluated bounds for "+pose["id"])
                m=np.asarray(obj.matrix_world,dtype=float)
                bounds[name].append(corners@m[:3,:3].T+m[:3,3])
        finally:
            for key,old,_ in restore:
                key.value=old
            bpy.context.view_layer.update()
    points={name:(np.concatenate(values),) for name,values in bounds.items()}
    return fit(points,focus,views,margin,size)


def setup(cfg):
    stage=bpy.data.scenes.new("Ink review")
    res=stage.render
    res.resolution_x,res.resolution_y=cfg["size"]
    res.resolution_percentage=100
    res.pixel_aspect_x=res.pixel_aspect_y=1.
    res.use_border=False
    res.use_compositing=False
    res.use_sequencer=False
    res.image_settings.file_format="PNG"
    res.image_settings.color_mode="RGB"
    res.image_settings.color_depth="8"
    res.film_transparent=False
    stage.view_settings.view_transform="Standard"
    if cfg.get("engine","cycles")=="cycles":
        res.engine="CYCLES"
        stage.cycles.device="CPU"
        stage.cycles.samples=cfg["samples"]
        stage.cycles.use_denoising=False
    elif cfg["engine"]=="eevee":
        for mode in ("BLENDER_EEVEE_NEXT","BLENDER_EEVEE"):
            try:
                res.engine=mode
                break
            except TypeError:
                continue
        else:
            raise ValueError("EEVEE is unavailable in this Blender build")
    else:
        raise ValueError("engine must be cycles or eevee")
    stage.world=bpy.data.worlds.new("Ink ambient")
    stage.world.use_nodes=True
    bg=next(n for n in stage.world.node_tree.nodes if n.type=="BACKGROUND")
    bg.inputs["Color"].default_value=(.76,.82,.87,1.)
    bg.inputs["Strength"].default_value=.82
    light(stage,"Ink key",(-.45,-.8,.95),1.3)
    light(stage,"Ink fill",(.75,-.3,.4),.4)
    data=bpy.data.cameras.new("Ink observer")
    data.type="ORTHO"
    data.sensor_fit="HORIZONTAL"
    obj=bpy.data.objects.new("Ink observer",data)
    stage.collection.objects.link(obj)
    stage.camera=obj
    return stage


def position(stage,s,fit,size):
    cam=stage.camera
    r=fit["radius"]
    if r<=0 or not all(map(math.isfinite,[r,fit["diameter"],*fit["centre"]])):
        raise ValueError("Invalid saved camera fit")
    rot=orientation(s)
    cam.matrix_world=Matrix.Translation(Vector(fit["centre"])+rot.col[2].copy()*(3*r))@rot.to_4x4()
    cam.data.ortho_scale=fit["diameter"]
    cam.data.clip_start=max(1.e-5,.25*r)
    cam.data.clip_end=6*r
    with bpy.context.temp_override(scene=stage,view_layer=stage.view_layers[0]):
        stage.view_layers[0].update()
        deps=bpy.context.evaluated_depsgraph_get()
        obj=cam.evaluated_get(deps)
        view=obj.matrix_world.normalized().inverted()
        projection=obj.calc_matrix_camera(deps,x=size[0],y=size[1])
        clip=projection@view
    if abs(fit["diameter"]*projection[0][0]-2)>1.e-4:
        raise ValueError("Unexpected camera fit. Check horizontal sensor fit and scene scale.")
    return np.array(clip,dtype=float),np.array(view,dtype=float)


def set_pose(scene,pose):
    scene.frame_set(pose["frame"])
    restore=[]
    for name,values in pose.get("keys",{}).items():
        keys=scene.objects[name].data.shape_keys
        if not keys or not keys.use_relative:
            raise ValueError(name+": expected relative shape keys")
        for label,value in values.items():
            key=keys.key_blocks[label]
            if key==keys.reference_key or key.mute or not key.slider_min<=value<=key.slider_max:
                raise ValueError(label+": inactive or out of range")
            restore.append((key,key.value,value))
            key.value=value
    bpy.context.view_layer.update()
    if any(abs(key.value-value)>1.e-5 for key,_,value in restore):
        raise ValueError("Driven or shared key did not reach the requested value")
    return restore


def snapshot(scene,stage,names,assigned,slots):
    graph=bpy.context.evaluated_depsgraph_get()
    copies=[]
    parts={}
    for name in names:
        original=scene.objects[name]
        if not original.visible_get() or original.hide_render:
            raise ValueError(name+": object hidden at this pose")
        obj=original.evaluated_get(graph)
        mesh=bpy.data.meshes.new_from_object(obj,preserve_all_data_layers=True,depsgraph=graph)
        if mesh is None or not len(mesh.polygons):
            raise ValueError(name+": no evaluated faces")
        for i,slot in enumerate(obj.material_slots):
            if i<len(mesh.materials) and slot.link=="OBJECT":
                mesh.materials[i]=slot.material
        tmp=bpy.data.objects.new("Ink snapshot",mesh)
        stage.collection.objects.link(tmp)
        tmp.matrix_world=obj.matrix_world.copy()
        copies.append(tmp)
        table={int(i):k for i,k in slots.get(name,{}).items()}
        if any(i<0 or i>=len(mesh.materials) for i in table):
            raise ValueError(name+": check material slot indices")
        if not np.allclose(np.array(tmp.matrix_world),np.array(obj.matrix_world),rtol=1.e-6,atol=1.e-7):
            raise ValueError(name+": snapshot transform differs from evaluated surface")
        parts[name]=geometry(mesh,obj.matrix_world,assigned[name],table)
    return parts,copies



def assign(cfg,names):
    slots=cfg.get("slots",{})
    if not set(slots)<=set(names):
        raise ValueError("Select objects before assigning per-slot IDs")
    used=[i for table in slots.values() for i in table.values()]
    ids=cfg.setdefault("ids",{})
    if not set(ids)<=set(names):
        raise ValueError("Object ID refers to missing geometry")
    used.extend(ids.values())
    if any(type(i) is not int or not 1<=i<=65535 for i in used) or len(set(used))!=len(used):
        raise ValueError("Require separate positive object and slot IDs, up to 65535")
    if len(names)-len(ids)>65535-len(used):
        raise ValueError("No free labels for added objects. Review the ID table.")
    available=iter(sorted(set(range(1,65536))-set(used)))
    for name in names:
        if name not in ids:
            ids[name]=next(available)
    return ids,slots


def review(source,scene,catalog,args):
    root=args.out.resolve()
    root.mkdir(exist_ok=False,parents=True)
    if args.inventory:
        save(root/"inventory.json",catalog)
        return
    baseline=read(args.match) if args.match else None
    if baseline and (baseline.get("schema")!="ink-rig-1" or
                     digest([baseline["settings"],baseline["fit"]])!=baseline.get("rig_hash")):
        raise ValueError("Check saved rig and settings")
    cfg=(baseline["settings"] if baseline else (read(args.settings) if args.settings else {}))
    shots=cfg.setdefault("views",DEFAULT_VIEWS)
    poses=cfg.setdefault("poses",[{"id":"current","frame":scene.frame_current}])
    size=cfg.setdefault("size",[1024,1280])
    samples=cfg.setdefault("samples",12)
    cfg.setdefault("margin",.075)
    cfg.setdefault("engine","cycles")
    if baseline and args.framing:
        raise ValueError("--match always keeps the saved framing")
    cfg.setdefault("framing","all" if len(poses)>1 else "first")
    cfg.setdefault("device","auto")
    if args.framing:
        cfg["framing"]=args.framing
    if args.device:
        cfg["device"]=args.device
    if cfg["framing"] not in ("all","first"):
        raise ValueError("framing must be all or first")
    if (len(size)!=2 or not all(type(n) is int and 64<=n<=8192 for n in size)
            or size[0]*size[1]>16777216 or type(samples) is not int or not 1<=samples<=4096):
        raise ValueError("Check output size or sample count")
    if not shots or not poses:
        raise ValueError("Supply views and poses")
    for p in poses:
        if type(p.get("frame")) is not int:
            raise ValueError("Each pose requires an integer frame")
    codes=[p["id"]+"-"+s["id"] for p in poses for s in shots]
    if (not all(ID.fullmatch(k) and not k.endswith(".") for k in codes)
            or len(set(k.casefold() for k in codes))!=len(codes)):
        raise ValueError("Use short unique codes for poses and views")
    scene.frame_set(poses[0]["frame"])
    catalog=inventory(scene)
    names,focus,delta=selected(cfg,catalog,baseline,args.scope)
    ids,slots=assign(cfg,names)
    stage=setup(cfg)
    device=(select_device(stage,cfg["device"]) if cfg["engine"]=="cycles" else
            {"requested":"eevee","selected":"EEVEE","warnings":[]})
    print("Capture backend",device)
    locked=baseline["fit"] if baseline else None
    if not locked and cfg["framing"]=="all":
        locked=union_fit(scene,poses,names,focus,shots,cfg["margin"],size)
    rows=[]
    model_sha=hashed(source)
    catalog["model_sha256"]=model_sha
    save(root/"inventory.json",catalog)
    for pose in poses:
        restore=set_pose(scene,pose)
        stage.frame_set(pose["frame"])
        visible=sorted(o.name for o in bpy.context.view_layer.objects
                       if o.type in TYPES and o.visible_get() and not o.hide_render)
        if visible!=cfg["known_visible"]:
            raise ValueError(pose["id"]+": visibility changes across poses. Split the captures: "+
                             repr(sorted(set(visible)^set(cfg["known_visible"]))))
        parts,copies=snapshot(scene,stage,names,ids,slots)
        scope=dict(mode=cfg["selection"],ids=ids,slots=slots,delta=delta,
                   geometry={name:fingerprint(part[0],part[1]) for name,part in parts.items()})
        if locked is None:
            locked=fit(parts,focus,shots,cfg["margin"],size)
        live_labels=sorted({int(k) for geo in parts.values() for k in np.unique(geo[5])})
        for s in shots:
            stem=pose["id"]+"-"+s["id"]
            clip,view=position(stage,s,locked,size)
            if baseline:
                saved=baseline["matrices"][stem]
                if not compatible(clip.tolist(),saved):
                    raise ValueError(stem+": camera could not be reproduced")
            raster=Raster(size,clip,view)
            clipped=[]
            for name,part in parts.items():
                raster.draw(part)
                if name in focus or name in delta["added"]:
                    coords=part[0]@clip[:3,:3].T+clip[:3,3]
                    if np.abs(coords).max()>1.0001:
                        clipped.append(name)
            obj=raster.save(root,stem)
            row=dict(id=stem,group=pose["id"],pose=pose.get("pose",pose["id"]),frame=pose["frame"],
                     angle=s["angle"],pitch=s.get("pitch",0.),size=size,projection="ORTHO",
                     camera="Ink."+s["id"],clip_from_world=clip.tolist(),clipped=clipped,
                     pose_controls=pose.get("keys",{}),model_sha256=model_sha,mask_ids=live_labels,
                     image=stem+".png",mask=stem+"-mask.png",labels=stem+"-labels.png",
                     wire=stem+"-wire.png",clay=stem+"-clay.png")
            row["scope"]=scope
            row["capture_hash"]=stamp(row)
            if clipped:
                print(stem,"Outside fixed framing",clipped)
            if cfg.get("runs",True):
                row["runs"]=stem+"-runs.json"
                save(root/row["runs"],dict(width=size[0],height=size[1],frame=pose["frame"],
                    clip_from_world=clip.tolist(),ids=ids,scope=scope,size=size,capture_hash=row["capture_hash"],rows=encode(obj),pose_controls=pose.get("keys",{}),
                    model_sha256=model_sha,source_type=source.suffix.lower()),compact=True)
            actual=color_pass(stage,root/row["image"],device)
            row["render"]={"engine":cfg["engine"],"device":actual,
                           "samples":samples if cfg["engine"]=="cycles" else None}
            row["sha256"]={k:hashed(root/row[k]) for k in ("image","mask","labels","clay","wire")}
            if row.get("runs"):
                row["sha256"]["runs"]=hashed(root/row["runs"])
            rows.append(row)
        for tmp in copies:
            mesh=tmp.data
            bpy.data.objects.remove(tmp,do_unlink=True)
            bpy.data.meshes.remove(mesh)
        for key,old,_ in restore:
            key.value=old
        del parts
    save(root/"rig.json",dict(schema="ink-rig-1",settings=cfg,fit=locked,rig_hash=digest([cfg,locked]),
                             matrices={v["id"]:v["clip_from_world"]for v in rows}))
    save(root/"job.json",dict(revision=args.revision or root.name,views=rows,backend=device))
    if device["warnings"]:
        print("Capture notes",device["warnings"])
    if source!=source.resolve() or hashed(source)!=model_sha:
        raise RuntimeError("Source changed during capture. Repeat in a new folder.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--scope",choices=("auto","fixed"))
    parser.add_argument("--revision")
    parser.add_argument("--device",choices=DEVICES)
    parser.add_argument("--framing",choices=("first","all"))
    options=parser.add_mutually_exclusive_group()
    options.add_argument("--settings",type=Path)
    options.add_argument("--match",type=Path)
    options.add_argument("--inventory",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    src=args.model.resolve()
    original=opened(src)
    review(src,original,inventory(original),args)
