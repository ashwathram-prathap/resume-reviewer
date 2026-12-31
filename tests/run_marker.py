#!/usr/bin/env python3
"""One real review of a made-up résumé holding a random marker, then a search for anything left on this Mac.
The marker is made here, kept in memory and never printed."""
import base64, os, re, subprocess, tempfile, time, uuid
from pathlib import Path
from helpers import ROOT, make, line
import resume_review as rr

HOME = Path.home()
sysconf = lambda k: Path(subprocess.run(["getconf", k], stdout=subprocess.PIPE, text=True).stdout.strip())
ROOTS = [HOME / ".claude", HOME / ".claude.json", Path("/private/tmp"), Path("/private/var/tmp"), sysconf("DARWIN_USER_TEMP_DIR"),
         sysconf("DARWIN_USER_CACHE_DIR"), HOME / "Library/Caches/pagetool", HOME / "Library/Caches/claude-cli-nodejs", ROOT]


def files():
    out = {}
    for r in ROOTS:
        for d, _, names in os.walk(r) if r.is_dir() else [(r.parent, [], [r.name])]:
            for n in names:
                p = Path(d, n)
                try:
                    st = p.lstat()
                except OSError:
                    continue
                if p.is_file() and not p.is_symlink():
                    out[p] = (st.st_size, st.st_mtime_ns)
    return out


def search(paths, needles):
    hits, unread, size = [], 0, 0
    for p in paths:
        try:
            b = p.read_bytes()
        except OSError:
            unread += 1
            continue
        size += len(b)
        if any(n in b for n in needles):
            hits.append(p)
    return hits, unread, size


marker = "Zq" + uuid.uuid4().hex.translate(str.maketrans("0123456789", "ghijklmnop"))
data = make("png", [line("Sam Example", 18), line("Education", 13), line("BSc Biology, Example University, 2022 - 2026"),
                    line("Experience", 13), line("Lab Assistant, Example Lab, 2024 - 2025"), line(f"- Ran the {marker} project and logged 300 samples"),
                    line("- Helped with various tasks"), line("Skills", 13), line("Pipetting, Excel, R")])
pages, text = rr.read_pages(data, "png")
print("marker readable on the page:", marker.lower() in re.sub(r"\s", "", text).lower())
m = marker.encode()
needles = [m, m.lower(), m.decode().encode("utf-16-le"), data[2000:2064]]
for off in range(3):
    needles.append(base64.b64encode(b"\0" * off + m)[4:-4])
for pg in pages:
    raw = base64.b64decode(pg)
    needles += [raw[len(raw) // 2:][:64], pg.encode()[len(pg) // 2:][:64]]

before = files()
r = rr.review(data)
print("result:", r.kind, "| reply mentions the marker:", marker.lower() in r.text.lower())
time.sleep(3)
after = files()
new, changed = sorted(after.keys() - before.keys()), sorted(p for p in after.keys() & before.keys() if after[p] != before[p])
short = lambda p: str(p).replace(str(HOME), "~")
print(f"files before {len(before)}, after {len(after)}, removed {len(before.keys() - after.keys())}")
print("new:", *map(short, new), sep="\n  ")
print("changed:", *map(short, changed), sep="\n  ")
print("folders left by us:", [p.name for p in Path(tempfile.gettempdir()).glob("resume-review-*")])
hits, unread, size = search(after, needles)
print(f"searched {len(after)} files, {size / 1e6:.0f} MB, {unread} unreadable; files holding the marker or page: {[short(h) for h in hits]}")

control = []
with tempfile.TemporaryDirectory(dir=ROOT, prefix="control-") as c:  # the search must find what is planted
    for name, body in {"plain": b"x" + m, "b64": base64.b64encode(b"abcd" + m + b"xyz"), "file": data, "page": pages[0].encode()}.items():
        Path(c, name).write_bytes(body)
    control = [h.name for h in search([p for p in files() if Path(c) in p.parents], needles)[0]]
print("control, planted copies found:", sorted(control), "of 4")
