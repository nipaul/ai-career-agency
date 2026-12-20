"""Eval personas: fictional people with a career inventory and a profile.

`jordan` is the template persona the skills ship with (shared/templates); the others live in this folder. Their
files are named *.persona.md / *.persona.json so .gitignore, which keeps real career-inventory.md and profile.json
files out of the repository, doesn't hide them. Runners copy them under the real names into a scratch folder.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def persona_files(name):
    """{"inventory": Path, "profile": Path} for a persona."""
    if name == "jordan":
        t = ROOT / "shared" / "templates"
        return {"inventory": t / "career-inventory.example.md", "profile": t / "profile.example.json"}
    d = HERE / name
    files = {"inventory": d / "career-inventory.persona.md", "profile": d / "profile.persona.json"}
    for f in files.values():
        if not f.is_file():
            raise FileNotFoundError(f"persona {name!r}: missing {f}")
    return files


def names():
    return ["jordan"] + sorted(p.name for p in HERE.iterdir() if (p / "career-inventory.persona.md").is_file())
