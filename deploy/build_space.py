"""Assemble a read-only hosted copy of ForgeAI for a Hugging Face Docker Space.

    python deploy/build_space.py          # writes ./space_build/

Then, on huggingface.co: New Space -> SDK "Gradio" -> Blank template -> Public (Docker is a paid option). In the Space open
Files -> Add file -> Upload files, and drag in the CONTENTS of space_build/ (not the folder itself).
The Space builds the image and serves the UI on port 7860. It is read-only: no model, no keys, no uploads.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "space_build"

README = """---
title: ForgeAI
emoji: 📰
colorFrom: red
colorTo: gray
sdk: gradio
sdk_version: 5.0.0
app_file: app.py
pinned: false
---

# ForgeAI (read-only demo)

Browse the factory's committed runs: the held-out score first, then the groundability guard, tool decisions,
the repair loop with kept and reverted changes, every generated eval case and what still fails.

This hosted copy is read-only (no model, no keys). The agents run on a local model; to build or chat with one,
clone the repository and run `python -m forge ui`.
"""

APP = """import os
os.environ["FORGE_READONLY"] = "1"
try:  # a ZeroGPU Space refuses to start without a @spaces.GPU function; this one is never called
    import spaces

    @spaces.GPU
    def _unused():
        return None
except Exception:
    pass
from forge.ui.server import serve
serve(port=7860, open_browser=False, host="0.0.0.0")
"""

if __name__ == "__main__":
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(ROOT / "forge", OUT / "forge", ignore=ignore)
    shutil.copytree(ROOT / "runs", OUT / "runs", ignore=ignore)
    (OUT / "README.md").write_text(README, encoding="utf-8")
    (OUT / "app.py").write_text(APP, encoding="utf-8")
    (OUT / "requirements.txt").write_text("requests>=2.31\npyyaml>=6.0\npypdf>=4.0\nspaces\n", encoding="utf-8")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(f"built {OUT} ({size:.1f} MB). Upload the CONTENTS of that folder to your Hugging Face Space.")
