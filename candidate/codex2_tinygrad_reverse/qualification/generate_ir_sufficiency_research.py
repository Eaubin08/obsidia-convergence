"""Generate bounded expressivity matrices from the pinned native catalog."""
from __future__ import annotations
import hashlib, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
matrix = json.loads((ROOT / "matrices/tinygrad_ops_0_14_0.json").read_text(encoding="utf-8"))
ops = matrix["operations"]
alphabet = matrix["ir_alphabet"]
assert len(ops) == matrix["operation_count"] == 79
assert set(alphabet) == {"VALUE","STATE","READ","WRITE","FLOW","COND","LOOP","CALL","RETURN","EVENT","TIME","ERROR"}

notes = {
 "BUFFER":"Resource/buffer descriptor; identity, allocation and lifetime semantics are not equivalent to STATE without a typed resource contract.",
 "ALLOC":"Allocation-like native operation; resource creation, ownership and deallocation contract unresolved.",
 "SPECIAL":"Backend/special value; meaning is target- and context-dependent.",
 "SINK":"Graph/container boundary; not an operation result by itself.",
 "AFTER":"Ordering/dependency marker; must not be collapsed into data flow or causality.",
 "STACK":"Tuple/aggregate construction or extraction family; representable only if STRUCTURE/arity/field relations are retained.",
 "BARRIER":"Synchronization operation; FLOW alone may erase synchronization scope and memory-order semantics.",
 "REDUCE":"Reduction computation; operator, axes, identity and shape constraints are required.",
 "WMMA":"Matrix-multiply-accumulate target operation; tile, layout, dtype and target constraints are required.",
 "COPY":"Copy/movement operation; READ+WRITE composition is a candidate, but overlap/ordering/effects need a contract.",
 "END":"Region/scope terminator; grammatical/control role is not established by a token name.",
 "ENDIF":"Conditional-region marker; pairing and region ownership are needed.",
 "RETURN":"Tinygrad 0.14.0 Ops registry has no RETURN member; historical IR RETURN remains intact. Do not invent a Tinygrad mapping.",
}
family = {
 "ENTITY":"BUFFER,PARAM,PROGRAM,FUNCTION,SINK,SOURCE",
 "TYPE":"CAST,BITCAST,CONST,PARAM,LOAD,STORE,INDEX,GETADDR",
 "RELATION":"AFTER,ALLREDUCE,BARRIER,CONTIGUOUS_BACKWARD,END,ENDIF",
 "STRUCTURE":"STACK,TUPLE,GETTUPLE,FUNCTION,PROGRAM,SINK,LINEAR,GROUP",
 "OPERATION":"ALU,CAST,BITCAST,REDUCE,WMMA,COPY,LOAD,STORE",
 "CONSTRAINT":"RANGE,SPECIAL,INDEX,SHRINK,PAD,PERMUTE,RESHAPE",
 "REFERENCE":"PARAM,GETADDR,INDEX,BUFFER",
 "LIFECYCLE":"ALLOC,BUFFER,CONTIGUOUS,CONTIGUOUS_BACKWARD,DETACH",
 "SYNC":"AFTER,BARRIER,ALLREDUCE",
 "TRANSFORM":"REWRITE_ERROR,CONTIGUOUS,CONTIGUOUS_BACKWARD,EXPAND,RESHAPE,PERMUTE,SHRINK,PAD",
}
family_sets = {k:set(v.split(",")) for k,v in family.items()}
native_source=ROOT/"references/tinygrad/uop_init_0_14_0.py"
source_text=native_source.read_text(encoding="utf-8")
source_lines=source_text.splitlines()
source_sha=hashlib.sha256(native_source.read_bytes()).hexdigest()
source_locations={}
for line_no,line in enumerate(source_lines,1):
    for op_name in re.findall(r"\b([A-Z][A-Z0-9_]*)\s*=\s*auto\(\)",line):
        source_locations.setdefault(op_name,line_no)
def native_context(name):
    line_no=source_locations.get(name)
    if line_no is None: return {"line":None,"section":None,"comment":None}
    section=None
    for prior in reversed(source_lines[:line_no-1]):
        match=re.match(r"\s*#\s*\*\*\s*\d+\s*--\s*(.*?)\s*\*\*",prior)
        if match: section=match.group(1); break
    comments=[]
    for prior in reversed(source_lines[:line_no-1]):
        stripped=prior.strip()
        if not stripped:
            if comments: break
            continue
        if not stripped.startswith("#"): break
        if "**" in stripped: break
        comments.append(stripped[1:].strip())
    return {"line":line_no,"section":section,"comment":" ".join(reversed(comments)) or None}
records=[]
for op in ops:
    name=op["native_op"]
    records.append({
      "family":"Tinygrad 0.14.0 Ops",
      "native_structure":name,
      "native_families":op.get("native_families",[]),
      "native_source":{"path":"references/tinygrad/uop_init_0_14_0.py","sha256":source_sha,**native_context(name)},
      "contract":"Pinned Tinygrad 0.14.0 Ops registry membership plus GroupOp family tags and nearby source comment; opcode semantics remain governed by native implementation, args, dtype and context.",
      "current_representation":{"primitive":op.get("candidate_ir_primitive"),"status":"CANDIDATE_ONLY" if op.get("candidate_ir_primitive") else "UNMAPPED"},
      "composition_candidates":[k for k,s in family_sets.items() if name in s],
      "information_preserved":["native opcode", "source dependency indices", "dtype/shape/argument only where export contract provides them"],
      "information_at_risk":["native argument details if redacted", "dtype/shape constraints if omitted", "effect/synchronization semantics without an explicit contract"],
      "reverse":"Bounded native reconstruction only for supported descriptor families; no behavioral equivalence implied.",
      "counterexample_or_limit":notes.get(name,"A candidate primitive label alone erases native operation identity; preserve opcode, types, arguments, operand roles and provenance in a typed schema."),
      "classification":{"A_adapter":"NOT_FULLY_QUALIFIED","B_native_information":"INSPECTED_FROM_PINNED_CATALOG_ONLY","C_schema":"CANDIDATE_GAP_POSSIBLE","D_grammar":"OPEN","E_composition":"CANDIDATE_RULES_ONLY","F_type_system":"NEEDS_TYPED_DESCRIPTOR","G_relation_model":"NEEDS_TYPED_RELATIONS","H_intrinsic_loss":"PROFILE_DEPENDENT","I_alphabet":"UNRESOLVED","J_fidelity_contract":"NOT_UNIVERSALLY_DEFINED"},
      "candidate_extension":None,
      "evidence":{"catalog_status":matrix.get("catalog_status"),"operation_catalogue_status":"AVAILABLE_REGISTRY_READ_ONLY","profile_status":"CATALOGUED_NOT_INDIVIDUALLY_QUALIFIED"},
      "qualification":"CATALOGUED; not a per-operation semantic or roundtrip qualification"
    })

def write(name,obj):
 (ROOT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")

write("IR_EXPRESSIVITY_MATRIX.json",{
 "schema":"OBSIDIA_IR_EXPRESSIVITY_RESEARCH_CANDIDATE_V1","alphabet_status":"HISTORICAL_ALPHABET_PRESERVED; no promotion or grammar change",
 "historical_alphabet":alphabet,"corpus":{"family":"Tinygrad","version":"0.14.0","catalogued_operations":79,"catalog_sha256":matrix.get("catalog_sha256"),"native_ops_source":{"path":"references/tinygrad/uop_init_0_14_0.py","sha256":source_sha},"individually_semantically_qualified":0,"catalog_membership_is_not_semantic_qualification":True},"structures":records,
 "bounded_observation":"Primitive-only VALUE projection collapses operations and type/shape distinctions. An enriched candidate record can preserve tested fields, but sufficiency of the historical IR schema/grammar remains unproved.",
 "scope_limit":"Finite catalog, fixtures, and candidate payloads; no universal sufficiency claim."})

gaps=[]
for op in records:
 if op["current_representation"]["status"]=="UNMAPPED" or op["native_structure"] in notes:
  gaps.append({"native_structure":op["native_structure"],"issue":op["counterexample_or_limit"],"classification":op["classification"],"alphabet_insufficiency_established":False,"next_evidence":"Inspect native operation contract, all operands/args/types/effects, then test representation and reverse under explicit fidelity profile."})
write("IR_STRUCTURAL_GAPS.json",{"schema":"OBSIDIA_IR_STRUCTURAL_GAPS_CANDIDATE_V1","count":len(gaps),"gaps":gaps})

candidates=[
 {"concept":"TYPE","initial_status":"STRUCTURED_TYPE_SYSTEM_CANDIDATE","hypothesis":"Keep as typed schema/attribute unless a cross-family counterexample proves token-level primitive is needed.","tested_distinction":"signed vs unsigned; scalar vs vector shape", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"RELATION","initial_status":"RELATION_SCHEMA_CANDIDATE","hypothesis":"Typed edge kinds may distinguish data, control, containment, reference, ordering and synchronization without a new operation token.","tested_distinction":"data dependency vs control successor", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"ENTITY","initial_status":"IDENTITY_AND_SCOPE_SCHEMA_CANDIDATE","hypothesis":"Stable scoped identities may be attributes/relations; VALUE/STATE labels alone do not retain identity.","tested_distinction":"two equal-valued but distinct resources", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"STRUCTURE","initial_status":"GRAMMAR_OR_COMPOSITION_CANDIDATE","hypothesis":"Tuple/region/function structure may be represented by grammar and typed containment relations.","tested_distinction":"tuple arity/order vs flat value list", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"CONSTRAINT","initial_status":"TYPED_CONSTRAINT_CANDIDATE","hypothesis":"Shape, range, alignment, alias and target constraints need explicit representation; token need not be primitive.","tested_distinction":"same opcode under distinct shape/target preconditions", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"REFERENCE","initial_status":"IDENTITY_RELATION_CANDIDATE","hypothesis":"References/aliases require scoped target identity and may be represented relationally.","tested_distinction":"same payload referencing different definitions", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"LIFECYCLE","initial_status":"OPERATION_COMPOSITION_CANDIDATE","hypothesis":"Creation, mutation and destruction may compose from operations and state transitions if identity and ownership are modeled.","tested_distinction":"allocation vs existing buffer", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"SYNC","initial_status":"ORDERING_CONTRACT_CANDIDATE","hypothesis":"Barriers and memory order need typed scope/order relations; FLOW alone may be too coarse.","tested_distinction":"ordered dependency vs synchronization barrier", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"TRANSFORM","initial_status":"META_RELATION_CANDIDATE","hypothesis":"Program representation transformation may be a relation between graph versions with provenance/loss mapping, distinct from an in-program operation.","tested_distinction":"source graph to rewritten graph vs runtime operation", "irreducibility":"NOT_ESTABLISHED"},
 {"concept":"OPERATION","initial_status":"GRAMMAR_AND_OPERATOR_ATTRIBUTE_CANDIDATE","hypothesis":"Opcode identity and typed operands can parameterize VALUE/READ/WRITE/etc; primitive token set need not enumerate opcodes.","tested_distinction":"ADD vs SUB", "irreducibility":"NOT_ESTABLISHED"},
]
write("IR_MINIMAL_PRIMITIVES_CANDIDATES.json",{"schema":"OBSIDIA_IR_MINIMAL_PRIMITIVES_RESEARCH_CANDIDATE_V1","status":"RESEARCH_ONLY_NO_CANONICAL_CHANGE","candidates":candidates,"criterion":"Minimality is relative to an explicit representation grammar, typing rules, composition operators and fidelity contract; none is fully fixed here."})

rules=[
 ("DATA_DEPENDENCY","producer value to consumer operand; not causality"),
 ("CONTROL_SUCCESSOR","basic block/branch successor; not data flow"),
 ("CONTAINS","scoped structure containment with order/field key"),
 ("REFERENCES","symbol or object identity reference in declared scope"),
 ("READ_EFFECT","operation reads resource under address-space/alias contract"),
 ("WRITE_EFFECT","operation writes resource under memory/effect contract"),
 ("ORDERED_AFTER","ordering relation without inferring synchronization"),
 ("SYNCHRONIZES_WITH","only when native memory model supplies proof/contract"),
 ("TRANSFORMS_VERSION","source graph version to target graph version with rule/provenance/loss map"),
]
write("IR_COMPOSITION_RULES_CANDIDATES.json",{"schema":"OBSIDIA_IR_COMPOSITION_RULES_CANDIDATE_V1","status":"CANDIDATE_NOT_CANONICAL","rules":[{"relation_kind":k,"rule":v,"proof_status":"UNPROVED_GENERAL_RULE"} for k,v in rules]})

counterexamples=[
 ("ADD_vs_SUB","VALUE","native opcode erased","retain operator descriptor or distinction fails"),
 ("CONST_signed_vs_unsigned","VALUE","dtype erased","retain full dtype identity/width/format"),
 ("scalar_vs_vector","VALUE","shape erased","retain shape and broadcast constraints"),
 ("data_edge_vs_control_edge","FLOW","edge role erased","typed relation labels required"),
 ("PURE_ADD_vs_MEMORY_EFFECT","VALUE","effect contract erased","preserve effect/alias/address-space contract"),
 ("distinct_buffer_identity_same_shape","STATE","entity identity erased","preserve scoped object identity and alias relation"),
 ("BARRIER_vs_AFTER","FLOW","ordering and synchronization collapsed","retain native sync scope and memory order"),
 ("REDUCE_vs_elementwise","VALUE","axes/reduction semantics erased","preserve operator, axes, identity and shape"),
]
write("IR_REVERSE_COUNTEREXAMPLES.json",{"schema":"OBSIDIA_IR_REVERSE_COUNTEREXAMPLES_V1","cases":[{"pair":a,"shared_primitive":b,"loss_if_projected_to_token_only":c,"candidate_recovery":d,"classification":"SCHEMA_OR_PAYLOAD_GAP_CANDIDATE; alphabet insufficiency not established"} for a,b,c,d in counterexamples]})

types={"tinygrad_public_scalar_dtypes":20,"families":{"signed_integer":"DType descriptor name/bitsize/fmt/priority; exact 0.14.0 catalogue", "unsigned_integer":"same", "floating":"same", "boolean":"same", "vector":"UOp shape/argument context rather than a separate public scalar DType", "tensor":"shape plus operation graph; no universal tensor DType claim", "pointer":"no general PtrDType in the pinned public catalogue; address-like ops/ParamArg/AddrSpace carry partial data", "address_space":"native AddrSpace descriptor where present", "generic":"only where native API exposes it", "composite":"tuple/group ops; must preserve arity/order", "function":"FUNCTION/CALL structures; signatures and control context need a contract", "interface":"not a Tinygrad scalar DType concept", "opaque":"SPECIAL/backend target-dependent"},"required_distinctions":["signedness","bit width","float format","vector shape","address space","alias/reference identity","target constraints","nullable/opaque status when present"],"finding":"TYPE is presently better modeled as a typed descriptor system than as a new primitive token; sufficiency remains open for families without full descriptors."}
write("IR_NATIVE_TYPE_RESEARCH.json",{"schema":"OBSIDIA_IR_NATIVE_TYPE_RESEARCH_V1",**types})

relations={"candidate_kinds":["DATA_DEPENDENCY","CONTROL_SUCCESSOR","CONTAINS","REFERENCES","ALIAS_OF","EQUIVALENT_TO","ORDERED_AFTER","SYNCHRONIZES_WITH","CAUSALITY_PROVEN","TRANSFORMS_VERSION"],"tinygrad":"UOp source edges establish operand dependency in the graph; they do not prove execution, control or causality.","llvm_mlir":"SSA use-def, CFG successors, region/block containment and memory/sync effects are distinct native relations.","roslyn_typescript":"AST containment and symbol/reference/type relations are distinct from CFG control flow.","candidate_gap":"A single untyped FLOW relation would collapse relation semantics; a typed relation model may resolve this without alphabet expansion.","causality_default":"UNKNOWN_UNLESS_NATIVE_EVIDENCE"}
write("IR_RELATION_MODEL_RESEARCH.json",{"schema":"OBSIDIA_IR_RELATION_MODEL_RESEARCH_V1",**relations})

obligations=[
 {"property":"alphabet_preservation","kind":"invariant","obligation":"the research module's historical alphabet constant remains exactly the twelve historical names; mapper conformance is not covered by this test","status":"ALPHABET_CONSTANT_TESTED; MAPPER_CONFORMANCE_OPEN"},
 {"property":"native_identity_preservation","kind":"formal_or_runtime","obligation":"distinct native operations/objects remain distinguishable under the declared fidelity profile","status":"COUNTEREXAMPLE_FOUND_FOR_TOKEN_ONLY"},
 {"property":"type_preservation","kind":"typed_roundtrip","obligation":"dtype, width, signedness, shape, addrspace, constraints survive export/import","status":"PARTIAL_PROFILE_TESTS"},
 {"property":"relation_preservation","kind":"graph_roundtrip","obligation":"data/control/containment/reference/sync edges survive without conflation","status":"OPEN"},
 {"property":"composition","kind":"formal","obligation":"composed adapters satisfy stated preconditions and expose accumulated losses","status":"OPEN"},
 {"property":"reverse_uniqueness","kind":"formal","obligation":"reverse is single-valued only when retained information makes the source unique","status":"OPEN"},
 {"property":"minimality","kind":"formal","obligation":"prove no smaller alphabet under fixed grammar/types/relations/fidelity contract","status":"NOT_WELL_FORMED_UNTIL_SYSTEM_FIXED"},
 {"property":"universal_sufficiency","kind":"formal","obligation":"cover all industrial structures/programs","status":"NOT_CLAIMED; finite corpus cannot establish this"},
]
write("IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json",{"schema":"OBSIDIA_IR_SUFFICIENCY_FORMAL_OBLIGATIONS_V1","scope":"bounded research; no canonical changes","obligations":obligations})

report=f'''# Recherche de suffisance de l'IR — Codex 2\n\n## Portée et résultat\n\nRecherche candidate isolée sur l'alphabet historique de douze primitives. Aucun nouvel alphabet ni grammaire canonique n'est adopté. Le registre Tinygrad 0.14.0 contient 79 opérations; leur présence dans le registre n'est pas une qualification sémantique individuelle.\n\nLe corpus met en évidence des collisions concrètes si l'on ne conserve que le jeton IR : ADD/SUB, entier signé/non signé, scalaire/vecteur, dépendance de données/successeur de contrôle, et opération pure/effet mémoire. Ces résultats montrent que le jeton seul est insuffisant pour la fidélité des distinctions testées. Ils ne démontrent pas que l'alphabet est fondamentalement insuffisant : des attributs typés, des relations, une grammaire et des règles de composition peuvent porter l'information sans ajouter de primitive. Le contrat historique complet de ces payloads n'est pas établi par le graphe candidat UOp.\n\n## Matrice Tinygrad\n\n`IR_EXPRESSIVITY_MATRIX.json` contient les 79 opérations du catalogue, les familles natives publiées, le candidat actuel, les pertes et les classifications A-J. Les opérations non mappées restent explicitement non mappées. RETURN est une primitive historique IR mais n'est pas une opération du registre Tinygrad 0.14.0. Les anciens noms DIV/TRUNCDIV/MOD/TRUNCMOD de la matrice antérieure sont absents de ce registre et ne sont pas maintenus comme opérations Tinygrad.\n\nLes cas BUFFER, ALLOC, SPECIAL, SINK, AFTER, STACK, BARRIER, REDUCE, WMMA, COPY, END et ENDIF ont chacun des limites explicites. Une composition possible (par exemple READ+WRITE pour COPY) n'est pas une équivalence démontrée.\n\n## Types, relations et transformation\n\nLe DType scalaire public ne couvre pas à lui seul formes vectorielles, buffers, références, types composites, signatures de fonction et contraintes de cible. Les descripteurs du graphe peuvent garder une partie de ces informations selon profil, mais une valeur expurgée n'est pas inversible. Une dépendance UOp n'est ni un successeur de contrôle ni une causalité. LLVM/MLIR et les analyseurs de haut niveau disposent de catégories relationnelles distinctes qu'il faut conserver.\n\nLes transformations de graphes doivent relier des versions de graphe avec provenance, règles attestées et pertes. Elles ne sont pas à confondre avec une opération exécutée dans le programme.\n\n## État de preuve\n\nLes tests sont des contre-exemples finis sur les distinctions déclarées. Les obligations formelles identifient les propriétés restant ouvertes. Aucun théorème de suffisance universelle, d'irréductibilité des candidats, ni d'équivalence comportementale n'est revendiqué. La question de minimalité demeure indéfinie tant que la grammaire, le système de types, les relations et le contrat de fidélité ne sont pas fixés.\n\n## KX108\n\nLa recherche de suffisance IR est distincte de Kernel Language. Les paquets de contexte consultatifs, les stubs dry-run et les candidats P0/PRE ne constituent pas une consommation intrinsèque générale par KX108 mère. Aucun langage d'action n'est inventé ou modifié dans ce chantier.\n'''
report += f"\n\nAuthentic Tinygrad 0.14.0 source: `references/tinygrad/uop_init_0_14_0.py`, copied from the supplied MIT wheel, SHA-256 `{source_sha}`. All 79 registry entries link to this source in the matrix.\n"
(ROOT/"IR_SUFFICIENCY_RESEARCH_REPORT.md").write_text(report,encoding="utf-8")

# Keep the prior correspondence matrix synchronized with the authentic 0.14.0 Ops registry.
write("matrices/ir_correspondence.json",{
 "schema":"OBSIDIA_CODEX2_IR_CORRESPONDENCE_CANDIDATE_V2","historical_alphabet":alphabet,
 "catalog":{"version":"Tinygrad 0.14.0","operation_count":79,"individual_semantic_qualification":False},
 "correspondences":[{"tinygrad_ops":[x["native_op"] for x in ops if x.get("candidate_ir_primitive")==p],"ir":p,"status":"CANDIDATE_ONLY","why":"Primitive projection is lossy without native opcode, dtype, args, operands, relations, effects and provenance."} for p in alphabet if any(x.get("candidate_ir_primitive")==p for x in ops)],
 "unmapped_ops":[x["native_op"] for x in ops if not x.get("candidate_ir_primitive")],
 "historical_return":"IR RETURN is preserved; no Tinygrad 0.14.0 Ops member named RETURN exists.",
 "relation_model":{"uop_source_edges":"DATA_DEPENDENCY_CANDIDATE","causal":False,"control":"NOT_INFERRED_FROM_DATA_EDGES"},
 "kernel_language":"NO_MAPPING_ESTABLISHED"})
print(f"Generated sufficiency research for {len(ops)} Tinygrad operations; {len(gaps)} unmapped/structural gap records.")
