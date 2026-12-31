/- Model of parse_stream's isolation gate and build_reply in src/resume_review.py.
   An item is (characters, bytes, passed the contact filter). `whole` is the final check of the whole text. -/
inductive Verdict | resume | notResume | other deriving DecidableEq, Repr
structure Item where (chars bytes : Nat) (clean : Bool) deriving DecidableEq, Repr
inductive Out | review (works fixes : List Item) | refused | failed deriving DecidableEq, Repr

def maxItem := 260
def maxChars := 900
def maxBytes := 1000

/-- Size of the laid-out reply: fixed headings plus "- " and a line break for each item. -/
def size (f : Item → Nat) (works fixes : List Item) : Nat :=
  (if works.isEmpty then 0 else 13 + (works.map (fun i => f i + 3)).sum)
    + 18 + (fixes.map (fun i => f i + 3)).sum

def fits (w fs : List Item) : Bool := size Item.chars w fs ≤ maxChars && size Item.bytes w fs ≤ maxBytes
def keep (l : List Item) : List Item := l.filter fun i => i.clean && decide (0 < i.chars) && decide (i.chars ≤ maxItem)

def shrink (w : List Item) : Nat → List Item → List Item
  | 0, fs => fs
  | n + 1, fs => if fs.length > 1 && !fits w fs then shrink w n fs.dropLast else fs

def gate (isolated : Bool) (v : Verdict) (ws fs : List Item) (whole : Bool) : Out :=
  if !isolated then .failed else match v with
  | .notResume => .refused
  | .other => .failed
  | .resume =>
    let w := (keep ws).take 1
    let f := shrink w 3 ((keep fs).take 3)
    if f.isEmpty || !fits w f || !whole then .failed else .review w f

theorem mem_shrink (w) (n) (fs : List Item) (i) (h : i ∈ shrink w n fs) : i ∈ fs := by
  induction n generalizing fs with
  | zero => exact h
  | succ n ih =>
    unfold shrink at h
    split at h
    · exact List.dropLast_subset fs (ih _ h)
    · exact h

theorem mem_keep {l : List Item} {i} (h : i ∈ keep l) : i ∈ l ∧ i.clean = true ∧ i.chars ≤ maxItem := by
  simp only [keep, List.mem_filter, Bool.and_eq_true, decide_eq_true_eq] at h
  exact ⟨h.1, h.2.1.1, h.2.2⟩

/-- If a review comes out: the call was isolated, the verdict was résumé, the whole text passed the contact
    check, every line passed it and came from the model's lines, there is a fix, and the size limits hold. -/
theorem review_safe {iso v ws fs whole w f} (h : gate iso v ws fs whole = .review w f) :
    iso = true ∧ v = .resume ∧ whole = true ∧ f ≠ [] ∧
    size Item.chars w f ≤ maxChars ∧ size Item.bytes w f ≤ maxBytes ∧
    (∀ i ∈ w, i ∈ ws ∧ i.clean = true) ∧ (∀ i ∈ f, i ∈ fs ∧ i.clean = true) := by
  unfold gate at h
  cases iso <;> cases v <;> try (simp at h; done)
  simp only [Bool.not_true, Bool.false_eq_true, ite_false] at h
  split at h
  · cases h
  rename_i hc
  injection h with hw hf
  subst hw hf
  simp only [Bool.or_eq_true, Bool.not_eq_true', not_or, Bool.not_eq_true, Bool.not_eq_false] at hc
  obtain ⟨⟨hne', hfit⟩, hwh⟩ := hc
  have hne : shrink ((keep ws).take 1) 3 ((keep fs).take 3) ≠ [] := by
    intro e; rw [e] at hne'; exact absurd hne' (by decide)
  simp only [fits, Bool.and_eq_true, decide_eq_true_eq] at hfit
  refine ⟨rfl, rfl, hwh, hne, hfit.1, hfit.2, ?_, ?_⟩
  · intro i hi
    have := mem_keep (List.mem_of_mem_take hi); exact ⟨this.1, this.2.1⟩
  · intro i hi
    have := mem_keep (List.mem_of_mem_take (mem_shrink _ _ _ _ hi)); exact ⟨this.1, this.2.1⟩

/-- A document the model calls "not a résumé" can only produce the fixed refusal. -/
theorem notResume_refused (ws fs whole) : gate true .notResume ws fs whole = .refused := rfl
/-- A call that is not isolated can only fail. -/
theorem not_isolated_fails (v ws fs whole) : gate false v ws fs whole = .failed := rfl

#print axioms review_safe
#print axioms notResume_refused
#print axioms not_isolated_fails

/- Run mode, for comparing with the Python. Input line: iso verdict whole | c,b,k ... | c,b,k ... -/
def item (s : String) : Item :=
  match (s.splitOn ",").map String.toNat! with
  | [c, b, k] => ⟨c, b, k == 1⟩
  | _ => ⟨0, 0, false⟩
def items (s : String) : List Item := ((s.splitOn " ").filter (· ≠ "")).map item
def answer (l : String) : String :=
  match l.splitOn "|" with
  | [h, a, b] =>
    let hd := (h.splitOn " ").filter (· ≠ "")
    let v := match hd[1]! with | "resume" => Verdict.resume | "not" => .notResume | _ => .other
    match gate (hd[0]! == "1") v (items a) (items b) (hd[2]! == "1") with
    | .failed => "failed" | .refused => "refused"
    | .review w f => s!"review {w.length} {f.length} {size Item.chars w f} {size Item.bytes w f}"
  | _ => "bad"
def main : IO Unit := do
  let text ← (← IO.getStdin).readToEnd
  for l in text.splitOn "\n" do
    if l ≠ "" then IO.println (answer l)
