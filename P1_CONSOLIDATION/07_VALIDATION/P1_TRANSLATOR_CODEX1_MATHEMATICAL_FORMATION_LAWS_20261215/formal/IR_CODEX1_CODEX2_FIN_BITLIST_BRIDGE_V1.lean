/-
  Bounded bridge between Codex1's low-to-high List Bool bit encoding and the
  width-indexed Fin (2^width) value model used in the Codex2 research archive.
  This is mathematical model correspondence, not Python/ABI conformance.
-/
import Lean

namespace ObsidiaIRBitListFinBridge

abbrev Codex2Bits (width : Nat) := Fin (2 ^ width)

def bitsLE : Nat → Nat → List Bool
  | 0, _ => []
  | width + 1, value => decide (value % 2 = 1) :: bitsLE width (value / 2)

def valueOfBitsLE : List Bool → Nat
  | [] => 0
  | bit :: rest => (if bit then 1 else 0) + 2 * valueOfBitsLE rest

def unsignedInterpret {width : Nat} (bits : Codex2Bits width) : Nat := bits.val

def signedTwosComplementInterpret (width : Nat) (bits : Codex2Bits width) : Int :=
  if bits.val < 2 ^ (width - 1) then Int.ofNat bits.val
  else Int.ofNat bits.val - Int.ofNat (2 ^ width)

theorem bounded_unsigned_bit_encoding_roundtrip (width value : Nat) (h : value < 2 ^ width) :
    valueOfBitsLE (bitsLE width value) = value := by
  induction width generalizing value with
  | zero =>
      have hv : value = 0 := by simpa using h
      subst value
      rfl
  | succ width ih =>
      have hquot : value / 2 < 2 ^ width := by omega
      have hmod := Nat.mod_two_eq_zero_or_one value
      rcases hmod with hzero | hone
      · simp [bitsLE, valueOfBitsLE, hzero, ih (value / 2) hquot]
        omega
      · simp [bitsLE, valueOfBitsLE, hone, ih (value / 2) hquot]
        omega

theorem p1_bit_list_value_equals_codex2_unsigned_fin_value
    (width value : Nat) (h : value < 2 ^ width) :
    valueOfBitsLE (bitsLE width value) =
      unsignedInterpret (⟨value, h⟩ : Codex2Bits width) := by
  rw [bounded_unsigned_bit_encoding_roundtrip width value h]
  rfl

theorem codex2_eight_bit_unsigned_signed_interpretations_differ :
    unsignedInterpret (⟨255, by decide⟩ : Codex2Bits 8) = 255 ∧
    signedTwosComplementInterpret 8 (⟨255, by decide⟩ : Codex2Bits 8) = -1 := by
  decide

theorem same_fin_pattern_has_distinct_signed_and_unsigned_values :
    (unsignedInterpret (⟨255, by decide⟩ : Codex2Bits 8) : Int) ≠
      signedTwosComplementInterpret 8 (⟨255, by decide⟩ : Codex2Bits 8) := by
  decide

#print axioms bounded_unsigned_bit_encoding_roundtrip
#print axioms p1_bit_list_value_equals_codex2_unsigned_fin_value
#print axioms codex2_eight_bit_unsigned_signed_interpretations_differ
#print axioms same_fin_pattern_has_distinct_signed_and_unsigned_values

end ObsidiaIRBitListFinBridge
