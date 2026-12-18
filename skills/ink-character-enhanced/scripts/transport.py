"""Parallel transport of hair sections, with authored width and bounded roll correction.

Wang et al., Computation of Rotation Minimizing Frames (2008), Table I.
This module uses only the Python standard library. No geometry is written by the CLI.
"""
import argparse
import json
import math
from pathlib import Path


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def scale(v,k):
    return tuple(x*k for x in v)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def cross(u,v):
    a,b,c=u
    x,y,z=v
    return b*z-c*y,c*x-a*z,a*y-b*x


def unit(x):
    d=math.sqrt(dot(x,x))
    if not math.isfinite(d) or d<1e-9:
        raise ValueError("Coincident sections or degenerate span")
    return scale(x,1/d)


def perpendicular(v,t):
    return sub(v,scale(t,dot(v,t)))


def reflect(v,normal):
    n2=dot(normal,normal)
    if n2<1e-20:
        return v
    return sub(v,scale(normal,2*dot(v,normal)/n2))


def carry(span,prev,now,chord):
    if dot(prev,now)<-.985:
        raise ValueError("Near U-turn in centreline. Move or insert an authored section.")
    along=unit(chord)
    r=reflect(span,along)
    k=reflect(prev,along)
    return unit(perpendicular(reflect(r,sub(now,k)),now))


def turn(v,t,angle):
    return add(scale(v,math.cos(angle)),scale(cross(t,v),math.sin(angle)))


def sections(cfg):
    rows=cfg["rows"]
    n=len(rows)
    if n<3 or any(len(r) not in {6,7} or not all(map(math.isfinite,r)) or r[-1]<=0 for r in rows):
        raise ValueError("Require 3 or more finite sections with thickness")
    pts=[r[:3] for r in rows]
    steps=[math.dist(a,b) for a,b in zip(pts,pts[1:])]
    if min(steps)<1e-7:
        raise ValueError("Repeated centre")
    opts=cfg.get("flow",{})
    strength=float(opts.get("strength",.65))
    cap=float(opts.get("max_roll_deg",12))
    alert=float(opts.get("alert_deg",32))
    anchors=set(opts.get("pins",[]))|{0,n-1}
    if not 0<=strength<=1 or not 0<=cap<=45 or not 0<alert<=180:
        raise ValueError("Invalid flow limits")
    if not all(isinstance(i,int) and 0<=i<n for i in anchors):
        raise ValueError("Bad pin index")
    tangents=[unit(sub(pts[min(j+1,n-1)],pts[max(j-1,0)])) for j in range(n)]
    spans=[perpendicular(r[3:6] if len(r)==7 else (r[3],0.,r[4]),t) for r,t in zip(rows,tangents)]
    widths=[math.sqrt(dot(b,b)) for b in spans]
    source=list(map(unit,spans))
    base=[source[0]]
    angles=[0.]
    for j in range(1,n):
        axis=carry(base[-1],tangents[j-1],tangents[j],sub(pts[j],pts[j-1]))
        base.append(axis)
        a=math.atan2(dot(cross(axis,source[j]),tangents[j]),dot(axis,source[j]))
        angles.append(angles[-1]+math.remainder(a-angles[-1],math.tau))
    # Interpolate authored roll in true arc length. One bounded smooth pass.
    refined, flags = [], []
    for j,value in enumerate(angles):
        prev=angles[j-1] if j else value
        jump=abs(math.degrees(value-prev))
        if jump>alert:
            flags.append({"row":j,"kind":"roll","degrees":round(jump,3)})
        if j not in anchors:
            ahead=steps[j-1]/(steps[j-1]+steps[j])
            aim=prev+(angles[j+1]-prev)*ahead
            change=max(-math.radians(cap),min(math.radians(cap),strength*(aim-value)))
        else:
            change=0.
        refined.append(value+change)
    # Discontinuous 180-degree reversals need a human decision about authoring order.
    if any(f["degrees"]>135 for f in flags):
        raise ValueError(f"Check authored span signs before transport: {flags}")
    side=cfg.get("normal","positive")
    if side not in {"positive","negative","radial"}:
        raise ValueError("Bad normal mode")
    p=pts[0]
    if side=="radial" and "pivot" not in cfg:
        raise ValueError("Specify a pivot for radial orientation")
    radial=(p[0],min(0.,p[1]-cfg.get("pivot",0.)),p[2])
    sign=-1 if side=="negative" or (side=="radial" and dot(cross(tangents[0],base[0]),radial)<0) else 1
    frames=[]
    for j,(axis,t,a,w) in enumerate(zip(base,tangents,refined,widths)):
        b=unit(turn(axis,t,a))
        outside=scale(unit(cross(t,b)),sign)
        frames.append({"width_axis":scale(b,w),"normal":outside,
                       "source_roll":round(math.degrees(angles[j]),5),
                       "change_deg":round(math.degrees(a-angles[j]),5),
                       "pinned":j in anchors})
    return {"name":cfg["name"],"flags":flags,"frames":frames}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("job",type=Path)
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    spec=json.loads(args.job.read_text(encoding="utf-8-sig"))
    locks=spec.get("locks",spec.get("parts",[]))
    reports=[sections({"name":lock.get("id"),**lock}) for lock in locks if "rows" in lock]
    if not reports:
        raise ValueError("No authored rows in locks or parts")
    with args.out.open("x",encoding="utf-8") as stream:
        json.dump(reports,stream,ensure_ascii=False,indent=2,allow_nan=False)
