"""Compare matched captures. Locate changes without assigning a visual score."""
from pathlib import Path
import argparse
import json

from PIL import Image,ImageChops,ImageDraw,ImageOps

from camera_match import compatible
from guide import read,hashed,local,ID,capture_digest


def frame(root,v,channel):
    source=local(root,v[channel])
    if v.get("sha256",{}).get(channel)!=hashed(source):
        raise ValueError(v["id"]+": verify the "+channel+" file against its capture first")
    with Image.open(source) as image:
        image=ImageOps.exif_transpose(image)
        if list(image.size)!=v["size"]:
            raise ValueError("Image dimensions changed")
        return image.convert("RGB")


def compare(left,right,channel,cutoff,manual):
    a,b=left[1],right[1]
    row={"id":a["id"],"protected":bool(a.get("protect"))}
    if any((v.get("scope") or v.get("capture_hash")) and (not v.get("scope") or
           capture_digest(v)!=v.get("capture_hash")) for v in (a,b)):
        return dict(row,status="incompatible",fields=["capture_hash"])
    if a.get("scope") or b.get("scope"):
        if not (a.get("scope") and b.get("scope")):
            return dict(row,status="unknown_scope")
        first,last=a["scope"],b["scope"]
        removed=sorted(set(first["ids"])-set(last["ids"]))
        added=sorted(set(last["ids"])-set(first["ids"]))
        row.update(added=added,removed=removed,excluded=last["delta"]["excluded"])
        if removed:
            return dict(row,status="incompatible",fields=["scope"])
    fields=["size","pose","group","frame","time","angle","pitch","camera","projection","lens","mirror","pose_controls"]
    if channel in ("image","flat"):
        fields.append("render")
    mismatch=[k for k in fields if a.get(k)!=b.get(k)]
    if mismatch or a.get("clipped") or b.get("clipped"):
        return dict(row,status="incompatible",fields=mismatch or ["clipped"])
    if "clip_from_world" in a or "clip_from_world" in b:
        x,y=a.get("clip_from_world"),b.get("clip_from_world")
        if not compatible(x,y):
            return dict(row,status="different_projection")
    elif not manual or any(a.get(k) is None for k in ("size","angle","pitch","camera","pose")):
        return dict(row,status="confirm_camera")
    else:
        row["manual_camera"]=True
    if not a.get(channel) or not b.get(channel):
        return dict(row,status="missing_pass")
    before=frame(*left,channel)
    after=frame(*right,channel)
    if a["sha256"][channel]==b["sha256"][channel]:
        return dict(row,status="scope_changed" if row.get("added") or row.get("excluded") else "identical")
    diff=ImageChops.difference(before,after)
    r,g,b=diff.split()
    delta=ImageChops.lighter(r,ImageChops.lighter(g,b))
    hist=delta.histogram()
    visible=delta.point(lambda x:255 if x>=cutoff else 0)
    box=visible.getbbox()
    if not box:
        return dict(row,status="below_cutoff")
    return dict(row,status="changed",pixels=sum(hist[cutoff:]),fraction=sum(hist[cutoff:])/(before.width*before.height),
                box=list(box))


def card(old,new,key,channel,box,out):
    a,b=[frame(root,table[key],channel) for root,table in (old,new)]
    w,h=a.size
    x,y,X,Y=box
    border=max(16,round(max(X-x,Y-y)*.2))
    rect=max(0,x-border),max(0,y-border),min(w,X+border),min(h,Y+border)
    overview=b.copy()
    ImageDraw.Draw(overview).rectangle(box,outline="#FF6638",width=max(1,int(min(w,h)*.004)))
    a,b=a.crop(rect),b.crop(rect)
    tile=Image.new("RGB",(4*324+10,362),"#182531")
    d=ImageDraw.Draw(tile)
    for j,(label,im) in enumerate((("context",overview),("accepted",a),("candidate",b),("overlay",Image.blend(a,b,.5)))):
        im.thumbnail((316,316),Image.Resampling.LANCZOS)
        d.text((11+324*j,10),label,fill="#f1f8fa")
        tile.paste(im,(8+324*j+(316-im.width)//2,35+(316-im.height)//2))
    with (out/("compare-"+key+".png")).open("xb") as f:
        tile.save(f,format="PNG")


def load(file):
    data=read(file)
    table={row["id"]:row for row in data["views"]}
    if (not table or len(table)!=len(data["views"]) or len({k.casefold() for k in table})!=len(table)
            or any(not ID.fullmatch(k) or k in {".",".."} for k in table)):
        raise ValueError("Supply unique short view IDs")
    return file.resolve().parent,table


def main(s):
    if not 1<=s.cutoff<=255 or not 0<=s.cards<=12:
        raise ValueError("Use an 8-bit difference threshold and 0 to 12 pictures")
    a,b=load(s.accepted),load(s.candidate)
    report=[]
    for key in sorted(set(a[1])|set(b[1])):
        if key not in a[1] or key not in b[1]:
            report.append(dict(id=key,status="new" if key not in a[1] else "missing",
                               protected=bool(a[1].get(key,{}).get("protect"))))
            continue
        report.append(compare((a[0],a[1][key]),(b[0],b[1][key]),s.channel,s.cutoff,s.confirm_camera))
    top=sorted([r for r in report if r["status"]=="changed"],
               key=lambda r:(not r["protected"],-r["fraction"],r["id"]))[:s.cards]
    s.out.mkdir(parents=True,exist_ok=False)
    for row in top:
        card(a,b,row["id"],s.channel,row["box"],s.out)
    with (s.out/"changes.json").open("x",encoding="utf-8") as f:
        json.dump(dict(accepted_sha256=hashed(s.accepted),candidate_sha256=hashed(s.candidate),
                       channel=s.channel,cutoff=s.cutoff,views=report,cards=[r["id"] for r in top]),
                  f,ensure_ascii=False,indent=2,allow_nan=False)
    print("Check",*[r["id"] for r in report if r["status"] not in {"identical","below_cutoff"} or r.get("added") or r.get("excluded")])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("accepted","candidate","out"):
        p.add_argument(name,type=Path)
    p.add_argument("--channel",choices=["image","wire","clay","flat"],default="image")
    p.add_argument("--cutoff",type=int,default=12)
    p.add_argument("--cards",type=int,default=4)
    p.add_argument("--confirm-camera",action="store_true")
    main(p.parse_args())
