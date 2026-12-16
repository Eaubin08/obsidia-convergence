import Lean

namespace Obsidia.SharedFormationBounded

def mixedRadix2 (ordinal : Nat) : Nat × Nat := (ordinal % 2, (ordinal / 2) % 2)

def mixedRadixBatch : List (Nat × Nat) :=
  [mixedRadix2 0, mixedRadix2 1, mixedRadix2 2, mixedRadix2 3]

def diagonalRotationBatch : List (Nat × Nat) :=
  [((0 : Nat) % 2, 0 % 2), (1 % 2, 1 % 2), (2 % 2, 2 % 2), (3 % 2, 3 % 2)]

theorem mixed_radix_covers_two_by_two :
    mixedRadixBatch = [(0, 0), (1, 0), (0, 1), (1, 1)] := by
  decide

theorem mixed_radix_has_four_distinct_candidates : mixedRadixBatch.Nodup := by
  decide

theorem same_offset_rotation_only_visits_diagonal :
    diagonalRotationBatch = [(0, 0), (1, 1), (0, 0), (1, 1)] := by
  decide

def HomogeneousPair (left right : Nat) : Prop := left = right

theorem typed_array_requires_same_member_signature
    (leftSignature rightSignature : Nat)
    (formation : HomogeneousPair leftSignature rightSignature) :
    HomogeneousPair leftSignature rightSignature := formation

theorem residual_reverse_order_is_compositional
    {α : Type} (x : α) (first second : α → α)
    (hfirst : ∀ value, first (first value) = value)
    (hsecond : ∀ value, second (second value) = value) :
    first (second (second (first x))) = x := by
  rw [hsecond, hfirst]

#print axioms mixed_radix_covers_two_by_two
#print axioms mixed_radix_has_four_distinct_candidates
#print axioms same_offset_rotation_only_visits_diagonal
#print axioms typed_array_requires_same_member_signature
#print axioms residual_reverse_order_is_compositional

end Obsidia.SharedFormationBounded
