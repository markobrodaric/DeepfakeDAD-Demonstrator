"""Build the self-contained Windows x64 setup from the current source checkout.
Run with Python 3 and Go 1.22+ on Windows, Linux or macOS; no app packages needed.
"""
from pathlib import Path
import os
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "installer"
DIST = ROOT / "dist"
VERSION = (ROOT / "deepfakedad" / "__init__.py").read_text().split('"')[-2]
# Include only what the app needs. The sample/default.mp4 is automatically included
# if supplied by the project maintainer, while personal settings remain external.
with zipfile.ZipFile(INSTALLER / "payload.zip", "w", zipfile.ZIP_DEFLATED) as z:
    files = [ROOT / x for x in ("main.py", "models.json", "requirements-base.txt", "requirements-hcsi.txt", "LICENSE-DRAFT.txt")]
    files += list((ROOT / "deepfakedad").rglob("*.py"))
    files += [p for p in (ROOT / "samples").rglob("*") if p.is_file()]
    for p in sorted(files):
        z.write(p, p.relative_to(ROOT).as_posix())
DIST.mkdir(exist_ok=True)
output = DIST / f"DeepfakeDAD-Setup-v{VERSION}.exe"
env = dict(os.environ, GOOS="windows", GOARCH="amd64", CGO_ENABLED="0")
subprocess.run(["go", "build", "-trimpath", "-ldflags", "-s -w -H=windowsgui", "-o", str(output), "."], cwd=INSTALLER, env=env, check=True)
print(output)
