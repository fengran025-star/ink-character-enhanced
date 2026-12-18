"""Bind agent observations to source pixels without opening a browser.
Use name=x,y for --measure, name=x,y/u,v for --fit, --check, or --edit.
"""
import argparse
import json
from math import isclose, isfinite
from pathlib import Path

from guide import ID, hashed, local, read


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identifier(s):
    require(isinstance(s,str) and ID.fullmatch(s) and s not in (".",".."),"Invalid name or view ID")
    return s


def pair(value):
    x,y=map(float,value.split(","))
    require(isfinite(x) and isfinite(y),"Expected a finite x,y pair")
    return x,y


def bind(root,view,role,name,preview):
    from PIL import Image
    old=view.get(role)
    name=name or old
    require(name and not Path(name).is_absolute(),"Use a local file relative to the output directory")
    p=local(root,name)
    require(not old or local(root,old)==p,"Use a new job to change a source file")
    name=old or p.relative_to(root).as_posix()
    hashes=view.setdefault("sha256",{})
    sig=hashed(p)
    require(not old or hashes.get(role)==sig,"Existing image is stale or lacks a digest")
    with Image.open(p) as im:
        require(im.format in {"PNG","JPEG","WEBP"} and getattr(im,"n_frames",1)==1,
                "Use one still PNG, JPEG, or WebP")
        require(im.getexif().get(274,1)==1,"Normalize EXIF orientation before annotating")
        w,h=im.size
        require(w*h<=32000000,"Use a smaller working image")
        im.load()
    key="size" if role=="image" else "reference_size"
    require(not old or view.get(key)==[w,h],"Image dimensions changed")
    view[role]=name
    hashes[role]=sig
    view[key]=[w,h]
    pw,ph=pair(preview) if preview else (w,h)
    require(pw>=1 and ph>=1 and isclose(w/pw,h/ph,rel_tol=1/min(pw,ph)),
            "Provide a complete, unpadded preview with the original aspect ratio")
    def pixels(xy):
        a,b=pair(xy)
        require(0<=a<pw and 0<=b<ph,"Point outside the supplied view")
        return [round(a*w/pw,5),round(b*h/ph,5)]
    return pixels


def main(a):
    dest=a.output
    root=dest.resolve().parent
    require(dest.suffix.lower()==".json" and not dest.exists(),"Use a fresh JSON output")
    mono=bool(a.measure)
    require(mono or a.fit or a.check or a.edit,"Supply at least one observation")
    require(not mono or not (a.fit or a.check or a.edit or a.image or a.image_preview),
            "Single-image measurements and paired observations are separate jobs")
    if a.base:
        require(a.base.resolve().parent==root,"Write next to the existing manifest")
        job=read(a.base)
        require((job.get("mode")=="measure")==mono,"Cannot mix job types")
    else:
        job={"revision":a.revision or "v01","views":[]}
        if mono:
            job["mode"]="measure"
    if a.revision:
        job["revision"]=a.revision
    ids=[identifier(row["id"]) for row in job["views"]]
    require(len(ids)==len(set(ids)),"Duplicate view ID")
    view_id=identifier(a.view)
    if view_id in ids:
        view=job["views"][ids.index(view_id)]
    else:
        require(not a.base or mono or a.image,"Specify a listed view or provide both files")
        view={"id":view_id}
        job["views"].append(view)
    marks=view.setdefault("marks",{})
    if marks:
        require(view.get("reference") and (mono or view.get("image")),
                "Do not attach new files to unverified old points")
    ref=bind(root,view,"reference",a.reference,a.ref_preview)
    if not mono:
        shot=bind(root,view,"image",a.image,a.image_preview)
        require(view["image"]!=view["reference"],"Provide distinct source and shot files")
    src=view.setdefault("source",{})
    kind=a.kind or src.get("kind","unknown")
    require(src.get("kind") in {None,"unknown",kind},"Do not relabel an existing source")
    use=a.use or src.get("use","pending")
    require(kind!="unknown" or use!="shape","Identify the source before using it for shape")
    src.update(kind=kind,use=use)
    if kind=="generated" and use=="shape":
        approved=a.approved_sha256 or src.get("approved_sha256")
        require(approved==view["sha256"]["reference"],
                "Get approval for this exact generated image before supplying its SHA-256")
        src["approved_sha256"]=approved
    else:
        require(not a.approved_sha256,"Only provide an approval digest for a generated shape reference")
        src.pop("approved_sha256",None)
    written=set()
    for role in ("measure","fit","check","edit"):
        for raw in getattr(a,role) or []:
            key,value=raw.split("=",1)
            identifier(key)
            require(key not in written,"Duplicate input point "+key)
            require(key not in marks or a.replace,"Point exists. Confirm --replace for an intentional change")
            point={"role":role,"confidence":a.confidence}
            if mono:
                point["ref"]=ref(value)
            else:
                left,right=value.split("/")
                point.update(ref=ref(left),shot=shot(right))
            # A changed observation must not inherit an old mesh binding.
            marks[key]=point
            written.add(key)
    with dest.open("x",encoding="utf-8") as out:
        json.dump(job,out,ensure_ascii=False,indent=2,allow_nan=False)
        out.write("\n")
    print(json.dumps({"view":view_id,"written":sorted(written),"use":use,
                      "reference_sha256":view["sha256"]["reference"]},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--base",type=Path)
    parser.add_argument("--view",default="front")
    parser.add_argument("--revision")
    parser.add_argument("--reference")
    parser.add_argument("--image")
    parser.add_argument("--ref-preview",metavar="W,H")
    parser.add_argument("--image-preview",metavar="W,H")
    parser.add_argument("--kind",choices=["provided","generated","unknown"])
    parser.add_argument("--use",choices=["shape","pose","pending","reject"])
    parser.add_argument("--approved-sha256")
    parser.add_argument("--replace",action="store_true")
    parser.add_argument("--confidence",default=1.0,type=float)
    for name in ("measure","fit","check","edit"):
        parser.add_argument("--"+name,nargs="+",action="extend",
                            metavar="NAME=X,Y" if name=="measure" else "NAME=X,Y/U,V")
    args=parser.parse_args()
    try:
        require(0<args.confidence<=1,"Use confidence in (0,1]")
        main(args)
    except ImportError as exc:
        parser.error(str(exc)+". Install Pillow 10+ for image metadata or use the offline page.")
    except (OSError,ValueError,TypeError,KeyError) as exc:
        parser.error(str(exc))
