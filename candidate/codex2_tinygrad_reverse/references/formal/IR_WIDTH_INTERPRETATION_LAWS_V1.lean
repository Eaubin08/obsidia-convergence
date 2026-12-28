/-
  Width-indexed bitvector interpretation obligations. These propositions cover
  mathematical Fin models and selected 8-bit examples, not compiler runtime
  conformance or IEEE floating-point arithmetic.
-/
import Lean

namespace ObsidiaIRWidthLaws

abbrev Bits (width : Nat) := Fin (2 ^ width)

def unsignedInterpret {width : Nat} (bits : Bits width) : Nat := bits.val

def signedInterpret (width : Nat) (bits : Bits width) : Int :=
  if bits.val < 2 ^ (width - 1) then Int.ofNat bits.val
  else Int.ofNat bits.val - Int.ofNat (2 ^ width)

def addModulo {width : Nat} (left right : Bits width) : Bits width :=
  ⟨(left.val + right.val) % (2 ^ width), Nat.mod_lt _ (Nat.two_pow_pos width)⟩

theorem unsigned_interpretation_is_in_range (width : Nat) (bits : Bits width) :
    unsignedInterpret bits < 2 ^ width := bits.isLt

theorem modular_addition_is_closed (width : Nat) (left right : Bits width) :
    (addModulo left right).val < 2 ^ width := (addModulo left right).isLt

theorem modular_addition_definition (width : Nat) (left right : Bits width) :
    (addModulo left right).val = (left.val + right.val) % (2 ^ width) := rfl

theorem signed_interpret_8_ff :
    signedInterpret 8 (⟨255, by decide⟩ : Bits 8) = -1 := by decide

theorem signed_interpret_8_minimum :
    signedInterpret 8 (⟨128, by decide⟩ : Bits 8) = -128 := by decide

theorem signed_interpret_8_maximum :
    signedInterpret 8 (⟨127, by decide⟩ : Bits 8) = 127 := by decide

theorem unsigned_and_signed_are_distinct_at_ff :
    (unsignedInterpret (⟨255, by decide⟩ : Bits 8) : Int) ≠
    signedInterpret 8 (⟨255, by decide⟩ : Bits 8) := by decide

#print axioms unsigned_interpretation_is_in_range
#print axioms modular_addition_is_closed
#print axioms modular_addition_definition
#print axioms signed_interpret_8_ff
#print axioms signed_interpret_8_minimum
#print axioms signed_interpret_8_maximum
#print axioms unsigned_and_signed_are_distinct_at_ff

end ObsidiaIRWidthLaws
