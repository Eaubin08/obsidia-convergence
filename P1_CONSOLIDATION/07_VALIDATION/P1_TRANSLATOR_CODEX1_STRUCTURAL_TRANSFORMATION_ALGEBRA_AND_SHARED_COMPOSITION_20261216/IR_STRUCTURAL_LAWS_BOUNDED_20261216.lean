import Lean

namespace Obsidia.StructuralBounded

inductive Ty where
  | scalar : Nat → Ty
  | tuple : List Ty → Ty
  | array : Ty → Ty
  deriving Repr

inductive Value where
  | atom : Nat → Value
  | tuple : List Value → Value
  | array : List Value → Value
  deriving Repr

inductive Forms : Ty → Value → Prop where
  | scalar (n : Nat) : Forms (.scalar n) (.atom n)
  | tupleNil : Forms (.tuple []) (.tuple [])
  | tupleCons {ty : Ty} {tys : List Ty} {value : Value} {values : List Value}
      (head : Forms ty value) (tail : Forms (.tuple tys) (.tuple values)) :
      Forms (.tuple (ty :: tys)) (.tuple (value :: values))
  | array {element : Ty} (values : List Value)
      (members : ∀ value, value ∈ values → Forms element value) :
      Forms (.array element) (.array values)

def swap2 {α : Type} (xs : List α) : List α :=
  match xs with
  | a :: b :: tail => b :: a :: tail
  | _ => xs

theorem permutation_inverse_swap2 {α : Type} (xs : List α)
    (h : 2 ≤ xs.length) : swap2 (swap2 xs) = xs := by
  cases xs with
  | nil => simp at h
  | cons x rest =>
    cases rest with
    | nil => simp at h
    | cons y tail => rfl

theorem recursive_tuple_formation_swap {a b : Ty} {x y : Value}
    (ha : Forms a x) (hb : Forms b y) :
    Forms (.tuple [a, b]) (.tuple [x, y]) := by
  exact Forms.tupleCons ha (Forms.tupleCons hb Forms.tupleNil)

theorem recursive_tuple_formation_permuted {a b : Ty} {x y : Value}
    (ha : Forms a x) (hb : Forms b y) :
    Forms (.tuple [b, a]) (.tuple [y, x]) := by
  exact Forms.tupleCons hb (Forms.tupleCons ha Forms.tupleNil)

def Homogeneous (element : Ty) (values : List Value) : Prop :=
  ∀ value, value ∈ values → Forms element value

theorem homogeneous_cons (t : Ty) (x : Value) (xs : List Value)
    (hx : Forms t x) (hxs : Homogeneous t xs) : Homogeneous t (x :: xs) := by
  intro value hmem
  simp only [List.mem_cons] at hmem
  rcases hmem with heq | htail
  · cases heq
    exact hx
  · exact hxs value htail

theorem homogeneous_array_formation {t : Ty} {values : List Value}
    (h : Homogeneous t values) : Forms (.array t) (.array values) := by
  apply Forms.array
  intro value hmem
  exact h value hmem

theorem heterogeneous_values_rejected_by_scalar_array {a b : Nat}
    (hDifferent : a ≠ b) :
    ¬ Forms (.array (.scalar a)) (.array [.atom a, .atom b]) := by
  intro h
  cases h with
  | array values members =>
    have hb : Forms (.scalar a) (.atom b) := members (.atom b) (by simp)
    cases hb
    exact hDifferent rfl

def prependResidual (residual : Value) (target : List Value) : List Value :=
  residual :: target

theorem independent_residual_restore (head : Value) (tail target : List Value)
    (residual : Value) (hTarget : target = tail) (hResidual : residual = head) :
    prependResidual residual target = head :: tail := by
  simp [prependResidual, hTarget, hResidual]

theorem reverse_composition_restores {α : Type} (x : α)
    (f g : α → α) (hf : ∀ a, f (f a) = a) (hg : ∀ a, g (g a) = a) :
    f (g (g (f x))) = x := by
  rw [hg, hf]

#print axioms permutation_inverse_swap2
#print axioms recursive_tuple_formation_swap
#print axioms recursive_tuple_formation_permuted
#print axioms homogeneous_cons
#print axioms homogeneous_array_formation
#print axioms heterogeneous_values_rejected_by_scalar_array
#print axioms independent_residual_restore
#print axioms reverse_composition_restores

end Obsidia.StructuralBounded
