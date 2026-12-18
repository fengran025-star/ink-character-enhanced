"""Derive measurements from named integer-ID passes, never infer IDs from RGB renders."""
from collections import Counter
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageChops


def label_set(items):
    result=set(items)
    if any(type(v) is not int or not (0<v<=65535) for v in result):
        raise ValueError("IDs must be nonzero integers up to 65535")
    return result


def median_luminance(image, mask):
    hist=image.histogram(mask)
    n=sum(hist)
    if not n:
        return None
    total=0
    found=[]
    for i,count in enumerate(hist):
        total+=count
        while len(found)<2 and total>((n-1)//2 if not found else n//2):
            found.append(i)
        if len(found)==2:
            return sum(found)/2
    return None


def light_probe(v, scan, labels, folder, local):
    pair=scan["light_pair"]
    left,right=label_set(pair[0]),label_set(pair[1])
    if not left or not right or left & right:
        raise ValueError("Choose disjoint ID sets for the two regions")
    masks=[Image.new("L", labels.size) for _ in range(2)]
    raw=list(labels.getdata())
    for mask, chosen in zip(masks,(left,right)):
        mask.putdata([255 if p in chosen else 0 for p in raw])
    if "image" not in v:
        raise ValueError("An image is required to read light levels")
    result={}
    for k in ("image","flat","clay"):
        if not v.get(k):
            continue
        with Image.open(local(folder,v[k])) as im:
            if im.size!=labels.size:
                raise ValueError("Pass size mismatch")
            rgb=im.convert("RGB")
            lum=rgb.convert("L")
            values=[median_luminance(lum,m) for m in masks]
            channels=rgb.split()
            levels=[[median_luminance(c,m) for c in channels] for m in masks]
        delta=None if None in values else [a-b for a,b in zip(*levels)]
        result[k]={"levels":values,"rgb":levels,"channel_delta":delta,
                   "max_channel":None if delta is None else max(map(abs,delta)),
                   "difference":None if None in values else abs(values[0]-values[1])}
    box=ImageChops.lighter(*masks).getbbox()
    return result,box


def extract(job,folder,local):
    """Make a short-lived four-class mask per view. Return only metrics."""
    if not any(v.get("scan") for v in job["views"]):
        return None
    runner=shutil.which("node")
    if runner is None and any(v.get("scan",{}).get(k) for v in job["views"] for k in ("hair","iris")):
        raise RuntimeError("The optional ID scan requires Node.js")
    temporary=tempfile.TemporaryDirectory(prefix="ink-passes-")
    with temporary as tmp:
        root=Path(tmp)
        shots=[]
        lights={}
        sweeps={}
        for i,v in enumerate(job["views"]):
            spec=v.get("scan")
            if not spec:
                continue
            mask_name=f"m{i}.json"
            sample={"id":v["id"]}
            with Image.open(local(folder,v["mask"])) as raster:
                if raster.mode not in {"P","L","I","I;16"} or list(raster.size)!=v["size"]:
                    raise ValueError("Use integer IDs at exact render dimensions")
                hair=label_set(spec.get("hair",[]))
                figure=label_set(spec.get("figure",[]))
                requested=hair|figure|label_set(spec.get("iris",[]))
                for side in spec.get("light_pair",[]):
                    requested.update(label_set(side))
                if "mask_ids" in v and not requested<=set(v["mask_ids"]):
                    raise ValueError(v["id"]+": requested labels absent from the captured geometry")
                if hair & figure:
                    raise ValueError("An ID cannot belong to two classes")
                if hair:
                    rows=[]
                    for y in range(raster.height):
                        row=[]
                        last=None
                        for x,code in enumerate(raster.crop((0,y,raster.width,y+1)).getdata()):
                            k=1 if code in hair else 2 if code in figure else 0 if code==0 else 3
                            if k!=last:
                                row.append([x,k])
                                last=k
                        rows.append(row)
                    data=dict(width=raster.width,height=raster.height,rows=rows)
                    (root/mask_name).write_text(json.dumps(data,separators=(",",":")),encoding="utf-8")
                    sample["mask"]=mask_name
                    if spec.get("border"):
                        sample["border"]=spec["border"]
                if spec.get("iris"):
                    iris=label_set(spec["iris"])
                    counts=Counter(raster.getdata())
                    if not spec.get("sweep") or not math.isfinite(v["angle"]):
                        raise ValueError("Set the sweep name and angle")
                    basis=[v.get(k) for k in ("group","pose","pitch","size","frame","time","pose_controls","projection","lens")]
                    basis.append(sorted(iris))
                    if sweeps.setdefault(spec["sweep"],basis)!=basis:
                        raise ValueError("A sweep requires the same expression, pose, frame, pitch, size and iris IDs")
                    sample.update(sweep=spec["sweep"],angle=v["angle"],iris_px=sum(counts[k] for k in iris))
                if spec.get("light_pair"):
                    lights[v["id"]]=light_probe(v,spec,raster,folder,local)
                if len(sample)>1:
                    shots.append(sample)
                elif not spec.get("light_pair"):
                    raise ValueError("Select hair, iris or light_pair in scan")
        report={"shots":[],"sweeps":[]}
        if shots:
            inp,out=root/"in.json",root/"out.json"
            inp.write_text(json.dumps({"shots":shots},ensure_ascii=False),encoding="utf-8")
            subprocess.run([runner,str(Path(__file__).with_name("review.mjs")),str(inp),str(out)],
                           cwd=root,check=True)
            report=json.loads(out.read_text(encoding="utf-8"))
        report["lights"]=lights
        report["counts"]={s["id"]:s["iris_px"] for s in shots if "iris_px" in s}
        return report
