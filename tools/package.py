"""Create allowlisted release archives in dist without copying the working directory."""
import argparse
import hashlib
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

SKILL = "ink-character-enhanced"
ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "SKILL.md",
    "VERSION",
    "agents/openai.yaml",
    "examples/cameras.json",
    "examples/check.json",
    "examples/cuts.json",
    "examples/design.json",
    "examples/forms.json",
    "examples/job.json",
    "examples/lock.json",
    "examples/pins.json",
    "examples/proportions.json",
    "examples/references.json",
    "examples/responses.json",
    "examples/scan.json",
    "examples/shots.json",
    "examples/studio.json",
    "examples/topology.json",
    "ink.py",
    "presets/studio/acting.mjs",
    "presets/studio/acting_board.py",
    "presets/studio/author.py",
    "presets/studio/bake.mjs",
    "presets/studio/blouse.mjs",
    "presets/studio/blouse.py",
    "presets/studio/contact.mjs",
    "presets/studio/dress.mjs",
    "presets/studio/dynamics.mjs",
    "presets/studio/eyes.mjs",
    "presets/studio/fingers.py",
    "presets/studio/form-fit.mjs",
    "presets/studio/linework.mjs",
    "presets/studio/locks.py",
    "presets/studio/orbit.mjs",
    "presets/studio/paint.mjs",
    "presets/studio/perform.mjs",
    "presets/studio/sections.py",
    "presets/studio/silk.mjs",
    "presets/studio/uniform.mjs",
    "presets/studio/view-fit.mjs",
    "references/aesthetic.md",
    "references/build.md",
    "references/delivery.md",
    "references/edit.md",
    "references/evidence.md",
    "references/face.md",
    "references/feedback.md",
    "references/geometry.md",
    "references/guide.md",
    "references/hair.md",
    "references/pose.md",
    "references/process.md",
    "references/runtime.md",
    "references/sources.md",
    "references/studio.md",
    "references/tools.md",
    "scripts/board.py",
    "scripts/build.py",
    "scripts/camera_match.py",
    "scripts/capture.mjs",
    "scripts/cards.py",
    "scripts/changes.py",
    "scripts/check.py",
    "scripts/contours.mjs",
    "scripts/curves.py",
    "scripts/draft.py",
    "scripts/glb.py",
    "scripts/guide.py",
    "scripts/landmarks.py",
    "scripts/luma.mjs",
    "scripts/marks.html",
    "scripts/markup.py",
    "scripts/passes.py",
    "scripts/pins.py",
    "scripts/plates.py",
    "scripts/points.py",
    "scripts/project.py",
    "scripts/proportions.py",
    "scripts/raster.py",
    "scripts/reference-frames.mjs",
    "scripts/refs.py",
    "scripts/registration.mjs",
    "scripts/response.py",
    "scripts/review.mjs",
    "scripts/scope.py",
    "scripts/silhouette.py",
    "scripts/studio.py",
    "scripts/surface.py",
    "scripts/topology.py",
    "scripts/trace.html",
    "scripts/transport.py"
]
META = ["CHANGELOG.md", "README.md", "README_EN.md", "NOTICE.md", "LICENSE", ".gitignore", ".gitattributes",
        "ink.py", "tools/install.py", "tools/package.py"]


def content(path):
    file = ROOT/path
    if file.is_symlink() or not file.resolve().is_relative_to(ROOT):
        raise ValueError(path)
    data = file.read_bytes().replace(b"\r\n",b"\n")
    if path in {"README.md", "README_EN.md"} and b"<!-- local-gallery:" in data:
        text, count = re.subn(r"<!-- local-gallery:start -->.*?<!-- local-gallery:end -->\s*",
                              "", data.decode("utf-8"), flags=re.S)
        if count != 1 or "gallery/" in text:
            raise ValueError("Check README gallery markup")
        data = text.encode("utf-8")
    if path in {"README.md","README_EN.md"} and b"gallery/" in data:
        raise ValueError("No gallery in tool archives")
    return data


def build():
    dist = ROOT/"dist"
    if dist.is_symlink() or not dist.resolve().is_relative_to(ROOT):
        raise ValueError("Use a local dist directory")
    dist.mkdir(exist_ok=True)
    src = "skills/"+SKILL+"/"
    repo = {k:content(k) for k in META}
    single = {k:content(src+k) for k in FILES}
    repo.update({src+k:v for k,v in single.items()})
    single["LICENSE"], single["NOTICE.md"] = repo["LICENSE"], repo["NOTICE.md"]
    checksum=dist/"SHA256SUMS.txt"
    if checksum.is_symlink() or checksum.resolve().parent!=dist.resolve():
        raise ValueError("Use a local checksum path")
    sums=[]
    for name, files in [("repo",repo),("skill",single)]:
        dest = dist/f"{SKILL}-{name}.zip"
        if dest.is_symlink() or dest.resolve().parent!=dist.resolve():
            raise ValueError("Expected a local archive path")
        with ZipFile(dest, mode="w") as output:
            for path, data in sorted(files.items()):
                item = ZipInfo(SKILL+"/"+path, (2026, 12, 19, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                output.writestr(item, data, compress_type=ZIP_DEFLATED, compresslevel=8)
        sums.append(hashlib.sha256(dest.read_bytes()).hexdigest()+"  "+dest.name)
        print(sums[-1])
    with checksum.open("w",encoding="utf-8",newline="\n") as stream:
        stream.write("\n".join(sums)+"\n")


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    build()
