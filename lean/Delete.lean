/-! When the reviewed file is deleted. Model of `should_delete` in src/resume_review.py. -/
inductive Kind | review | refused | badInput | failed
deriving DecidableEq, Repr

def shouldDelete (k : Kind) (inInbox unchanged : Bool) : Bool := k != .failed && inInbox && unchanged

theorem never_outside_inbox (k : Kind) (u : Bool) : shouldDelete k false u = false := by
  cases k <;> cases u <;> rfl
theorem never_a_swapped_file (k : Kind) (i : Bool) : shouldDelete k i false = false := by
  cases k <;> cases i <;> rfl
theorem deleted_iff_finished (k : Kind) : shouldDelete k true true = true ↔ k ≠ .failed := by
  cases k <;> decide

#print axioms never_outside_inbox
#print axioms never_a_swapped_file
#print axioms deleted_iff_finished

def main : IO Unit := do
  for (n, k) in [("review", Kind.review), ("refused", .refused), ("bad_input", .badInput), ("failed", .failed)] do
    for i in [false, true] do
      for u in [false, true] do
        IO.println s!"{n} {i} {u} {shouldDelete k i u}"
