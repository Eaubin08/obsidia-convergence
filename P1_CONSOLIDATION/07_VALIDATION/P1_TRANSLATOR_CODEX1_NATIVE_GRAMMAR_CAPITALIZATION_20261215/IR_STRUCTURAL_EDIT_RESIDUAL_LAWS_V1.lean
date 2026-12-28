import Std

namespace Obsidia.StructuralEditResidual

def insertAt {α : Type} : Nat → α → List α → List α
  | 0, value, xs => value :: xs
  | _ + 1, value, [] => [value]
  | index + 1, value, x :: xs => x :: insertAt index value xs

def removeAt {α : Type} : Nat → List α → Option (α × List α)
  | _, [] => none
  | 0, x :: xs => some (x, xs)
  | index + 1, x :: xs => do
      let (removed, rest) ← removeAt index xs
      pure (removed, x :: rest)

theorem insert_remove_roundtrip {α : Type} (xs : List α) (index : Nat)
    (removed : α) (rest : List α)
    (h : removeAt index xs = some (removed, rest)) :
    insertAt index removed rest = xs := by
  induction index generalizing xs removed rest with
  | zero =>
      cases xs with
      | nil => simp [removeAt] at h
      | cons head tail =>
          simp [removeAt] at h
          rcases h with ⟨rfl, rfl⟩
          rfl
  | succ index ih =>
      cases xs with
      | nil => simp [removeAt] at h
      | cons head tail =>
          simp only [removeAt] at h
          cases step : removeAt index tail with
          | none => simp [step] at h
          | some pair =>
              cases pair with
              | mk child remaining =>
                  simp [step] at h
                  rcases h with ⟨rfl, rfl⟩
                  simp only [insertAt]
                  congr 1
                  exact ih tail child remaining step

def reverseByCardinality {α : Type} (targetCount : Nat) (residual : List α) : Option (List α) :=
  if targetCount = residual.length then some residual else none

theorem cardinality_residual_roundtrip {α : Type} (residual : List α) :
    reverseByCardinality residual.length residual = some residual := by
  simp [reverseByCardinality]

theorem cardinality_residual_refuses_mismatch {α : Type} (targetCount : Nat) (residual : List α)
    (h : targetCount ≠ residual.length) : reverseByCardinality targetCount residual = none := by
  simp [reverseByCardinality, h]

def tupleNonEmpty {α : Type} (items : List α) : Prop := 0 < items.length

theorem empty_tuple_not_valid {α : Type} : ¬ tupleNonEmpty ([] : List α) := by
  simp [tupleNonEmpty]

theorem remove_singleton_yields_invalid_empty_tuple {α : Type} (item : α) :
    ¬ tupleNonEmpty (match removeAt 0 [item] with | some (_, rest) => rest | none => []) := by
  simp [removeAt, tupleNonEmpty]

#print axioms insert_remove_roundtrip
#print axioms cardinality_residual_roundtrip
#print axioms cardinality_residual_refuses_mismatch
#print axioms empty_tuple_not_valid
#print axioms remove_singleton_yields_invalid_empty_tuple

end Obsidia.StructuralEditResidual
