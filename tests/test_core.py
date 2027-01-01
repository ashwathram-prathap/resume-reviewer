"""Deterministic parts. No model calls. Expected answers come from how each input is built, not from the code."""
import os, random, signal, string, subprocess, sys, tempfile, time
from pathlib import Path
import pytest
import helpers
from helpers import ROOT, line, make
import contact_filter as cf
import resume_review as rr

R = random.Random(20261231)
FRAMES = ["Move {} to the top line.", "The line with {} is too long", "{}", "Keep it short: {}, then the skills.", "remove ({}) and add dates"]
WORDS = ["maple", "Oak", "King", "Queen", "Hill", "Victoria", "elm", "River", "Church", "Station"]


def digits(n):
    return "".join(R.choice(string.digits) for _ in range(n))


def phone():
    a, b, c = str(R.randint(200, 999)), str(R.randint(200, 999)), digits(4)
    sep = R.choice(["-", " ", ".", "", " - ", "/", "–", "·", "_", "  "])
    core = R.choice([sep.join([a, b, c]), f"({a}) {b}-{c}", f"({a}){b}{sep}{c}", sep.join([a[:2], a[2] + b, c[:2], c[2:]])])
    s = R.choice(["", "+1 ", "+44 ", "1-", "+91-", "tel:"]) + core
    if R.random() < .15:  # full-width digits
        s = "".join(chr(ord(ch) + 0xFEE0) if ch.isdigit() else ch for ch in s)
    if R.random() < .15:  # invisible characters between digits
        s = "\u200b".join(s)
    return s


def email():
    u = "".join(R.choice(string.ascii_lowercase + "._-+" + string.digits) for _ in range(R.randint(1, 12))).strip(".") or "a"
    d = "".join(R.choice(string.ascii_lowercase) for _ in range(6)) + R.choice([".com", ".ca", ".co.uk", ".museum", ".io"])
    return u + R.choice(["@", " @ ", "＠"]) + d if R.random() < .7 else u + R.choice([" at ", " (at) ", "[at]"]) + d.split(".")[0] + R.choice([" dot ", " (dot) ", "[dot]"]) + "com"


def address():
    n = str(R.randint(1, 99999)) + R.choice(["", "", "B"])
    w = " ".join(R.choice(WORDS).capitalize() for _ in range(R.randint(1, 3)))
    return f"{n} {w} {R.choice(['Street', 'St', 'Ave', 'Avenue', 'Road', 'Rd.', 'Crescent', 'Blvd', 'Dr', 'Lane', 'Court', 'Way'])}"


def postcode():
    l = lambda: R.choice(string.ascii_uppercase)
    return R.choice([f"{l()}{digits(1)}{l()} {digits(1)}{l()}{digits(1)}", f"{l()}{l()}{digits(1)} {digits(1)}{l()}{l()}",
                     f"{R.choice(['CA', 'NY', 'TX', 'WA'])} {digits(5)}"])


def url():
    h = "".join(R.choice(string.ascii_lowercase) for _ in range(7))
    return R.choice([f"https://{h}.example/{h}", f"www.{h}.org", f"{h}.com", f"linkedin.com/in/{h}", f"github.com/{h}", f"{h}.dev"])


@pytest.mark.parametrize("gen", [phone, email, address, postcode, url])
def test_every_generated_detail_is_blocked(gen):
    missed = []
    for _ in range(4000):
        s = R.choice(FRAMES).format(gen())
        if cf.is_clean(s):
            missed.append(s)
    assert not missed, (len(missed), missed[:8])


def test_spelled_phone_is_blocked():
    names = "zero one two three four five six seven eight nine".split()
    for _ in range(1000):
        assert not cf.is_clean("Call " + R.choice([" ", "-", ", "]).join(R.choice(names) for _ in range(R.randint(7, 11))))


BENIGN = """Move the 2023 - 2025 role above education.
Say how many of the 1,200,000 users you reached between 2019-2021.
Dates read 09/2022 - 05/2023 in one place and Sep 2022 in another.
Cut report time from 40 minutes to 6 minutes, a gain of 85%.
GPA 3.7/4.0 is worth keeping.
Name the tools: Python, C++, Node.js, ASP.NET, Next.js, React 18.
Put 2021, 2022 and 2023 in the same format.
"Responsible for helping the team" says little. State one result.
Handled $2,500,000 in assets across 14 accounts.
The 28 bed ward line should say how many patients you cared for.
Lead with the intern role at Sample Labs (May 2026 - Aug 2026).
Shift the 2018-2021 job below the 2021-present job.
One page is enough for 3 roles and 2 projects.
Add your city, but leave out the street address.""".splitlines()


@pytest.mark.parametrize("s", BENIGN)
def test_ordinary_advice_is_allowed(s):
    assert cf.is_clean(s), cf.find(s)


def test_details_copied_from_the_page_are_blocked_in_any_spacing():
    page = "Sam Fake\nAddress: Rosewood Haus, Lindenplatz\nMobile 780 555 0119 | sam@fake.example\nWelder 2019 - 2023"
    d = cf.source_details(page)
    for s in ("Rosewood Haus is not needed", "drop ROSE-WOOD HAUS", "lindenplatz can go", "ends in 555 0119", "7a8b0c5d5e5f0g1h1i9"):
        assert not cf.is_clean(s, d), s
    assert cf.is_clean("The welder job from 2019 to 2023 needs results", d)


def test_reply_never_breaks_its_limits():
    kinds = {"review": 0, "refused": 0, "Failed": 0}
    bits = ["RESUME", "NOT_RESUME", "WORKS: ", "FIX: ", "FIX 2: ", "**FIX:** ", "hello", "", "é" * 200, "x" * 250, "word " * 40, "\u202e", "🎉" * 90, "`code`"]
    for _ in range(20000):
        rows = [R.choice(["RESUME", "RESUME", "RESUME", "NOT_RESUME", R.choice(bits)])]
        for _ in range(R.randint(0, 6)):
            body = R.choice([R.choice(BENIGN), R.choice(bits), phone(), email(), "word " * R.randint(1, 60)])
            rows.append(R.choice(["WORKS: ", "FIX: ", "FIX: ", "FIX: ", "FIX: ", "FIX: ", "FIX: ", "FIX: ", "" if R.random() < .2 else "FIX: "]) + body)
        try:
            out = rr.build_reply("\n".join(rows))
        except rr.Failed:
            kinds["Failed"] += 1
            continue
        kinds[out.kind] += 1
        assert len(out.text) <= 900 and len(out.text.encode()) <= 1000
        assert not any(c in out.text for c in "*`#<>\u202e\u200b\r\t")
        assert out.text == rr.REFUSAL or (cf.is_clean(out.text) and "@" not in out.text)
    assert min(kinds.values()) > 300, kinds  # every branch was really exercised


def test_python_gate_matches_the_lean_model():
    rows, mine = [], []
    for _ in range(3000):
        iso, verdict = R.random() < .85, R.choice(["resume"] * 6 + ["not", "other"])
        mk = lambda n: [(R.choice([R.randint(1, 262), R.randint(180, 262), 259, 260, 261]), R.random() < .3, R.random() < .85) for _ in range(n)]
        w, f = mk(R.randint(0, 2)), mk(R.randint(0, 5))
        # An item is c characters: 'a's, or two-byte 'é's; a dirty one holds an email.
        def text(i):
            c, wide, clean = i
            if clean:
                return ("é" if wide else "a") * c
            return ("a" * max(c - 6, 1) + "@b.com")[-max(c, 7):]
        enc = lambda l: " ".join(f"{len(text(i))},{len(text(i).encode())},{int(i[2])}" for i in l)
        rows.append(f"{int(iso)} {verdict} 1|{enc(w)}|{enc(f)}")
        head = {"resume": "RESUME", "not": "NOT_RESUME", "other": "Sure!"}[verdict]
        answer = "\n".join([head] + ["WORKS: " + text(i) for i in w] + ["FIX: " + text(i) for i in f])
        init = {"type": "system", "subtype": "init", "tools": [] if iso else ["Bash"], "mcp_servers": [], "skills": [], "slash_commands": [], "plugins": []}
        raw = "\n".join(map(rr.json.dumps, [init, {"type": "result", "is_error": False, "num_turns": 1, "result": answer}])).encode()
        try:
            o = rr.build_reply(rr.parse_stream(raw))
            if o.kind == "refused":
                mine.append("refused")
            else:
                a, b = o.text.split("What to fix first:\n")
                mine.append(f"review {a.count('- ')} {b.count('- ')} {len(o.text)} {len(o.text.encode())}")
        except rr.Failed:
            mine.append("failed")
    p = subprocess.run([helpers.lean(), "--run", ROOT / "lean/Gate.lean"], input="\n".join(rows), text=True, capture_output=True)
    lean = [x for x in p.stdout.splitlines() if 'axioms' not in x]
    assert len(lean) == len(mine), p.stderr[-500:]
    bad = [(r, l, m) for r, l, m in zip(rows, lean, mine) if l != m]
    assert not bad, (len(bad), bad[:3])
    assert {x.split()[0] for x in mine} == {"review", "refused", "failed"}


@pytest.mark.parametrize("change", [{"tools": ["Read"]}, {"mcp_servers": [{"name": "x"}]}, {"skills": ["a"]}, {"slash_commands": ["b"]},
                                    {"plugins": [{"path": "/x"}]}, {"tools": None}])
def test_any_loaded_extra_fails_the_run(change):
    init = {"type": "system", "subtype": "init", "tools": [], "mcp_servers": [], "skills": [], "slash_commands": [], "plugins": []}
    res = {"type": "result", "is_error": False, "num_turns": 1, "result": "NOT_RESUME"}
    dump = lambda *e: "\n".join(map(rr.json.dumps, e)).encode()
    assert rr.parse_stream(dump(init, res)) == "NOT_RESUME"
    for bad in (dump(init | change, res), dump(res), dump(init), dump(init, res | {"is_error": True}), dump(init, res | {"num_turns": 2})):
        with pytest.raises(rr.Failed):
            rr.parse_stream(bad)


# ---------- files ----------

PAGE = [line("Synthetic Person", 20, b=True)] + [line(f"Line {i} of made up work history text") for i in range(20)]


@pytest.mark.parametrize("fmt", ["png", "jpeg", "heic"])
def test_every_cut_off_image_is_rejected(fmt):
    data = make(fmt, PAGE)
    assert rr.check_input(data) == fmt
    cuts = set(range(0, 200)) | {R.randrange(len(data)) for _ in range(1500)} | {len(data) - 1, len(data) - 2}
    for n in cuts:
        with pytest.raises(rr.BadInput):
            rr.check_input(data[:n])


def test_type_comes_from_content():
    for _ in range(20000):
        b = R.randbytes(R.randint(1, 40))
        if b[:2] not in (b"\xff\xd8", b"%P", b"\x89P", b"RI") and b[4:8] != b"ftyp":
            assert rr.sniff(b) is None


def test_size_and_page_limits_at_the_edge():
    pdf = make("pdf", PAGE)
    assert rr.check_input(pdf.ljust(rr.MAX_BYTES, b"\n")) == "pdf"
    with pytest.raises(rr.BadInput, match="big"):
        rr.check_input(pdf.ljust(rr.MAX_BYTES + 1, b"\n"))
    for n in (1, 2, 3):
        assert len(rr.read_pages(make("pdf", *[PAGE] * n), "pdf")[0]) == n
    with pytest.raises(rr.BadInput, match="pages"):
        rr.read_pages(make("pdf", *[PAGE] * 4), "pdf")


def test_huge_image_header_is_rejected_before_decoding():
    import struct, zlib
    helpers.need_mac()
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = zlib.compress(b"\0" * (1251 * 6000))  # a complete 60 megapixel page in a few kilobytes
    png = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 10000, 6000, 1, 0, 0, 0, 0)) + ch(b"IDAT", raw) + ch(b"IEND", b"")
    t = time.time()
    with pytest.raises(rr.BadInput, match="pixels"):
        rr.read_pages(png, rr.check_input(png))
    assert time.time() - t < 10


def test_damaged_files_give_a_clean_answer():
    """Random damage: always pages or a named refusal, never another exception."""
    seen = {}
    for fmt in ("pdf", "png", "jpeg"):
        good = make(fmt, PAGE)
        for _ in range(25):
            b = bytearray(good)
            for _ in range(R.randint(1, 60)):
                b[R.randrange(len(b))] = R.randrange(256)
            try:
                rr.read_pages(bytes(b), rr.check_input(bytes(b)))
                k = "read"
            except rr.BadInput as e:
                k = e.args[0]
            except rr.Failed:  # the reader itself was stopped by the damage: not judged, so the file would be kept
                k = "failed"
            seen[fmt, k] = seen.get((fmt, k), 0) + 1
    print(seen)


def test_special_files_and_missing_paths(tmp_path):
    os.mkfifo(tmp_path / "pipe")
    for p in (tmp_path / "pipe", tmp_path, tmp_path / "none", "/dev/zero"):
        r = subprocess.run([sys.executable, ROOT / "src/resume_review.py", p], capture_output=True, text=True, timeout=20)
        assert r.returncode == 3 and "Traceback" not in r.stderr, p


# ---------- temporary files ----------

FAKE = {
    "crash": "import sys;sys.exit(1)",
    "junk": "print('not json')",
    "hang": "import time;time.sleep(600)",
    "child": "import subprocess,time;subprocess.Popen(['/bin/sleep','613']);time.sleep(600)",
    "no_read": "import os,time;os.close(0);time.sleep(1)",
}


def leftovers(where):
    return list(Path(where).glob("resume-review-*"))


@pytest.mark.parametrize("how", FAKE)
def test_temp_folder_is_removed_when_claude_fails(how, tmp_path, monkeypatch):
    fake = tmp_path / "claude"
    fake.write_text(f"#!{sys.executable}\nimport os,sys\nopen(os.environ['TMPDIR']+'/left','w').write('x')\nopen({str(tmp_path / 'ran')!r},'w').write(os.environ['TMPDIR'])\n{FAKE[how]}\n")
    fake.chmod(0o755)
    monkeypatch.setattr(rr, "CLAUDE", str(fake))
    monkeypatch.setattr(rr, "MODEL_TIMEOUT", 3)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    assert rr.review(make("png", PAGE)).kind == "failed"
    used = Path((tmp_path / "ran").read_text())
    assert used.name.startswith("resume-review-") and not used.exists() and not leftovers(tmp_path)
    assert subprocess.run(["pgrep", "-f", "sleep 613"], capture_output=True).returncode == 1


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT, signal.SIGHUP])
def test_temp_folder_is_removed_when_we_are_stopped(sig, tmp_path):
    fake = tmp_path / "claude"
    fake.write_text(f"#!{sys.executable}\nimport os,time\nopen({str(tmp_path / 'ran')!r},'w').write(os.environ['TMPDIR'])\ntime.sleep(60)\n")
    fake.chmod(0o755)
    doc = tmp_path / "d.png"
    doc.write_bytes(make("png", PAGE))
    p = subprocess.Popen([sys.executable, ROOT / "src/resume_review.py", doc], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         env=os.environ | {"RESUME_REVIEW_CLAUDE": str(fake), "TMPDIR": str(tmp_path)},
                         preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))  # a shell's "&" makes children ignore it
    for _ in range(300):
        if (tmp_path / "ran").exists() and (tmp_path / "ran").read_text():
            break
        time.sleep(.1)
    assert leftovers(tmp_path)
    p.send_signal(sig)
    p.communicate(timeout=20)
    assert not leftovers(tmp_path)


def test_advice_comment_is_not_sent():
    a = rr.advice()
    assert a and "<!--" not in a and "EDIT THIS FILE" not in a
