/-
  Bounded mathematical laws for interpreting the same 8-bit pattern as uint8
  or signed two's-complement int8. This does not model a complete ABI or
  floating-point formats.
-/
import Lean

namespace ObsidiaIRBinaryResearch

abbrev Pattern8 := Fin 256

def unsigned8 (bits : Pattern8) : Nat := bits.val

def signedTwosComplement8 (bits : Pattern8) : Int :=
  if bits.val < 128 then Int.ofNat bits.val else Int.ofNat bits.val - 256

def addMod8 (left right : Pattern8) : Pattern8 :=
  ⟨(left.val + right.val) % 256, Nat.mod_lt _ (by decide)⟩

def addModWidth (width : Nat) (left right : Fin (2 ^ width)) : Fin (2 ^ width) :=
  ⟨(left.val + right.val) % (2 ^ width), Nat.mod_lt _ (Nat.two_pow_pos width)⟩

theorem add_mod_width_result_is_in_domain (width : Nat) (left right : Fin (2 ^ width)) :
    (addModWidth width left right).val < 2 ^ width := by
  exact (addModWidth width left right).isLt

theorem add_mod_width_uses_modular_sum (width : Nat) (left right : Fin (2 ^ width)) :
    (addModWidth width left right).val = (left.val + right.val) % (2 ^ width) := by
  rfl

theorem same_bits_unsigned_255_signed_minus_one :
    unsigned8 (⟨255, by decide⟩ : Pattern8) = 255 ∧
    signedTwosComplement8 (⟨255, by decide⟩ : Pattern8) = -1 := by
  decide

theorem same_bits_can_have_distinct_interpretations :
    (unsigned8 (⟨255, by decide⟩ : Pattern8) : Int) ≠
    signedTwosComplement8 (⟨255, by decide⟩ : Pattern8) := by
  decide

theorem modular_addition_wraps_255_plus_1 :
    unsigned8 (addMod8 (⟨255, by decide⟩ : Pattern8) ⟨1, by decide⟩) = 0 := by
  decide

theorem signed_maximum_plus_one_wraps_to_minimum_pattern :
    signedTwosComplement8 (addMod8 (⟨127, by decide⟩ : Pattern8) ⟨1, by decide⟩) = -128 := by
  decide

def littleEndianTwoByteValue (low high : Fin 256) : Nat := low.val + 256 * high.val

theorem little_endian_two_byte_value (low high : Fin 256) :
    littleEndianTwoByteValue low high = low.val + 256 * high.val := by
  rfl

#print axioms same_bits_unsigned_255_signed_minus_one
#print axioms same_bits_can_have_distinct_interpretations
#print axioms modular_addition_wraps_255_plus_1
#print axioms signed_maximum_plus_one_wraps_to_minimum_pattern
#print axioms little_endian_two_byte_value
#print axioms add_mod_width_result_is_in_domain
#print axioms add_mod_width_uses_modular_sum

end ObsidiaIRBinaryResearch
