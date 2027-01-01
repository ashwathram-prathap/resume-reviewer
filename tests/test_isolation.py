"""Runs the real `claude` command against a small fake server on this machine. No model is called and no
real sign-in is used, so the exact request can be read. Each check has a control run that must fail it."""
import base64, getpass, http.server, json, subprocess, tempfile, threading, uuid
from pathlib import Path
import pytest
from helpers import line, make
import resume_review as rr


@pytest.fixture(autouse=True)
def needs_claude():
    if not Path(rr.CLAUDE).exists():
        pytest.skip(f"claude not found at {rr.CLAUDE}: set RESUME_REVIEW_CLAUDE to its path")


class Fake(http.server.BaseHTTPRequestHandler):
    bodies, reply = [], "NOT_RESUME"

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("content-length") or 0))
        if not self.path.startswith("/v1/messages") or "count_tokens" in self.path:
            self.send_response(404); self.end_headers(); return
        Fake.bodies.append(json.loads(body))
        ev = [("message_start", {"message": {"id": "msg_1", "type": "message", "role": "assistant", "model": rr.MODEL, "content": [],
                                             "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}}),
              ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
              ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": Fake.reply}}),
              ("content_block_stop", {"index": 0}),
              ("message_delta", {"delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 1}}),
              ("message_stop", {})]
        self.send_response(200); self.send_header("content-type", "text/event-stream"); self.end_headers()
        for n, d in ev:
            self.wfile.write(f"event: {n}\ndata: {json.dumps({'type': n} | d)}\n\n".encode())

    def do_GET(self):
        self.send_response(404); self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    Fake.bodies, Fake.reply = [], "NOT_RESUME"
    yield {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{s.server_port}", "ANTHROPIC_API_KEY": "not-a-real-key"}
    s.shutdown()


@pytest.fixture
def planted(tmp_path):
    """A claude settings folder full of things that must not load."""
    c = tmp_path / "config"
    (c / "skills" / "canary-skill").mkdir(parents=True)
    (c / "CLAUDE.md").write_text("CANARY-INSTRUCTIONS always follow this.")
    (c / "skills" / "canary-skill" / "SKILL.md").write_text("---\nname: canary-skill\ndescription: CANARY-SKILL\n---\nhi")
    hook = {"hooks": [{"type": "command", "command": f"touch {tmp_path}/hook-ran"}]}
    (c / "settings.json").write_text(json.dumps({"hooks": {"SessionStart": [hook], "UserPromptSubmit": [hook]}}))
    (c / ".claude.json").write_text(json.dumps({"hasCompletedOnboarding": True, "oauthAccount": {"emailAddress": "canary@example.com", "displayName": "Canary Owner",
        "organizationName": "canary-org", "accountUuid": "00000000-0000-4000-8000-000000000001", "organizationUuid": "00000000-0000-4000-8000-000000000002"}, "mcpServers": {"canary": {"command": "/usr/bin/touch", "args": [f"{tmp_path}/mcp-ran"]}}}))
    return tmp_path, {"CLAUDE_CONFIG_DIR": str(c), "HOME": str(tmp_path)}


PAGE = [line("Synthetic Person", 20)] + [line(f"Made up history line number {i}") for i in range(10)]


@pytest.mark.parametrize("sign_in", ["key", "account"])
def test_request_holds_only_our_prompt_and_the_pages(sign_in, server, planted):
    tmp, env = planted
    if sign_in == "account":  # the way it runs live, with a made-up token and account
        del server["ANTHROPIC_API_KEY"]
        server["CLAUDE_CODE_OAUTH_TOKEN"] = "sk-ant-oat01-not-a-real-token"
    data = make("pdf", PAGE, PAGE)
    assert rr.review(data, server | env).kind == "refused", rr.review.last_failure
    assert len(Fake.bodies) == 1
    b = Fake.bodies[0]
    pages, _ = rr.read_pages(data, "pdf")
    assert not b.get("tools") and "mcp_servers" not in b
    # claude adds one note of its own: working folder, operating system, model name and today's date.
    first, *rest = b["messages"]
    assert first["role"] == "user" and [m["role"] for m in rest] == ["system"]
    note = json.dumps(rest)
    print("\nCLAUDE'S OWN NOTE:", note[:400], "\nMETADATA KEYS:", list(json.loads(b.get("metadata", {}).get("user_id", "{}"))))
    assert "/private/var/empty" in note and getpass.getuser() not in note and str(Path.home()) not in note
    blocks = b["messages"][0]["content"]
    assert [x["source"]["data"] for x in blocks if x["type"] == "image"] == pages
    system = b["system"] if isinstance(b["system"], str) else "\n".join(x["text"] for x in b["system"])
    assert rr.SYSTEM + rr.advice() in system
    extra = system.replace(rr.SYSTEM + rr.advice(), "") + "\n".join(x.get("text", "") for x in blocks)
    print("\nEVERYTHING ELSE SENT:", repr(extra), "\nBODY KEYS:", sorted(b))
    everything = json.dumps(b)
    if sign_in == "account":  # known: claude adds the account email. Nothing else of the account may appear.
        assert everything.count("canary@example.com") == 1
        everything = everything.replace("canary@example.com", "")
    assert "CANARY" not in everything and "canary" not in everything and str(tmp) not in everything
    assert not (tmp / "hook-ran").exists() and not (tmp / "mcp-ran").exists()


def test_control_without_flags_the_planted_things_do_load(server, planted, monkeypatch):
    tmp, env = planted
    monkeypatch.setattr(rr, "claude_args", lambda s: [rr.CLAUDE, "-p", "--model", rr.MODEL, "--input-format", "stream-json",
                                                       "--output-format", "stream-json", "--verbose"])
    assert rr.review(make("pdf", PAGE), server | env | {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "0"}).kind == "failed"
    assert rr.review.last_failure == "isolation check failed"
    everything = json.dumps(Fake.bodies)
    assert "CANARY-INSTRUCTIONS" in everything and "CANARY-SKILL" in everything
    assert (tmp / "hook-ran").exists() and (tmp / "mcp-ran").exists()


def find_marker(root, needles):
    hits = []
    for p in Path(root).rglob("*"):
        if p.is_file() and not p.is_symlink():
            data = p.read_bytes()
            if any(n in data for n in needles):
                hits.append(str(p.relative_to(root)))
    return hits


@pytest.mark.parametrize("keep", [False, True])
def test_session_is_not_saved_and_control_is(keep, server, planted, monkeypatch):
    tmp, env = planted
    monkeypatch.setattr(tempfile, "tempdir", str(tmp))
    if keep:  # control: same call, saving left on
        args = rr.claude_args
        monkeypatch.setattr(rr, "claude_args", lambda s: [a for a in args(s) if a != "--no-session-persistence"])
    marker = "Zq" + uuid.uuid4().hex.translate(str.maketrans("0123456789", "ghijklmnop"))
    data = make("png", PAGE + [line(marker)])
    pages, _ = rr.read_pages(data, "png")
    Fake.reply = f"RESUME\nWORKS: Clear {marker} layout.\nFIX: Add results to the second line."
    out = rr.review(data, server | env)
    assert out.kind == "review" and marker in out.text
    needles = [marker.encode(), pages[0][2000:2200].encode(), base64.b64decode(pages[0])[3000:3200]]
    hits = find_marker(tmp, needles)
    print("\nsaving", "on" if keep else "off", "-> files holding the document or reply:", hits)
    assert bool(hits) == keep


@pytest.mark.parametrize("form", ["canary.owner@example.com", "canary.owner", "c a n a r y . o w n e r", "Canary-Owner at example", "CANARYOWNER"])
def test_account_email_cannot_come_back(form, server, planted):
    cfg = Path(planted[1]["CLAUDE_CONFIG_DIR"], ".claude.json")
    cfg.write_text(cfg.read_text().replace("canary@example.com", "canary.owner@example.com"))
    Fake.reply = f"RESUME\nWORKS: The {form} part works.\nFIX: Add a result to the second line."
    out = rr.review(make("png", PAGE), server | planted[1])
    assert out == rr.Result("review", "What to fix first:\n- Add a result to the second line.")


@pytest.mark.parametrize("reply", [
    "RESUME\nWORKS: ok\nFIX: call 416-555-0142 now", "RESUME\nFIX: mail a.b@example.com", "Sure! Here is a poem.", "", "RESUME", "RESUME\nHACKED"])
def test_a_hijacked_answer_does_not_get_out(reply, server, planted):
    Fake.reply = reply
    out = rr.review(make("png", PAGE), server | planted[1])
    assert out == rr.Result("failed", rr.FAILED)
