"""Prepare editable sections from registered silhouette strips. No learned assets.

init OUT IMAGE... --angles 0 90 creates a worksheet next to the input images.
fit SPEC DIR writes reprojectable cross sections and their uncertainty.
The orthographic assumption is always recorded. A silhouette cannot recover concavities.
"""
import argparse
from itertools import combinations
import json
import math
from pathlib import Path

from PIL import Image, ImageOps
from guide import ID, hashed, local, read


def write(path,value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n")


def mask(file, view):
    with Image.open(file) as im:
        pic=ImageOps.exif_transpose(im)
        w,h=pic.size
        box=view.get("roi",[0,0,w,h])
        x,y,x1,y1=box
        if not all(type(i) is int for i in box) or not (0<=x<x1<=w and 0<=y<y1<=h):
            raise ValueError("Use a nonempty integer ROI inside the reference")
        pic=pic.crop(box)
        if "ids" in view:
            if pic.mode not in {"1","P","L","I","I;16"}:
                raise ValueError("Object masks need integer values, not display colours")
            chosen=set(view["ids"])
            if not chosen or any(type(v) is not int or v<=0 for v in chosen):
                raise ValueError("Supply positive label IDs")
            out=Image.new("L",pic.size)
            out.putdata([255 if k in chosen else 0 for k in pic.getdata()])
        elif "background" in view:
            # Opt-in only. Use a rectangular studio crop with an even background.
            bg=view["background"]
            tol=view["tolerance"]
            if len(bg)!=3 or not all(type(v) is int and 0<=v<=255 for v in [*bg,tol]):
                raise ValueError("Use an 8-bit RGB background and tolerance")
            out=Image.new("L",pic.size)
            out.putdata([255 if max(abs(a-b) for a,b in zip(p,bg))>tol else 0
                         for p in pic.convert("RGB").getdata()])
        else:
            alpha=pic.convert("RGBA").getchannel("A")
            if alpha.getextrema()[0]>=128:
                raise ValueError("Opaque image: provide a mask, measured spans or explicit background and tolerance")
            out=alpha.point(lambda p:255 if p>=128 else 0)
    bounds=out.getbbox()
    if not bounds:
        raise ValueError("No foreground in the selected region")
    return out,box,bounds


def runs(mask,y,x0):
    values=mask.crop((0,y,mask.width,y+1)).tobytes()
    out=[]
    start=None
    for x,v in enumerate(values+b'\x00'):
        if v and start is None:
            start=x
        if not v and start is not None:
            out.append([x0+start,x0+x])
            start=None
    return out


def worksheet(args):
    if len(args.angles)!=len(args.images):
        raise ValueError("Give one signed horizontal angle per input")
    part={"id":"Form","sides":32,"rounding":1.,"levels":[j/16 for j in range(17)],"views":[]}
    if args.depth_ratio is not None:
        part["assume_depth_ratio"]=args.depth_ratio
    for i,(angle,file) in enumerate(zip(args.angles,args.images)):
        path=file.resolve()
        rel=path.relative_to(args.out.resolve().parent).as_posix()
        with Image.open(path) as im:
            w,h=ImageOps.exif_transpose(im).size
        row={"id":"view"+str(i+1),"image":rel,"sha256":hashed(path),"angle":angle,"size":[w,h],
             "source":{"kind":"provided","use":"pending"}}
        try:
            _,box,(x,y,a,b)=mask(path,row)
            row.update(top_px=y,bottom_px=b,axis_px=(x+a)/2)
        except ValueError:
            row.update(top_px=None,bottom_px=None,axis_px=None)
        part["views"].append(row)
    write(args.out,{"unit_mm":args.unit_mm,"parts":[{**part,"height":args.height}]})


def strips(view,levels,folder,height):
    key=view["id"]
    policy=view["source"]
    if policy.get("kind") not in ("provided","generated") or policy.get("use")!="shape":
        raise ValueError(key+": choose an approved shape reference")
    img=local(folder,view["image"])
    digest=hashed(img)
    if digest!=view["sha256"] or (policy["kind"]=="generated" and policy.get("approved_sha256")!=digest):
        raise ValueError(key+": confirm the exact reference again")
    with Image.open(img) as im:
        if list(ImageOps.exif_transpose(im).size)!=view["size"]:
            raise ValueError(key+": reference dimensions changed")
    supplied=view.get("spans")
    if supplied is None:
        raster=local(folder,view["mask"]) if view.get("mask") else img
        with Image.open(raster) as im:
            if list(ImageOps.exif_transpose(im).size)!=view["size"]:
                raise ValueError(key+": mask and reference do not match")
        out,box,(x,y,a,b)=mask(raster,view)
        defaults=[box[1]+y,box[1]+b,box[0]+(x+a)/2]
    else:
        if len(supplied)!=len(levels):
            raise ValueError(key+": one [left,right] pair per level")
        defaults=[None]*3
    def choose(name,default):
        v=view.get(name)
        return default if v is None else v
    top,base,origin=(choose(k,v)for k,v in zip(("top_px","bottom_px","axis_px"),defaults))
    if any(type(v) not in (int,float) or not math.isfinite(v)for v in (top,base,origin,view["angle"])):
        raise ValueError(key+": need top_px, bottom_px, axis_px and angle")
    if not 0<=top<base<=view["size"][1]:
        raise ValueError(key+": invalid vertical registration")
    if base-top<1:
        raise ValueError(key+": span must be at least one pixel high")
    scale=height/(base-top)
    rad=math.radians(view["angle"])
    result=[]
    for i,u in enumerate(levels):
        row=math.floor(min(base-1.e-6,top+(base-top)*u))
        if supplied is not None:
            candidates=[[None,None] if supplied[i] is None else supplied[i]]
        else:
            if not box[1]<=row<box[3]:
                raise ValueError(key+": row outside ROI")
            candidates=runs(out,row-box[1],box[0])
        if len(candidates)!=1:
            raise ValueError(f"{key}, row {row}: found {len(candidates)} spans. Split parts or supply spans.")
        if not isinstance(candidates[0],list) or len(candidates[0])!=2:
            raise ValueError(key+": expected [left,right] in image coordinates")
        l,r=candidates[0]
        if any(n is not None and (type(n) not in (int,float) or not 0<=n<=view["size"][0])
               for n in (l,r)) or (l is not None and r is not None and l>=r):
            raise ValueError(key+": reversed or invalid span")
        convert=lambda n: None if n is None else (n-origin)*scale
        result.append((math.cos(rad),math.sin(rad),convert(l),convert(r),scale))
    return result,dict(id=key,sha256=digest,angle=view["angle"],axis_px=origin,top_px=top,
                       bottom_px=base,mode="manual" if supplied is not None else "mask",
                       mask_sha256=hashed(raster) if supplied is None else None)



def det(a,b):
    return a[0]*b[1]-a[1]*b[0]


def section(views,sides,rounding,ratio):
    planes=[v for v in views if v[2] is not None or v[3] is not None]
    if not planes:
        raise ValueError("No observed edges. Add a view or remove this level from every view.")
    assumed=False
    if len(planes)==1:
        if None in planes[0][2:4]:
            raise ValueError("A single edge cannot determine a width. Add another view.")
        if type(ratio) not in (float,int) or not math.isfinite(ratio) or ratio<=0:
            raise ValueError("One view needs an explicit positive assume_depth_ratio. The unseen axis is inferred.")
        a,b,l,r,_=planes[0]
        half=(r-l)*ratio/2
        planes.append((-b,a,-half,half,None))
        assumed=True
    major=max(combinations(planes,2),key=lambda pair:abs(det(*pair)))
    strength=abs(det(*major))
    if strength < .15:
        raise ValueError("Directions nearly parallel. Keep one view as an estimate or provide a second angle.")
    # Half-planes n.x <= h. Start at the centroid of their feasible vertices.
    limits=[]
    for a,b,l,r,_ in planes:
        if r is not None:
            limits.append((a,b,r))
        if l is not None:
            limits.append((-a,-b,-l))
    angles=sorted(math.atan2(b,a) for a,b,_ in limits)
    gap=max(v-u for u,v in zip(angles,angles[1:]+[angles[0]+math.tau]))
    if gap>=math.pi-math.asin(.15):
        raise ValueError("Open or ill-conditioned section. Supply missing opposing boundaries.")
    tol=max(1.e-12,max(abs(h) for _,_,h in limits)*1.e-8)
    corners=[]
    for p,q in combinations(limits,2):
        d=det(p,q)
        if abs(d)<1.e-10:
            continue
        x=(p[2]*q[1]-q[2]*p[1])/d
        y=(p[0]*q[2]-q[0]*p[2])/d
        if all(a*x+b*y<=h+tol for a,b,h in limits) and all(math.hypot(x-i,y-j)>tol for i,j in corners):
            corners.append((x,y))
    if len(corners)<3:
        raise ValueError("No common volume. Check pose, view direction, axis and level alignment.")
    cx,cy=[sum(v)/len(corners) for v in zip(*corners)]
    slack=[(a,b,h-a*cx-b*cy) for a,b,h in limits]
    if min(h for a,b,h in slack)<=tol:
        raise ValueError("Degenerate slice. Correct the input instead of forcing a sharp collapse.")
    axes=[]
    for a,b,l,r,_ in major:
        extent=[a*x+b*y for x,y in corners]
        axes.append((a,b,min(extent) if l is None else l,max(extent) if r is None else r))
    ring=[]
    for j in range(sides):
        theta=math.tau*j/sides
        x,y=math.cos(theta),math.sin(theta)
        radius=min(h/(a*x+b*y) for a,b,h in slack if a*x+b*y>1.e-10)
        # Round the two best-constrained axes, keeping every supporting strip as a hard bound.
        weights=[]
        for a,b,l,r in axes:
            delta=a*x+b*y
            mid=a*cx+b*cy
            weights.append(delta/(r-mid if delta>=0 else mid-l))
        soft=min(radius,1/math.hypot(*weights))
        dist=radius*(1-rounding)+soft*rounding
        ring.append([cx+x*dist,cy+y*dist])
    residual=[]
    for a,b,l,r,scale in views:
        coords=[a*x+b*y for x,y in ring]
        residual.append(dict(left_px=None if l is None else (min(coords)-l)/scale,
                             right_px=None if r is None else (max(coords)-r)/scale,
                             measured=[l,r],fitted=[min(coords),max(coords)]))
    return ring,dict(inferred_depth=assumed,missing_edges=sum(t is None for v in views for t in v[2:4]),axis_determinant=None if assumed else strength,
                     support_vertices=len(corners),views=residual)


def positive(v):
    return type(v) in (float,int) and math.isfinite(v) and v>0


def fit(args):
    src=args.spec.resolve()
    spec=read(src)
    units=spec.get("unit_mm")
    if units is not None and not positive(units):
        raise ValueError("unit_mm must be positive or null for relative scale")
    out=[]
    evidence=[]
    for cfg in spec["parts"]:
        key=cfg["id"]
        if not ID.fullmatch(key) or any(o["id"]==key for o in out):
            raise ValueError("Invalid or duplicate part id")
        h=cfg["height"]
        sides=cfg.get("sides",32)
        mix=cfg.get("rounding",1)
        lv=cfg["levels"]
        if (not positive(h) or not 0<=mix<=1 or type(sides) is not int or not 8<=sides<=512
                or len(lv)<2 or len(lv)>2048 or not all(0<=a<b<=1 for a,b in zip(lv,lv[1:]))):
            raise ValueError(key+": invalid height, rounding, sides or levels")
        views=cfg["views"]
        if not 1<=len(views)<=32 or len({v["id"] for v in views})!=len(views):
            raise ValueError(key+": use 1 to 32 uniquely named registered views")
        measurements,meta=zip(*(strips(v,lv,src.parent,h) for v in views))
        rings=[]
        errors=[]
        for u,row in zip(lv,zip(*measurements)):
            try:
                ring,info=section(row,sides,mix,cfg.get("assume_depth_ratio"))
            except ValueError as exc:
                raise ValueError(f"{key}, level {u}: {exc}") from exc
            rings.append([[x,y,(1-u)*h] for x,y in ring])
            errors.append({"level":u,**info})
        out.append(dict(id=key,rings=rings,**{k:cfg[k] for k in ("origin","caps","color","subdiv") if k in cfg}))
        evidence.append(dict(id=key,views=meta,sections=errors,rounding=mix,height=h,
                             depth_ratio=cfg.get("assume_depth_ratio") if any(e["inferred_depth"] for e in errors) else None,
                             max_abs_edge_error_px=max(abs(d[side]) for e in errors for d in e["views"]
                                                       for side in ("left_px","right_px") if d[side] is not None)))
    if not out:
        raise ValueError("No parts")
    dst=args.directory
    dst.mkdir(exist_ok=False,parents=True)
    write(dst/"evidence.json",dict(spec_sha256=hashed(src),unit_mm=units,parts=evidence,
        assumptions=["Registered orthographic views. Same height and pose across directions.",
        "Positive Z up. At zero yaw screen right is X. Only outer strips constrain each slice.",
        "Centres, rounding, topology and unobserved concavities are hypotheses. Compare other angles."]))
    write(dst/"forms.json",dict(unit_mm=units,parts=out))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="action",required=True)
    ini=commands.add_parser("init")
    ini.add_argument("out",type=Path)
    ini.add_argument("images",type=Path,nargs="+")
    ini.add_argument("--angles",nargs="+",type=float,required=True)
    ini.add_argument("--height",type=float,default=1.)
    ini.add_argument("--unit-mm",type=float)
    ini.add_argument("--depth-ratio",type=float)
    use=commands.add_parser("fit")
    use.add_argument("spec",type=Path)
    use.add_argument("directory",type=Path)
    args=p.parse_args()
    (fit if args.action=="fit" else worksheet)(args)


if __name__=="__main__":
    main()
