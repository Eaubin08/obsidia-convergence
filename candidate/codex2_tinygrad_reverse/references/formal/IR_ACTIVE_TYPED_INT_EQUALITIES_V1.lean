import Lean
namespace ObsidiaActiveTypedIntEqualities
theorem active_pair_0 (v0 : Int) (v1 : Int) : ((v0 + v1) + v1) = (v0 + (v1 * (2 : Int))) := by omega
#print axioms active_pair_0
theorem active_pair_1 (v0 : Int) (v1 : Int) : ((v0 + (0 : Int)) + v1) = (v0 + v1) := by omega
#print axioms active_pair_1
theorem active_pair_2 (v0 : Int) (v1 : Int) : ((v0 * (0 : Int)) * v1) = (0 : Int) := by omega
#print axioms active_pair_2
theorem active_pair_3 (v0 : Int) : ((v0 * (0 : Int)) * (0 : Int)) = (0 : Int) := by omega
#print axioms active_pair_3
theorem active_pair_4 (v0 : Int) : (v0 + v0) = (v0 * (2 : Int)) := by omega
#print axioms active_pair_4
theorem active_pair_5 (v0 : Int) : (v0 * (1 : Int)) = v0 := by omega
#print axioms active_pair_5
theorem active_pair_6 (v0 : Int) : (v0 * (0 : Int)) = (0 : Int) := by omega
#print axioms active_pair_6
theorem active_pair_7 (v0 : Int) (v1 : Int) : ((v0 + ((0 : Int) * v1)) + ((0 : Int) * v1)) = v0 := by omega
#print axioms active_pair_7
theorem active_pair_8 (v0 : Int) : (v0 + (0 : Int)) = v0 := by omega
#print axioms active_pair_8
theorem active_pair_9 (v0 : Int) (v1 : Int) : ((v0 + ((0 : Int) * v1)) + v1) = (v0 + v1) := by omega
#print axioms active_pair_9
theorem active_pair_10 (v0 : Int) : ((v0 * (0 : Int)) + ((0 : Int) * v0)) = (0 : Int) := by omega
#print axioms active_pair_10
theorem active_pair_11 (v0 : Int) (v1 : Int) : ((v0 + v1) + ((0 : Int) * v1)) = (v0 + v1) := by omega
#print axioms active_pair_11
theorem active_pair_12 (v0 : Int) : ((-1 : Int) * ((0 : Int) + v0)) = ((-1 : Int) * v0) := by omega
#print axioms active_pair_12
theorem active_pair_13 (v0 : Int) : (v0 + ((0 : Int) * v0)) = v0 := by omega
#print axioms active_pair_13
theorem active_pair_14 (v0 : Int) : ((v0 + (0 : Int)) + (0 : Int)) = v0 := by omega
#print axioms active_pair_14
end ObsidiaActiveTypedIntEqualities
