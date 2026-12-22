theorem eq_mlir18_add_zero (x0 : Int) : (x0 + (0 : Int)) = x0 := by
  simp
#print axioms eq_mlir18_add_zero

theorem eq_mlir18_sub_zero (x0 : Int) : (x0 - (0 : Int)) = x0 := by
  simp
#print axioms eq_mlir18_sub_zero

theorem eq_mlir18_mul_zero (x0 : Int) : (x0 * (0 : Int)) = (0 : Int) := by
  simp
#print axioms eq_mlir18_mul_zero

theorem eq_mlir18_mul_one (x0 : Int) : (x0 * (1 : Int)) = x0 := by
  simp
#print axioms eq_mlir18_mul_one
