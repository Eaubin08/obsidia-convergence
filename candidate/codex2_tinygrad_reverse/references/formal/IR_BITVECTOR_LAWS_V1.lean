import Std

namespace ObsidiaCodex2BitVecLaws

theorem and_zero (w : Nat) (x : BitVec w) : x &&& 0 = 0 := by
  exact BitVec.and_zero

theorem or_zero (w : Nat) (x : BitVec w) : x ||| 0 = x := by
  exact BitVec.or_zero

theorem xor_zero (w : Nat) (x : BitVec w) : x ^^^ 0 = x := by
  exact BitVec.xor_zero

theorem mul_zero (w : Nat) (x : BitVec w) : x * 0 = 0 := by
  exact BitVec.mul_zero

#print axioms and_zero
#print axioms or_zero
#print axioms xor_zero
#print axioms mul_zero

end ObsidiaCodex2BitVecLaws
