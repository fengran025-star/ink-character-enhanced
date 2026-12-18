"""Read project marks and reports locally. Decide the next small action, retain full evidence."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re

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
             "size","reference_size","mirror","scale_pair","frame","reference","projection","source","clip_from_world","pose_controls")}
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


def registered(view, result, prior, events, policy):
    fit = result.get("fit", {})
    label = view["id"]
    protected = result["protect"] or bool(prior and prior["protect"])
    result["protect"] = protected
    if fit.get("status") == "blocked":
        add(events, 0, "anchors", view, "重选可见且分散的定位点，检查镜像与眼线。", fit["reason"])
    if fit.get("status") == "review":
        add(events, 2, "hold", view, "补第三个稳定点和独立验收点，复核被排除的标注。", fit["rejected"])
    if prior:
        same = result["basis"] == prior["basis"]
        if not same:
            add(events, 0 if protected else 2, "setup", view, "机位、参考或标注规则变化，重新取得可比画面。")
        elif protected:
            before = prior.get("fit", {}).get("measurements", {})
            now = fit.get("measurements", {})
            before_holds = {k:r for k,r in before.items() if r["role"]=="check"}
            if not before_holds:
                add(events, 0, "no_guard", view, "保护机位没有独立验收点，先人工核对。")
            if fit.get("anchors") != prior.get("fit", {}).get("anchors"):
                add(events, 0, "anchor_change", view, "定位点集合不同，不比较保护项。")
            else:
                for name, old in before_holds.items():
                    if name not in now:
                        add(events, 0, "missing", view, "原先可测的保护点已缺失，先检查遮挡。", name)
                    elif now[name]["error"] > old["error"]+policy["regression"]:
                        add(events, 0, "regression", view, "退回候选，检查受影响的已认可机位。", name,now[name]["shot"])
            if not prior.get("image_hash") or not result.get("image_hash"):
                add(events, 1, "no_image", view, "保护机位缺少可核对的图像文件，保留人工检查。")
    if fit.get("status") == "measured":
        for mark in fit["problems"]:
            add(events, 4, "residual", view, "先核对姿势和轮廓，再看局部标记偏移。",
                {"point":mark["point"],"error":mark["error"],"confidence":mark["confidence"]},mark["shot"])
    if protected and prior is None and not any(t["role"]=="check" for t in fit.get("measurements",{}).values()):
        add(events, 1, "no_guard", view, "给保护机位补充定位和独立验收点。")
    return label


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
                    if (frame["projection"]!=observed.get("clip_from_world") or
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


def process(job, folder, previous=None):
    policy={**DEFAULTS,**job.get("policy",{})}
    if set(policy)!=set(DEFAULTS) or not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in policy.values()):
        raise ValueError("Use known, positive policy values")
    if type(policy["cards"]) is not int or not 1<=policy["cards"]<=12:
        raise ValueError("cards must be 1..12")
    if not isinstance(job.get("revision"),str) or not job["revision"].strip() or not job.get("views"):
        raise ValueError("Provide revision and views")
    if previous and (previous.get("schema")!="ink-review-1" or previous["revision"]==job["revision"]):
        raise ValueError("Use a prior ink-review-1 report with another revision")
    old={s["id"]:s for s in previous["views"]} if previous else {}
    if previous and previous.get("views_hash")!=digest(previous["views"]):
        raise ValueError("Comparison report has been changed")
    absent=(previous or {}).get("absent",{})
    if previous and previous.get("absent_hash")!=digest(absent):
        raise ValueError("Use the intact list of absent protected views")
    old.update(absent)
    missing_guards={}
    rows, views, events=[],{},[]
    for view in job["views"]:
        key=view["id"]
        if not ID.fullmatch(key) or key in views:
            raise ValueError("Use unique, short shot IDs")
        if key in {".",".."}:
            raise ValueError("Invalid shot ID")
        views[key]=view
        for field in ("angle","pitch","time","lens"):
            if field in view and (type(view[field]) not in (float,int) or not math.isfinite(view[field])):
                raise ValueError(key+": invalid "+field)
        if any(not isinstance(view.get(k),list) or len(view[k])!=2 or
               any(type(n) is not int or n<=0 for n in view[k])
               for k in (["size","reference_size"] if view.get("marks") else ["size"])):
            raise ValueError(key+": specify positive image dimensions")
        if view.get("marks") and view.get("camera") and not view.get("pose"):
            raise ValueError("Record the pose of a calibrated view")
        if view.get("marks"):
            mismatches=[name for name,m in view["marks"].items()
                        if m.get("binding",{}).get("status")=="manual_mismatch"]
            if mismatches:
                add(events,0,"pin_mismatch",view,"点击位置与三维顶点不符，先核对点号和相机。",mismatches)
        if view.get("clipped"):
            add(events,0,"crop",view,"目标超出取景范围，检查轮廓并重新固定两个版本的机位。",view["clipped"])
        hashes={}
        for kind in ("reference","image","wire","clay","labels","mask","flat","runs","marked"):
            if view.get(kind):
                file=local(folder,view[kind])
                hashes[kind]=hashed(file)
                if kind in view.get("sha256",{}) and view["sha256"][kind]!=hashes[kind]:
                    add(events,0,"stale",view,"截图与标注摘要不一致，重新确认图片版本。",kind)
        if "markup" in view:
            note=view["markup"]
            if (note.get("original_sha256")!=hashes.get("image") or note.get("marked_sha256")!=hashes.get("marked")
                    or not hashes.get("marked") or note["size"]!=view["size"]):
                add(events,0,"stale",view,"圈画与原图不匹配，直接核对用户给的画面。")
            else:
                for region in note["groups"]:
                    add(events,1,"marked",view,"核对用户笔迹。判定是标问题范围还是描期望走线，按依赖处理。",region,region["centre"])
        missing=set(view.get("sha256",{}))-set(hashes)
        if missing:
            add(events,0,"stale",view,"缺少登记过摘要的图片。",sorted(missing))
        row = {k:view[k] for k in ("id","group","size","camera","frame","angle","pitch","pose","time","lens","projection","model_sha256","clip_from_world","pose_controls","clipped") if k in view}
        row.update(hashes=hashes,image_hash=hashes.get("image"),protect=bool(view.get("protect")),
                   basis=signature(view,policy,hashes.get("reference")))
        if view.get("marks") and reference_ok(view,events):
            row["fit"]=solve(view,policy)
        if view.get("source"):
            row["source"]=view["source"]
        prior=old.get(key)
        # A chain of small degradations must still be compared with the accepted view.
        baseline=(prior.get("guard",prior) if prior and prior.get("protect") else None)
        if baseline and baseline["protect"]:
            row["guard"]=baseline
            row["guard_revision"]=prior.get("guard_revision",previous["revision"])
        elif row["protect"]:
            row["guard_revision"]=job["revision"]
        registered(view,row,baseline or (None if row["protect"] else prior),events,policy)
        rows.append(row)
    for name,prior in old.items():
        if prior["protect"] and name not in views:
            missing_guards[name]=prior
            add(events,0,"missing_guard",prior,"恢复缺失的保护机位，停止自动修改。")
    automated=None
    if any(v.get("scan") for v in views.values()):
        from passes import extract
        automated=extract(job,folder,local)
    sources=ingest_reports(job,folder,views,events,automated)
    response_checks=read_responses(job,views,rows,events,policy)
    if not any(r.get("fit") for r in rows) and not sources and not automated and not response_checks and not events:
        if not all(r["image_hash"] for r in rows):
            add(events,0,"empty",rows[0],"提供图像、标记点或已有检查报告。")
    method=job.get("method")
    focus=job.get("focus")
    intent=job.get("intent",(previous or {}).get("intent",{}))
    if (not isinstance(intent,dict) or set(intent)-{"goal","preserve","unknown","pending"}
            or any(not isinstance(v,str) or len(v)>300 or "\n" in v or "\r" in v for v in intent.values())):
        raise ValueError("Use short project notes: goal, preserve, unknown, pending")
    if previous and previous.get("intent_hash")!=digest(previous.get("intent",{})):
        raise ValueError("Use the original notes from the previous report")
    comparable=[{k:v for k,v in row.items() if k not in ("guard","guard_revision")} for row in rows]
    signature_now=digest({"shots":comparable,"reports":sources,"scan":automated,"policy":policy,"method":method,"focus":focus,"hypothesis":job.get("hypothesis"),
                          "responses":response_checks,"response_specs":job.get("responses"),
                          "attachments":job.get("attachments"), "motion":job.get("second_mm"),
                          "frames":job.get("mesh_views"),"markup":{k:v.get("markup") for k,v in views.items()},"scans":{k:v.get("scan") for k,v in views.items()}})
    same=bool(previous and previous["input_hash"]==signature_now)
    stall_count=0
    if focus:
        active={r["id"]:r for r in rows}.get(focus["view"])
        if active is None:
            raise ValueError("Unknown focus view")
        target=focus["point"]
        value=active.get("fit",{}).get("measurements",{}).get(target)
        if value is None or value["role"]!="check":
            add(events,0,"invalid_focus",active,"主验收点不可见或参与了拟合，补独立观察。",target)
        elif previous and not same and previous.get("method")==method and method and previous.get("focus")==focus:
            prior=old.get(active["id"],{})
            baseline=prior.get("fit",{}).get("measurements",{}).get(target)
            if (baseline and active["basis"]==prior.get("basis")
                and active["fit"].get("anchors")==prior["fit"].get("anchors")
                and value["error"]>policy["point"] and
                value["error"]>=baseline["error"]-policy["regression"]*.25):
                stall_count=previous.get("stall_count",0)+1
                add(events,1,"stalled",active,"相同方法没有改善主验收点，保留当前版本，改查相机、表情或遮挡层。",target,value["shot"])
    # Preserve a short record across A -> B -> A, without sending the full history back to the model.
    failures=list((previous or {}).get("failed",[]))
    if previous and previous.get("failed_hash")!=digest(failures):
        raise ValueError("Use an unmodified prior failure log")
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
    return dict(schema="ink-review-1",revision=job["revision"],policy=policy,decision=decision,
                failed=failures,failed_hash=digest(failures),absent=missing_guards,absent_hash=digest(missing_guards),
                method=method,focus=focus,stall_count=stall_count,responses=response_checks,
                intent=intent,intent_hash=digest(intent),
                source_hash=digest(job),input_hash=signature_now,reports=sources,scan=automated,
                views=rows,views_hash=digest(rows),events=events,shortlist=summary)


def brief(result):
    verbs={"revert":"保护项变差，先退回认可版。","hold":"先补齐或纠正输入。",
           "change_method":"同一方法无改善，改查其他原因。",
           "unchanged":"数据与上轮相同，跳过重复修改。","inspect":"先复查下列区域。",
           "visual_review":"没有触发已配置的检查，仍需核对成图。"}
    lines=["# "+verbs[result["decision"]],"",f'{len(result["views"])} 个机位，{len(result["events"])} 条提示。']
    for label,key in (("目标","goal"),("保持","preserve"),("未知","unknown"),("待办","pending")):
        if result.get("intent",{}).get(key):
            lines.append("- "+label+"　"+result["intent"][key])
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
    if opts.pictures and report["decision"]!="unchanged":
        from cards import write_cards
        write_cards(job,report,folder,opts.out,local)
    print(brief(report))
