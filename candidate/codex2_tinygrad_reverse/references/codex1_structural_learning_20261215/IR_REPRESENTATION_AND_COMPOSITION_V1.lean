/-
  Bounded candidate laws for representation descriptors and transformation
  composition. This file does not model Python runtime conformance, native
  byte layouts, or universal sufficiency.
-/

inductive HistoricalToken where
  | value | state | read | write | flow | cond | loop | call | ret | event | time | error
  deriving DecidableEq, Repr

inductive CandidateSort where
  | entity | structureNode | typ | value | state | operation | eventNode
  deriving DecidableEq, Repr

inductive EpistemicPhase where
  | declared | available | invoked | observed | executed | unknown
  deriving DecidableEq, Repr

structure Identity where
  scope : String
  localName : String
  deriving DecidableEq, Repr

structure CandidateTerm where
  identity : Identity
  token : HistoricalToken
  sort : CandidateSort
  phase : EpistemicPhase
  typeKey : String
  sourceRef : String
  deriving DecidableEq, Repr

structure EncodedTerm where
  scope : String
  localName : String
  token : HistoricalToken
  sort : CandidateSort
  phase : EpistemicPhase
  typeKey : String
  sourceRef : String
  deriving DecidableEq, Repr

def encodeTerm (term : CandidateTerm) : EncodedTerm :=
  { scope := term.identity.scope, localName := term.identity.localName,
    token := term.token, sort := term.sort, phase := term.phase,
    typeKey := term.typeKey, sourceRef := term.sourceRef }

def decodeTerm (encoded : EncodedTerm) : CandidateTerm :=
  { identity := { scope := encoded.scope, localName := encoded.localName },
    token := encoded.token, sort := encoded.sort, phase := encoded.phase,
    typeKey := encoded.typeKey, sourceRef := encoded.sourceRef }

theorem candidate_term_roundtrip_complete (term : CandidateTerm) :
    decodeTerm (encodeTerm term) = term := by
  cases term
  rfl

structure Signature where
  inputType : String
  outputType : String
  operationKey : String
  deriving DecidableEq, Repr

def composeSignature (left right : Signature) : Option Signature :=
  if left.outputType = right.inputType then
    some { inputType := left.inputType, outputType := right.outputType,
           operationKey := left.operationKey ++ ";" ++ right.operationKey }
  else none

theorem composition_rejects_incompatible_seam (left right : Signature)
    (h : left.outputType ≠ right.inputType) : composeSignature left right = none := by
  simp [composeSignature, h]

theorem composition_retains_outer_types (left right : Signature)
    (h : left.outputType = right.inputType) :
    composeSignature left right = some
      { inputType := left.inputType, outputType := right.outputType,
        operationKey := left.operationKey ++ ";" ++ right.operationKey } := by
  simp [composeSignature, h]

def composeLosses (first second : List String) : List String := first ++ second

theorem loss_propagation_associative (a b c : List String) :
    composeLosses (composeLosses a b) c = composeLosses a (composeLosses b c) := by
  simp [composeLosses, List.append_assoc]

def composeFunctions {A B C D : Type} (f : A → B) (g : B → C) (h : C → D) : A → D :=
  fun x => h (g (f x))

theorem function_composition_associative {A B C D : Type}
    (f : A → B) (g : B → C) (h : C → D) :
    composeFunctions f g h = fun x => h (g (f x)) := by
  rfl

def bitsLE : Nat → Nat → List Bool
  | 0, _ => []
  | width + 1, value => decide (value % 2 = 1) :: bitsLE width (value / 2)

def valueOfBitsLE : List Bool → Nat
  | [] => 0
  | bit :: rest => (if bit then 1 else 0) + 2 * valueOfBitsLE rest

theorem bounded_unsigned_bit_encoding_roundtrip (width value : Nat) (h : value < 2 ^ width) :
    valueOfBitsLE (bitsLE width value) = value := by
  induction width generalizing value with
  | zero =>
      have hv : value = 0 := by simpa using h
      subst value
      rfl
  | succ width ih =>
      have hpow : 0 < 2 ^ width := Nat.pow_pos (by decide)
      have hquot : value / 2 < 2 ^ width := by omega
      have hmod := Nat.mod_two_eq_zero_or_one value
      rcases hmod with hzero | hone
      · simp [bitsLE, valueOfBitsLE, hzero, ih (value / 2) hquot]
        omega
      · simp [bitsLE, valueOfBitsLE, hone, ih (value / 2) hquot]
        omega

#print axioms candidate_term_roundtrip_complete
#print axioms composition_rejects_incompatible_seam
#print axioms composition_retains_outer_types
#print axioms loss_propagation_associative
#print axioms function_composition_associative
#print axioms bounded_unsigned_bit_encoding_roundtrip
