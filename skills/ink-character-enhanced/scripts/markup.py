"""Locate user-drawn strokes on an otherwise unchanged frame. Never interpret their meaning."""
import argparse
import math
from pathlib import Path
import json

from PIL import Image, ImageOps, ImageChops
from guide import hashed,read,local


def rgb(file):
    with Image.open(file) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def find(clean,annotated,tolerance=36,tile=6,ink=None):
    a,b=rgb(clean),rgb(annotated)
    if a.size!=b.size or min(a.size)<32:
        raise ValueError("Use the same uncropped frame, size and orientation")
    if not 1<=tolerance<=255 or not 1<=tile<=64:
        raise ValueError("Check colour tolerance and grid size")
    r,g,v=ImageChops.difference(a,b).split()
    diff=ImageChops.lighter(r,ImageChops.lighter(g,v))
    hist=diff.histogram()
    total=a.width*a.height
    changed=sum(hist[tolerance:])
    quiet=sum(hist[:min(tolerance,16)])/total
    if not changed or changed/total>.18 or quiet<.78:
        raise ValueError("No reliable sparse changes. Re-register or inspect the annotation directly.")
    pixels=diff.load()
    sample=b.load()
    cells={}
    bounds=diff.point(lambda x:255 if x>=tolerance else 0).getbbox()
    l,t,u,d=bounds
    for y in range(t,d):
        for x in range(l,u):
            if pixels[x,y]<tolerance:
                continue
            if ink is not None and max(abs(a-b) for a,b in zip(sample[x,y],ink))>64:
                continue
            key=x//tile,y//tile
            if key not in cells:
                cells[key]=[x,y,x+1,y+1,1]
            else:
                p,q,r,s,n=cells[key]
                cells[key]=[min(p,x),min(q,y),max(r,x+1),max(s,y+1),n+1]
    groups=[]
    while cells:
        seed=next(iter(cells))
        queue=[seed]
        boxes=[cells.pop(seed)]
        for i,j in queue:
            for c in range(i-1,i+2):
                for r in range(j-1,j+2):
                    if (c,r) in cells:
                        queue.append((c,r))
                        boxes.append(cells.pop((c,r)))
        xs,ys,us,vs,ns=zip(*boxes)
        count=sum(ns)
        if count<max(3,math.ceil(total*.000003)):
            continue
        x,y,u,v=min(xs),min(ys),max(us),max(vs)
        groups.append(dict(box=[x,y,u,v],centre=[(x+u)/2,(y+v)/2],pixels=count))
    if not groups or len(groups)>128:
        raise ValueError("No reliable stroke clusters. Check colour, layout and compression.")
    return dict(original_sha256=hashed(clean),marked_sha256=hashed(annotated),size=list(a.size),
                changed=changed,quiet_fraction=quiet,groups=sorted(groups,key=lambda r:-r["pixels"]))


def main(s):
    job=read(s.job)
    view,=[v for v in job["views"] if v["id"]==s.view]
    folder=s.job.resolve().parent
    if folder!=s.out.resolve().parent:
        raise ValueError("Keep the output beside the source job")
    clean=local(folder,view["image"])
    path=s.marked.resolve().relative_to(folder).as_posix()
    marked=local(folder,path)
    if view.get("sha256",{}).get("image",hashed(clean))!=hashed(clean):
        raise ValueError("Original image has changed")
    found=find(clean,marked,s.tolerance,s.tile,bytes.fromhex(s.ink.removeprefix("#")) if s.ink else None)
    if view["size"]!=found["size"]:
        raise ValueError("Wrong frame size")
    view["marked"]=path
    view["markup"]=found
    view.setdefault("sha256",{}).update(image=found["original_sha256"],marked=found["marked_sha256"])
    with s.out.open("x",encoding="utf-8") as f:
        json.dump(job,f,indent=2,ensure_ascii=False,allow_nan=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path)
    p.add_argument("view")
    p.add_argument("marked",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--tolerance",type=int,default=36)
    p.add_argument("--tile",type=int,default=6)
    p.add_argument("--ink",help="Optional RRGGBB colour")
    args=p.parse_args()
    if args.ink and len(bytes.fromhex(args.ink.removeprefix("#")))!=3:
        p.error("Use six hexadecimal digits")
    main(args)
