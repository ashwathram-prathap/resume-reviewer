import json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def line(t, s=10.5, **k):
    return {"t": t, "s": s, **k}


def lean():
    """Path of the Lean program, or skip the test. The Lean checks compare the Python with the proven model."""
    import pytest
    exe = shutil.which("lean") or os.path.expanduser("~/.elan/bin/lean")
    if not os.path.exists(exe):
        pytest.skip("Lean 4 is not installed (see the README); this test compares the Python with the Lean model")
    return exe


def need_mac():
    """Skip a test that needs the Swift programs that ./build.sh compiles on a Mac."""
    import pytest
    if not (ROOT / "bin" / "makedoc").exists() or not (ROOT / "bin" / "pagetool").exists() or sys.platform != "darwin":
        pytest.skip("needs a Mac and ./build.sh (bin/makedoc and bin/pagetool are Swift programs)")


def make(fmt, *pages, **k):
    """Document bytes, made in memory."""
    need_mac()
    spec = json.dumps({"format": fmt, "pages": pages, **k}).encode()
    return subprocess.run([ROOT / "bin" / "makedoc"], input=spec, stdout=subprocess.PIPE, check=True).stdout
