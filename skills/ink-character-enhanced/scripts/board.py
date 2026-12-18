"""Publish selected, existing matched renders as a three-column PNG. No scene execution."""
from pathlib import Path
import argparse
from PIL import Image, ImageDraw, ImageFont
from guide import read, local, hashed, digest, verify_report


def compose(job, report, folder, keys, width, font, diagnostic=False):
    verify_report(report)
    if report["source_hash"]!=digest(job):
        raise ValueError("Use the exact input associated with this report")
    if report["decision"]=="hold" or report.get("stage")!="evaluated":
        raise ValueError("Input or camera mismatch. Resolve the hold before making a board.")
    if (report["decision"] in {"revert","change_method"} or any(e["priority"]<=1 for e in report["events"])) and not diagnostic:
        raise ValueError("Resolve the serious warnings first. Use --diagnostic only for a marked review image.")
    info={v["id"]:v for v in report["views"]}
    if report["views_hash"]!=digest(report["views"]):
        raise ValueError("View ledger was modified")
    for role,h in report["reports"].items():
        if hashed(local(folder,job["reports"][role]))!=h:
            raise ValueError("Report inputs changed. Re-run guide.py.")
    views={v["id"]:v for v in job["views"]}
    for name,entry in info.items():
        for channel,h in entry["hashes"].items():
            if hashed(local(folder,views[name][channel]))!=h:
                raise ValueError(name+": report input changed. Re-run guide.py.")
    if len(set(keys))!=len(keys) or not 1<=len(keys)<=6 or not 180<=width<=1280:
        raise ValueError("Choose 1 to 6 unique views and a column width of 180..1280")
    rows=[]
    for i,name in enumerate(keys,1):
        view=views[name]
        w,h=view["size"]
        if w<=0 or h<=0 or not .3<=w/h<=3:
            raise ValueError("Use an uncropped portrait or landscape frame")
        height=round(width*h/w)
        label=view.get("caption",name)
        if not font and not label.isascii():
            raise ValueError("Supply a local --font covering the caption characters")
        row=Image.new("RGB",(width*3+8,height+42),"#18232e")
        draw=ImageDraw.Draw(row)
        draw.text((8,7),f"{i:02}",font=font or ImageFont.load_default(),fill="#89d8c6")
        draw.text((52,7),label,font=font or ImageFont.load_default(),fill="#e0e9ef")
        for j,k in enumerate(["image","wire","clay"]):
            file=local(folder,view[k])
            if hashed(file)!=info[name]["hashes"][k]:
                raise ValueError("Pass changed after review: "+name)
            with Image.open(file) as image:
                if image.size!=(w,h):
                    raise ValueError("Expect identical dimensions for every column")
                tile=image.convert("RGBA")
                bg=Image.new("RGBA",tile.size,"#e4eaee")
                bg.alpha_composite(tile)
                row.paste(bg.convert("RGB").resize((width,height),Image.Resampling.LANCZOS),
                          (j*(width+4),42))
        rows.append(row)
    page=Image.new("RGB",(width*3+32,64+sum(r.height for r in rows)),"#18232e")
    draw=ImageDraw.Draw(page)
    for col,label in enumerate(("COLOR","WIRE","CLAY")):
        draw.text((20+col*(width+4),16),label,font=font or ImageFont.load_default(),fill="#f2f5f8")
    y=52
    for row in rows:
        page.paste(row,(12,y))
        y+=row.height
    if diagnostic:
        stamped=Image.new("RGB",(page.width,page.height+46),"#852F24")
        stamped.paste(page,(0,46))
        ImageDraw.Draw(stamped).text((14,12),"DIAGNOSTIC ONLY   /   "+report["decision"].upper(),font=font or ImageFont.load_default(),fill="#FFFFFF")
        return stamped
    return page


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for arg in ("job","report","out"):
        ap.add_argument(arg,type=Path)
    ap.add_argument("views",nargs="+")
    ap.add_argument("--width",type=int,default=560)
    ap.add_argument("--font",type=Path)
    ap.add_argument("--diagnostic",action="store_true",help="Always stamp an internal review board")
    cfg=ap.parse_args()
    f=ImageFont.truetype(str(cfg.font),21) if cfg.font else None
    result=compose(read(cfg.job),read(cfg.report),cfg.job.resolve().parent,cfg.views,cfg.width,f,cfg.diagnostic)
    with cfg.out.open("xb") as dest:
        result.save(dest,format="PNG")
