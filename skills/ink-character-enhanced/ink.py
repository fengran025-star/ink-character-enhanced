"""Ink Character. Local operations only. Run 'python ink.py doctor' to see available tasks."""
import argparse
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import webbrowser

ROOT=Path(__file__).resolve().parent
SCRIPTS=ROOT/"scripts"
VERSION=(ROOT/"VERSION").read_text(encoding="utf-8-sig").strip()


def binary(name):
    custom=os.environ.get(name.upper()+"_BIN") or (os.environ.get("FFMPEG") if name=="ffmpeg" else None)
    if custom:
        return shutil.which(custom)
    found=shutil.which(name)
    if found or name!="blender":
        return found
    if os.name=="nt":
        if not os.environ.get("ProgramFiles"):
            return None
        root=Path(os.environ["ProgramFiles"])/"Blender Foundation"
        def order(folder):
            return tuple(int(x) for x in re.findall(r"\d+",folder.parent.name))
        choices=sorted(root.glob("Blender */blender.exe"),key=order,reverse=True)
    elif sys.platform=="darwin":
        choices=[p/"Blender.app/Contents/MacOS/Blender" for p in (Path("/Applications"),Path.home()/"Applications")]
    else:
        choices=[Path("/snap/bin/blender"),Path("/opt/blender/blender")]
    return next((str(p) for p in choices if p.is_file() and os.access(p,os.X_OK)),None)


def package(name,module):
    if importlib.util.find_spec(module) is None:
        return None
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "present"


def doctor(as_json=False,paths=False):
    """Identify candidates without starting a renderer, installing software or probing a GPU."""
    executables={k:binary(k) for k in ("blender","node","ffmpeg")}
    modules={k:package(k,v) for k,v in (("Pillow","PIL"),("svgpathtools","svgpathtools"),
                                         ("imageio-ffmpeg","imageio_ffmpeg"))}
    tools={"Python":".".join(map(str,sys.version_info[:3])),
           **{k:(v if paths else "found") if v else None for k,v in executables.items()},**modules}
    good={k:bool(v) for k,v in tools.items()}
    good["Python"]=sys.version_info>=(3,10)
    if modules["Pillow"] and modules["Pillow"]!="present":
        good["Pillow"]=int(modules["Pillow"].split(".")[0])>=10
    tasks={"reference / GLB":[], "editable draft":["blender"],"capture":["blender"],
           "contact / rig":["blender"],"points / image spans / board":["Pillow"],
           "image ID sweep":["Pillow","node"],"SVG curves":["svgpathtools"],
           "video frames":["node"]+([] if good["imageio-ffmpeg"] else ["ffmpeg"])}
    missing={k:[n for n in ["Python",*requirements] if not good[n]] for k,requirements in tasks.items()}
    report={"version":VERSION,"tools":tools,"missing":missing,"scope":"Discovery only. No runtime or GPU test."}
    if as_json:
        print(json.dumps(report,ensure_ascii=False,indent=2))
        return
    print("Ink Character",VERSION,"· 本地环境")
    for k,v in tools.items():
        print(f"{k:<20}",v or "未发现")
    for k,v in missing.items():
        print(f"{k:<25}","依赖已找到" if not v else "缺少 "+"、".join(v))
    print("仅检查路径和包信息。不会启动 Blender、检测驱动或安装软件。")
    print("可用 BLENDER_BIN、NODE_BIN、FFMPEG_BIN 指定程序路径。")


def run(name,argv,*,blender=False):
    env=os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"]="1"
    if binary("node"):
        env["PATH"]=str(Path(binary("node")).resolve().parent)+os.pathsep+env.get("PATH","")
    script=str(SCRIPTS/(name+".py"))
    if blender:
        app=binary("blender")
        if not app:
            raise SystemExit("未找到 Blender。设置 BLENDER_BIN 后再运行 ink.py doctor。")
        cmd=[app,"--background","--factory-startup","--disable-autoexec","--python-exit-code","1",
             "--python",script,"--"]
    else:
        cmd=[sys.executable,"-B","-X","utf8",script]
    result=subprocess.run([*cmd,*map(str,argv)],env=env,check=False)
    if result.returncode:
        raise SystemExit(result.returncode)


def capture(a):
    opts=[a.model,a.out]
    for name in ("revision","settings","match","device","framing","scope"):
        value=getattr(a,name)
        if value is not None:
            opts.extend(["--"+name,value])
    run("studio",opts,blender=True)
    print("Job",a.out/"job.json")
    if a.board:
        job=a.out/"job.json"
        report=a.out/"review"
        run("guide",[job,report])
        result=json.loads((report/"report.json").read_text(encoding="utf-8"))
        if result["decision"] in {"hold","revert","change_method"} or any(e["priority"]<=1 for e in result["events"]):
            raise SystemExit("Board withheld. See "+str(report/"next.md"))
        ids=[v["id"] for v in result["views"]][:6]
        run("board",[job,report/"report.json",a.out/"board.png",*ids])
        print("Board",a.out/"board.png")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version",action="version",version=VERSION)
    sub=ap.add_subparsers(dest="cmd",required=True)
    check=sub.add_parser("doctor",help="Discover programs and optional dependencies")
    check.add_argument("--json",action="store_true")
    check.add_argument("--paths",action="store_true")
    mark=sub.add_parser("annotate",help="Open a local annotation page")
    mark.add_argument("mode",choices=["marks","trace","measure"],nargs="?",default="marks")
    mark.add_argument("--path",action="store_true",help="Show the page location only")
    frames=sub.add_parser("frames",help="Extract requested stills from local videos using Node and FFmpeg")
    frames.add_argument("cuts",type=Path)
    frames.add_argument("out",type=Path)
    assets=sub.add_parser("inspect",help="Read a GLB or list objects and expressions in Blender")
    assets.add_argument("model",type=Path)
    assets.add_argument("out",type=Path)
    assets.add_argument("--inventory",action="store_true")
    take=sub.add_parser("capture",help="Create matching image passes from a GLB or Blender file")
    take.add_argument("model",type=Path)
    take.add_argument("out",type=Path)
    choice=take.add_mutually_exclusive_group()
    choice.add_argument("--settings",type=Path)
    choice.add_argument("--match",type=Path)
    take.add_argument("--device",choices=["auto","cpu","optix","cuda","metal","hip","oneapi"])
    take.add_argument("--scope",choices=["auto","fixed"],help="Resolve legacy rig selection when matching")
    take.add_argument("--framing",choices=["first","all"])
    take.add_argument("--revision")
    take.add_argument("--board",action="store_true",help="Also compose a sheet with up to six views")
    for key,name,description in (
        ("refs","refs","Organize image references"),("points","points","Bind observed points to image files"),
        ("draft","draft","Prepare an editable character draft"),
        ("build","build","Construct a new Blender file"),("review","guide","Check evidence and prioritize changes"),
        ("compare","changes","Compare two fixed camera captures"),("board","board","Compose matching passes")):
        sub.add_parser(key,help=description,add_help=False).set_defaults(script=name)
    args,rest=ap.parse_known_args()
    if hasattr(args,"script"):
        run(args.script,rest,blender=args.script=="build")
        return
    if rest:
        ap.error("Unknown arguments: "+" ".join(rest))
    if args.cmd=="doctor":
        doctor(args.json,args.paths)
    elif args.cmd=="annotate":
        page=SCRIPTS/(("marks" if args.mode=="measure" else args.mode)+".html")
        address=page.as_uri()+("#measure" if args.mode=="measure" else "")
        print(address)
        if not args.path:
            webbrowser.open(address,new=2)
    elif args.cmd=="frames":
        node=binary("node")
        if not node:
            ap.error("Set NODE_BIN or install Node.js before extracting frames")
        env={**os.environ,"INK_PYTHON":sys.executable}
        cmd=[node,str(SCRIPTS/"reference-frames.mjs"),str(args.cuts),str(args.out)]
        raise SystemExit(subprocess.run(cmd,env=env,check=False).returncode)
    elif args.cmd=="inspect":
        if args.inventory or args.model.suffix.lower()==".blend":
            run("studio",[args.model,args.out,"--inventory"],blender=True)
        elif args.model.suffix.lower()==".glb":
            run("glb",[args.model,args.out])
        else:
            ap.error("Choose a .glb or .blend file")
    elif args.cmd=="capture":
        if args.scope and not args.match:
            ap.error("--scope requires a legacy --match rig")
        if args.match and args.framing:
            ap.error("--match retains the saved framing")
        capture(args)


if __name__=="__main__":
    main()
