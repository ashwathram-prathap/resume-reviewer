# resume-reviewer

Give it a résumé (PDF or picture) and it writes a short, friendly review you can edit and send. If the file is not a résumé, it politely says no. It never sends anything itself.

I decided what it should do. Claude wrote the code, tests, proofs and this README.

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

## Privacy

A résumé is someone's personal information. Tell them how you review it.

- **The page pictures go to Anthropic** through your Claude account. What is kept is up to their terms and your settings.
  Do not tell people nothing is kept.
- On your Mac, this program writes neither the file nor the review to disk. Each review is a new `claude` process with no
  tools, connectors, project notes or saved session. If `claude` reports anything extra at startup, no review is given.
- `claude` also gives the model your account email, and we found no switch for that. Replies containing it are blocked.
- The model is told not to repeat contact details, and a filter drops any reply line that looks like one or repeats
  part of one printed on the page. The filter is not perfect (see [CHECKS.md](CHECKS.md)), so read the review before you send it.
- **A file inside `Inbox/` is permanently deleted once its reply is printed.** That covers a review, a "not a résumé"
  reply, and a file that can never be used (empty, wrong type, too large, damaged, password, too many pages, no readable
  text). If the review could not finish (exit code 4: the page reader was slow or stopped, the file could not be read,
  the model call failed, or the reply was blocked), the file stays for another try. Files anywhere else are never
  deleted. Put only a copy you can lose in `Inbox/`.
- A backup such as Time Machine, or the app the file came from, may still have a copy.

## Does it work?

The reply check and the file deletion rule are proven in Lean, on a model of the code, and tested on made-up résumés. Nothing shows the advice is good, and the contact-details filter can miss unusual formats, so read every review before you send it.

[CHECKS.md](CHECKS.md) has what was proven, what was tested and what was not.

## Licence

MIT.
