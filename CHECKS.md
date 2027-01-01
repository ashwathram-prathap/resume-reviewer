# What was checked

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
