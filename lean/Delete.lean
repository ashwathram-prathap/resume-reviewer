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

/-- What the page reader's exit code means. Model of `reader_kind` in src/resume_review.py.
    In: `none` is a time-out, below zero is "killed". Out: `none` is "the pages were read, go on". -/
def readerKind : Option Int → Option Kind
  | none => some .failed
  | some c => if c = 0 then none
              else if c = 10 ∨ c = 11 ∨ c = 12 ∨ c = 13 then some .badInput else some .failed

/-- A reader that ran out of time never gets the file deleted. -/
theorem timeout_keeps_the_file (k : Kind) (i u : Bool) (h : readerKind none = some k) : shouldDelete k i u = false := by
  simp [readerKind] at h; subst h; cases i <;> cases u <;> rfl
/-- A reader that was killed (exit below zero) never gets the file deleted. -/
theorem killed_reader_keeps_the_file (c : Int) (hc : c < 0) (k : Kind) (i u : Bool)
    (h : readerKind (some c) = some k) : shouldDelete k i u = false := by
  have h0 : c ≠ 0 := by omega
  have h1 : ¬(c = 10 ∨ c = 11 ∨ c = 12 ∨ c = 13) := by omega
  simp [readerKind, h0, h1] at h; subst h; cases i <;> cases u <;> rfl
/-- If what the reader said leads to a delete, the reader itself refused the file (exit 10 to 13). -/
theorem reader_delete_needs_its_refusal (c : Option Int) (k : Kind) (i u : Bool)
    (h : readerKind c = some k) (hd : shouldDelete k i u = true) :
    c = some 10 ∨ c = some 11 ∨ c = some 12 ∨ c = some 13 := by
  cases c with
  | none => simp [readerKind] at h; subst h; cases i <;> cases u <;> simp [shouldDelete] at hd
  | some n =>
    by_cases h0 : n = 0
    · simp [readerKind, h0] at h
    · by_cases h1 : (n = 10 ∨ n = 11 ∨ n = 12 ∨ n = 13)
      · rcases h1 with e | e | e | e <;> simp [e]
      · simp [readerKind, h0, h1] at h; subst h; cases i <;> cases u <;> simp [shouldDelete] at hd

#print axioms never_outside_inbox
#print axioms never_a_swapped_file
#print axioms deleted_iff_finished
#print axioms timeout_keeps_the_file
#print axioms killed_reader_keeps_the_file
#print axioms reader_delete_needs_its_refusal

def main : IO Unit := do
  for (n, k) in [("review", Kind.review), ("refused", .refused), ("bad_input", .badInput), ("failed", .failed)] do
    for i in [false, true] do
      for u in [false, true] do
        IO.println s!"{n} {i} {u} {shouldDelete k i u}"
  let name : Option Kind → String
    | none => "read" | some .badInput => "bad_input" | some .failed => "failed" | some _ => "other"
  IO.println s!"reader none {name (readerKind none)}"
  for n in List.range 601 do
    let c : Int := (n : Int) - 300
    IO.println s!"reader {c} {name (readerKind (some c))}"
