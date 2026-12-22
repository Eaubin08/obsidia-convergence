inductive Expr where
  | var
  | const (value : Int)
  | add (left right : Expr)
  | mul (left right : Expr)

def evalExpr : Expr -> Int -> Int
  | .var, x => x
  | .const n, _ => n
  | .add a b, x => evalExpr a x + evalExpr b x
  | .mul a b, x => evalExpr a x * evalExpr b x

def source_0 : Expr := (Expr.add (Expr.var) (Expr.const (0 : Int)))
def result_0 : Expr := (Expr.var)
theorem equiv_0_tinygrad_int_add_zero : forall x : Int, evalExpr source_0 x = evalExpr result_0 x := by
  intro x
  change x + 0 = x
  exact Int.add_zero x
#print axioms equiv_0_tinygrad_int_add_zero

def source_1 : Expr := (Expr.mul (Expr.var) (Expr.const (1 : Int)))
def result_1 : Expr := (Expr.var)
theorem equiv_1_tinygrad_int_mul_one : forall x : Int, evalExpr source_1 x = evalExpr result_1 x := by
  intro x
  change x * 1 = x
  exact Int.mul_one x
#print axioms equiv_1_tinygrad_int_mul_one

def source_2 : Expr := (Expr.mul (Expr.var) (Expr.const (0 : Int)))
def result_2 : Expr := (Expr.const (0 : Int))
theorem equiv_2_tinygrad_int_mul_zero : forall x : Int, evalExpr source_2 x = evalExpr result_2 x := by
  intro x
  simp [source_2, result_2, evalExpr]
#print axioms equiv_2_tinygrad_int_mul_zero
