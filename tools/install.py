"""Install this skill without replacing a pre-existing version."""
import argparse
import os
from pathlib import Path
import shutil

SKILL = "ink-character-enhanced"
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/"skills"/SKILL
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--to", type=Path,
                        default=Path(os.environ.get("CODEX_HOME", Path.home()/".codex"))/"skills")
    dest = parser.parse_args().to.expanduser().resolve()/SKILL
    if not (SRC/"SKILL.md").is_file():
        raise FileNotFoundError("Missing skill entry")
    if dest.is_relative_to(SRC):
        raise ValueError("Choose a destination outside the skill source")
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"Keep existing installation at {dest}")
    # Install only files on the package allowlist, never work folders or local dependencies.
    from package import FILES
    inputs=[(SRC/k,dest/k) for k in FILES]
    inputs.extend((ROOT/k,dest/k) for k in ("LICENSE","NOTICE.md"))
    for source,target in inputs:
        if (not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(ROOT)
                or not target.resolve().is_relative_to(dest)):
            raise ValueError(source)
    dest.mkdir(parents=True,exist_ok=False)
    for source,target in inputs:
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    print(dest)
