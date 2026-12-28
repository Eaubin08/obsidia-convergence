/-
  Bounded formal model for the P1 application IR grammar candidate.
  This file does not alter the historical IR contract or prove universal
  sufficiency. It records local properties of candidate data structures only.
-/

inductive HistoricalToken where
  | value | state | read | write | flow | cond | loop | call | ret | event | time | error
  deriving DecidableEq, Repr

inductive Phase where
  | declared | available | invoked | observed
  deriving DecidableEq, Repr

inductive TermSort where
  | entity | structureNode | typ | value | operation | eventNode
  deriving DecidableEq, Repr

inductive RelationKind where
  | contains | dataDependency | controlSuccessor | references | synchronizes | causes
  deriving DecidableEq, Repr

structure ScopedIdentity where
  scope : String
  localName : String
  deriving DecidableEq, Repr

structure Signature where
  inputType : String
  outputType : String
  operator : String
  deriving DecidableEq, Repr

structure TypedTerm where
  id : ScopedIdentity
  token : HistoricalToken
  sort : TermSort
  phase : Phase
  typeKey : String
  deriving DecidableEq, Repr

structure TypedRelation where
  source : TypedTerm
  target : TypedTerm
  kind : RelationKind
  deriving DecidableEq, Repr

def binarySignature : Signature :=
  { inputType := "i32", outputType := "i32", operator := "ADD" }

def tokenOnly (_ : Signature) : HistoricalToken := .value

def typedDescriptor (s : Signature) : HistoricalToken × Signature := (.value, s)

def compatible (left right : Signature) : Prop := left.outputType = right.inputType

def compose (left right : Signature) : Option Signature :=
  if left.outputType = right.inputType then
    some { inputType := left.inputType, outputType := right.outputType,
           operator := left.operator ++ ";" ++ right.operator }
  else none

def validRelation (r : TypedRelation) : Prop :=
  match r.kind with
  | .contains => r.source.sort = .entity ∨ r.source.sort = .structureNode ∨ r.source.sort = .typ
  | .dataDependency =>
      (r.source.sort = .operation ∨ r.source.sort = .value) ∧
      (r.target.sort = .operation ∨ r.target.sort = .value)
  | .controlSuccessor => r.source.sort = .operation ∧ r.target.sort = .operation
  | .references => True
  | .synchronizes => r.source.sort = .operation ∧ r.target.sort = .operation
  | .causes => r.source.phase = .observed ∧ r.target.phase = .observed

theorem scoped_identity_distinguishes_same_local_name
    (s1 s2 localName : String) (h : s1 ≠ s2) :
    ScopedIdentity.mk s1 localName ≠ ScopedIdentity.mk s2 localName := by
  intro heq
  exact h (congrArg ScopedIdentity.scope heq)

theorem declaration_is_not_invocation (t : TypedTerm) (h : t.phase = .declared) :
    t.phase ≠ .invoked := by
  intro hinv
  rw [h] at hinv
  cases hinv

theorem declared_event_is_not_observed (t : TypedTerm) (hp : t.phase = .declared) : t.phase ≠ .observed := by
  intro ho
  rw [hp] at ho
  cases ho

theorem typed_add_sub_distinguishable :
    tokenOnly { binarySignature with operator := "ADD" } =
      tokenOnly { binarySignature with operator := "SUB" } ∧
    typedDescriptor { binarySignature with operator := "ADD" } ≠
      typedDescriptor { binarySignature with operator := "SUB" } := by
  constructor
  · rfl
  · intro h
    have hs := congrArg Prod.snd h
    have hop := congrArg Signature.operator hs
    simp [typedDescriptor] at hop

theorem composition_rejects_incompatible_types
    (a b : Signature) (h : a.outputType ≠ b.inputType) : compose a b = none := by
  simp [compose, h]

theorem composition_preserves_boundary_types
    (a b : Signature) (h : a.outputType = b.inputType) :
    compose a b = some { inputType := a.inputType, outputType := b.outputType,
                          operator := a.operator ++ ";" ++ b.operator } := by
  simp [compose, h]

theorem cause_relation_requires_observed_endpoints
    (r : TypedRelation) (h : r.kind = .causes) (hv : validRelation r) :
    r.source.phase = .observed ∧ r.target.phase = .observed := by
  cases r with
  | mk source target kind =>
    cases kind <;> simp_all [validRelation]

def encodeBounded (t : TypedTerm) : HistoricalToken × String × Phase :=
  (t.token, t.typeKey, t.phase)

def decodeBounded (id : ScopedIdentity) (x : HistoricalToken × String × Phase) : TypedTerm :=
  { id := id, token := x.1, sort := .value, phase := x.2.2, typeKey := x.2.1 }

theorem bounded_term_roundtrip (t : TypedTerm) :
    (decodeBounded t.id (encodeBounded t)).id = t.id ∧
    (decodeBounded t.id (encodeBounded t)).token = t.token ∧
    (decodeBounded t.id (encodeBounded t)).phase = t.phase ∧
    (decodeBounded t.id (encodeBounded t)).typeKey = t.typeKey := by
  cases t
  exact ⟨rfl, rfl, rfl, rfl⟩

#print axioms scoped_identity_distinguishes_same_local_name
#print axioms declaration_is_not_invocation
#print axioms declared_event_is_not_observed
#print axioms typed_add_sub_distinguishable
#print axioms composition_rejects_incompatible_types
#print axioms composition_preserves_boundary_types
#print axioms cause_relation_requires_observed_endpoints
#print axioms bounded_term_roundtrip
