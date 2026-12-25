"""Put the browser demo together: the page, the example files, and the engine with its Excel library.

    python tools/build_site.py _site && python -m http.server -d _site 8000
"""
import hashlib
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

PYODIDE, PYODIDE_SHA256 = "314.0.8", "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb"
ROOT, out = Path(__file__).resolve().parent.parent, Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
shutil.rmtree(out, ignore_errors=True)
(out / "samples").mkdir(parents=True)
shutil.copy(ROOT / "site" / "index.html", out)
for f in (ROOT / "samples").iterdir():
    if f.suffix in (".csv", ".xlsx"):
        shutil.copy(f, out / "samples")
with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(out / "handoff.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "-d", tmp, "openpyxl==3.1.5", "et_xmlfile==2.0.0"], check=True)
    for wheel in Path(tmp).glob("*.whl"):
        with zipfile.ZipFile(wheel) as w:
            for name in w.namelist():
                bundle.writestr(name, w.read(name))
    for f in (ROOT / "addons" / "handoff" / "engine").glob("*.py"):
        bundle.write(f, f"engine/{f.name}")
    bundle.write(ROOT / "site" / "bridge.py", "bridge.py")
# Python itself, compiled for the browser. Served from the same place as the page, so no other site is involved.
raw = urllib.request.urlopen(f"https://registry.npmjs.org/pyodide/-/pyodide-{PYODIDE}.tgz", timeout=120).read()
if hashlib.sha256(raw).hexdigest() != PYODIDE_SHA256:
    sys.exit("The Pyodide download isn't the version this was tested with.")
(out / "python").mkdir()
with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
    for name in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"):
        (out / "python" / name).write_bytes(tar.extractfile(f"package/{name}").read())
print("Built", out)
