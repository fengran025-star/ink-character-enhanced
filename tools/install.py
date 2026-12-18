"""Local install and reversible upgrades. Run from an unpacked Ink Character repository."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

sys.dont_write_bytecode=True
from package import FILES, ROOT, SKILL

SRC=ROOT/"skills"/SKILL
RECEIPT=".ink-install.json"
OLD={
    "6e57366c548be866e54d196dc8fd8a7e8a9360f932dccfd3856b117fc945fdab",  # 0.2.0 standalone
    "77f63f7b71eb35cf81b748c8e073d86da8e291de87839716e2efcb9273ac159b",
    "0a1fcbb0d1f66d938cd1157aafa4359c96b2ffd76aaea07d64c3d7766c15613c",
}


def file_id(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()


def identity(index):
    raw=json.dumps(index,sort_keys=True,separators=(",",":")).encode()
    return hashlib.sha256(raw).hexdigest()


def linked(p):
    return p.is_symlink() or (p.exists() and bool(getattr(p.lstat(),"st_file_attributes",0)&
                                     getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024)))


def inspect_tree(path):
    if linked(path) or not path.is_dir():
        raise ValueError("Use an ordinary skill directory. Links and special files are unsupported.")
    index={}
    for folder,dirs,files in os.walk(path,followlinks=False,onerror=raise_error):
        here=Path(folder)
        for name in dirs+files:
            if linked(here/name):
                raise ValueError("No links inside installed skills: "+str(here/name))
        for name in files:
            file=here/name
            if not file.is_file():
                raise ValueError("Special file: "+str(file))
            key=file.relative_to(path).as_posix()
            if key==RECEIPT or ("__pycache__" in file.parts and file.suffix==".pyc"):
                continue
            index[key]=file_id(file)
    return index


def raise_error(err):
    raise err


def version(path):
    v=path/"VERSION"
    return v.read_text(encoding="utf-8-sig").strip() if v.is_file() else "unversioned"


def recognized(path,existing):
    if identity(existing) in OLD:
        return True
    receipt=path/RECEIPT
    if not receipt.is_file():
        return False
    entry=json.loads(receipt.read_text(encoding="utf-8"))
    return (entry.get("name")==SKILL and entry.get("version")==version(path)
            and entry.get("sha256")==identity(existing))


def main(args):
    parent=args.to.expanduser().resolve()
    dest=parent/SKILL
    if dest.is_relative_to(ROOT) or ROOT.is_relative_to(dest) or linked(dest):
        raise ValueError("Choose a real directory outside the checkout")
    inputs={k:SRC/k for k in FILES}
    inputs.update({k:ROOT/k for k in ("LICENSE","NOTICE.md")})
    for key,p in inputs.items():
        if linked(p) or not p.is_file() or not p.resolve().is_relative_to(ROOT) or not (dest/key).resolve().is_relative_to(dest):
            raise ValueError("Unexpected source or destination in manifest: "+key)
    want={k:file_id(p) for k,p in inputs.items()}
    current=None
    if dest.exists():
        current=inspect_tree(dest)
        if "SKILL.md" not in current or ("name: "+SKILL) not in (dest/"SKILL.md").read_text(encoding="utf-8-sig").splitlines():
            raise ValueError("Existing directory does not identify this skill")
        print("Installed",version(dest),"->",version(SRC))
        if current==want:
            print("Already up to date:",dest)
            return
        if not args.upgrade:
            raise SystemExit("Existing copy kept. Preview with --upgrade --dry-run")
        if not recognized(dest,current) and not args.backup_modified:
            raise SystemExit("Local edits or unknown version. Review first, then --upgrade --backup-modified to preserve the entire old folder.")
    archive=parent.parent/"ink-character-backups"
    if current is not None and (linked(archive) or archive.resolve().is_relative_to(dest)):
        raise ValueError("Invalid backup directory")
    print("Destination",dest,"version",version(SRC))
    if current is not None:
        print("Backup parent",archive)
    if args.dry_run:
        return
    parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".ink-stage-",dir=parent))
    backup=None
    try:
        for key,p in inputs.items():
            target=stage/key
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,target)
        if inspect_tree(stage)!=want:
            raise ValueError("Staged files changed")
        entry={"name":SKILL,"version":version(stage),"sha256":identity(want)}
        (stage/RECEIPT).write_text(json.dumps(entry,indent=2)+"\n",encoding="utf-8")
        if current is not None:
            archive.mkdir(parents=True,exist_ok=True)
            base=Path(tempfile.mkdtemp(prefix=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-"),dir=archive))
            saved=base/SKILL
            if inspect_tree(dest)!=current:
                raise ValueError("Installation changed during preparation. Retry after checking local edits.")
            dest.rename(saved)
            backup=saved
            print("Backup",backup)
        if dest.exists() or linked(dest):
            raise FileExistsError(dest)
        stage.rename(dest)
        print("Installed",dest)
    except BaseException:
        if backup and backup.is_dir() and not dest.exists() and not linked(dest):
            backup.rename(dest)
            print("Restored previous installation")
        raise
    finally:
        if stage.is_dir() and not linked(stage) and stage.resolve().parent==parent:
            shutil.rmtree(stage)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--to",type=Path,default=Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))/"skills")
    ap.add_argument("--dry-run",action="store_true",help="Preview changes without writing files")
    ap.add_argument("--upgrade",action="store_true",help="Keep a backup and replace a known prior version")
    ap.add_argument("--backup-modified",action="store_true",help="Explicitly move local edits to the backup without merging")
    opts=ap.parse_args()
    if opts.backup_modified and not opts.upgrade:
        ap.error("--backup-modified needs --upgrade")
    main(opts)
