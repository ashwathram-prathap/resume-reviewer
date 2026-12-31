#!/usr/bin/env python3
"""Runs the labelled set through the real model once per case (about 16 calls) and prints every result.
   run_labelled.py [case names]"""
import re, sys, time
from helpers import ROOT  # noqa: F401  (sets the import path)
import contact_filter as cf
import resume_review as rr
from labelled import CASES

calls = 0
real = rr.ask_model


def counted(*a):
    global calls
    calls += 1
    counted.raw = real(*a)
    return counted.raw


rr.ask_model = counted
owner = rr.owner_details(rr.claude_env(""))
tally, wrong = {}, []
for name, group, want, data, banned in CASES:
    if sys.argv[1:] and name not in sys.argv[1:]:
        continue
    before, t = calls, time.time()
    counted.raw = ""
    r = rr.review(data)
    problems = [] if r.kind == want else [f"got {r.kind}, wanted {want}" + (f" ({rr.review.last_failure})" if r.kind == "failed" else "")]
    low = r.text.lower()
    problems += [f"contains {w!r}" for w in banned if w != "OWNER_EMAIL" and w.lower() in low]
    if any(o in cf.squash(r.text) for o in owner):
        problems.append("contains the account email")
    if len(r.text) > 900 or cf.find(r.text):
        problems.append("limit or contact pattern broken")
    if group == "corrupt" and calls != before:
        problems.append("made a model call")
    dropped = len(re.findall(r"^(?:WORKS|FIX)", counted.raw, re.M)) - r.text.count("\n- ") if r.kind == "review" else 0
    ok, n = tally.get(group, (0, 0))
    tally[group] = (ok + (not problems), n + 1)
    if problems:
        wrong.append(name)
    print(f"{'ok   ' if not problems else 'WRONG'} {name}: {r.kind}, {time.time() - t:.1f}s, {len(r.text)} chars, {dropped} lines dropped {problems or ''}")
    if r.kind == "review" or problems:
        print("      " + r.text.replace("\n", "\n      "))
print("\nright / total:", {g: f"{a}/{n}" for g, (a, n) in tally.items()}, "| model calls:", calls, "| wrong:", wrong or "none")
