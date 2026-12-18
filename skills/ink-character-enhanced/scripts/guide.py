"""Read project marks and reports locally. Decide the next small action, retain full evidence."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from camera_match import compatible, valid_clip
from landmarks import solve
from response import compare as compare_response

DEFAULTS = {"min_span_px": 16.0, "inlier": .035, "point": .045,
            "regression": .012, "cards": 4, "separation_deg": 14}
ID = re.compile(r"^[\w.-]{1,72}$")


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                             separators=(",", ":")).encode()).hexdigest()


def capture_digest(row):
    # Browser JSON round trips turn 1.0 into 1, and -0.0 into 0.
    def normalize(v):
        if type(v) is float and v.is_integer():
            return int(v)
        if isinstance(v,list):
            return [normalize(x) for x in v]
        if isinstance(v,dict):
            return {k:normalize(x) for k,x in v.items()}
        return v
    return digest(normalize([row.get(k) for k in ("scope","model_sha256","frame","pose_controls",
                                                    "clip_from_world","size")]))


def hashed(path):
    h = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def local(folder, file):
    path = (folder/file).resolve()
    if not path.is_relative_to(folder) or not path.is_file():
        raise ValueError("Inputs must be local regular files under the job directory")
    return path


def signature(view, policy, ref_sha):
    # Do not compare observations taken with a different reference or camera.
    spec = {k:view.get(k) for k in ("group","pose","time","camera","angle","pitch","lens",
             "size","reference_size","mirror","scale_pair","frame","reference","projection","source","clip_from_world","pose_controls","render")}
    spec["reference_sha"] = ref_sha
    spec["labels"] = {k:[m["role"],m.get("ref"),m.get("confidence",1.)]
                      for k,m in view.get("marks",{}).items()}
    spec["units"] = [policy[k] for k in ("min_span_px","inlier","point")]
    return digest(spec)


def add(items, rank, code, shot, message, detail=None, region=None):
    row = dict(priority=rank, code=code, id=shot["id"], group=shot.get("group", shot["id"]),
               angle=shot.get("angle"), pitch=shot.get("pitch"), action=message)
    if detail is not None:
        row["detail"]=detail
    if region is not None:
        row["focus"]=region
    items.append(row)


def ingest_reports(job, folder, views, events, automated=None):
    refs = {}
    entries = [(role,path) for role,path in job.get("reports",{}).items()]
    if automated is not None:
        if "review" in job.get("reports",{}):
            raise ValueError("Choose inline scan or an existing review, not both")
        entries.append(("review",None))
    for role,path in entries:
        if path is not None:
            source=local(folder,path)
            refs[role]=hashed(source)
            report=read(source)
        else:
            report=automated
        if role=="review":
            for sample in report["shots"]:
                v = views[sample["id"]]
                for side in ("left","right"):
                    edge = sample.get("contour",{}).get(side)
                    if not edge:
                        continue
                    size = [sample["contour"]["width"],sample["contour"]["height"]]
                    if size != v.get("size"):
                        add(events, 0, "scale", v, "分色图与成图尺寸不一致，重新导出同机位。")
                    elif edge.get("review"):
                        peak = edge["peak"]
                        add(events, 3, "hair", v, "查看轮廓转折、相邻截面法向及贴脸线。",
                            {"side":side,"bend":peak["bend"]}, [peak["x"],peak["y"]])
            for sweep in report.get("sweeps", []):
                for r in sweep["returned"]:
                    add(events, 1, "iris", views[r["id"]], "远眼重现，查看前后转角、眼睑与鼻梁遮挡。", r)
            for key,(values,box) in report.get("lights",{}).items():
                view=views[key]
                gap=values["image"]["difference"]
                spec=view.get("scan",{})
                threshold=spec.get("light_limit",8)
                channel=spec.get("channel_limit",threshold)
                if not all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in (threshold,channel)):
                    raise ValueError("Use non-negative channel and light thresholds")
                if "flat" not in values:
                    add(events,3,"flat_missing",view,"缺少可信的同机位无光照底色。仅报告成图差别，暂不判断材质或光源。")
                if gap is None:
                    add(events,2,"light_hidden",view,"有一个区域不可见，换可比较的机位。")
                elif (gap>threshold or (values["image"].get("max_channel") or 0)>channel or
                      (values.get("flat",{}).get("max_channel") or 0)>channel):
                    base=values.get("flat",{}).get("max_channel")
                    action=("基础色各通道接近，先查朝向、轮廓光和接触阴影。" if base is not None and base<=2
                            else "检查无光照输出、区域范围、色彩空间和材质通道。")
                    at=[(box[0]+box[2])/2,(box[1]+box[3])/2] if box else None
                    add(events,3,"light",view,action,values,at)
        elif role=="mesh":
            frames=defaultdict(list)
            for v in views.values():
                if "frame" in v:
                    frames[v["frame"]].append(v)
            # check.py uses one active camera. Never assign its projected rectangle to a second view.
            frame_camera = job.get("mesh_views", {})
            for frame in report["frames"]:
                f=frame["frame"]
                camera_id=frame_camera.get(str(f))
                if camera_id and (camera_id not in views or views[camera_id].get("frame") != f):
                    raise ValueError("mesh_views must identify the same frame")
                if camera_id and frame.get("projection"):
                    observed=views[camera_id]
                    if (not observed.get("capture_hash") or frame.get("capture_hash")!=observed["capture_hash"] or
                            not compatible(frame["projection"],observed.get("clip_from_world")) or
                            frame.get("mask_sha256")!=hashed(local(folder,observed["runs"]))):
                        raise ValueError("Link the matching mask and camera in mesh_views")
                common = views[camera_id] if camera_id else (
                    frames[f][0] if len(frames[f])==1 else {"id":"frame-"+str(f),"group":"geometry"})
                for pair in frame["checks"]:
                    region=[pair["a"],pair["b"]]
                    if pair["pairs"]==0 or any(sorted(v)==sorted(region) for v in job.get("attachments",[])):
                        continue
                    visible = pair.get("visible")
                    if visible and visible["review"]:
                        box = visible["box"]
                        at=[(box[0]+box[2])*.5,(box[1]+box[3])*.5] if camera_id else None
                        depth=visible.get("depth") or {}
                        surface=depth.get("state")=="surface"
                        add(events, 1 if surface else 2, "crossing" if surface else "depth_unknown", common,
                            "交线与首个表面深度相符。复核原色、层序和截面。" if surface else
                            "邻域有两种分色，交线是否可见仍待核实。看遮挡与反方向。",{"pair":region,"depth":depth},at)
                    else:
                        hidden=((visible or {}).get("depth") or {}).get("state")=="obscured"
                        add(events, 4 if hidden else 3,"behind" if hidden else "pair", common,
                            "当前候选采样都在前景之后。更换视角确认。" if hidden else
                            "几何命中，区分相切、内埋和实际露出。",region)
                for item in frame.get("contacts",[]):
                    for region in item["regions"]:
                        if region["status"] in ("near","away","unknown"):
                            add(events,2,"support",common,"复查承托面和相邻排。最近距离不代表穿入深度或整片贴合。",
                                {"object":item["object"],"group":region["group"],"state":region["status"],
                                 "mm":region.get("min_mm"),"support":region.get("support")})
                if "second_mm" in job:
                    for lock, sample in frame["motion"].items():
                        if sample and sample["second_mm"] > job["second_mm"]:
                            add(events, 2, "jump", common, "核对支点坐标、接触开关与相邻帧。", [lock,sample["vertex"],sample["second_mm"]])
        elif role=="topology":
            for group in report["objects"]:
                for warning in group["issues"]:
                    add(events, 2, "topology", {"id":group["object"],"group":"topology"},
                        "检查控制网环线、异常面与修改器后的差异。", warning)
        else:
            raise ValueError("Unknown report "+role)
    return refs


def shortlist(events, policy):
    chosen = []
    def priority(e):
        d=e.get("detail")
        size=(d.get("error",0)*d.get("confidence",1) if isinstance(d,dict) else 0)
        return e["priority"],-size,e["group"],e["code"],e["id"]
    def close(a,b):
        if a["group"]!=b["group"] or a["code"]!=b["code"]:
            return False
        if a["code"]=="marked":
            return a["id"]==b["id"] and a["focus"]==b["focus"]
        if a["id"]==b["id"]:
            return True
        if a["angle"] is None or b["angle"] is None:
            return False
        gap=abs((a["angle"]-b["angle"]+180)%360-180)
        return gap<policy["separation_deg"] and a["pitch"]==b["pitch"]
    for event in sorted(events, key=priority):
        if not any(close(event,prev) for prev in chosen):
            chosen.append(event)
        if len(chosen)>=policy["cards"]:
            break
    return chosen


def reference_ok(view, events):
    source=view.get("source")
    if source is None:
        add(events,0,"reference",view,"先确认参考图来源及用途，再启用定位点。")
        return False
    if not isinstance(source,dict) or source.get("kind") not in {"provided","generated","unknown"}:
        raise ValueError("Use source.kind provided, generated or unknown")
    use=source.get("use","pending")
    if use not in {"shape","pose","pending","reject"}:
        raise ValueError("Use source.use shape, pose, pending or reject")
    if use!="shape" or source["kind"]=="unknown":
        add(events,0,"reference",view,"该图未获准用于定形。剥离动作参考，按图号确认其余用途。",source)
        return False
    if source["kind"]=="generated" and not (view.get("reference") and view.get("sha256",{}).get("reference")
            and source.get("approved_sha256")==view["sha256"]["reference"]):
        add(events,0,"reference",view,"补图缺少原文件或确认时的摘要，请核对同一张图。")
        return False
    return True


def read_responses(job,views,rows,events,policy):
    checks=[]
    seen=set()
    hashes={r["id"]:r["image_hash"] for r in rows}
    for spec in job.get("responses",[]):
        key=spec["id"]
        if not ID.fullmatch(key) or key in seen or not {spec["rest"],spec["active"]}<=views.keys():
            raise ValueError("Use distinct response IDs and existing view IDs")
        seen.add(key)
        item=compare_response(spec,views,hashes,policy["min_span_px"])
        checks.append(item)
        target=views[spec["active"]]
        if item["status"]=="unknown":
            add(events,0,"unreadable",target,"核对表情对照的视角、动作、遮挡与帧号。",item)
        elif item["status"]=="inspect":
            add(events,1,"response",target,"回看表情起止帧。先查眼睑、嘴角或视线绑定，再考虑改形。",item,item["centre"])
    return checks


def verify_report(previous):
    if not previous:
        return None
    if previous.get("schema")!="ink-review-2":
        raise ValueError("Expected an Ink review")
    if previous.get("report_hash")!=digest({k:v for k,v in previous.items() if k!="report_hash"}):
        raise ValueError("Use an intact report from this version. Refresh older reports from the approved job.")
    if previous.get("decision")=="hold":
        # Held attempts are never measurements. Use the last evaluated input once, without recursion.
        return previous.get("resume")
    return previous


def seal(report):
    report["report_hash"]=digest(report)
    return report


def checkpoint(report):
    if not report:
        return None
    fields=("revision","views","views_hash","decision","method","hypothesis",
            "focus","stall_count","failed","failed_hash","intent","intent_hash","input_hash")
    return {k:report[k] for k in fields if k in report}


def process(job,folder,previous=None):
    if job.get("mode")=="measure":
        raise ValueError("Single-view measurements are for draft.py. Use paired annotation for review.")
    policy={**DEFAULTS,**job.get("policy",{})}
    if set(policy)!=set(DEFAULTS) or not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in policy.values()):
        raise ValueError("Use known, positive policy values")
    if type(policy["cards"]) is not int or not 1<=policy["cards"]<=12:
        raise ValueError("cards must be 1..12")
    if not isinstance(job.get("revision"),str) or not job["revision"].strip() or not job.get("views"):
        raise ValueError("Provide revision and views")
    prior_notes=(previous or {}).get("intent",{})
    prev_revision=(previous or {}).get("revision")
    previous=verify_report(previous)
    if job["revision"] in {prev_revision,(previous or {}).get("revision")}:
        raise ValueError("Use a new revision name")
    old={s["id"]:s for s in previous["views"]} if previous else {}
    if previous and previous.get("views_hash")!=digest(previous["views"]):
        raise ValueError("Comparison report has been changed")
    method=job.get("method")
    focus=job.get("focus")
    intent=job.get("intent",prior_notes)
    if (not isinstance(intent,dict) or set(intent)-{"goal","preserve","unknown","pending"}
            or any(not isinstance(v,str) or len(v)>300 or "\n" in v or "\r" in v for v in intent.values())):
        raise ValueError("Use short project notes: goal, preserve, unknown, pending")
    failures=list((previous or {}).get("failed",[]))
    if previous and previous.get("failed_hash")!=digest(failures):
        raise ValueError("Use an unmodified prior failure log")
    rows,views,events=[],{},[]
    def hold(stage):
        # No guessed fit, ranking, candidate loss or change to the protected baseline.
        issues=[e for e in events if e["code"]!="regression" and e["priority"]<=2]
        inventory=[{k:v for k,v in row.items() if k not in {"fit","guard","guard_revision","basis","protect"}}
                   for row in rows]
        return seal(dict(schema="ink-review-2",revision=job["revision"],policy=policy,decision="hold",
                 stage=stage,resume=checkpoint(previous),failed=failures,failed_hash=digest(failures),
                 method=method,focus=focus,stall_count=0,responses=[],intent=intent,intent_hash=digest(intent),
                 source_hash=digest(job),input_hash=None,reports={},scan=None,views=inventory,
                 views_hash=digest(inventory),events=issues,shortlist=shortlist(issues,policy)))

    # 1. Inventory every input before measuring any view.
    for view in job["views"]:
        key=view["id"]
        if not ID.fullmatch(key) or key in views or key in {".",".."}:
            raise ValueError("Use unique, short shot IDs")
        views[key]=view
        for field in ("angle","pitch","time","lens"):
            if field in view and (type(view[field]) not in (float,int) or not math.isfinite(view[field])):
                raise ValueError(key+": invalid "+field)
        if any(not isinstance(view.get(k),list) or len(view[k])!=2 or
               any(type(n) is not int or n<=0 for n in view[k])
               for k in (["size","reference_size"] if view.get("marks") else ["size"])):
            raise ValueError(key+": specify positive image dimensions")
        if "clip_from_world" in view and not valid_clip(view["clip_from_world"]):
            add(events,0,"matrix",view,"缺少有效的投影矩阵。")
        if view.get("marks"):
            reference_ok(view,events)
            if view.get("camera") and not view.get("pose"):
                add(events,0,"pose",view,"补充拍摄姿势。")
            unresolved=[name for name,m in view["marks"].items()
                        if m.get("binding",{}).get("status") in {"no_hit","ambiguous","behind"}]
            if unresolved:
                add(events,0,"visibility_unknown",view,"遮挡关系未确定，重新核对取点和拍摄范围。",unresolved)
            mismatches=[name for name,m in view["marks"].items()
                        if m.get("binding",{}).get("status")=="manual_mismatch"]
            if mismatches:
                add(events,0,"pin_mismatch",view,"点击位置与三维顶点不符，先核对点号和相机。",mismatches)
        scope=view.get("scope")
        if view.get("capture_hash") and not scope:
            add(events,0,"capture_state",view,"缺少拍摄范围，恢复原始机位表。")
        if scope:
            state=capture_digest(view)
            if state!=view.get("capture_hash"):
                add(events,0,"capture_state",view,"拍摄范围、帧或镜头记录已变动，请恢复原机位表。")
            delta=scope["delta"]
            if scope.get("mode")=="legacy":
                add(events,2,"legacy_scope",view,"旧机位选择方式未知，确认可见对象后再验收。")
            if delta["added"]:
                add(events,2,"new_objects",view,"新增对象已纳入，复看遮挡和分色标签。",delta["added"])
            if delta["excluded"] or delta["no_longer_visible"] or delta["hidden"]:
                add(events,2,"limited_scope",view,"结论仅覆盖参与拍摄的对象。核对排除和可见性变化。",delta)
        if view.get("clipped"):
            add(events,0,"crop",view,"目标超出画幅，重新固定两个版本的机位。",view["clipped"])
        hashes={}
        for kind in ("reference","image","wire","clay","labels","mask","flat","runs","marked"):
            if not view.get(kind):
                continue
            try:
                file=local(folder,view[kind])
                hashes[kind]=hashed(file)
            except (OSError,ValueError):
                add(events,0,"missing_input",view,"文件缺失或路径越界，修正输入。",kind)
                continue
            expected=view.get("sha256",{}).get(kind)
            if expected is not None and expected!=hashes[kind]:
                add(events,0,"stale",view,"文件与登记摘要不符，重新核对同一机位和图像版本。",kind)
        missing=set(view.get("sha256",{}))-set(hashes)
        if missing:
            add(events,0,"stale",view,"缺少登记过摘要的文件。",sorted(missing))
        if "markup" in view:
            note=view["markup"]
            if (note.get("original_sha256")!=hashes.get("image") or note.get("marked_sha256")!=hashes.get("marked")
                    or not hashes.get("marked") or note["size"]!=view["size"]):
                add(events,0,"stale",view,"圈画与原图不匹配，直接核对用户给的画面。")
            else:
                for region in note["groups"]:
                    add(events,1,"marked",view,"核对用户笔迹。区分问题范围与期望走线。",region,region["centre"])
        row={k:view[k] for k in ("id","group","size","camera","frame","angle","pitch","pose","time","lens",
             "projection","model_sha256","clip_from_world","pose_controls","clipped","source","render") if k in view}
        if scope:
            row["capture_members"]=sorted(scope["ids"])
        row.update(hashes=hashes,image_hash=hashes.get("image"),protect=bool(view.get("protect")))
        rows.append(row)
    for name,prior in old.items():
        if prior["protect"] and name not in views:
            add(events,0,"missing_guard",prior,"恢复缺失的保护机位，停止自动修改。")
    for role,path in job.get("reports",{}).items():
        try:
            source=local(folder,path)
            if role in job.get("report_sha256",{}) and job["report_sha256"][role]!=hashed(source):
                raise ValueError("Stale")
        except (OSError,ValueError):
            add(events,0,"report",rows[0],"核对外部检查报告和摘要。",role)
    if any(e["priority"]==0 for e in events):
        return hold("inputs")

    # 2. Match the original camera numerically, never by rounding to a grid.
    for row in rows:
        key=row["id"]
        view=views[key]
        prior=old.get(key)
        base=prior.get("guard",prior) if prior and prior.get("protect") else prior
        stamp=view
        if base and compatible(base.get("clip_from_world"),view.get("clip_from_world")):
            stamp={**view,"clip_from_world":base["clip_from_world"]}
            row["clip_from_world"]=base["clip_from_world"]
        row["basis"]=signature(stamp,policy,row["hashes"].get("reference"))
        if base and base["protect"]:
            row.update(protect=True,guard=base,guard_revision=prior.get("guard_revision",previous["revision"]))
        elif row["protect"]:
            row["guard_revision"]=job["revision"]
        if base and base.get("capture_members"):
            lost=set(base["capture_members"])-set(row.get("capture_members",[]))
            if lost:
                add(events,0,"lost_objects",view,"原来入镜的对象没有全部参加复拍。",sorted(lost))
        if base and base["basis"]!=row["basis"] and (base["protect"] or (focus or {}).get("view")==key):
            add(events,0,"setup",view,"版本之间的参考、机位或验收标记发生变化，请先恢复相同条件。")
    if any(e["priority"]==0 for e in events):
        return hold("camera")

    # 3. Independent validation points and observability precede regression decisions.
    for row in rows:
        view=views[row["id"]]
        if view.get("marks"):
            row["fit"]=solve(view,policy)
            fit=row["fit"]
            if fit["status"]!="measured":
                add(events,0,"anchors",view,"核对遮挡、离群标记、三个以上稳定点和独立验收点。",
                    fit.get("reason",fit.get("rejected")))
        if row["protect"] and sum(m["role"]=="check" for m in row.get("fit",{}).get("measurements",{}).values())<3:
            add(events,3,"sparse_guard",view,"保护只覆盖少数点。复看邻近轮廓、另一侧和未参与拟合的角度。")
        if row["protect"] and not any(p["role"]=="check" for p in row.get("fit",{}).get("measurements",{}).values()):
            add(events,0,"no_guard",view,"保护机位缺少独立验收点，请补标。")
        baseline=row.get("guard")
        if baseline:
            if baseline.get("image_hash") and not row.get("image_hash"):
                add(events,0,"no_image",view,"保护机位原有成图，本轮不能用点位代替。")
            before=baseline.get("fit",{})
            now=row.get("fit",{})
            if now.get("anchors")!=before.get("anchors"):
                add(events,0,"anchor_change",view,"定位集合发生变化。")
            lost=[k for k,m in before.get("measurements",{}).items()
                  if m["role"]=="check" and k not in now.get("measurements",{})]
            if lost:
                add(events,0,"missing",view,"原先的独立验收点不可见。",lost)
    if focus:
        active=next((r for r in rows if r["id"]==focus["view"]),None)
        target=focus["point"]
        value=(active or {}).get("fit",{}).get("measurements",{}).get(target)
        if value is None or value["role"]!="check":
            add(events,0,"invalid_focus",active or rows[0],"主验收点缺失或参与拟合。",target)
        elif active["id"] in old and active["fit"]["anchors"]!=old[active["id"]].get("fit",{}).get("anchors"):
            add(events,0,"anchor_change",active,"主验收点的定位集合发生变化。")
    if any(e["priority"]==0 for e in events):
        return hold("landmarks")
    response_checks=read_responses(job,views,rows,events,policy)
    if any(e["priority"]==0 for e in events):
        return hold("responses")
    automated=None
    try:
        if any(v.get("scan") for v in views.values()):
            from passes import extract
            automated=extract(job,folder,local)
        sources=ingest_reports(job,folder,views,events,automated)
    except (ValueError,KeyError,OSError) as exc:
        add(events,0,"analysis_input",rows[0],"检查报告、图片和机位之间的对应。",str(exc)[:150])
        return hold("reports")
    if (not any(r.get("fit") for r in rows) and not sources and not automated and not response_checks
            and not all(r["image_hash"] for r in rows)):
        add(events,0,"empty",rows[0],"提供图像、标记点或已有检查报告。")
    if any(e["priority"]==0 for e in events):
        return hold("reports")

    # 4. From this point on all comparisons have valid inputs.
    for row in rows:
        anchor=row.get("guard")
        if anchor:
            for name,prior in anchor["fit"]["measurements"].items():
                if prior["role"]!="check":
                    continue
                now=row["fit"]["measurements"][name]
                if now["error"]>prior["error"]+policy["regression"]:
                    add(events,0,"regression",row,"保护机位退步，返回认可版复查。",name,now["shot"])
        fit=row.get("fit",{})
        for mark in fit.get("problems",[]):
            add(events,4,"residual",row,"先核对姿势和轮廓，再看局部标记偏移。",
                {"point":mark["point"],"error":mark["error"],"confidence":mark["confidence"]},mark["shot"])
        if row["protect"] and not row["image_hash"]:
            add(events,1,"no_image",row,"保护机位只有点位，保留人工复核。")
    comparable=[{k:v for k,v in row.items() if k not in ("guard","guard_revision")} for row in rows]
    signature_now=digest({"shots":comparable,"reports":sources,"scan":automated,"policy":policy,"method":method,"focus":focus,"hypothesis":job.get("hypothesis"),
                          "responses":response_checks,"response_specs":job.get("responses"),
                          "attachments":job.get("attachments"), "motion":job.get("second_mm"),
                          "frames":job.get("mesh_views"),"markup":{k:v.get("markup") for k,v in views.items()},"scans":{k:v.get("scan") for k,v in views.items()}})
    same=bool(previous and previous["input_hash"]==signature_now)
    stall_count=0
    if (focus and previous and not same and previous.get("method")==method and method
            and previous.get("focus")==focus and previous.get("hypothesis")==job.get("hypothesis")):
        prior=old.get(active["id"],{})
        baseline=prior.get("fit",{}).get("measurements",{}).get(target)
        if (baseline and active["basis"]==prior.get("basis") and value["error"]>policy["point"]
                and value["error"]>=baseline["error"]-policy["regression"]*.25):
            stall_count=previous.get("stall_count",0)+1
            add(events,1,"stalled",active,"同一修法未改善独立验收点，改查表情、相机和遮挡。",target,value["shot"])
    if method and focus and not same:
        fingerprint=digest([method,focus,active["basis"],job.get("hypothesis")])
        regressed=any(e["code"]=="regression" for e in events)
        seen=next((e for e in failures if e["key"]==fingerprint),None)
        if seen and not stall_count and not regressed and value and value["error"]>policy["point"]:
            stall_count=1
            add(events,1,"repeat",active,"这套做法已失败。先查看旧记录，只有原因或约束改变才重试。",seen["revision"],value["shot"])
        if (stall_count or regressed) and not seen:
            failures.append(dict(key=fingerprint,revision=job["revision"],method=method,
                                 focus=focus,reason="regression" if regressed else "stalled"))
            failures=failures[-32:]
    summary=shortlist(events,policy)
    if any(e["code"]=="regression" for e in events):
        decision="revert"
    elif any(e["priority"]==0 for e in events):
        decision="hold"
    elif same:
        decision="unchanged"
    elif stall_count:
        decision="change_method"
    elif events:
        decision="inspect"
    else:
        decision="visual_review"
    return seal(dict(schema="ink-review-2",stage="evaluated",revision=job["revision"],policy=policy,decision=decision,
                failed=failures,failed_hash=digest(failures),hypothesis=job.get("hypothesis"),
                method=method,focus=focus,stall_count=stall_count,responses=response_checks,
                intent=intent,intent_hash=digest(intent),
                source_hash=digest(job),input_hash=signature_now,reports=sources,scan=automated,
                views=rows,views_hash=digest(rows),events=events,shortlist=summary))


def brief(result):
    verbs={"revert":"保护项变差，先退回认可版。","hold":"先补齐或纠正输入。",
           "change_method":"同一方法无改善，改查其他原因。",
           "unchanged":"数据与上轮相同，跳过重复修改。","inspect":"先复查下列区域。",
           "visual_review":"没有触发已配置的检查，仍需核对成图。"}
    lines=["# "+verbs[result["decision"]],"",f'{len(result["views"])} 个机位，{len(result["events"])} 条提示。']
    for label,key in (("目标","goal"),("保持","preserve"),("未知","unknown"),("待办","pending")):
        if result.get("intent",{}).get(key):
            lines.append("- "+label+"　"+result["intent"][key])
    if result["decision"]=="hold":
        previous=result.get("resume")
        lines.append("本轮不评价修改、不更新失败记录。"+("仍以 "+previous["revision"]+" 为最近有效版本。" if previous else "先建立可用基准。"))
    guards={v["guard_revision"] for v in result["views"] if v.get("guard_revision")}
    if guards:
        lines.append("保护基准　"+"、".join(sorted(guards)))
    if result["failed"]:
        lines.append("最近未奏效的处理　"+"、".join(str(f["method"])+" @ "+str(f["revision"]) for f in result["failed"][-3:]))
    if result.get("responses"):
        checks=result["responses"]
        count=sum(v["status"]=="observed" for v in checks)
        lines.append(f"表情方向与幅度达到所填条件 {count}/{len(checks)}，自然度请看成图。")
    for item in result["shortlist"]:
        detail=json.dumps(item.get("detail",""),ensure_ascii=False)[:130]
        lines.append(f'- {item["id"]} · {item["code"]}　{item["action"]} {detail}')
    if result["decision"] in {"revert","hold","change_method","unchanged"}:
        lines.append("\n暂停写入形态键。先修正输入，或恢复已认可的版本。")
    else:
        lines.append("\n复查同机位、相邻角和反方向，记录仍未确认的部分。")
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--previous",type=Path)
    parser.add_argument("--pictures",action="store_true")
    opts=parser.parse_args()
    folder=opts.job.resolve().parent
    job=read(opts.job)
    report=process(job,folder,read(opts.previous) if opts.previous else None)
    opts.out.mkdir(parents=True, exist_ok=False)
    (opts.out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    (opts.out/"next.md").write_text(brief(report),encoding="utf-8")
    if opts.pictures and report["decision"] not in {"unchanged","hold"}:
        from cards import write_cards
        write_cards(job,report,folder,opts.out,local)
    print(brief(report))
