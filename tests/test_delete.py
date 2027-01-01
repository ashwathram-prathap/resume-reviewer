"""A reviewed file in Inbox is removed; nothing else ever is."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from helpers import ROOT, lean
import resume_review as rr

KINDS = ["review", "refused", "bad_input", "failed"]


def test_rule_matches_the_lean_model_in_every_case():
    p = subprocess.run([lean(), "--run", str(ROOT / "lean/Delete.lean")], capture_output=True, text=True, check=True)
    rows = [x.split() for x in p.stdout.splitlines() if x.split()[0] in KINDS]
    assert len(rows) == 16
    for k, i, u, want in rows:
        assert rr.should_delete(k, i == "true", u == "true") == (want == "true")
    # and what each exit of the page reader means, for a time-out and every code from -300 to 300
    rows = [x.split() for x in p.stdout.splitlines() if x.startswith("reader ")]
    assert len(rows) == 602
    for _, code, want in rows:
        assert (rr.reader_kind(None if code == "none" else int(code)) or "read") == want, code


@pytest.fixture
def box(tmp_path, monkeypatch):
    (tmp_path / "Inbox").mkdir()
    (tmp_path / "Other").mkdir()
    monkeypatch.setattr(rr, "INBOX", tmp_path / "Inbox")
    rr.review.last_failure = "test"
    return tmp_path


def run(monkeypatch, path, kind, during=lambda: None):
    def fake(data):
        during()
        return rr.Result(kind, "reply")
    monkeypatch.setattr(rr, "review", fake)
    fake.last_failure = "test"
    return rr.main(["x", str(path)])


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("folder", ["Inbox", "Other", "Inbox/sub"])
def test_real_files(box, monkeypatch, capsys, kind, folder):
    (box / folder).mkdir(exist_ok=True)
    f, neighbour = box / folder / "a.pdf", box / folder / "b.pdf"
    f.write_bytes(b"one"), neighbour.write_bytes(b"two")
    run(monkeypatch, f, kind)
    assert f.exists() == (folder != "Inbox" or kind == "failed")
    assert neighbour.read_bytes() == b"two"
    assert capsys.readouterr().out == "reply\n"


def test_dotted_and_linked_routes(box, monkeypatch):
    other = box / "Other" / "mine.pdf"
    other.write_bytes(b"mine")
    run(monkeypatch, box / "Inbox" / ".." / "Other" / "mine.pdf", "review")
    link = box / "Inbox" / "link.pdf"
    link.symlink_to(other)
    run(monkeypatch, link, "review")
    assert other.read_bytes() == b"mine"


def test_file_swapped_during_the_review_is_kept(box, monkeypatch):
    f = box / "Inbox" / "a.pdf"
    f.write_bytes(b"one")
    def swap():
        (box / "new").write_bytes(b"different")
        os.replace(box / "new", f)
    run(monkeypatch, f, "review", swap)
    assert f.read_bytes() == b"different"


def test_nothing_is_deleted_if_the_reply_could_not_be_printed(box, monkeypatch):
    f = box / "Inbox" / "a.pdf"
    f.write_bytes(b"one")
    class Broken:
        def write(self, *_): raise BrokenPipeError
        def flush(self): raise BrokenPipeError
    monkeypatch.setattr(sys, "stdout", Broken())
    with pytest.raises(BrokenPipeError):
        run(monkeypatch, f, "review")
    assert f.exists()


# ---------- a review that could not finish keeps its file (README: "it stays for another try") ----------

def png():
    import struct, zlib
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0)) + ch(b"IDAT", zlib.compress(b"\0" * 72)) + ch(b"IEND", b"")


def reader(monkeypatch, code):
    """Stand-in for the page reader: it ends with this exit code, or runs out of time (None)."""
    def run(*a, **k):
        if code is None:
            raise subprocess.TimeoutExpired("pagetool", 60)
        return subprocess.CompletedProcess(a, code, b"")
    monkeypatch.setattr(rr.subprocess, "run", run)


@pytest.mark.parametrize("code,why", [(None, "the reader ran out of time"), (-9, "the reader was killed"), (-11, "the reader crashed"),
                                      (14, "the reader could not write a page"), (15, "the text reader failed"), (1, "unknown"), (64, "wrong arguments")])
def test_file_stays_when_the_reader_did_not_finish(box, monkeypatch, capsys, code, why):
    f = box / "Inbox" / "a.png"
    f.write_bytes(png())
    reader(monkeypatch, code)
    assert rr.main(["x", str(f)]) == 4
    out = capsys.readouterr()
    assert f.read_bytes() == png() and out.out == rr.FAILED + "\n" and "file kept in Inbox" in out.err


@pytest.mark.parametrize("code,reply", [(10, "corrupt"), (11, "locked"), (12, "pages"), (13, "pixels")])
def test_file_the_reader_refused_is_removed(box, monkeypatch, capsys, code, reply):
    f = box / "Inbox" / "a.png"
    f.write_bytes(png())
    reader(monkeypatch, code)
    assert rr.main(["x", str(f)]) == 3
    assert not f.exists() and capsys.readouterr().out == rr.BAD[reply] + "\n"


def test_only_the_readers_own_refusal_removes_a_file(box, monkeypatch, capsys):
    """Every exit code from -300 to 300 except 0 (pages read), and a time-out."""
    for code in [None] + [c for c in range(-300, 301) if c]:
        f = box / "Inbox" / f"doc {code}.png"
        f.write_bytes(png())
        reader(monkeypatch, code)
        rr.main(["x", str(f)])
        assert f.exists() == (code not in (10, 11, 12, 13)), code
    capsys.readouterr()


@pytest.mark.parametrize("error", [PermissionError(13, "Permission denied"), OSError(5, "Input/output error"), BlockingIOError(11, "busy")])
def test_file_that_could_not_be_read_stays(box, monkeypatch, capsys, error):
    f = box / "Inbox" / "a.png"
    f.write_bytes(png())
    def read_file(path):
        raise error
    monkeypatch.setattr(rr, "read_file", read_file)
    assert rr.main(["x", str(f)]) == 4
    out = capsys.readouterr()
    assert f.exists() and out.out == rr.FAILED + "\n" and "could not read the file" in out.err


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read any file, so a file without read permission cannot be tried as root")
def test_file_without_read_permission_stays(box, capsys):
    f = box / "Inbox" / "a.png"
    f.write_bytes(png())
    f.chmod(0)
    assert rr.main(["x", str(f)]) == 4 and f.exists()
    capsys.readouterr()


def test_unusable_files_are_still_removed(box, capsys):
    """Empty, the wrong type, or cut off: no retry can help, so these go, as the README says."""
    for name, data in (("empty.pdf", b""), ("notes.docx", b"PK\x03\x04 not a picture"), ("cut.png", png()[:40])):
        f = box / "Inbox" / name
        f.write_bytes(data)
        assert rr.main(["x", str(f)]) == 3 and not f.exists()
    capsys.readouterr()


def test_no_delete_warning_when_there_is_no_inbox(tmp_path, monkeypatch, capsys):
    """A fresh clone has no Inbox until build.sh runs. A file somewhere else must give no warning about deleting."""
    monkeypatch.setattr(rr, "INBOX", tmp_path / "Inbox")  # does not exist
    f = tmp_path / "elsewhere" / "notes.txt"
    f.parent.mkdir()
    f.write_bytes(b"hello")
    assert rr.main(["x", str(f)]) == 3
    assert f.read_bytes() == b"hello" and capsys.readouterr().err == ""
    assert rr.main(["x", str(tmp_path / "missing" / "a.pdf")]) == 3 and capsys.readouterr().err == ""


def test_pdf_with_stray_bytes_before_its_header_is_a_pdf():
    """PDF readers look for the header in the first 1024 bytes."""
    for lead in (b"", b"\n", b"\xef\xbb\xbf", b"\r\n\r\n", b" " * 1019):
        assert rr.sniff(lead + b"%PDF-1.7\nrest") == "pdf"
    assert rr.sniff(b" " * 1020 + b"%PDF-1.7\n") is None and rr.sniff(b"PDF-1.7") is None
    assert rr.sniff(b"\x89PNG\r\n\x1a\n %PDF-") == "png"
