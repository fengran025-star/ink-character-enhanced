"""Run the installed skill's entry point from a repository checkout."""
from pathlib import Path
import runpy

if __name__=="__main__":
    root=Path(__file__).resolve().parent
    runpy.run_path(str(root/"skills"/"ink-character-enhanced"/"ink.py"),run_name="__main__")
