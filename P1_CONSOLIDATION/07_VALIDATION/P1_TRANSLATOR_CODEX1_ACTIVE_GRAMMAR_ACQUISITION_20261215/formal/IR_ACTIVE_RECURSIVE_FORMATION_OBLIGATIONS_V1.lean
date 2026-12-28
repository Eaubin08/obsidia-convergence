import Lean

inductive NativeTypeTree where
  | atom : String -> NativeTypeTree
  | array : NativeTypeTree -> NativeTypeTree
  | tuple : List NativeTypeTree -> NativeTypeTree
  deriving Repr

mutual
  inductive WellFormed : NativeTypeTree -> Prop
    | atom (name : String) : WellFormed (.atom name)
    | array {child : NativeTypeTree} : WellFormed child -> WellFormed (.array child)
    | tuple {children : List NativeTypeTree} : Nat.le 2 children.length ->
        AllWellFormed children -> WellFormed (.tuple children)

  inductive AllWellFormed : List NativeTypeTree -> Prop
    | nil : AllWellFormed []
    | cons {head : NativeTypeTree} {tail : List NativeTypeTree} :
        WellFormed head -> AllWellFormed tail -> AllWellFormed (head :: tail)
end

def nestArrays : Nat -> NativeTypeTree -> NativeTypeTree
  | 0, tree => tree
  | n + 1, tree => .array (nestArrays n tree)

theorem nested_arrays_preserve_well_formed
    (tree : NativeTypeTree) (h : WellFormed tree) (depth : Nat) :
    WellFormed (nestArrays depth tree) := by
  induction depth with
  | zero => exact h
  | succ depth ih =>
      change WellFormed (.array (nestArrays depth tree))
      exact WellFormed.array ih

structure OrderedSignature where
  parameterTypes : List String
  declaredArity : Nat
  arityMatches : declaredArity = parameterTypes.length

def reconstructParameterTypes (signature : OrderedSignature) : List String :=
  signature.parameterTypes

theorem ordered_signature_cardinality_roundtrip (signature : OrderedSignature) :
    (reconstructParameterTypes signature).length = signature.declaredArity := by
  exact signature.arityMatches.symm

theorem ordered_signature_sequence_roundtrip (signature : OrderedSignature) :
    reconstructParameterTypes signature = signature.parameterTypes := rfl

#print axioms nested_arrays_preserve_well_formed
#print axioms ordered_signature_cardinality_roundtrip
#print axioms ordered_signature_sequence_roundtrip
