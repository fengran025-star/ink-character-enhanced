"""Small visual packets. Read existing files only, without changing the originals."""
from PIL import Image, ImageDraw, ImageOps


def write_cards(job, result, folder, out, local):
    views = {v["id"]:v for v in job["views"]}
    rows = {v["id"]:v for v in result["views"]}
    chosen = result["shortlist"]
    if not chosen:
        chosen = [{"id":v["id"],"code":"manual"} for v in result["views"] if v.get("image_hash")]
        chosen = chosen[:result["policy"]["cards"]]
    manifest = []
    for index,item in enumerate(chosen,1):
        view = views.get(item["id"])
        if not view or not view.get("image"):
            continue
        size = tuple(view["size"])
        x,y = item.get("focus",(size[0]*.5, size[1]*.5))
        edge = min(int(view.get("crop_px",min(size)*.34)),min(size))
        if item["code"]=="marked":
            l,t,r,b=item["detail"]["box"]
            pad=max(12,round(max(r-l,b-t)*.4))
            rect=(max(0,l-pad),max(0,t-pad),min(size[0],r+pad),min(size[1],b+pad))
        elif "focus" not in item:
            rect = (0,0,*size)
        else:
            if edge<8:
                raise ValueError("crop_px is too small")
            l = max(0,min(size[0]-edge,round(x-edge/2)))
            t = max(0,min(size[1]-edge,round(y-edge/2)))
            rect = (l,t,l+edge,t+edge)
        def image(key):
            with Image.open(local(folder,view[key])) as im:
                expected = tuple(view["reference_size"]) if key=="reference" else size
                im=ImageOps.exif_transpose(im)
                if im.size != expected:
                    raise ValueError(f"Dimension mismatch at {view['id']} {key}")
                return im.convert("RGB")
        source=image("image")
        panels=[]
        if rect!=(0,0,*size):
            context=source.copy()
            ImageDraw.Draw(context).rectangle(rect,outline="#ec5c36",width=max(1,round(min(size)*.005)))
            panels.append(("context",context))
        fit=rows[view["id"]].get("fit",{})
        if "reference" in view and fit.get("transform"):
            ref=image("reference")
            if view.get("mirror"):
                ref=ImageOps.mirror(ref)
            a,b,u,v=fit["transform"]
            aligned=ref.transform(size,Image.Transform.AFFINE,(a,-b,u,b,a,v),Image.Resampling.BICUBIC,fillcolor="#202a35")
            panels.append(("reference",aligned.crop(rect)))
        if item["code"]=="marked":
            panels.append(("marked",image("marked").crop(rect)))
        panels.append(("current",source.crop(rect)))
        layers=("labels","clay","wire") if item["code"] in ("crossing","depth_unknown","marked","pair","hair","iris") else ("wire","clay","labels")
        for name in layers:
            if view.get(name) and len(panels)<5:
                panels.append((name,image(name).crop(rect)))
        tw,th=292,292
        tile=Image.new("RGB",(tw*len(panels),th+28),"#172431")
        ink=ImageDraw.Draw(tile)
        for i,(label,im) in enumerate(panels):
            im.thumbnail((tw-4,th-4),Image.Resampling.NEAREST if label=="labels" else Image.Resampling.LANCZOS)
            tile.paste(im,(i*tw+(tw-im.width)//2,28+(th-im.height)//2))
            ink.text((i*tw+9,8),f"{index:02} / {label}",fill="#d8ebe9")
        filename=f"focus-{index:02d}.png"
        tile.save(out/filename)
        manifest.append(f'- [{filename}]({filename})　{item["id"]}　{item["code"]}　{rect}')
    with (out/"next.md").open("a",encoding="utf-8") as f:
        f.write("\n"+"\n".join(manifest)+"\n" if manifest else "\n没有可排版的同帧图。\n")
