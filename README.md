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
- **A file inside `Inbox/` is permanently deleted once its reply is printed.** If the review could not finish, it stays
  for another try. Files anywhere else are never deleted. Put only a copy you can lose in `Inbox/`.
- A backup such as Time Machine, or the app the file came from, may still have a copy.

## What was checked

**Proven in Lean** ([lean/Gate.lean](lean/Gate.lean), [lean/Delete.lean](lean/Delete.lean)), for a model of the reply check
and the delete rule: a review is only given if the isolation check passed, the file was judged a résumé, every line
passed the contact-details filter and the whole reply fits. A file is only deleted if it is in `Inbox/`, has not been
swapped for another, and the review finished.

**Tested:** the real code against made-up résumés and bad files, and the real `claude` program against a stand-in server on
the same Mac, to see exactly what it sends. The people in the tests do not exist, and the token in them is fake.

**Not proven:** that the advice is good, or that the model always judges a file correctly. A filter can miss an unusual
way of writing contact details.

    python3 -m pip install pytest
    python3 -B -m pytest -p no:cacheprovider tests     # about a minute, no model calls; needs ./build.sh first and Lean 4 in ~/.elan/bin
    lean lean/Gate.lean; lean lean/Delete.lean
    python3 -B tests/run_labelled.py                   # real model, 16 calls on your account
    python3 -B tests/run_marker.py                     # real model, 1 call; searches your Mac for leftovers

## Licence

MIT.
