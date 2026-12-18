"""Calculate manual picture ratios. Same-frame upright landmarks only, in image pixels."""
import argparse
import json
import math
from pathlib import Path


def measure(view):
    tag = view["id"]
    def point(name):
        p = view.get(name)
        if p is None:
            return None
        if (not isinstance(p, list) or len(p) != 2
                or not all(type(v) in (int,float) and math.isfinite(v) for v in p)):
            raise ValueError(f"{tag}: {name} must be [x,y] or null")
        return p

    top,chin,ground=(point(k) for k in ("crown","chin","floor"))
    if not (top and chin and ground) or not top[1] < chin[1] < ground[1]:
        return {"id":tag,"heads":None,"reason":"need ordered crown, chin and support plane"}
    h = ground[1]-top[1]
    head = chin[1]-top[1]
    def span(left,right):
        a,b=point(left),point(right)
        return abs(a[0]-b[0]) if a and b else None
    def height(name):
        p=point(name)
        return (ground[1]-p[1])/h if p else None
    shoulders=span("shoulderL","shoulderR")
    width=span("headL","headR")
    return {"id":tag,"height_px":h,"head_px":head,"heads":h/head,
            "shoulder_over_head_width":shoulders/width if width and shoulders else None,
            "height_fraction":{k:height(k) for k in ("eye","chin","shoulderL","shoulderR",
                    "elbow","wrist","waist","hem","knee")}}


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("points",type=Path)
    cli.add_argument("out",type=Path)
    args=cli.parse_args()
    views=json.loads(args.points.read_text(encoding="utf-8-sig"))["views"]
    if not views or len({v["id"] for v in views})!=len(views):
        raise ValueError("Give one unique ID per upright reference or candidate")
    result=[measure(v) for v in views]
    with args.out.open("x",encoding="utf-8") as file:
        json.dump(result,file,ensure_ascii=False,indent=2,allow_nan=False)
        file.write("\n")
