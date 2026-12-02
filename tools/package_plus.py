"""Build a portable desktop Plus archive on the current runner."""
from pathlib import Path
import shutil
import subprocess
import sys

name = "y-mt-dna-analyzer-plus"
target = sys.argv[1]
args = [sys.executable, "-m", "PyInstaller", "--windowed", "--name", name,
        "--add-data", "cram_assets:cram_assets"]
for path in Path("required_files").iterdir():
    if path.is_file():
        args.extend(["--add-data", f"{path}:."])
args.extend(["--hidden-import", "mtda_gui", "--hidden-import", "yda_gui", "y-mt-dna-analyzer.py"])
subprocess.run(args, check=True)
Path("release").mkdir(exist_ok=True)
archive = f"release/{name}-{target}"
if target.startswith("macos"):
    subprocess.run(["ditto", "-c", "-k", "--keepParent", f"dist/{name}.app", archive + ".zip"], check=True)
else:
    shutil.make_archive(archive, "zip", "dist", name)
