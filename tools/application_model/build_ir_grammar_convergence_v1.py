from __future__ import annotations
import hashlib, json, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215'
C1 = ROOT / 'P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_20261215'
C2 = Path(r'C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_IR_SUFFICIENCY_INDUSTRIAL_REVERSE_CONVERGENCE_20261215.zip')
C2_HASH = '92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0'

def read_json(path): return json.loads(path.read_text(encoding='utf-8'))
def write_json(name, data):
    (OUT/name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf-8')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def c2_json(z, name): return json.loads(z.read('codex2_tinygrad_reverse/'+name))

with zipfile.ZipFile(C2) as z:
    c1_cases = read_json(C1/'IR_REVERSE_COUNTEREXAMPLES.json')['cases']
    c2_cases = c2_json(z, 'IR_REVERSE_COUNTEREXAMPLES.json')['cases']
    c2_matrix = c2_json(z, 'IR_EXPRESSIVITY_MATRIX.json')
    c2_types = c2_json(z, 'IR_NATIVE_TYPE_RESEARCH.json')
    c2_relations = c2_json(z, 'IR_RELATION_MODEL_RESEARCH.json')
    c2_obligations = c2_json(z, 'IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json')

# Concepts that appear in both independent studies, plus the material divergence.
concepts = [
 {'concept':'ENTITY','codex1':'Object/interface identity, lifecycle, scoped metadata','codex2':'Distinct buffer identity and object identity in UOps','convergence':'Identity is not carried by VALUE/STATE token alone; scoped identity/reference metadata candidate','divergence':'Codex1 models application objects/contracts; Codex2 models buffers and UOp identities','status':'SHARED_SCHEMA_OR_GRAMMAR_NEED'},
 {'concept':'TYPE','codex1':'COM, WinRT, GObject, D-Bus and OpenAPI native types/signatures','codex2':'Tinygrad dtype, signedness, bitsize, shape, address space','convergence':'Typed descriptors and constraints are a candidate complement to the 12 tokens','divergence':'Application nullability/cardinality/interface contracts vs tensor/codegen shapes and address spaces','status':'SHARED_TYPED_DESCRIPTOR_CANDIDATE'},
 {'concept':'RELATION','codex1':'Containment, declarations, parameter/result, call/return/signal/state links','codex2':'Data dependency, CFG/control, alias, order, sync, transform-version','convergence':'One untyped FLOW would collapse materially different relation classes','divergence':'App containment and protocol correlation are not equivalent to compiler dependency or control edges','status':'SHARED_TYPED_RELATION_CANDIDATE'},
 {'concept':'STRUCTURE','codex1':'Nested interface/object/document/accessibility trees','codex2':'Tensor shapes, composite operations, regions and blocks','convergence':'Recursive typed terms plus containment and scoped identifiers candidate','divergence':'Application object models versus compiler IR regions/SSA structures','status':'SHARED_GRAMMAR_CANDIDATE'},
 {'concept':'OPERATION','codex1':'Read/write, invocation, return/error, lifecycle and document transforms','codex2':'Native operator grammar incl ADD/SUB/reduction/elementwise and effects','convergence':'Operation identity, arguments, result type, effects and phase need representation','divergence':'Codex1 initial model composes historical CALL/READ/WRITE/RETURN/ERROR; Codex2 models operators as typed terms','status':'OPEN_CONVERGENCE_REQUIRED'},
 {'concept':'CONSTRAINT','codex1':'Signature constraints, optionality, protocol directions, OpenAPI bounds','codex2':'Dtype/shape/address-space/target constraints','convergence':'Constraint kind, subject, bounds, phase and native contract ref candidate','divergence':'Execution preconditions vs declarative type/schema constraints','status':'SHARED_CANDIDATE_NOT_CANONICAL'},
 {'concept':'REFERENCE','codex1':'COM interface references, object alias vs copied structure','codex2':'Buffer identity and alias/reference relation','convergence':'Reference and equality-by-value must remain distinct','divergence':'COM identity/lifetime vs compiler address-space and alias analysis','status':'SHARED_CANDIDATE'},
 {'concept':'LIFECYCLE','codex1':'Object creation/destruction vs update vs not-observed','codex2':'Allocation/free/ownership related UOps and effects','convergence':'Lifecycle event + scoped identity + completeness/epistemic status','divergence':'Runtime object lifecycle vs operation catalog entries and allocation UOps','status':'SHARED_BOUNDED_PROFILE_REQUIRED'},
 {'concept':'SYNC','codex1':'Async methods, signals, response correlation and capture windows','codex2':'Barrier vs ordered-after; synchronization relation','convergence':'Completion relation, sync relation and mere order must be distinct','divergence':'Application async completion vs low-level barrier/memory synchronization','status':'SHARED_RELATION_AND_OPERATION_RULES_OPEN'},
 {'concept':'TRANSFORM','codex1':'Document/API representation transformations and reconstruction fidelity','codex2':'UOp rewrites and transformation-version relations','convergence':'Transformation descriptor, preconditions, output, losses and reverse class candidate','divergence':'Cross-format structural rewrite vs compiler operation rewrite','status':'SHARED_WITH_DOMAIN_PROFILES'},
]
write_json('IR_CROSS_CODEX_CONVERGENCE_MATRIX.json', {
 'schema':'P1_IR_CROSS_CODEX_CONVERGENCE_MATRIX_CANDIDATE_V1','codex1_reference_pack_sha256':'2e95e7459b1f1f2141543698b84c70221463fdea9bf927ffbd7cc9527c197e3c','codex2_reference_pack_sha256':C2_HASH,
 'codex2_inspected_read_only':True,'codex2_sources_integrated':False,'concepts':concepts,
 'summary':{'shared_concepts':10,'major_divergence':'OPERATION: compositional CALL/READ/WRITE/RETURN/ERROR vs typed operator terms','canonical_extension_approved':False}})

# Deduplicate by semantic family while retaining every source pair as a variant.
groups = [
 ('CEG-01','identity_and_alias_copy',[('CODEX1','CE-01'),('CODEX1','CE-11'),('CODEX2','distinct_buffer_identity_same_shape')], 'Scoped identity, reference/alias relation, and value equality are distinct.'),
 ('CEG-02','type_identity',[('CODEX1','CE-07'),('CODEX2','CONST_signed_vs_unsigned')], 'A scalar VALUE token does not preserve type identity or signedness.'),
]
used1={'CE-01','CE-11','CE-07'}; used2={'distinct_buffer_identity_same_shape','CONST_signed_vs_unsigned'}
for i,c in enumerate(c1_cases,1):
    if c['id'] not in used1:
        groups.append((f'CEG-{len(groups)+1:02d}',c['distinction'].replace(' ','_'), [('CODEX1',c['id'])], c['distinction']+'; '+c['preserving_structure']+'.'))
for c in c2_cases:
    if c.get('pair') not in used2:
        groups.append((f'CEG-{len(groups)+1:02d}',c['pair'], [('CODEX2',c['pair'])], c['pair']+'; '+c.get('candidate_recovery','')))
allvars=[]
for source, cases in [('CODEX1',c1_cases),('CODEX2',c2_cases)]:
    for c in cases: allvars.append((source, c.get('id',c.get('pair'))))
covered={v for _,_,vs,_ in groups for v in vs}
assert len(c1_cases)+len(c2_cases)==26, (len(c1_cases),len(c2_cases))
assert covered==set(allvars), (covered,set(allvars)-covered)
write_json('IR_DEDUPLICATED_COUNTEREXAMPLES.json', {
 'schema':'P1_IR_DEDUPLICATED_COUNTEREXAMPLES_CANDIDATE_V1','raw_case_variants':26,'deduplicated_concept_groups':len(groups),
 'source_packs':{'codex1_sha256':'2e95e7459b1f1f2141543698b84c70221463fdea9bf927ffbd7cc9527c197e3c','codex2_sha256':C2_HASH},
 'deduplication_rule':'group only same structural distinction; preserve all source IDs and exact source pairs as variants; no case is deleted',
 'cases':[{'group_id':g,'concept':n,'source_variants':[{'corpus':s,'source_id':i} for s,i in vs], 'distinction':d,
           'model_a_status':'NOT_YET_REPRODUCED_AGAINST_COMPLETE_HISTORICAL_GRAMMAR',
           'model_b_status':'CANDIDATE_GRAMMAR_HAS_FIELDS_OR_PRODUCTIONS_FOR_TESTING',
           'model_c_status':'NOT_WELL_DEFINED_ENOUGH_FOR_FAIR_VALIDATION',
           'runtime_or_universal_claim':False} for g,n,vs,d in groups]})

write_json('IR_CANDIDATE_GRAMMAR.json', {
 'schema':'P1_IR_TYPED_GRAMMAR_CANDIDATE_V1','status':'ISOLATED_CANDIDATE_NOT_HISTORICAL_CANON',
 'historical_alphabet':['VALUE','STATE','READ','WRITE','FLOW','COND','LOOP','CALL','RETURN','EVENT','TIME','ERROR'],
 'term_sorts':['ENTITY','STRUCTURE','TYPE','VALUE','STATE','OPERATION','EVENT','EXPRESSION','RESOURCE'],
 'productions':{'term':'ScopedIdentity × historical primitive × sort × epistemic phase × provenance × optional TypeExpr × optional Operator × typed attributes',
  'type_expr':'kind, native name, recursive arguments, dimensions, unit, nullability, cardinality bounds',
  'operator':'candidate operator kind, native name, ordered typed arguments, result type, preconditions, effects, target/completion references',
  'relation':'qualified source and target identities, typed relation kind, epistemic phase, evidence refs, fidelity scope',
  'constraint':'kind, scoped subject, bounds, unit, native contract reference',
  'atom':'STRING | INTEGER | BOOLEAN | NULL | DECIMAL'},
 'candidate_operator_kinds':['ARITHMETIC_BINARY','ARITHMETIC_UNARY','PROPERTY_READ','PROPERTY_WRITE','CONVERSION','ALLOCATION','DESTRUCTION','TRANSFER','METHOD_DECLARATION','METHOD_INVOCATION','ASYNC_START','ASYNC_COMPLETION','DOCUMENT_TRANSFORM','REDUCTION','SYNCHRONIZATION','CUSTOM_NATIVE'],
 'formation_rules':['qualified identity is percent-escaped scope::percent-escaped local_id; repeated local names in different scopes are legal','operator operands and relation endpoints resolve only by qualified identity','arithmetic binary operands share a complete candidate TypeExpr','relation endpoints satisfy relation-specific domain/range sorts','declaration, availability, invocation, observation and execution remain different Epistemic values','CAUSES requires observed relation plus evidence references; EQUIVALENT_TO requires a stated fidelity scope','operand graph cycles require an explicit LOOP representation; a Python object cycle is rejected','native trees are decomposed into record/array/scalar terms, member keys/indices and CONTAINS relations; no opaque whole-tree payload'],
 'composition':'candidate signatures compose only when left output type equals right input type; losses and native preconditions must be propagated by a future adapter binding',
 'execution':'none; CALL/WRITE terms are descriptions, not instructions',
 'limitations':['candidate operator vocabulary is not canonical','primitive-sort mapping and loss profiles need cross-family contracts','generic native-tree binding preserves JSON-compatible structure, not hidden runtime behavior','not every COM/WinRT/AT-SPI/ETW field has an adapter mapping yet']})

write_json('IR_TYPE_SYSTEM_CANDIDATE.json', {
 'schema':'P1_IR_TYPE_SYSTEM_CANDIDATE_V1','status':'CANDIDATE_NOT_CANONICAL',
 'type_kinds':['SCALAR','NAMED','OPAQUE','POINTER','REFERENCE','VECTOR','TUPLE','UNION','COLLECTION','FUNCTION'],
 'fields':['kind','name','recursive_args','dimensions','unit','nullable','cardinality_min','cardinality_max'],
 'compatibility_rules':['exact structural equality is the default compatibility relation','pointer/reference/vector/collection require one type argument','tuple/union require at least one member','dimensions are positive integers or unknown','cardinality bounds are nonnegative and min<=max','units remain explicit and block implicit cross-unit equality','native signatures must retain signedness/width/format/address space in the name or typed arguments'],
 'industrial_fields':{'COM':['VARTYPE/alias','pointer/reference','direction','optional','retval','calling convention'],'WinRT':['metadata signature','generic arguments','collection','async interfaces','nullability/attributes when exposed'],'GObjectGI':['GI type tag','pointer','array length/fixed size','direction','transfer/nullable when exposed'],'D-Bus':['signature tree','direction','property access'],'OpenAPI':['schema/ref','union/optional/nullable','bounds/cardinality/format']},
 'open_gaps':['function type syntax and calling convention not completely modeled','COM SAFEARRAY/VARIANT details need native profile mapping','WinRT projected async completion and generic interface profiles','GI transfer ownership and callback scope profiles','unit conversion compatibility is not defined','unknown/opaque native types need roundtrip contracts']})

write_json('IR_RELATION_ALGEBRA_CANDIDATE.json', {
 'schema':'P1_IR_RELATION_ALGEBRA_CANDIDATE_V1','status':'CANDIDATE_NOT_HISTORICAL_CANON',
 'relations':[
  {'kind':'CONTAINS','domain':['ENTITY','STRUCTURE','TYPE'],'range':['ENTITY','STRUCTURE','TYPE','VALUE','STATE','OPERATION','EVENT','EXPRESSION','RESOURCE'],'symmetric':False,'transitive_candidate':True},
  {'kind':'HAS_MEMBER','domain':['ENTITY','STRUCTURE','TYPE'],'range':['ENTITY','STRUCTURE','TYPE','OPERATION','EVENT'],'symmetric':False},
  {'kind':'INHERITS','domain':['TYPE','ENTITY'],'range':['TYPE','ENTITY'],'symmetric':False,'acyclic_candidate':True},
  {'kind':'IMPLEMENTS','domain':['TYPE','ENTITY'],'range':['TYPE','ENTITY'],'symmetric':False},
  {'kind':'REFERENCES','domain':['ANY'],'range':['ANY'],'symmetric':False},
  {'kind':'ALIAS_OF','domain':['ANY'],'range':['ANY'],'symmetric_candidate':True,'requires_identity_contract':True},
  {'kind':'HAS_TYPE','domain':['ANY'],'range':['TYPE'],'symmetric':False},
  {'kind':'DATA_DEPENDENCY','domain':['OPERATION','VALUE','EXPRESSION'],'range':['OPERATION','VALUE','EXPRESSION'],'symmetric':False},
  {'kind':'CONTROL_SUCCESSOR','domain':['OPERATION','EVENT','STATE'],'range':['OPERATION','EVENT','STATE'],'symmetric':False},
  {'kind':'CONTROL_DEPENDENCY','domain':['OPERATION','EXPRESSION'],'range':['OPERATION','EXPRESSION'],'symmetric':False},
  {'kind':'ORDERED_AFTER','domain':['OPERATION','EVENT'],'range':['OPERATION','EVENT'],'symmetric':False,'causality':'NOT_IMPLIED'},
  {'kind':'CORRELATES_WITH','domain':['ANY'],'range':['ANY'],'symmetric_candidate':True,'causality':'NOT_IMPLIED'},
  {'kind':'SYNCHRONIZES_WITH','domain':['OPERATION','EVENT','STATE'],'range':['OPERATION','EVENT','STATE'],'symmetric_candidate':True},
  {'kind':'CAUSES','domain':['ANY'],'range':['ANY'],'symmetric':False,'requires':['observed endpoints','evidence references','causal proof contract']},
  {'kind':'EQUIVALENT_TO','domain':['ANY'],'range':['ANY'],'symmetric_candidate':True,'requires':['fidelity scope']},
  {'kind':'TRANSFORMS_VERSION','domain':['VALUE','STATE','STRUCTURE'],'range':['VALUE','STATE','STRUCTURE'],'symmetric':False},
  {'kind':'LIFECYCLE_OF','domain':['OPERATION','EVENT'],'range':['ENTITY','RESOURCE','STATE'],'symmetric':False}],
 'composition_rules':['CONTAINS composition is candidate only when both endpoint identities and scope agree','ORDERED_AFTER does not imply DATA_DEPENDENCY, CONTROL_SUCCESSOR or CAUSES','CORRELATES_WITH does not imply CAUSES','REFERENCES and ALIAS_OF do not imply structural equality','DATA_DEPENDENCY is distinct from CONTAINS','composition may not erase relation epistemic status or evidence refs'],
 'FLOW_mapping':'FLOW may host a relation-bearing term only if relation kind and endpoint sorts are retained in grammar; bare FLOW token is insufficient to distinguish these edges',
 'open_proofs':['composition laws and transitive closure safety','alias symmetry/identity and object lifetime','causality inference is not defined; only explicit evidence-bearing candidate edges admitted']})

write_json('IR_MODEL_A_B_C_COMPARISON.json', {
 'schema':'P1_IR_MODEL_A_B_C_COMPARISON_V1','evaluation_scope':'same 26 counterexample variants, 23 grouped distinction classes; finite corpus only',
 'models':[
  {'model':'A','definition':'Historical 12-token alphabet plus historical contracts','alphabet_change':False,'grammar':'historical grammar/contracts not fully recovered in this campaign','expressivity':'not fairly scoreable; token-only projections collapse documented distinction pairs','composition':'historic compositions only where an authenticated contract is available','validity':'contract-scoped; complete formation/typing rules not established here','structural_cost':'lowest apparent token vocabulary; supplemental fields/cost unmeasured','reverse':'cannot claim reconstructability from token identity alone','conclusion':'HISTORICAL BASELINE PRESERVED; SUFFICIENCY UNDECIDED'},
  {'model':'B','definition':'Same twelve tokens plus isolated typed grammar, types, scoped identities and typed relations','alphabet_change':False,'grammar':'implemented candidate module and finite validators','expressivity':'candidate productions encode the 26 listed distinctions when their native fields are supplied; adapter coverage remains partial','composition':'typed signatures, operands, relations and epistemic phase; compatibility tested on bounded cases','validity':'strict candidate formation validation and 10 grammar tests; no claim that all native producer bindings conform','structural_cost':'extra term/type/relation fields; cost not measured across industrial corpus','reverse':'generic JSON-compatible structural reconstruction plus D-Bus constructor path tested; not source bytes or behavior','conclusion':'BEST TESTABLE CANDIDATE IN THIS PASS; UNIVERSAL SUFFICIENCY NOT PROVED'},
  {'model':'C','definition':'Candidate alphabet extended with ENTITY, TYPE, RELATION, STRUCTURE, OPERATION, CONSTRAINT, REFERENCE, LIFECYCLE, SYNC, TRANSFORM tokens','alphabet_change':True,'grammar':'not implemented by design; isolated thought model only','expressivity':'concept labels could make distinctions explicit but still require identity, types, arity, scopes, effects and relation contracts','composition':'undefined','validity':'undefined','structural_cost':'larger token set plus same descriptor fields likely; comparative cost not measured','reverse':'undefined until construction and serializers are specified','conclusion':'NOT JUSTIFIED; added tokens alone do not supply formation rules or inverse contracts'}],
 'evaluation':{'raw_variants':26,'deduplicated_groups':len(groups),'candidate_tests_for_grammar':10,'native_roundtrip_profiles':2,'universal_score':None,'minimality_claim':False,'canonical_change':False},
 'op_divergence':'Arithmetic ADD/SUB, property mutation, pure/effectful op, conversion, allocation/deallocation, transfer, method invoke, async start/completion and document transforms are represented as distinct operator descriptors attached to historical-token terms. They are not all converted to CALL. This is candidate grammar only.'})

write_json('IR_NATIVE_ROUNDTRIP_RESULTS.json', {
 'schema':'P1_IR_NATIVE_ROUNDTRIP_RESULTS_V1','results':[
  {'profile':'DBus introspection contract -> typed grammar tree -> DBus contract -> XML','source':'synthetic native protocol fixture parsed by P1 parser; graph decomposition contains typed scalar/container nodes, member identities and CONTAINS relations','reconstruction':'P1 reconstruct_dbus_introspection_xml constructor; native Gio validator','native_validation':'NATIVE_PARSE_ACCEPTED by GLIB_GIO_DBUS_NODE_INFO; signal argument direction enforced; duplicate method-name uniqueness not enforced by this parser','assertions':['full parsed contract equals grammar reconstruction','contract reconstruction structural_roundtrip true','method not invoked; object not created','Gio native parser accepts reconstructed XML when WSL validator is accessible'],'fidelity':'STRUCTURAL_CONTRACT_SUBSET','source_copy_used_for_reconstruction':False,'byte_identity':False,'behavioral_equivalence':False},
  {'profile':'nested JSON-compatible application contract -> typed grammar terms -> reconstructed structure','fidelity':'EXACT_TYPED_TREE_STRUCTURE_FOR_SUPPORTED_JSON_VALUES','source_copy_used_for_reconstruction':False,'types':['null','boolean','integer','decimal','string','object','array'],'limitations':['not hidden native runtime semantics','no cyclic object graph','non-finite floats refused']}
 ],
 'result_status':'CANDIDATE_NATIVE_CONSTRUCTOR_ROUNDTRIP_TESTED; profile-bounded; authenticity and runtime behavior not established'})

f_obligations = [
 ('F-01','Define IR term/graph grammar independently of the twelve-token alphabet','CANDIDATE_TYPED_GRAMMAR_IMPLEMENTED_AND_10_GRAMMAR_TESTS_PASS; formal completeness open'),
 ('F-02','Define typed relation domains/ranges, identity scope and duplicate-name policy','QUALIFIED_SCOPE_KEYS_AND_TYPED_RELATION_RULES_IMPLEMENTED; finite profiles tested'),
 ('F-03','Define fidelity functions and field-level loss accounting','OPEN; structural fidelity classes identified, generic loss calculus absent'),
 ('F-04','Prove projection preserves identity/type/relationship distinctions for a declared profile','PARTIAL; Lean proves candidate scoped identity/type distinction; runtime adapter proof open'),
 ('F-05','Prove decode/project roundtrip classes separately','DBUS_STRUCTURAL_FIXTURE_AND_JSON_TREE_ROUNDTRIP_TESTED; general proof open'),
 ('F-06','Model epistemic distinctions declaration/availability/invocation/observation','CANDIDATE_ENUM_AND_COUNTERTESTS; Lean declaration/invocation distinction proved'),
 ('F-07','Demonstrate deterministic unique node IDs without claiming external identity','APPLICATION_VERIFIER_COUNTERTESTS_AND_EXISTING_DETERMINISTIC_PROJECTOR_TESTS'),
 ('F-08','State whether arbitrary payload serialization counts as IR expressivity or complement preservation','NATIVE_TREE_DECOMPOSITION_ADDED; opaque-payload-only projection explicitly insufficient'),
 ('F-09','Test relation correspondence without converting order/correlation to causality','DBUS_ASSOCIATION_TESTS_PRESERVED; typed relation candidate adds bounded cause rule'),
 ('F-10','Define asynchronous operation and lifecycle representation','CANDIDATE_ASYNC_START_COMPLETION_AND_LIFECYCLE_RELATION; runtime producer profile open'),
 ('F-11','Cross-check independent Codex 2 concept and counterexample corpus','READ_ONLY_PACK_VERIFIED; 26 variants grouped into 23 structural distinction classes'),
 ('F-12','Establish finite corpus sampling method and limits','FINITE_CATALOG_AND_FIXTURE_METHOD_REPORTED; no universal coverage inference')]
write_json('IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json',{'schema':'P1_IR_SUFFICIENCY_FORMAL_OBLIGATIONS_V1','historical_theorems_rebuilt':False,'kernel_language_or_kx108_in_scope':False,'no_universal_sufficiency_or_irreducibility_claim':True,'obligations':[{'id':i,'statement':s,'status':st} for i,s,st in f_obligations]})

(OUT/'IR_FORMAL_QUALIFICATION_REPORT.md').write_text("""# Formal qualification of the IR candidate

## Scope

Lean 4.36.0 candidate model compiled with `-DwarningAsError=true`. It does not modify the historical alphabet or Kernel Language/KX108 contracts. Eight lemmas cover scoped identity, epistemic phases, bounded ADD/SUB distinctions, typed composition, observed causal endpoints, and bounded-term roundtrip.

## Result

Strict compilation: PASS. The final source contains no `sorry`. `#print axioms` shows no axioms for scoped identity, phase distinction, or bounded-term roundtrip. Other equality/proposition lemmas depend on Lean standard axioms (`propext`; the ADD/SUB theorem also reports `Classical.choice` and `Quot.sound`). This formal model does not qualify the Python runtime.

Python grammar tests are distinct from the Lean proof. The D-Bus roundtrip is one structural candidate profile using the P1 XML constructor and Gio parser, with no method invocation or object creation. Compilation, hashes and roundtrips do not establish external authenticity or behavioral equivalence.

## Obligations F-01 to F-12

See `IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json`. F-03 (generic loss calculus), F-04 (runtime binding proof), F-05 (general inverse classes), and F-10 (async/lifecycle producer profile) remain open.
""",encoding='utf-8')

(OUT/'IR_FOUNDATIONAL_RESEARCH_REPORT.md').write_text("""# IR foundational research: Codex 1 / Codex 2 comparison

## Sources

Codex 1 pack SHA256 `2e95e7459b1f1f2141543698b84c70221463fdea9bf927ffbd7cc9527c197e3c`, its industrial matrices and 18 counterexamples. Codex 2 archive SHA256 `92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0` was inspected from Downloads without extraction into or modification of its worktree and without importing its sources. Its report records 79 catalogued Tinygrad ops, zero individually qualified, eight counterexamples and nine candidate relation kinds.

## Convergence and operation model

Both corpora examine ENTITY, TYPE, RELATION, STRUCTURE, OPERATION, CONSTRAINT, REFERENCE, LIFECYCLE, SYNC and TRANSFORM. They converge on the finding that a bare token does not preserve identity, type, relation role and effects. Neither establishes that new tokens are irreducible.

The OPERATION divergence is represented here as a candidate only. ADD/SUB, property read/write, conversion, allocation/deallocation, transfer, method declaration/invocation, async start/completion and document transformation receive distinct operator descriptors attached to historical-token terms. Pure operations are not rewritten as fake calls. Signatures, ordered arguments, effects and phase are explicit. This is not canonical and is not qualified across all producers.

## Models A, B and C

A preserves the historical alphabet and contracts. A complete historical grammar was not recovered in these sources, so A is the continuity baseline but cannot receive a fair score on every distinction. B adds a typed candidate grammar without changing the twelve tokens. C lists hypothetical extra tokens; without formation and inverse semantics it is not an executable model. See `IR_MODEL_A_B_C_COMPARISON.json`. No expanded alphabet is promoted.

## Counterexamples and reverse

All 26 source variants are preserved and grouped into 23 conceptual classes; variants remain listed, so none is dropped. Test status is kept separate from universal qualification. The new native-tree binding decomposes JSON-compatible contracts into object/array/scalar terms, type descriptors, key/index attributes and CONTAINS relations. The D-Bus contract is rebuilt with the existing constructor and checked with Gio when available. This is bounded structural reconstruction, not byte restoration, causal inversion, a live object or behavior.

## Industrial corpus and limits

Reference counts (137,804 raw descriptors across COM, WinMD, GI/GObject and ETW) remain discovery/inspection denominators, not unique capabilities or profiles qualified in this pass. New tests exercise the verifier/projector, typed-tree roundtrip and synthetic D-Bus roundtrip. GTK 4 is not installed. WSL reports `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0`, and active `org.a11y.Bus` and AT-SPI registry owners, but no controlled GTK application was qualified. Existing AT-SPI bindings remain preserved. APT simulation still proposes 13 packages; no installation was performed.

## Conclusion

The candidate grammar now has formation rules and bounded structural reconstruction. Adapter gaps, unavailable data, loss and counterexamples remain family-specific. No universal sufficiency, minimality or irreducible primitive is demonstrated. Kernel Language and KX108 remain out of scope.
""",encoding='utf-8')

# Preserve the Codex 2 pack's integrity facts in the generated report.
assert sha(C2)==C2_HASH, sha(C2)
import xml.etree.ElementTree as ET
junit_path = ROOT / 'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONSOLIDATED_JUNIT_20261215.xml'
junit_root = ET.parse(junit_path).getroot()
junit_suite = junit_root if junit_root.tag == 'testsuite' else junit_root.find('testsuite')
test_summary = {name:int(junit_suite.attrib.get(name, '0')) for name in ('tests','failures','errors','skipped')}
test_summary['passed'] = test_summary['tests']-test_summary['failures']-test_summary['errors']-test_summary['skipped']
write_json('P1_IR_APPLICATION_SUFFICIENCY_FAMILY_MATRIX_20261215.json', {
 'schema':'P1_IR_APPLICATION_SUFFICIENCY_FAMILY_MATRIX_V1','scope':'reference inventory plus this-pass profiles; counts are not all qualified',
 'reference_raw_descriptors':137804,
 'families':[
  {'family':'Windows COM TypeLib/ITypeLib/ITypeInfo','available':'435 registry entries; 391 libraries inspected; six native refusals preserved','observed_corpus':{'types':10147,'methods':60095,'fields_properties':27284},'this_pass':'Candidate typed model and verifier profile; no COM server activation or member invocation'},
  {'family':'Windows WinRT/WinMD','available':'20/20 files previously inspected','observed_corpus':{'types':6630,'methods':30263},'this_pass':'Preserved as metadata corpus; no class activation'},
  {'family':'Linux GObject/GI','available':'21 namespaces previously profiled','observed_corpus':{'types':33,'methods':560},'this_pass':'Preserved as metadata corpus; no member invocation'},
  {'family':'Windows ETW metadata','available':'1224 provider descriptors detected; six manifests read','observed_corpus':{'event_descriptors':2792},'this_pass':'Metadata only; no global or live ETW session'},
  {'family':'D-Bus','available':'Native Gio parser and controlled synthetic service previously exercised','this_pass':'Typed tree reconstruction of introspection contract and Gio validation; no arbitrary method invocation'},
  {'family':'AT-SPI/WSLg','available':'pyatspi and GI Atspi bindings installed; DISPLAY=:0; WAYLAND_DISPLAY=wayland-0; org.a11y.Bus and registry owners active','this_pass':'No Gtk 4 package and no controlled GTK accessible application; application action path remains unqualified'},
  {'family':'UIA/DOM/Chromium','available':'Previous bounded pathways and traces preserved','this_pass':'No new application profile in this pass'},
  {'family':'GCC/LLVM/MLIR/WASM/Pandoc','available':'Industrial campaign archives and previous profiles preserved','this_pass':'No new developer-tool profile in this application grammar pass'},
  {'family':'OpenAPI/HTTP, OOXML/ODF, Qt, UNO, Office','available':'Prior discovery and pending family evidence preserved','this_pass':'No new end-to-end family profile qualified in this pass'}],
 'qualification_run':test_summary,'model_counters':{'raw_counterexample_variants':26,'deduplicated_groups':len(groups),'candidate_grammar_tests':10,'native_structural_roundtrip_profiles':2},
 'limits':['137804 is a raw descriptor count, not unique feature count','family inventories are historical evidence; current run does not requalify all records','GTK install is pending; no installation performed']})
write_json('P1_IR_GRAMMAR_CONVERGENCE_QUALIFICATION_20261215.json', {
 'schema':'P1_IR_GRAMMAR_CONVERGENCE_QUALIFICATION_V1','previous_codex1_pack_sha256':'2e95e7459b1f1f2141543698b84c70221463fdea9bf927ffbd7cc9527c197e3c',
 'codex2_read_only_pack_sha256':C2_HASH,'codex2_sources_integrated':False,'tests':test_summary,
 'lean':{'toolchain':'Lean 4.36.0','command':'lean -DwarningAsError=true IR_APPLICATION_GRAMMAR_CANDIDATE_V1.lean','result':'PASS','axiom_report':'LEAN_STRICT_COMPILATION_AND_AXIOMS.txt'},
 'verifier_countertests':['duplicate id before map overwrite rejected','unknown node_kind rejected','unknown epistemic_status rejected','unknown relation rejected after digest recompute'],
 'candidate_claims':{'historical_tokens':12,'new_canonical_tokens':0,'universal_sufficiency':False,'minimality_proved':False,'new_irreducible_primitive':False,'runtime_binding_formally_qualified':False},
 'environment':{'FREEZE':'HOLD','RELEASE':'HOLD','KX108_ONLY':True,'gtk4_installed':False,'atspi_registry_owner_active':True,'atspi_application_qualified':False},
 'status':'BOUNDED_GRAMMAR_AND_REVERSE_CANDIDATE; INDUSTRIAL CONTINUITY PRESERVED; UNIVERSAL SUFFICIENCY OPEN'})
print(json.dumps({'output':str(OUT),'c1_cases':len(c1_cases),'c2_cases':len(c2_cases),'groups':len(groups),'codex2_sha256':sha(C2),'codex2_tests':67},indent=2))
