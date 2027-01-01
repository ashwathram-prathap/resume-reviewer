# resume-reviewer

Give it one résumé as a PDF or picture. It prints a short, friendly review you can edit and send, or a polite refusal if
the file is not a résumé. It sends nothing to anyone itself.

**This was built with AI.** A person set the goal and made the decisions. Claude wrote the code, tests, proofs and this page.

## Use it

Needs a Mac with Apple's command line tools, Python 3, and [Claude Code](https://claude.com/claude-code) signed in.
Each review uses your Claude account.

    ./build.sh                                  # once, and again after a macOS update
    python3 src/resume_review.py FILE           # or: < FILE
    # exit codes: 0 review, 2 not a résumé, 3 unusable file, 4 review failed

If `claude` is not at `/opt/homebrew/bin/claude`, set `RESUME_REVIEW_CLAUDE` to its path.

Change the advice in [REVIEW_ADVICE.md](REVIEW_ADVICE.md). What is there now is opinion, not research. The model sees
pictures of the pages, so it cannot check links or whether hiring software can read the PDF. Read every review before
you send it.

Limits: 10 MB, 3 pages, 50 million pixels, reply up to 900 characters. PDF, JPEG, PNG, WebP or HEIC.

## What is true about privacy

A résumé is someone's personal information. Tell them how you review it.

- **The page pictures go to Anthropic** through your Claude account. What is kept is up to their terms and your settings.
  Do not tell people nothing is kept.
- On your Mac, this program writes neither the file nor the review to disk. Each review is a new `claude` process with no
  tools, connectors, project notes or saved session. If `claude` reports anything extra at startup, no review is given.
- `claude` also gives the model your account email, and we found no switch for that. Replies containing it are blocked.
- The model is told not to repeat contact details, and a filter drops any reply line that looks like one or repeats
  part of one printed on the page. The filter is not perfect (see "Not proven" below), so read the review before you send it.
- **A file inside `Inbox/` is permanently deleted once its reply is printed.** That covers a review, a "not a résumé"
  reply, and a file that can never be used (empty, wrong type, too large, damaged, password, too many pages, no readable
  text). If the review could not finish (exit code 4: the page reader was slow or stopped, the file could not be read,
  the model call failed, or the reply was blocked), the file stays for another try. Files anywhere else are never
  deleted. Put only a copy you can lose in `Inbox/`.
- A backup such as Time Machine, or the app the file came from, may still have a copy.

## What was checked

**Proven in Lean** ([lean/Gate.lean](lean/Gate.lean), [lean/Delete.lean](lean/Delete.lean)), for a model of the reply check
and the delete rule: a review is only given if the isolation check passed, the file was judged a résumé, every line
passed the contact-details filter and the whole reply fits. A file is only deleted if it is in `Inbox/`, has not been
swapped for another, and the run ended with a reply other than "couldn't finish". A page reader that ran out of time or
was stopped never counts as a damaged file. The filter itself is not modelled in Lean, only tested.

**Tested:** the real code against made-up résumés and bad files, and the real `claude` program against a stand-in server on
the same Mac, to see exactly what it sends. The people in the tests do not exist, and the token in them is fake.

**Not proven:** that the advice is good, or that the model always judges a file correctly. A filter can miss an unusual
way of writing contact details. Measured on made-up, hand-labelled lines that the patterns were not tuned on, it blocked
224 of 249 on one set and 79 of 81 on another, so expect it to miss about 1 in 10 of the odd ones. It knows North
American, UK and western European formats best. What it still misses is listed in [tests/test_filter.py](tests/test_filter.py):
mostly a user name that is a plain word with nothing to mark it, and a town followed by a short number. It also blocks
some harmless lines on purpose, such as a bare five-digit number.

The tests need `pytest`. The filter, delete-rule and reply tests run anywhere. The tests that make documents and
read pages need a Mac and `./build.sh` first; the ones that run `claude` against a stand-in server need `claude`; the
two that compare the Python with the Lean models need [Lean 4](https://github.com/leanprover/elan) (`lean` on your PATH or
in `~/.elan/bin`). Whatever is missing is skipped with a message saying why, not failed.

    python3 -m pip install pytest
    python3 -B -m pytest -p no:cacheprovider -rs tests # about a minute, no model calls; -rs lists what was skipped
    lean lean/Gate.lean; lean lean/Delete.lean         # needs Lean 4
    python3 -B tests/run_labelled.py                   # real model, 16 calls on your account
    python3 -B tests/run_marker.py                     # real model, 1 call; searches your Mac for leftovers

## Licence

MIT.
