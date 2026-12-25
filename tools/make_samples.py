"""Write one generated customer to samples/. Pass a number for a different one."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "addons" / "handoff" / "tests"))
from messy_files import make  # noqa: E402

files, truth, planted = make(int(sys.argv[1]) if len(sys.argv) > 1 else 7)
for name, raw in files.items():
    (ROOT / "samples" / name).write_bytes(raw)
(ROOT / "samples" / "truth.json").write_text(json.dumps({"records": truth, "planted": planted}, indent=1, ensure_ascii=False))
print({k: len(v) for k, v in truth.items()}, len(planted), "planted problems")
