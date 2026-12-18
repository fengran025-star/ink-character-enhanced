"""Read local SVG geometry without rendering CSS, text, filters or linked content."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from xml.etree import ElementTree

from svgpathtools import CubicBezier, Line, QuadraticBezier, parse_path

IDENTITY=(1.,0.,0.,1.,0.,0.)
NUMBER=re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")
TRANSFORM=re.compile(r"([a-zA-Z]+)\s*\(([^()]*)\)")


def numbers(expr):
    if NUMBER.sub("",expr).strip(" \n\r\t,"):
        raise ValueError("Unexpected units or expression: "+expr[:80])
    result=[float(s) for s in NUMBER.findall(expr)]
    if not all(map(math.isfinite,result)):
        raise ValueError("Invalid coordinate")
    return result


def one(el,name,default=None):
    s=el.get(name,default)
    if s is None:
        raise ValueError("Missing "+name)
    v,=numbers(s.removesuffix("px"))
    return v


def apply(m,z):
    a,b,c,d,e,f=m
    return complex(a*z.real+c*z.imag+e,b*z.real+d*z.imag+f)


def join(m,n):
    a,b,c,d,e,f=m
    p,q,r,s,x,y=n
    return a*p+c*q,b*p+d*q,a*r+c*s,b*r+d*s,a*x+c*y+e,b*x+d*y+f


def transform(s):
    m=IDENTITY
    if TRANSFORM.sub("",s).strip(" ,\r\n\t"):
        raise ValueError("Re-export with a flattened transform")
    for name,args in TRANSFORM.findall(s):
        v=numbers(args)
        if name=="matrix" and len(v)==6:
            b=v
        elif name=="translate" and len(v) in (1,2):
            b=1,0,0,1,v[0],(v[1] if len(v)>1 else 0)
        elif name=="scale" and len(v) in (1,2):
            b=v[0],0,0,v[-1],0,0
        elif name=="rotate" and len(v) in (1,3):
            angle=math.radians(v[0])
            co,si=math.cos(angle),math.sin(angle)
            x,y=v[1:] if len(v)==3 else (0,0)
            b=co,si,-si,co,x-co*x+si*y,y-si*x-co*y
        elif name in ("skewX","skewY") and len(v)==1:
            t=math.tan(math.radians(v[0]))
            b=(1,0,t,1,0,0) if name=="skewX" else (1,t,0,1,0,0)
        else:
            raise ValueError("Unsupported transform: "+name)
        m=join(m,b)
    if abs(m[0]*m[3]-m[1]*m[2])<1.e-15:
        raise ValueError("Collapsed SVG transform")
    return m


def cubic_sheet(expr,m,count):
    # In this specific drawing schema Z is a separate closing instruction.
    if not re.search(r"[zZ]\s*$",expr):
        raise ValueError("The studio schema needs a closed outline")
    seq=parse_path(re.sub(r"[zZ]\s*$","",expr))
    if len(seq)!=count or not seq.iscontinuous():
        raise ValueError("Studio path topology differs. Use the general line output or author matching controls.")
    data=[]
    for i,seg in enumerate(seq):
        a,d=seg.start,seg.end
        if isinstance(seg,CubicBezier):
            b,c=seg.control1,seg.control2
        elif isinstance(seg,QuadraticBezier):
            b,c=a+(seg.control-a)*2/3,d+(seg.control-d)*2/3
        elif isinstance(seg,Line):
            b,c=a+(d-a)/3,d+(a-d)/3
        else:
            raise ValueError("Studio output needs exact cubic controls. Convert arcs before exporting.")
        for p in ([a,b,c,d] if not i else [b,c,d]):
            z=apply(m,p)
            data.extend([z.real,z.imag])
    return data


def read_svg(filename,steps,studio):
    if filename.stat().st_size>8*1024*1024:
        raise ValueError("Export a smaller standalone geometry sheet")
    raw=filename.read_bytes()
    source=raw.decode("utf-8-sig")
    if "\0" in source or re.search(r"<!\s*(?:ENTITY|DOCTYPE)",source,re.I):
        raise ValueError("Use a UTF-8 SVG without document type or entities")
    root=ElementTree.fromstring(source)
    if root.tag.split("}")[-1]!="svg":
        raise ValueError("Expected one SVG root")
    if "viewBox" in root.attrib:
        x,y,w,h=numbers(root.get("viewBox"))
    elif studio:
        x,y,w,h=0.,0.,1.,1.
    else:
        x,y,w,h=0.,0.,one(root,"width"),one(root,"height")
    if w<=0 or h<=0:
        raise ValueError("Use a nonempty viewBox")
    paths=[]
    sheet={}
    iris=[]
    ids=set()
    expected={"aperture","brow","upper","lower","crease","profile-aperture","profile-upper","profile-crease"}
    budget=0
    def emit(key,pts,m,closed):
        nonlocal budget
        coords=[]
        for p in pts:
            z=apply(m,p)
            if not coords or abs(coords[-1]-z)>1.e-9:
                coords.append(z)
        if closed and len(coords)>1 and abs(coords[0]-coords[-1])<1.e-8:
            coords.pop()
        if len(coords)<(3 if closed else 2):
            raise ValueError("Degenerate path "+key)
        budget+=len(coords)
        if budget>400000:
            raise ValueError("Reduce sampling or split the sheet")
        paths.append(dict(id=key,closed=closed,uv=[[(z.real-x)/w,(z.imag-y)/h]for z in coords]))
    def walk(el,m,group=False):
        tag=el.tag.split("}")[-1]
        if tag in {"title","desc","metadata","defs","namedview"}:
            return
        if tag=="svg" and el is not root:
            raise ValueError("Flatten nested SVG viewports")
        if tag not in {"svg","g","path","ellipse","circle","polyline","polygon","line"}:
            raise ValueError("Convert "+tag+" into standalone paths")
        if any(k in el.attrib for k in ("clip-path","mask")) or "transform" in el.get("style",""):
            raise ValueError("Flatten clipping, masks and CSS transforms")
        m=join(m,transform(el.get("transform","")))
        key=el.get("id")
        if key:
            if key in ids:
                raise ValueError("Duplicate SVG id: "+key)
            ids.add(key)
        if tag in ("svg","g"):
            for child in el:
                walk(child,m,group or key=="iris")
            return
        key=key or "curve."+str(len(paths)+1)
        if tag=="path":
            d=el.get("d","")
            if not d.strip():
                raise ValueError("Empty path "+key)
            if studio:
                if key in expected:
                    sheet[key]=cubic_sheet(d,m,2 if key=="lower" else 4)
                return
            for j,part in enumerate(parse_path(d).continuous_subpaths()):
                if len(part)*steps>400000:
                    raise ValueError("Too many samples")
                seq=[part[0].start]
                for seg in part:
                    seq.extend(seg.point(i/steps) for i in range(1,steps+1))
                emit(key if not j else key+"."+str(j+1),seq,m,part.isclosed())
        elif tag in ("ellipse","circle"):
            c=complex(one(el,"cx","0"),one(el,"cy","0"))
            rx,ry=(one(el,"r"),)*2 if tag=="circle" else (one(el,"rx"),one(el,"ry"))
            if min(rx,ry)<=0:
                raise ValueError("Empty ellipse")
            if studio:
                if group:
                    a,b,p,q=m[:4]
                    u,v=math.hypot(a*rx,p*ry),math.hypot(b*rx,q*ry)
                    if abs(a*b*rx**2+p*q*ry**2)>1.e-8*u*v:
                        raise ValueError("The studio iris table only represents axis-aligned ellipses")
                    mid=apply(m,c)
                    iris.append([mid.real,mid.imag,u,v])
                return
            seq=[c+complex(rx*math.cos(t*math.tau/(4*steps)),ry*math.sin(t*math.tau/(4*steps))) for t in range(4*steps)]
            emit(key,seq,m,True)
        elif not studio:
            v=([one(el,k,"0") for k in ("x1","y1","x2","y2")] if tag=="line" else numbers(el.get("points","")))
            if len(v)%2:
                raise ValueError("Expected XY pairs")
            pts=[complex(*v[i:i+2]) for i in range(0,len(v),2)]
            if tag=="polygon" and pts and pts[0]!=pts[-1]:
                pts.append(pts[0])
            seq=[pts[0]] if pts else []
            for a,b in zip(pts,pts[1:]):
                seq.extend(a+(b-a)*i/steps for i in range(1,steps+1))
            emit(key,seq,m,tag=="polygon")
    walk(root,IDENTITY)
    if studio:
        if sheet.keys()!=expected or len(iris)!=6:
            raise ValueError("Studio conversion requires the eight named paths and six iris ellipses")
        return dict(**sheet,iris=iris)
    if not paths or len(set(p["id"] for p in paths))!=len(paths):
        raise ValueError("Provide distinct paths with unique IDs")
    return dict(schema="ink-curves-1",sha256=sha256(raw).hexdigest(),view_box=[x,y,w,h],paths=paths)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--steps",type=int,default=18)
    ap.add_argument("--studio",action="store_true")
    args=ap.parse_args()
    if not 3<=args.steps<=128:
        raise ValueError("Use 3 to 128 samples per segment")
    payload=read_svg(args.file,args.steps,args.studio)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(payload,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n")
