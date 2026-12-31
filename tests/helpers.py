import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def line(t, s=10.5, **k):
    return {"t": t, "s": s, **k}


def make(fmt, *pages, **k):
    """Document bytes, made in memory."""
    spec = json.dumps({"format": fmt, "pages": pages, **k}).encode()
    return subprocess.run([ROOT / "bin" / "makedoc"], input=spec, stdout=subprocess.PIPE, check=True).stdout
