/- A finite toy proof only: the token projection collapses ADD/SUB, while a
   tuple carrying opcode, type key and shape key preserves these two cases.
   This is not a proof about the historical IR implementation or all programs. -/
inductive Token where
  | value | state | flow | read | write | cond | loop | call | ret | event | time | error
  deriving DecidableEq, Repr

inductive Op where
  | add | sub
  deriving DecidableEq, Repr

def tokenOnly (_ : Op) : Token := .value

theorem token_only_collision : tokenOnly .add = tokenOnly .sub := rfl

def enriched (op : Op) (typeKey shapeKey : Nat) : Token × Op × Nat × Nat :=
  (.value, op, typeKey, shapeKey)

theorem enriched_injective : Function.Injective (fun op : Op => enriched op 32 0) := by
  intro left right h
  cases left <;> cases right <;> simp [enriched] at h ⊢

theorem enriched_separates_add_sub : enriched .add 32 0 ≠ enriched .sub 32 0 := by
  intro h
  have hop : Op.add = Op.sub := by simpa [enriched] using congrArg (fun x => x.2.1) h
  cases hop

#print axioms token_only_collision
#print axioms enriched_injective
#print axioms enriched_separates_add_sub
