/-
  Isolated research model for the historical IR alphabet.
  It defines a closed typed expression grammar and typed graph relations.
  This is a candidate model, not the historical runtime contract, not KX108,
  and not a universal sufficiency theorem.
-/

namespace ObsidiaIRResearch

inductive Primitive where
  | value | state | flow | read | write | cond | loop | call | ret | event | time | error
  deriving DecidableEq, Repr

inductive Opcode where
  | constant | add | sub | multiply | compareLt | cast | load | store
  | call | branch | range | returnOp | reduce | barrier | after
  | tuple | allocate | deallocate | transform
  deriving DecidableEq, BEq, Repr

inductive TypeDesc where
  | unit | boolean
  | integer (signed : Bool) (bits : Nat)
  | floating (bits : Nat)
  | vector (lanes : Nat) (elementTypeId : Nat)
  | buffer (addressSpace : Nat) (elementTypeId : Nat)
  | tuple (fieldTypeIds : List Nat)
  | function (argumentTypeIds : List Nat) (resultTypeId : Nat)
  | typeRef (typeId : Nat)
  deriving DecidableEq, BEq, Repr

structure ScopeId where
  moduleId : Nat
  localId : Nat
  deriving DecidableEq, BEq, Repr

structure EntityId where
  scope : ScopeId
  serial : Nat
  deriving DecidableEq, BEq, Repr

inductive MemoryOrder where
  | relaxed | acquire | release | acquireRelease | sequential
  deriving DecidableEq, BEq, Repr

inductive Effect where
  | pure
  | readResource (resource : EntityId)
  | writeResource (resource : EntityId)
  | atomicResource (resource : EntityId) (order : MemoryOrder)
  | synchronize (domain : EntityId) (order : MemoryOrder)
  | allocateResource (resource : EntityId)
  | destroyResource (resource : EntityId)
  deriving DecidableEq, Repr

inductive Argument where
  | none
  | boolean (value : Bool)
  | integer (value : Int)
  | floatBits (width : Nat) (bits : Nat)
  | entity (value : EntityId)
  deriving DecidableEq, Repr

inductive Constraint where
  | widthPositive (bits : Nat)
  | shapeEquals (shape : List Nat)
  | alignmentAtLeast (bytes : Nat)
  | addressSpaceEquals (space : Nat)
  | targetFeature (featureId : Nat)
  | operandTypeEquals (index : Nat) (ty : TypeDesc)
  deriving DecidableEq, Repr

mutual
  inductive Expr : TypeDesc -> Type where
    | integer (signed : Bool) (bits : Nat) (_positive : bits > 0) (value : Int) :
        Expr (.integer signed bits)
    | boolean (value : Bool) : Expr .boolean
    | reference (id : EntityId) (ty : TypeDesc) : Expr ty
    | add (signed : Bool) (bits : Nat) (_positive : bits > 0)
        (left : Expr (.integer signed bits)) (right : Expr (.integer signed bits)) :
        Expr (.integer signed bits)
    | sub (signed : Bool) (bits : Nat) (_positive : bits > 0)
        (left : Expr (.integer signed bits)) (right : Expr (.integer signed bits)) :
        Expr (.integer signed bits)
    | multiply (signed : Bool) (bits : Nat) (_positive : bits > 0)
        (left : Expr (.integer signed bits)) (right : Expr (.integer signed bits)) :
        Expr (.integer signed bits)
    | compareLt (signed : Bool) (bits : Nat) (_positive : bits > 0)
        (left : Expr (.integer signed bits)) (right : Expr (.integer signed bits)) :
        Expr .boolean
    | load (space : Nat) (elementTypeId : Nat)
        (buffer : Expr (.buffer space elementTypeId))
        (index : Expr (.integer false 64)) : Expr (.typeRef elementTypeId)
    | select (element : TypeDesc) (condition : Expr .boolean)
        (whenTrue : Expr element) (whenFalse : Expr element) : Expr element
    | call (callee : EntityId) (argumentTypes : List TypeDesc) (result : TypeDesc)
        (arguments : ExprList argumentTypes) : Expr result

  inductive ExprList : List TypeDesc -> Type where
    | nil : ExprList []
    | cons {ty : TypeDesc} {rest : List TypeDesc}
        (head : Expr ty) (tail : ExprList rest) : ExprList (ty :: rest)
end

inductive RelationKind where
  | dataDependency | controlSuccessor | contains | references | aliasOf
  | orderedAfter | synchronizesWith | transformsVersion | equivalentTo
  deriving DecidableEq, Repr

structure Relation where
  kind : RelationKind
  source : EntityId
  target : EntityId
  deriving DecidableEq, Repr

structure SourceNode where
  id : EntityId
  scope : ScopeId
  primitive : Primitive
  opcode : Opcode
  resultType : TypeDesc
  operands : List EntityId
  argument : Argument
  effect : Effect
  constraints : List Constraint
  deriving DecidableEq, Repr

structure CandidateGraph where
  nodes : List SourceNode
  relations : List Relation
  types : List TypeDesc
  deriving DecidableEq, Repr

def identifiers (graph : CandidateGraph) : List EntityId := graph.nodes.map SourceNode.id

def uniqueNodeIdentity (graph : CandidateGraph) : Prop :=
  (identifiers graph).Nodup

def endpointsPresent (graph : CandidateGraph) : Prop :=
  graph.relations.all (fun relation =>
    (identifiers graph).contains relation.source &&
    (identifiers graph).contains relation.target) = true

def referencesPresent (graph : CandidateGraph) : Prop :=
  graph.nodes.all (fun node => node.operands.all (identifiers graph |>.contains) = true) = true

def typeReferenceValid (graph : CandidateGraph) (ty : TypeDesc) : Bool :=
  match ty with
  | .vector _ typeId | .buffer _ typeId | .typeRef typeId => typeId < graph.types.length
  | .tuple typeIds => typeIds.all (fun typeId => typeId < graph.types.length)
  | .function argumentIds resultId =>
      argumentIds.all (fun typeId => typeId < graph.types.length) && resultId < graph.types.length
  | _ => true

def typeTableReferencesValid (graph : CandidateGraph) : Prop :=
  graph.types.all (typeReferenceValid graph) = true

def nodeTypesValid (graph : CandidateGraph) : Prop :=
  graph.nodes.all (fun node => typeReferenceValid graph node.resultType) = true

def constraintTypesValid (graph : CandidateGraph) : Prop :=
  graph.nodes.all (fun node => node.constraints.all (fun constraint =>
    match constraint with
    | .operandTypeEquals _ ty => typeReferenceValid graph ty
    | _ => true) = true) = true

def graphWellFormed (graph : CandidateGraph) : Prop :=
  And (And (And (uniqueNodeIdentity graph) (endpointsPresent graph))
    (referencesPresent graph)) (And (typeTableReferencesValid graph)
      (And (nodeTypesValid graph) (constraintTypesValid graph)))

def relationKindsDistinct (left right : Relation) : Prop :=
  Not (left.kind = right.kind)

def primitiveProjection (node : SourceNode) : Primitive := node.primitive

def tokenOnly (opcode : Opcode) : Primitive :=
  match opcode with
  | .constant | .add | .sub | .multiply | .compareLt | .cast | .reduce => .value
  | .load => .read
  | .store => .write
  | .call => .call
  | .branch => .cond
  | .range => .loop
  | .returnOp => .ret
  | .barrier | .after => .flow
  | .tuple | .allocate | .deallocate | .transform => .state

structure GrammarBRecord where
  id : EntityId
  scope : ScopeId
  primitive : Primitive
  opcode : Opcode
  resultType : TypeDesc
  operands : List EntityId
  argument : Argument
  effect : Effect
  constraints : List Constraint
  deriving DecidableEq, Repr

def encodeGrammarB (node : SourceNode) : GrammarBRecord :=
  { id := node.id, scope := node.scope, primitive := node.primitive,
    opcode := node.opcode, resultType := node.resultType, operands := node.operands,
    argument := node.argument, effect := node.effect, constraints := node.constraints }

def decodeGrammarB (record : GrammarBRecord) : SourceNode :=
  { id := record.id, scope := record.scope, primitive := record.primitive,
    opcode := record.opcode, resultType := record.resultType, operands := record.operands,
    argument := record.argument, effect := record.effect, constraints := record.constraints }

structure GrammarBGraph where
  nodes : List GrammarBRecord
  relations : List Relation
  types : List TypeDesc
  deriving DecidableEq, Repr

def encodeGrammarBGraph (graph : CandidateGraph) : GrammarBGraph :=
  { nodes := graph.nodes.map encodeGrammarB,
    relations := graph.relations,
    types := graph.types }

def decodeGrammarBGraph (graph : GrammarBGraph) : CandidateGraph :=
  { nodes := graph.nodes.map decodeGrammarB,
    relations := graph.relations,
    types := graph.types }

inductive CandidatePrimitive where
  | entity | type | relation | structure | operation | constraint | reference
  | lifecycle | sync | transform
  deriving DecidableEq, Repr

structure GrammarCRecord where
  base : GrammarBRecord
  addedTokens : List CandidatePrimitive
  deriving DecidableEq, Repr

def candidateTokens (node : SourceNode) : List CandidatePrimitive :=
  [CandidatePrimitive.entity, CandidatePrimitive.type, CandidatePrimitive.operation] ++
  (if node.operands.isEmpty then [] else [CandidatePrimitive.relation]) ++
  (if node.constraints.isEmpty then [] else [CandidatePrimitive.constraint]) ++
  (match node.effect with
   | .readResource _ | .writeResource _ => [CandidatePrimitive.lifecycle]
   | .atomicResource _ _ | .synchronize _ _ => [CandidatePrimitive.sync]
   | .allocateResource _ | .destroyResource _ => [CandidatePrimitive.lifecycle]
   | .pure => []) ++
  (if node.opcode == .transform then [CandidatePrimitive.transform] else [])

def encodeGrammarC (node : SourceNode) : GrammarCRecord :=
  { base := encodeGrammarB node, addedTokens := candidateTokens node }

def decodeGrammarC (record : GrammarCRecord) : SourceNode := decodeGrammarB record.base

theorem alphabet_size : [Primitive.value, .state, .flow, .read, .write, .cond,
    .loop, .call, .ret, .event, .time, .error].length = 12 := by decide

theorem add_sub_token_collision : tokenOnly .add = tokenOnly .sub := by rfl

theorem token_projection_not_injective :
    Not (Function.Injective tokenOnly) := by
  intro injective
  have equality : Opcode.add = Opcode.sub :=
    injective (a₁ := Opcode.add) (a₂ := Opcode.sub) rfl
  cases equality

theorem signed_unsigned_types_distinct :
    Not (TypeDesc.integer true 32 = TypeDesc.integer false 32) := by decide

theorem scalar_vector_types_distinct :
    Not (TypeDesc.integer true 32 = TypeDesc.vector 4 0) := by decide

theorem data_control_relations_distinct :
    Not (RelationKind.dataDependency = RelationKind.controlSuccessor) := by decide

theorem read_write_effects_distinct (resource : EntityId) :
    Not (Effect.readResource resource = Effect.writeResource resource) := by
  intro equality
  cases equality

theorem barrier_ordering_distinct (resource : EntityId) (order : MemoryOrder) :
    Not (Effect.synchronize resource order = Effect.pure) := by
  intro equality
  cases equality

theorem decodeGrammarB_injective : Function.Injective decodeGrammarB := by
  intro left right equality
  cases left
  cases right
  cases equality
  rfl

theorem grammarB_roundtrip (node : SourceNode) :
    decodeGrammarB (encodeGrammarB node) = node := by cases node <;> rfl

theorem grammarB_injective :
    Function.Injective encodeGrammarB := by
  intro left right equality
  calc
    left = decodeGrammarB (encodeGrammarB left) := (grammarB_roundtrip left).symm
    _ = decodeGrammarB (encodeGrammarB right) := congrArg decodeGrammarB equality
    _ = right := grammarB_roundtrip right

theorem decodeEncodeGrammarBNodes (nodes : List SourceNode) :
    (nodes.map encodeGrammarB).map decodeGrammarB = nodes := by
  induction nodes with
  | nil => rfl
  | cons node rest inductionHypothesis =>
      simp only [List.map_cons]
      rw [grammarB_roundtrip, inductionHypothesis]

theorem grammarB_graph_roundtrip (graph : CandidateGraph) :
    decodeGrammarBGraph (encodeGrammarBGraph graph) = graph := by
  cases graph with
  | mk nodes relations types =>
      simp only [encodeGrammarBGraph, decodeGrammarBGraph]
      rw [decodeEncodeGrammarBNodes]

theorem grammarB_graph_injective :
    Function.Injective encodeGrammarBGraph := by
  intro left right equality
  have decoded := congrArg decodeGrammarBGraph equality
  rw [grammarB_graph_roundtrip, grammarB_graph_roundtrip] at decoded
  exact decoded

theorem grammarB_graph_preserves_relation_list (graph : CandidateGraph) :
    (encodeGrammarBGraph graph).relations = graph.relations := by rfl

theorem grammarB_graph_preserves_type_table (graph : CandidateGraph) :
    (encodeGrammarBGraph graph).types = graph.types := by rfl

theorem grammarC_roundtrip (node : SourceNode) :
    decodeGrammarC (encodeGrammarC node) = node := by rfl

theorem grammarC_preserves_grammarB (node : SourceNode) :
    (encodeGrammarC node).base = encodeGrammarB node := by rfl

theorem extendedTagsDoNotRepairTokenCollision :
    (encodeGrammarC
      { id := { scope := { moduleId := 0, localId := 0 }, serial := 0 },
        scope := { moduleId := 0, localId := 0 }, primitive := .value, opcode := .add,
        resultType := .integer true 32, operands := [], argument := .none,
        effect := .pure, constraints := [] }).addedTokens =
    (encodeGrammarC
      { id := { scope := { moduleId := 0, localId := 0 }, serial := 0 },
        scope := { moduleId := 0, localId := 0 }, primitive := .value, opcode := .sub,
        resultType := .integer true 32, operands := [], argument := .none,
        effect := .pure, constraints := [] }).addedTokens := by rfl

def typed_add_composition_is_type_preserving
    (signed : Bool) (bits : Nat) (positive : bits > 0)
    (left right : Expr (.integer signed bits)) :
    Expr (.integer signed bits) := Expr.add signed bits positive left right

theorem data_dependency_and_control_are_distinct
    (source target : EntityId) :
    Relation.mk .dataDependency source target ≠ Relation.mk .controlSuccessor source target := by
  intro equality
  have kindEquality : RelationKind.dataDependency = RelationKind.controlSuccessor :=
    congrArg Relation.kind equality
  exact data_control_relations_distinct kindEquality

theorem entity_identity_contains_scope
    (leftScope rightScope : ScopeId) (serial : Nat)
    (scopeDiffers : leftScope ≠ rightScope) :
    EntityId.mk leftScope serial ≠ EntityId.mk rightScope serial := by
  intro equality
  injection equality with scopeEquality
  exact scopeDiffers scopeEquality

theorem allocation_and_destruction_are_distinct (resource : EntityId) :
    Effect.allocateResource resource ≠ Effect.destroyResource resource := by
  intro equality
  cases equality

theorem ordered_and_synchronizing_relations_are_distinct :
    RelationKind.orderedAfter ≠ RelationKind.synchronizesWith := by
  decide

#print axioms add_sub_token_collision
#print axioms token_projection_not_injective
#print axioms signed_unsigned_types_distinct
#print axioms scalar_vector_types_distinct
#print axioms data_control_relations_distinct
#print axioms read_write_effects_distinct
#print axioms barrier_ordering_distinct
#print axioms grammarB_roundtrip
#print axioms grammarB_injective
#print axioms decodeEncodeGrammarBNodes
#print axioms grammarB_graph_roundtrip
#print axioms grammarB_graph_injective
#print axioms grammarB_graph_preserves_relation_list
#print axioms grammarB_graph_preserves_type_table
#print axioms grammarC_roundtrip
#print axioms extendedTagsDoNotRepairTokenCollision
#print axioms typed_add_composition_is_type_preserving
#print axioms data_dependency_and_control_are_distinct
#print axioms entity_identity_contains_scope
#print axioms allocation_and_destruction_are_distinct
#print axioms ordered_and_synchronizing_relations_are_distinct

end ObsidiaIRResearch
