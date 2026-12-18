"""Index supplied reference images, exact duplicates and missing targets locally."""
import argparse
import json
from pathlib import Path
from collections import defaultdict
from guide import ID, local, hashed, read


def prepare(spec, folder):
    needs=spec["needs"]
    if not isinstance(needs,list) or not needs:
        raise ValueError("List at least one required view")
    items=list(spec.get("items",[]))
    # The index is produced by reference-frames.mjs. Keep original media paths private.
    if spec.get("frame_index"):
        path=local(folder,spec["frame_index"])
        for row in read(path):
            image=local(folder,str(path.parent/row["path"]))
            items.append({**row,"path":image.relative_to(folder).as_posix()})
    item_ids=set()
    seen=defaultdict(list)
    sources={}
    for item in items:
        key=item["id"]
        if not ID.fullmatch(key) or key in item_ids:
            raise ValueError("Check duplicate or invalid reference ID")
        item_ids.add(key)
        if item.get("kind","unknown") not in ("provided","generated","unknown"):
            raise ValueError("Check kind in "+key)
        if item.get("use","pending") not in ("shape","pose","reject","pending"):
            raise ValueError("Check use in "+key)
        img=local(folder,item["path"])
        digest=hashed(img)
        seen[digest].append(key)
        use=item.get("use","pending")
        kind=item.get("kind","unknown")
        reason=None
        if use!="reject":
            if item.get("sha256") and item["sha256"]!=digest:
                reason="changed"
            elif kind=="unknown":
                reason="source"
            elif use=="pending":
                reason="confirm_use"
            elif kind=="generated" and digest!=item.get("approved_sha256"):
                reason="confirm_this_image"
            elif item.get("approved_sha256") and item["approved_sha256"]!=digest:
                reason="changed"
        sources[key]={"id":key,"kind":kind,"use":use,"sha256":digest,"reason":reason}
    tags={v["id"]:v for v in items}
    for ids in seen.values():
        # Never use a duplicate to reclassify a rejected image as an original.
        flags={(sources[k]["kind"],sources[k]["use"]) for k in ids}
        inconsistent=any(len({str(tags[i].get(k))for i in ids if tags[i].get(k) is not None})>1
                         for k in ("angle","pitch","view","pose","expression","character","costume"))
        if len(flags)>1 or inconsistent:
            for k in ids:
                sources[k]["reason"]="conflicting_tags"
    eligible={}
    found={}
    for req in needs:
        key=req["id"]
        use=req["purpose"]
        match=req["match"]
        if (key in found or not ID.fullmatch(key) or use not in ("shape","pose") or not match
            or not isinstance(match,dict) or not set(match)<={"view","pose","expression","costume","area","angle","pitch","character"}):
            raise ValueError("Check reference target and its match fields")
        matches=[]
        for item in items:
            row=sources[item["id"]]
            if row["reason"] or row["use"]=="reject" or use=="shape" and row["use"]!="shape":
                continue
            if any(value in (None,"","unknown") or item.get(k)!=value for k,value in match.items()):
                continue
            matches.append((row["kind"]!="provided",len(matches),row["id"]))
        matches.sort()
        unique={}
        for _,_,k in matches:
            unique.setdefault(sources[k]["sha256"],k)
        found[key]=list(unique.values())
        for k in found[key]:
            eligible.setdefault(k,set()).add(key)
    left={k for k in found if found[k]}
    first=[]
    while left and len(first)<3:
        # Prefer a supplied image for each slot when one is available.
        def gain(k):
            useful=eligible[k]&left
            return sum(1 for i in useful if sources[found[i][0]]["kind"]==sources[k]["kind"])
        best=max(eligible,key=lambda k:(gain(k),sources[k]["kind"]=="provided"))
        if not gain(best):
            break
        first.append(best)
        left.difference_update(i for i in eligible[best] if sources[found[i][0]]["kind"]==sources[best]["kind"])
        eligible={k:v for k,v in eligible.items() if sources[k]["sha256"]!=sources[best]["sha256"]}
        if not eligible:
            break
    return {"start":first,"coverage":found,"missing":[k for k,v in found.items() if not v],
            "pending":[k for k,v in sources.items() if v["reason"]],
            "duplicates":[v for v in seen.values() if len(v)>1],"sources":sources}


def initialize(folder,out):
    folder=folder.resolve()
    root=out.resolve().parent
    if not folder.is_relative_to(root) or not folder.is_dir():
        raise ValueError("The image directory must be next to or below the new index")
    items=[]
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".png",".webp",".jpg",".jpeg",".bmp",".tif",".tiff"}:
            relative=path.relative_to(root).as_posix()
            file=local(root,relative)
            items.append(dict(id=f"ref{len(items)+1:03d}",path=relative,kind="unknown",use="pending",
                              view=None,expression=None,pose=None,sha256=hashed(file)))
    if not items:
        raise ValueError("No reference images found")
    needs=[dict(id="shape-"+v,purpose="shape",match={"view":v})
           for v in ("front","left34","right34","left","right","back")]
    return dict(needs=needs,items=items)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("spec",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--init",action="store_true",help="First argument is an image folder")
    args=ap.parse_args()
    result=initialize(args.spec,args.out) if args.init else prepare(read(args.spec),args.spec.resolve().parent)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
        f.write("\n")
    if args.init:
        print("Pending labels",len(result["items"]))
        raise SystemExit(0)
    for label in ("start","missing","pending"):
        print(label,", ".join(result[label]) or "-")
