"""Pack integer label scans, align two existing renders or place matched passes side by side."""
import argparse
import json
from math import cos, sin, radians
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


def raster(path):
    with Image.open(path) as image:
        return image.convert("RGBA")


def save_png(im, target):
    with target.open("xb") as dest:
        im.save(dest, format="PNG")


def rle(args):
    with Image.open(args.input) as image:
        if image.mode not in {"L", "P", "I", "I;16"}:
            raise ValueError("Feed an integer ID image or palette indices, without smoothing")
        w, h = image.size
        pixels = image.load()
        rows = []
        for y in range(h):
            row = [[0, int(pixels[0, y])]]
            for x in range(1, w):
                label = int(pixels[x, y])
                if label != row[-1][1]:
                    row.append([x, label])
            rows.append(row)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(dict(width=w, height=h, rows=rows), stream, separators=(",", ":"))


def overlay(args):
    report = json.loads(args.report.read_text(encoding="utf-8-sig"))
    row = next(r for r in report["shots"] if r["id"] == args.id)
    fit = row["fit"]
    if not fit.get("factor"):
        raise ValueError(fit.get("reason", "No transform"))
    target, candidate = raster(args.reference), raster(args.render)
    if row.get("mirrored"):
        target = ImageOps.mirror(target)
    # Pillow maps output coordinates back to the input raster.
    ax, ay = fit["A"][0]
    bx, by = fit["B"][0]
    theta = radians(fit["roll"])
    c, s = cos(theta)/fit["factor"], sin(theta)/fit["factor"]
    mat = (c, s, bx-c*ax-s*ay, -s, c, by+s*ax-c*ay)
    layer = candidate.transform(target.size, Image.Transform.AFFINE, mat, Image.Resampling.BICUBIC)
    layer.putalpha(layer.getchannel("A").point(lambda p: round(p*.5)))
    composite = Image.alpha_composite(target, layer)
    if args.marks:
        pen = ImageDraw.Draw(composite)
        for item in fit.get("reading", {}).values():
            if "p" not in item:
                continue
            p, q = item["p"], item["q"]
            pen.line([tuple(p), tuple(q)], fill="#21616b", width=1)
            for (x,y), color in ((p, "#e77436"), (q, "#007883")):
                pen.ellipse((x-2,y-2,x+2,y+2), fill=color)
    save_png(composite, args.out)


def tone(args):
    photo=raster(args.input)
    gray=photo.convert("RGB").convert("L",(.2126,.7152,.0722,0.))
    region=photo.getchannel("A").point(lambda p:255 if p>=128 else 0)
    if args.ids and not args.mask:
        raise ValueError("Provide the corresponding ID mask")
    if args.mask:
        with Image.open(args.mask) as m:
            if m.size!=gray.size or m.mode not in ("1","I","I;16","P","L"):
                raise ValueError("Use a matching integer ID pass")
            labels=set(args.ids or [])
            if 0 in labels or any(v<0 or v>65535 for v in labels):
                raise ValueError("Select positive integer labels")
            include=Image.new("L",m.size)
            include.putdata([255 if (v in labels if labels else v>0) else 0 for v in m.getdata()])
            region=ImageChops.darker(region,include)
    hist=gray.histogram(region)
    total=sum(hist)
    if not total:
        raise ValueError("No visible selected pixels")
    def percentile(q):
        n=0
        for i,c in enumerate(hist):
            n+=c
            if n>total*q:
                return i
        return 255
    lo,hi=args.levels or (percentile(.05),percentile(.95))
    if not 0<=lo<hi<=255:
        raise ValueError("Provide two ordered --levels to inspect a narrow luminance range")
    stretched=gray.point([round(255*max(0.,min(1.,(v-lo)/(hi-lo)))) for v in range(256)])
    bg=Image.new("L",gray.size,235)
    display=Image.composite(stretched,bg,region).convert("RGB")
    if args.outline:
        boundary=ImageChops.subtract(region,region.filter(ImageFilter.MinFilter(3)))
        display.paste((17,132,140),(0,0,*display.size),boundary)
    save_png(display,args.out)
    print("Pixels",total,"levels",lo,hi,"median",percentile(.5))


def sheet(args):
    imgs = [raster(f) for f in args.images]
    w, h = imgs[0].size
    if any(im.size != (w, h) for im in imgs):
        raise ValueError("Use the same camera, time and dimensions for every pass")
    if args.rect:
        x0, y0, x1, y1 = args.rect
        if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
            raise ValueError("Crop outside raster")
        imgs = [im.crop(args.rect) for im in imgs]
        w, h = imgs[0].size
    cols = min(len(imgs), args.columns or len(imgs))
    if cols < 1:
        raise ValueError("--columns must be positive")
    output = Image.new("RGBA", (w*cols, h*((len(imgs)+cols-1)//cols)), "#f0f2f3")
    for i, im in enumerate(imgs):
        output.paste(im, (w*(i % cols), h*(i//cols)))
    save_png(output, args.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    pack = commands.add_parser("runs", help="Encode a label PNG as [start, id] runs")
    pack.add_argument("input", type=Path)
    pack.add_argument("out", type=Path)
    pack.set_defaults(run=rle)
    reg = commands.add_parser("overlay", help="Write a registered half-opacity comparison")
    reg.add_argument("report", type=Path)
    reg.add_argument("id")
    reg.add_argument("reference", type=Path)
    reg.add_argument("render", type=Path)
    reg.add_argument("out", type=Path)
    reg.add_argument("--marks", action="store_true")
    reg.set_defaults(run=overlay)
    contact = commands.add_parser("sheet", help="Keep input order, no scaling or inferred passes")
    contact.add_argument("out", type=Path)
    contact.add_argument("images", nargs="+", type=Path)
    contact.add_argument("--columns", type=int)
    contact.add_argument("--rect", nargs=4, type=int)
    contact.set_defaults(run=sheet)
    gray=commands.add_parser("tone",help="Inspect contrast in the actual shaded render")
    gray.add_argument("input",type=Path)
    gray.add_argument("out",type=Path)
    gray.add_argument("--mask",type=Path)
    gray.add_argument("--ids",type=int,nargs="+")
    gray.add_argument("--levels",type=int,nargs=2)
    gray.add_argument("--outline",action="store_true")
    gray.set_defaults(run=tone)
    args = parser.parse_args()
    args.run(args)
