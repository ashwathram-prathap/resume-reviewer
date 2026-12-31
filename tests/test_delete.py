"""A reviewed file in Inbox is removed; nothing else ever is."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import resume_review as rr

KINDS = ["review", "refused", "bad_input", "failed"]


def test_rule_matches_the_lean_model_in_every_case():
    p = subprocess.run([os.path.expanduser("~/.elan/bin/lean"), "--run", str(ROOT / "lean/Delete.lean")],
                       capture_output=True, text=True, check=True)
    rows = [x.split() for x in p.stdout.splitlines() if x.split()[0] in KINDS]
    assert len(rows) == 16
    for k, i, u, want in rows:
        assert rr.should_delete(k, i == "true", u == "true") == (want == "true")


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
