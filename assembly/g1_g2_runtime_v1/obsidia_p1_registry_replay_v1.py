"""P1-METADATA-02 : rejeu exécutable des 43 registres récupérés de Codex 1, contre les moteurs présents dans P1.

Un registre n'est pas cru : chaque règle, loi, contre-exemple ou contrat est confronté au moteur qui prétend l'appliquer.
Verdicts : CONFORME, DIVERGENCE (le registre et le moteur disent autre chose ; rien n'est arbitré), NON_REJOUABLE (motif), DOCUMENTAIRE (aucun comportement à exécuter).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

import obsidia_p1_reunification_v1 as U
from obsidia_ir_candidate_grammar_v1 import (Argument, ArgumentMode, Atom, Attribute, Constraint, ConstraintKind, Effect, Epistemic, Graph, GrammarError, Identity,
                                             Operator, OperatorKind, Relation, RelationKind, Term, TermSort, TypeExpr, TypeKind, _RELATION_DOMAINS, canonical_roundtrip,
                                             graph_from_native_tree, native_tree_from_graph, validate_graph)
import obsidia_binary_representation_v1 as B1
import obsidia_ir_relation_algebra_candidate_v1 as AL

V = U.VALIDATION
MATH = "P1_IR_BINARY_MATH_LEARNING_20261215/"
CONV = "P1_IR_GRAMMAR_CONVERGENCE_20261215/"
ACQ = "P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_20261215/"
CONTR = "P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_20261215/"
FORM = "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215/"
CAPI = "P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_20261215/"
LEAN = (CONV + "formal/IR_APPLICATION_GRAMMAR_CANDIDATE_V1.lean", ACQ + "formal/IR_ACTIVE_RECURSIVE_FORMATION_OBLIGATIONS_V1.lean", FORM + "formal/IR_CODEX1_CODEX2_FIN_BITLIST_BRIDGE_V1.lean",
        CAPI + "IR_RECURSIVE_RESIDUAL_AND_GRAMMAR_V1.lean", CAPI + "IR_STRUCTURAL_EDIT_RESIDUAL_LAWS_V1.lean")
ENTIER = TypeExpr(TypeKind.SCALAR, "integer")
TEXTE = TypeExpr(TypeKind.SCALAR, "string")
D, EO = Epistemic.DECLARED_NOT_EXECUTED, Epistemic.OPERATION_OBSERVED


def _lire(p: str) -> dict:
    return json.loads((V / p).read_text(encoding="utf-8"))


def _t(nom: str, sorte: str = "VALUE", prim: str = "VALUE", *, ty: TypeExpr | None = None, op: Operator | None = None, ep: Epistemic = D, scope: str = "s", **attrs: Any) -> Term:
    at = tuple(Attribute(k, Atom("BOOLEAN" if type(v) is bool else "INTEGER" if type(v) is int else "STRING", v)) for k, v in attrs.items())
    return Term(Identity(scope, nom), prim, TermSort[sorte], ep, "registre", ty, op, at)


def _q(nom: str, scope: str = "s") -> str:
    return Identity(scope, nom).qualified_id


def _r(a: str, b: str, k: str, ep: Epistemic = D, portee: str | None = None) -> Relation:
    return Relation(_q(a), _q(b), RelationKind[k], ep, ("registre",), portee)


def _arg(*noms: str, mode: ArgumentMode = ArgumentMode.IN) -> tuple:
    return tuple(Argument(i, _q(n), mode) for i, n in enumerate(noms))


def _arith(op: str, ty: TypeExpr = ENTIER, effets: tuple = ()) -> Graph:
    return Graph((_t("a", ty=ty), _t("b", ty=ty), _t("o", "OPERATION", op=Operator(OperatorKind.ARITHMETIC_BINARY, op, _arg("a", "b"), ty, effects=effets))))


def _oper(kind: str, prim: str, args: tuple = ("a", "b"), nom: str = "op", ty: TypeExpr = ENTIER, **k: Any) -> Graph:
    return Graph((_t("a", ty=ty), _t("b", ty=ty), _t("o", "OPERATION", prim, op=Operator(OperatorKind[kind], nom, _arg(*args), **k), ep=EO)))


def paires_de_distinction() -> dict[str, tuple[Graph, Graph]]:
    """Pour chaque concept des 23 groupes de contre-exemples : deux constructions que la grammaire doit accepter ET séparer."""
    e, s = _t("e", "ENTITY", "STATE"), _t("s", "STATE", "STATE")
    methode = lambda ep, kind: Graph((e, _t("m", "OPERATION", "CALL", ep=ep, op=Operator(OperatorKind[kind], "m", (), target_id=_q("e")))))  # noqa: E731
    evt = lambda ep: Graph((_t("v", "EVENT", "EVENT", ep=ep),))  # noqa: E731
    # l'alphabet impose le jeton STATE à ALLOCATION et DESTRUCTION : le terme porteur est donc de sorte STATE
    cycle = lambda nom, kind, args: Graph((e, _t(nom, "STATE", "STATE", ep=EO, op=Operator(OperatorKind[kind], nom, args))), (_r("e", nom, "REFERENCES"),))  # noqa: E731
    lien = lambda k, *sortes: Graph((_t("x", *sortes), _t("y", *sortes)), (_r("x", "y", k),))  # noqa: E731
    vect = TypeExpr(TypeKind.VECTOR, "vec", (ENTIER,), (4,))
    borne = lambda k: _oper("CUSTOM_NATIVE", "CALL", ("a",), preconditions=(Constraint(ConstraintKind[k], _q("a"), 0, 9),))  # noqa: E731
    v1, v2 = _t("x", "STRUCTURE", "STATE"), _t("y", "STRUCTURE", "STATE")
    asynchrone = Graph((_t("fin", "EVENT", "EVENT"), _t("o", "OPERATION", "CALL", ep=EO, op=Operator(OperatorKind.ASYNC_START, "f", (), completion_id=_q("fin")))))
    synchrone = Graph((_t("fin", "EVENT", "EVENT"), e, _t("o", "OPERATION", "CALL", ep=Epistemic.INVOCATION_OBSERVED, op=Operator(OperatorKind.METHOD_INVOCATION, "f", (), target_id=_q("e")))))
    return {
        "identity_and_alias_copy": (Graph((_t("x", ty=ENTIER), _t("y", ty=ENTIER)), (_r("x", "y", "ALIAS_OF"),)), Graph((_t("x", ty=ENTIER), _t("y", ty=ENTIER)), (_r("x", "y", "EQUIVALENT_TO", portee="VALUE"),))),
        "type_identity": (Graph((_t("x", ty=TypeExpr(TypeKind.SCALAR, "i8")),)), Graph((_t("x", ty=TypeExpr(TypeKind.SCALAR, "u8")),))),
        "same_entity_before/after_update": (Graph((e, s)), Graph((e, s, _t("s2", "STATE", "STATE")), (_r("s", "s2", "TRANSFORMS_VERSION"),))),
        "homonymous_methods_across_interfaces": (Graph((_t("m", "OPERATION", "CALL", scope="I1"),)), Graph((_t("m", "OPERATION", "CALL", scope="I2"),))),
        "read-only_vs_writable_property": (_oper("PROPERTY_READ", "READ", ("a",)), _oper("PROPERTY_WRITE", "WRITE", ("a",), target_id=_q("b"))),
        "declared_vs_invoked_method": (methode(D, "METHOD_DECLARATION"), methode(Epistemic.INVOCATION_OBSERVED, "METHOD_INVOCATION")),
        "declared_vs_observed_event": (evt(Epistemic.EVENT_DECLARED), evt(Epistemic.EVENT_OBSERVED)),
        "creation_vs_update": (cycle("c", "ALLOCATION", ()), Graph((e, s, _t("s2", "STATE", "STATE")), (_r("s", "s2", "TRANSFORMS_VERSION"),))),
        "destruction_vs_not_observed": (cycle("d", "DESTRUCTION", _arg("e")), Graph((_t("e", "ENTITY", "STATE", ep=Epistemic.UNKNOWN),))),
        "containment_vs_data_dependency": (Graph((v1, _t("z")), (_r("x", "z", "CONTAINS"),)), Graph((_t("x"), _t("z")), (_r("x", "z", "DATA_DEPENDENCY"),))),
        "capture_order_vs_causality": (lien("ORDERED_AFTER", "EVENT", "EVENT"), None),
        "synchronous_vs_asynchronous_result": (synchrone, asynchrone),
        "type_constraint_vs_execution_condition": (borne("TYPE_COMPATIBILITY"), borne("PRECONDITION")),
        "structure_reconstruction_vs_source_restore": (Graph((v1, v2), (_r("x", "y", "EQUIVALENT_TO", portee="STRUCTURE"),)), Graph((v1, v2), (_r("x", "y", "EQUIVALENT_TO", portee="SOURCE_BYTES"),))),
        "units_and_dimensions": (Graph((_t("x", ty=TypeExpr(TypeKind.SCALAR, "integer", unit="m")),)), Graph((_t("x", ty=TypeExpr(TypeKind.SCALAR, "integer", unit="s")),))),
        "optional_vs_required_parameter": (Graph((_t("x", ty=TypeExpr(TypeKind.SCALAR, "integer", cardinality_min=0, cardinality_max=1)),)), Graph((_t("x", ty=TypeExpr(TypeKind.SCALAR, "integer", cardinality_min=1, cardinality_max=1)),))),
        "error_code_vs_ordinary_string_return": (Graph((_t("x", "EVENT", "ERROR", ep=Epistemic.ERROR_OBSERVED),)), Graph((_t("x", ty=TEXTE),))),
        "ADD_vs_SUB": (_arith("ADD"), _arith("SUB")),
        "scalar_vs_vector": (Graph((_t("x", ty=ENTIER),)), Graph((_t("x", ty=vect),))),
        "data_edge_vs_control_edge": (Graph((_t("x", "OPERATION", "CALL"), _t("y", "OPERATION", "CALL")), (_r("x", "y", "DATA_DEPENDENCY"),)), Graph((_t("x", "OPERATION", "CALL"), _t("y", "OPERATION", "CALL")), (_r("x", "y", "CONTROL_DEPENDENCY"),))),
        "PURE_ADD_vs_MEMORY_EFFECT": (_arith("ADD"), _arith("ADD", effets=(Effect.WRITE,))),
        "BARRIER_vs_AFTER": (Graph((_t("x", "OPERATION", "CALL"), _t("y", "OPERATION", "CALL")), (_r("x", "y", "SYNCHRONIZES_WITH"),)), Graph((_t("x", "OPERATION", "CALL"), _t("y", "OPERATION", "CALL")), (_r("x", "y", "ORDERED_AFTER"),))),
        "REDUCE_vs_elementwise": (_oper("REDUCTION", "VALUE"), _arith("ADD")),
    }


def _separe(concept: str, a: Graph, b: Graph | None) -> str:
    ha = canonical_roundtrip(a)
    if concept == "capture_order_vs_causality":        # l'ordre ne doit jamais devenir une cause, même composé
        x, y, z = (_t(n, "EVENT", "EVENT") for n in "xyz")
        c = AL.compose_relations(_r("x", "y", "ORDERED_AFTER"), _r("y", "z", "ORDERED_AFTER"), {t.identity.qualified_id: t for t in (x, y, z)})
        return "CONFORME" if c.causal_claim is False and c.result_kind is RelationKind.ORDERED_AFTER else "DIVERGENCE"
    if concept == "PURE_ADD_vs_MEMORY_EFFECT":          # l'addition à effet mémoire doit être refusée, pas confondue
        return _refuse(lambda: validate_graph(b), "ARITHMETIC_EFFECTS_UNQUALIFIED")
    hb = canonical_roundtrip(b)
    return "CONFORME" if ha["source_and_reconstructed_structure_equal"] and hb["source_and_reconstructed_structure_equal"] and ha["sha256"] != hb["sha256"] else "DIVERGENCE"


def _refuse(f: Callable, code: str | None = None) -> str:
    try:
        f()
    except (GrammarError, B1.BinaryRepresentationError, AL.RelationCompositionError) as exc:
        return "CONFORME" if code is None or code in str(exc) else "DIVERGENCE"
    return "DIVERGENCE"


def _ok(c: Any) -> str:
    return "CONFORME" if c else "DIVERGENCE"


# ───────────── rejeux, un par registre : liste de (règle, verdict, note) ─────────────
def contre_exemples() -> list:
    p = paires_de_distinction()
    return [(c["group_id"], _separe(c["concept"], *p[c["concept"]]) if c["concept"] in p else "NON_REJOUABLE", c["concept"]) for c in _lire(MATH + "IR_DEDUPLICATED_COUNTEREXAMPLES.json")["cases"]]


def _entiers(v: int) -> bool:
    raw = bytes.fromhex(B1.encode_integer(v, 32, signed=True, byteorder="little").encoded_hex)
    return B1.decode_integer(raw, 32, signed=True, byteorder="little").value == v and raw == v.to_bytes(4, "little", signed=True)


VECTEURS = (-2**31, -1, 0, 1, 255, 256, 2**31 - 1)
TEXTES = ("", "é", "a\u0000b", "\U0001f600", "e\u0301")


def _utf8(x: str) -> bool:
    return B1.decode_text(bytes.fromhex(B1.encode_text(x).encoded_hex)).value == x


def _flottant() -> bool:
    import struct
    raw = bytes.fromhex(B1.encode_float(0.1, 32, byteorder="little").encoded_hex)
    return raw == struct.pack("<f", 0.1) and B1.decode_float(raw, 32, byteorder="little").value == struct.unpack("<f", raw)[0] != 0.1


def _u8() -> bool:
    from obsidia_codex2 import binary_representation as B2
    return all(bytes.fromhex(B1.encode_integer(v, 8, signed=False, byteorder="little").encoded_hex) == bytes([v]) == B2.encode_unsigned(v, width=8, byteorder="little") for v in range(256))


def equivalences() -> list:
    arbre = {"a": [1, True, None, "x"], "b": {"c": 1.5}}
    g = graph_from_native_tree(arbre, scope="s", source_ref="r")
    ex = {"BINARY_IDENTITY": (lambda: _u8(), None), "VALUE_ROUNDTRIP": (lambda: all(map(_entiers, VECTEURS)) and all(map(_utf8, TEXTES)), None),
          "STRUCTURAL": (lambda: native_tree_from_graph(canonical_roundtrip(g)["graph"]) == arbre, None),
          "RELATIONAL": (lambda: sorted((r.kind.value, r.source_id, r.target_id) for r in canonical_roundtrip(g)["graph"].relations) == sorted((r.kind.value, r.source_id, r.target_id) for r in g.relations), None),
          "OPERATIONAL": (lambda: canonical_roundtrip(_arith("ADD"))["sha256"] != canonical_roundtrip(_arith("SUB"))["sha256"], None)}
    return [(c["name"], _ok(ex[c["name"]][0]()) if c["name"] in ex else "NON_REJOUABLE", c["criterion"]) for c in _lire(MATH + "IR_EQUIVALENCE_CONTRACTS.json")["classes"]]


def invariants() -> list:
    ex = {"u8 bit/octet map": _u8, "i32 encode/decode": lambda: all(map(_entiers, VECTEURS)), "strict UTF-8": lambda: all(map(_utf8, TEXTES)), "binary32": _flottant,
          "relation algebra": lambda: all(r["result"] != "CAUSES" for r in AL.candidate_rules())}
    return [(i["profile"], _ok(ex[i["profile"]]()) if i["profile"] in ex else "NON_REJOUABLE", i["invariant"]) for i in _lire(MATH + "IR_INVARIANT_RESEARCH.json")["invariants"]]


def regles_de_formation() -> list:
    a = _t("x", ty=ENTIER)
    ex = {"FORM-SCOPED-IDENTITY": lambda: _refuse(lambda: validate_graph(Graph((a, a))), "IDENTITY_DUPLICATE_IN_SCOPE"),
          "FORM-RECURSIVE-TYPE": lambda: _refuse(lambda: validate_graph(Graph((_t("x", ty=TypeExpr(TypeKind.VECTOR, "v")),))), "TYPE_ARITY_INVALID"),
          "FORM-ATOM-TYPING": lambda: _refuse(lambda: validate_graph(Graph((_t("x", ty=ENTIER, native_value="texte"),))), "NATIVE_VALUE_TYPE_MISMATCH"),
          "FORM-OPERATOR-ARGS": lambda: _refuse(lambda: validate_graph(_oper("CONVERSION", "VALUE")), "OPERATOR_ARITY_INVALID"),
          "FORM-ARITHMETIC-ADD-SUB": lambda: _refuse(lambda: validate_graph(_arith("ADD", TypeExpr(TypeKind.SCALAR, "i32"))), "ARITHMETIC_TYPE_SEMANTICS_UNQUALIFIED"),
          "FORM-RELATION-DOMAIN": lambda: _refuse(lambda: validate_graph(Graph((_t("x"), _t("y")), (_r("x", "y", "INHERITS"),)))),
          "FORM-UTF8-STRICT": lambda: _refuse(lambda: B1.encode_text("\ud800")),
          "FORM-I32": lambda: _refuse(lambda: B1.encode_integer(2**31, 32, signed=True, byteorder="little"))}
    return [(r["id"], ex[r["id"]]() if r["id"] in ex else "NON_REJOUABLE", r["rule"]) for r in _lire(MATH + "IR_REPRESENTATION_FORMATION_RULES.json")["rules"]]


def operateurs() -> list:
    ex = {"ADD": lambda: validate_graph(_arith("ADD")), "SUB": lambda: validate_graph(_arith("SUB")), "PROPERTY_READ": lambda: validate_graph(_oper("PROPERTY_READ", "READ", ("a",))),
          "PROPERTY_WRITE": lambda: validate_graph(_oper("PROPERTY_WRITE", "WRITE", ("a",), target_id=_q("b"))), "ALLOCATION/DESTRUCTION": lambda: (validate_graph(paires_de_distinction()["creation_vs_update"][0]), validate_graph(paires_de_distinction()["destruction_vs_not_observed"][0])),
          "ASYNC_START/COMPLETION": lambda: validate_graph(paires_de_distinction()["synchronous_vs_asynchronous_result"][1]), "DOCUMENT_TRANSFORM": lambda: validate_graph(_oper("DOCUMENT_TRANSFORM", "VALUE", ("a",)))}
    sortie = []
    for o in _lire(MATH + "IR_OPERATOR_SEMANTICS_CANDIDATE.json")["operators"]:
        try:
            ex[o["operator"]]()
            v = "CONFORME"
        except GrammarError as exc:
            v = "DIVERGENCE:" + str(exc)
        sortie.append((o["operator"], v, "formation acceptée par la grammaire ; effets natifs non qualifiés"))
    return sortie


def algebre() -> list:
    out = []
    for r in _lire(CONV + "IR_RELATION_ALGEBRA_CANDIDATE.json")["relations"]:
        dom, ran = _RELATION_DOMAINS[RelationKind[r["kind"]]]
        declare = lambda x: {s.value for s in TermSort} if x in ("ANY", ["ANY"], "ALL", ["ALL"], ["*"], "*") else set(x) if isinstance(x, list) else None  # noqa: E731
        d, g = declare(r.get("domain")), declare(r.get("range"))
        if d is None or g is None:
            out.append((r["kind"], "NON_REJOUABLE", f"domaine déclaré en texte : {r.get('domain')} → {r.get('range')}"))
        else:
            ok = d == {s.value for s in dom} and g == {s.value for s in ran}
            out.append((r["kind"], _ok(ok), "" if ok else f"registre {sorted(d)}→{sorted(g)} ; moteur {sorted(s.value for s in dom)}→{sorted(s.value for s in ran)}"))
    return out


def composition_des_relations() -> list:
    moteur = {(r["left"], r["right"]): r["result"] for r in AL.candidate_rules()}
    moteur[("CONTROL_SUCCESSOR", "CONTROL_SUCCESSOR")] = _controle()
    return [(r["rule_id"], _ok(moteur.get((r["left"], r["right"])) == r["result"]), f"registre {r['result']} ; moteur {moteur.get((r['left'], r['right']))}") for r in _lire(MATH + "IR_RELATION_COMPOSITION_CANDIDATE.json")["rules"]]


def _controle() -> str:
    x, y, z = (_t(n, "OPERATION", "CALL") for n in "xyz")
    return AL.compose_relations(_r("x", "y", "CONTROL_SUCCESSOR"), _r("y", "z", "CONTROL_SUCCESSOR"), {t.identity.qualified_id: t for t in (x, y, z)}).derived_kind


def derivation_des_relations() -> list:
    out = []
    for r in _lire(FORM + "IR_RELATION_DERIVATION_RULES.json")["rules"]:
        k = r["from"]
        if k == "CONTROL_SUCCESSOR":
            out.append((k, _ok(_controle() == "CONTROL_REACHABILITY_CANDIDATE"), "atteignabilité, jamais successeur immédiat"))
            continue
        sorte = {"CONTAINS": ("STRUCTURE", "STATE"), "INHERITS": ("TYPE", "VALUE"), "ORDERED_AFTER": ("EVENT", "EVENT")}.get(k, ("VALUE", "VALUE"))
        ts = {t.identity.qualified_id: t for t in (_t(n, *sorte) for n in "xyz")}
        p = "P" if k == "EQUIVALENT_TO" else None
        c = AL.compose_relations(_r("x", "y", k, portee=p), _r("y", "z", k, portee=p), ts)
        v = _ok(c.result_kind is RelationKind[k] and c.causal_claim is False)
        if k == "EQUIVALENT_TO" and v == "CONFORME":
            v = _refuse(lambda: AL.compose_relations(_r("x", "y", k, portee="P"), _r("y", "z", k, portee="Q"), ts), "EQUIVALENCE_SCOPE_MISMATCH")
        out.append((k, v, r.get("condition", "")))
    return out


def lois_de_transformation() -> list:
    from obsidia_representation_learning_v1 import build_profile_registry
    reg = build_profile_registry()
    out = []
    for l in _lire(MATH + "IR_TRANSFORMATION_LAWS_CANDIDATE.json")["laws"]:
        if l["id"] == "ieee-binary32":
            out.append((l["id"], _ok(_flottant()), "arrondi déclaré et observé"))
            continue
        m = reg.get(l["id"])
        c = reg.compose((l["id"], l["inverse"]))
        out.append((l["id"], _ok(m.source_space == l["source"] and m.target_space == l["target"] and m.inverse_law_id == l["inverse"] and not c.contradictions), "composée avec son inverse : " + c.status))
    return out


def reconstructions() -> list:
    ex = {"EXACT_BINARY_INVERSE": lambda: all(map(_entiers, VECTEURS)), "VALUE_INVERSE": lambda: all(map(_utf8, TEXTES)), "ROUNDED_VALUE_RECONSTRUCTION": _flottant,
          "STRUCTURAL_RECONSTRUCTION": lambda: U.representer({"a": [1, {"b": None}]}, source_ref="r")["status"] == "REPRESENTATIONS_CONCORDANTES", "SOURCE_RESTORATION": _restauration}
    return [(c["class"], _ok(ex[c["class"]]()), c["profile"]) for c in _lire(MATH + "IR_REVERSE_RECONSTRUCTION_CONTRACTS.json")["classes"]]


def _restauration() -> bool:
    """La reconstruction structurelle (Codex 2) ne doit pas être prise pour une restauration de la source."""
    from obsidia_codex2.python_language import reconstruct_python_syntax_candidate
    s = "x = 1  # note\n"
    r = reconstruct_python_syntax_candidate(s, source_ref="r")
    return r["ast_structure_equal"] is True and r["rendered_source"] != s and r["comments_and_formatting_preserved"] is False


def apprentissage(nom: str) -> Callable[[], list]:
    def f() -> list:
        from obsidia_representation_learning_v1 import run_learning_demonstrator
        d, r = json.loads(json.dumps(run_learning_demonstrator(), default=str)), _lire(nom)
        return [(k, _ok(d.get(k) == r[k]), "") for k in ("all_counterexamples_rejected", "all_positive_examples_passed", "counterexamples", "positive_example_counts", "qualified_profiles", "learning_mode")]
    return f


def familles_de_contraintes() -> list:
    dispo = set(U.induire([{"n": 1, "l": [1]}, {"n": 2, "l": [1, 2]}])["forme"]["constraint_families_available"])
    m = _lire(ACQ + "IR_NATIVE_CONSTRAINT_LEARNING_MATRIX.json")
    out = [(x["family"], _ok(x["family"] in dispo), "famille disponible dans le moteur d'induction") for x in m["historical_candidate_families"]]
    import jsonschema
    schema = {"type": "object", "required": ["n"], "additionalProperties": False, "properties": {"n": {"type": "integer", "minimum": 1, "maximum": 9}, "s": {"type": "string", "minLength": 1}, "l": {"type": "array", "minItems": 1, "items": {"type": "integer"}}}}
    val = jsonschema.Draft202012Validator(schema)
    js = val.is_valid({"n": 1, "s": "a", "l": [1]}) and not any(val.is_valid(x) for x in ({}, {"n": 0}, {"n": 10}, {"n": 1, "s": ""}, {"n": 1, "l": []}, {"n": 1, "l": ["a"]}, {"n": 1, "z": 1}))
    for x in m["new_native_constraints"]:
        out.append((x["family"], _ok(js), "moteur jsonschema Draft 2020-12") if x["family"].startswith("JSON") else (x["family"], _ok(_xsd()), "moteur libxml2") if x["family"].startswith("XML") else (x["family"], _ok(all(v == "CONFORME" for _, v, _ in lois_dbus())) if _dbus() else "NON_REJOUABLE", "validateur natif GLib/Gio sous WSL"))
    return out


def _xsd() -> bool:
    from lxml import etree
    X = "http://www.w3.org/2001/XMLSchema"
    s = etree.XMLSchema(etree.fromstring(f'''<x:schema xmlns:x="{X}"><x:element name="r"><x:complexType><x:sequence><x:element name="i" maxOccurs="unbounded"><x:complexType>
<x:attribute name="k" use="required"><x:simpleType><x:restriction base="x:string"><x:enumeration value="a"/><x:enumeration value="b"/></x:restriction></x:simpleType></x:attribute></x:complexType></x:element></x:sequence></x:complexType>
<x:unique name="u"><x:selector xpath="i"/><x:field xpath="@k"/></x:unique></x:element></x:schema>'''))
    v = lambda t: s.validate(etree.fromstring(t))  # noqa: E731
    return v('<r><i k="a"/><i k="b"/></r>') and not any(map(v, ('<r><i/></r>', '<r><i k="c"/></r>', '<r><i k="a"/><i k="a"/></r>')))


def composition_croisee() -> list:
    """Rejoue la composition Codex 1 (conformité structurelle) + Codex 2 (prédicat de cardinalité), y compris le candidat contradictoire."""
    from obsidia_codex2 import binary_representation as B2
    f = U.induire([{"arity": 1, "parameter_types": ["u8"]}, {"arity": 2, "parameter_types": ["u8", "bool"]}, {"arity": 3, "parameter_types": ["u8", "bool", "u8"]}],
                  [{"arity": 2, "parameter_types": ["u8", "bool"]}, {"arity": 1, "parameter_types": ["u8", "bool"]}])
    card = B2.evaluate(B2.pred("eq", B2.var("length"), B2.lit(2)), {"length": 2}).value
    vide = B2.domain_satisfiability((B2.pred("ge", B2.var("value"), B2.lit(2)), B2.pred("le", B2.var("value"), B2.lit(1)))).value
    p = _lire(CONTR + "IR_CROSS_CODEX_EXECUTABLE_COMPOSITION.json")
    return [("candidat cohérent accepté", _ok(f["conformite"][0] is p["composition"][0]["result"] and card == p["codex2_profile"]["cardinality_is_two"]), ""),
            ("candidat contradictoire refusé par Codex 1 seul", _ok(f["conformite"][1] is p["composition"][3]["codex1_match"]), "Codex 2 seul l'accepterait"),
            ("intervalle vide détecté", _ok(vide == p["codex2_profile"]["integer_interval_ge_2_and_le_1"]), "")]


_DBUS = r"""
import json, sys
from gi.repository import Gio, GLib
sigs = json.loads(SIGS)
V = {"b": True, "y": 7, "n": -3, "q": 3, "i": -5, "u": 5, "x": -9, "t": 9, "d": 1.5, "s": "a", "o": "/a", "g": "s"}
def un(s, i):
    # fin du premier type complet commencant en i
    if s[i] == "a": return un(s, i + 1)
    if s[i] in "({":
        f, i = {"(": ")", "{": "}"}[s[i]], i + 1
        while s[i] != f: i = un(s, i)
    return i + 1
def parts(s):
    out, i = [], 0
    while i < len(s):
        j = un(s, i); out.append(s[i:j]); i = j
    return out
def val(s):
    if s == "v": return GLib.Variant("s", "a")
    if s in V: return V[s]
    if s.startswith("a{"):
        k, v = parts(s[2:-1])
        return {val(k): val(v)}
    if s[0] == "a": return [val(s[1:])]
    if s[0] == "(": return tuple(val(x) for x in parts(s[1:-1]))
    raise ValueError(repr(s))
res = []
for s in sigs:
    corps = s if s.startswith("(") and GLib.VariantType.string_is_valid(s) else "(" + s + ")"
    r = {"signature": s, "valide": bool(GLib.VariantType.string_is_valid(corps)), "aller_retour": [], "retrait": None}
    if r["valide"]:
        v = GLib.Variant(corps, val(corps))
        for ordre in (Gio.DBusMessageByteOrder.LITTLE_ENDIAN, Gio.DBusMessageByteOrder.BIG_ENDIAN):
            m = Gio.DBusMessage.new_signal("/a", "a.b", "C"); m.set_serial(1); m.set_byte_order(ordre); m.set_body(v)
            blob = m.to_blob(Gio.DBusCapabilityFlags.NONE)
            blob = bytes(blob[0] if isinstance(blob, tuple) else blob)
            m2 = Gio.DBusMessage.new_from_blob(blob, Gio.DBusCapabilityFlags.NONE)
            b2 = m2.to_blob(Gio.DBusCapabilityFlags.NONE); b2 = bytes(b2[0] if isinstance(b2, tuple) else b2)
            r["aller_retour"].append(m2.get_body().equal(v) and b2 == blob)
        noms = parts(corps[1:-1])
        if len(noms) > 1: r["retrait"] = bool(GLib.VariantType.string_is_valid("(" + "".join(noms[:-1]) + ")"))
    res.append(r)
print("RESULT:" + json.dumps({"sigs": res, "invalides": [bool(GLib.VariantType.string_is_valid(s)) for s in ("(", "a", "a{vs}", "(i", "z", "{sv")]}))
"""
COMPOSEES = ["(is)", "(ias)", "(a{sv}u)", "((is)bv)", "(sogq)"]     # le registre ne liste que des corps à un composant : nécessaires à la loi de retrait
_dbus_cache: dict | None = None


def _dbus() -> dict | None:
    """Validateur natif GLib/Gio sous WSL : analyse et sérialisation locales, aucun message envoyé sur un bus. None si l'environnement manque."""
    global _dbus_cache
    if _dbus_cache is None:
        sigs = _lire(CONTR + "IR_DBUS_BINARY_FORMATION_LAWS.json")["tested_signatures"]
        _dbus_cache = {}
        if shutil.which("wsl.exe"):
            p = subprocess.run(["wsl.exe", "--exec", "python3", "-I", "-"], input=("SIGS = %r\n" % json.dumps(sigs + COMPOSEES) + _DBUS).encode(), capture_output=True)
            ligne = next((x for x in p.stdout.decode("utf-8", "replace").splitlines() if x.startswith("RESULT:")), None)
            _dbus_cache = json.loads(ligne[7:]) if ligne else {"erreur": p.stderr.decode("utf-8", "replace")[-300:]}
    return _dbus_cache if "sigs" in _dbus_cache else None


SANS_GIO = "validateur natif GLib/Gio indisponible (WSL)"


def lois_dbus() -> list:
    r = _dbus()
    if r is None:
        return [("lois D-Bus", "NON_REJOUABLE", SANS_GIO)]
    out = [(x["signature"], _ok(x["valide"] and x["aller_retour"] == [True, True]), "message sérialisé puis relu à l'identique, deux ordres d'octets") for x in r["sigs"]]
    return out + [("signatures invalides refusées", _ok(not any(r["invalides"])), "")]


def loi_de_cardinalite() -> list:
    out = []
    for l in _lire(CAPI + "IR_STRUCTURAL_TRANSFORMATION_LAW_REGISTRY.json")["laws"]:
        if l["id"] != "ORDERED_PARAMETER_CARDINALITY_CODEC":
            r = _dbus()
            essais = [x["retrait"] for x in (r or {}).get("sigs", []) if x["retrait"] is not None]
            out.append((l["id"], _ok(all(essais)) if essais else "NON_REJOUABLE", f"{len(essais)} signatures à plusieurs composants ; validité seule, aucune équivalence" if essais else SANS_GIO))
            continue
        enr = [{"i": i} for i in range(257)]
        raw = bytes.fromhex(B1.encode_integer(len(enr), 16, signed=False, byteorder="little").encoded_hex)
        ok = raw == b"\x01\x01" and B1.decode_integer(raw, 16, signed=False, byteorder="little").value == len(enr)
        out.append((l["id"], _ok(ok and _refuse(lambda: B1.encode_integer(65536, 16, signed=False, byteorder="little")) == "CONFORME"), "257 enregistrements, dépassement 16 bits refusé"))
    return out


# G porte un champ d'autorité, H affecte hors de l'organisation sans justification, K vise un instantané périmé : le moteur doit les refuser
ATTENDUS_B03 = {"G": "AUTHORITY_INJECTION_REFUSED", "H": "CROSS_ORGANIZATION_ASSIGNMENT_REFUSED", "K": "STALE_C1_SNAPSHOT"}


def scenarios_build03() -> list:
    """Les 12 scénarios d'évolution d'organisation, projetés par le moteur natif BUILD03. G porte un champ d'autorité : il doit être refusé."""
    import obsidia_product_organization_lifecycle_v1 as L
    d = _lire("P1_PRODUCT_BUILD03/BUILD03_EXAMPLES_INPUT.json")
    c1, b2 = d["company_model_c1"], d["build02_actor_assignment_extension"]
    out = []
    for s in d["scenarios"]:
        unites = [{"organization_ref": u["owner_organization_ref"], "label_ref": None, "claim_state": "DECLARED", "state": "DECLARED_ACTIVE", "valid_from_utc": None, "valid_until_utc": None,
                   "function_refs": [], "actor_refs": [], "resource_refs": [], "evidence_refs": [], **{k: v for k, v in u.items() if k != "owner_organization_ref"}} for u in d["build03_base_units"]]
        ext = {"schema": L.SCHEMA, "organization_id": b2["organization_id"], "company_model_snapshot_hash": c1["snapshot_hash"], "actor_assignment_extension_hash": b2["extension_hash"],
               "units": unites, "relations": s["structure_relations"], "transitions": s["declared_transitions"]}
        ext["extension_hash"] = L.canonical_hash(ext)
        inst = max([s["reference_time_utc"], *[t["effective_at_utc"] for t in s["declared_transitions"] if isinstance(t.get("effective_at_utc"), str)]])
        r = L.project_organization_change(company_model_snapshot=c1, actor_assignment_extension=b2, organization_lifecycle_extension=ext, reference_time_utc=inst)
        err = sorted({x["code"] for x in r["diagnostics"] if x["category"] == "ERROR"})
        texte = json.dumps(r)
        sain = '"execution_authorized": true' not in texte and '"authority_granted": true' not in texte
        attendu = ATTENDUS_B03.get(s["scenario"])
        out.append((s["scenario"], _ok(sain and (attendu in err if attendu else not err)), f"{s['title']} ; " + (",".join(err) or "projection candidate")))
    return out


def genres_d_unites() -> list:
    import obsidia_product_organization_lifecycle_v1 as L
    r = _lire("P1_PRODUCT_BUILD03/BUILD03_ORGANIZATION_STRUCTURE.json")
    return [("genres d'unités représentables", _ok(set(r["representable_unit_kinds"]) == set(L.UNIT_KINDS)), f"{len(L.UNIT_KINDS)} genres"), ("aucune autorité accordée", _ok(r["authority_granted"] is False), "")]


def exemple_missions() -> list:
    """Exemple BUILD04 : l'organisation déclarée est représentée, analysée et ses empreintes natives revérifiées."""
    import obsidia_product_mission_delegation_review_v1 as M
    d = _lire("P1_PRODUCT_BUILD04/BUILD04_EXAMPLES_INPUT.json")
    env = U.enveloppe_build04(d)
    h = lambda k: M.canonical_hash({a: b for a, b in env[k].items() if a != "extension_hash"}) == env[k]["extension_hash"]  # noqa: E731
    import obsidia_product_structural_optimization_v1 as O
    return [("empreintes natives", _ok(all(h(k) for k in ("actor_assignment_extension", "organization_lifecycle_extension", "mission_extension"))), ""),
            ("représentation double", _ok(U.representer(env, source_ref="b04")["status"] == "REPRESENTATIONS_CONCORDANTES"), ""),
            ("analyse structurelle", _ok(O.analyze_structure(U.modele_structurel(env))["status"] == "ANALYZED"), "")]


def obligations(p: str) -> Callable[[], list]:
    def f() -> list:
        d = _lire(p)
        textes = "\n".join((V / x).read_text(encoding="utf-8") for x in LEAN)
        noms = d.get("new_lean_theorems") or (d.get("lean") or {}).get("theorems") or []
        out = [(n, _ok(re.search(rf"theorem\s+{re.escape(n)}\b", textes)), "énoncé présent dans une source Lean récupérée ; la compilation est un contrôle séparé (--lean)") for n in noms]
        return out + [(o["id"], "DOCUMENTAIRE", o["status"]) for o in d["obligations"]]
    return f


DOCUMENTAIRES = {
    CONV + "IR_CROSS_CODEX_CONVERGENCE_MATRIX.json": "10 concepts comparés entre Codex 1 et Codex 2",
    "P1_PRODUCT_BUILD02/BUILD02_SOURCE_MANIFEST.json": "manifeste d'un état antérieur des sources", "P1_PRODUCT_BUILD03/BUILD03_CAPABILITY_DELTA.json": "écart de capacités à un jalon",
    "P1_PRODUCT_BUILD04/BUILD04_PHASE2_STATUS.json": "état d'un jalon (voir Resources)", "P1_PRODUCT_BUILD05/BUILD05_PHASE2_STATUS.json": "état d'un jalon (voir Resources)",
    "P1_PRODUCT_BUILD05/BUILD05_PRODUCT_MATRIX.json": "matrice des 15 fonctionnalités à un jalon", "P1_PRODUCT_BUILD06/BUILD06_NATIVE_SUBMISSION_MATRIX.json": "organes natifs réellement appelés à BUILD06",
    "P1_PRODUCT_BUILD06/BUILD06_PHASE2_STATUS.json": "état d'un jalon", "P1_PRODUCT_BUILD06/BUILD06_PRODUCT_MATRIX.json": "matrice à un jalon",
    "P1_S35_S36_NATIVE_CONVERGENCE_REPORT/DEPENDENCIES_AND_BLOCKERS.json": "dépendances externes et blocages techniques, toujours ouverts",
    FORM + "IR_APPLICATION_REPRESENTATION_CORRESPONDENCE.json": "correspondances descriptives",
    FORM + "IR_NATIVE_FORMATION_RULE_EXTRACTION.json": "statistiques d'un corpus industriel non rejoué ici", FORM + "IR_NATIVE_ROUNDTRIP_RESULTS.json": "résultats consolidés d'autres registres",
    CAPI + "IR_NATIVE_GRAMMAR_KNOWLEDGE_CAPITALIZATION.json": "synthèse de connaissances ; ses contraintes JSON et XML sont rejouées par IR_NATIVE_CONSTRAINT_LEARNING_MATRIX",
}
REJEUX: dict[str, Callable[[], list]] = {
    MATH + "IR_DEDUPLICATED_COUNTEREXAMPLES.json": contre_exemples, MATH + "IR_EQUIVALENCE_CONTRACTS.json": equivalences, MATH + "IR_INVARIANT_RESEARCH.json": invariants,
    MATH + "IR_LEARNED_RULES_PROVENANCE.json": apprentissage(MATH + "IR_LEARNED_RULES_PROVENANCE.json"), MATH + "IR_STRUCTURAL_LEARNING_DEMONSTRATOR.json": apprentissage(MATH + "IR_STRUCTURAL_LEARNING_DEMONSTRATOR.json"),
    MATH + "IR_OPERATOR_SEMANTICS_CANDIDATE.json": operateurs, MATH + "IR_RELATION_COMPOSITION_CANDIDATE.json": composition_des_relations, MATH + "IR_REPRESENTATION_FORMATION_RULES.json": regles_de_formation,
    MATH + "IR_REVERSE_RECONSTRUCTION_CONTRACTS.json": reconstructions, MATH + "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json": obligations(MATH + "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json"),
    MATH + "IR_TRANSFORMATION_LAWS_CANDIDATE.json": lois_de_transformation, CONV + "IR_RELATION_ALGEBRA_CANDIDATE.json": algebre, CONV + "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json": obligations(CONV + "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json"),
    "P1_PRODUCT_BUILD03/BUILD03_EXAMPLES_INPUT.json": scenarios_build03, "P1_PRODUCT_BUILD03/BUILD03_ORGANIZATION_STRUCTURE.json": genres_d_unites, "P1_PRODUCT_BUILD04/BUILD04_EXAMPLES_INPUT.json": exemple_missions,
    ACQ + "IR_GENERATED_FORMAL_OBLIGATIONS.json": obligations(ACQ + "IR_GENERATED_FORMAL_OBLIGATIONS.json"), ACQ + "IR_NATIVE_CONSTRAINT_LEARNING_MATRIX.json": familles_de_contraintes,
    CONTR + "IR_DBUS_BINARY_FORMATION_LAWS.json": lois_dbus, CONTR + "IR_CROSS_CODEX_EXECUTABLE_COMPOSITION.json": composition_croisee, CONTR + "IR_GENERATED_FORMAL_OBLIGATIONS.json": obligations(CONTR + "IR_GENERATED_FORMAL_OBLIGATIONS.json"),
    FORM + "IR_RELATION_DERIVATION_RULES.json": derivation_des_relations, CAPI + "IR_GENERATED_FORMAL_OBLIGATIONS.json": obligations(CAPI + "IR_GENERATED_FORMAL_OBLIGATIONS.json"),
    CAPI + "IR_STRUCTURAL_TRANSFORMATION_LAW_REGISTRY.json": loi_de_cardinalite,
}


def compiler_lean(fichiers: tuple = LEAN, *, version: str = "v4.36.0") -> list[dict]:
    """Compile réellement les sources avec la version qu'elles exigent, avertissements traités en erreurs. Absente : NON_REJOUABLE, jamais « prouvé »."""
    lean = Path.home() / ".elan" / "toolchains" / f"leanprover--lean4---{version}" / "bin" / ("lean.exe" if shutil.which("cmd") else "lean")

    def un(p: str) -> dict:
        src = (V / p).read_text(encoding="utf-8")
        base = {"registre": p, "axiomes_ajoutes": bool(re.search(r"(?m)^\s*axiom\b", src)), "sorry": bool(re.search(r"\bsorry\b", src))}
        if not lean.is_file():
            return {**base, "verdict": "NON_REJOUABLE", "note": f"Lean {version} absent"}
        r = subprocess.run([str(lean), "-DwarningAsError=true", str(V / p)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return {**base, "verdict": _ok(r.returncode == 0 and not base["sorry"] and not base["axiomes_ajoutes"]), "code": r.returncode, "note": f"Lean {version}, avertissements en erreurs", "sortie_sha256": U.sha(r.stdout.encode())}
    with ThreadPoolExecutor(max_workers=3) as ex:
        return list(ex.map(un, fichiers))


def rejouer(*, lean: bool = False) -> dict:
    registres = []
    for p, f in REJEUX.items():
        lignes = f()
        registres.append({"registre": p, "regles": [{"regle": a, "verdict": b, "note": c} for a, b, c in lignes]})
    for p, note in DOCUMENTAIRES.items():
        _lire(p)
        registres.append({"registre": p, "regles": [{"regle": "document", "verdict": "DOCUMENTAIRE", "note": note}]})
    for x in (compiler_lean() if lean else [{"registre": p, "verdict": "NON_LANCE", "note": "ajouter --lean"} for p in LEAN]):
        registres.append({"registre": x["registre"], "regles": [{"regle": "compilation", **{k: v for k, v in x.items() if k != "registre"}}]})
    bilan: dict[str, int] = {}
    for r in registres:
        for x in r["regles"]:
            k = x["verdict"].split(":")[0]
            bilan[k] = bilan.get(k, 0) + 1
    return {"schema": "P1_REGISTRY_REPLAY_V1", "registres": registres, "nombre": len(registres), "bilan": dict(sorted(bilan.items())), "arbitrage": "aucun : une divergence est montrée, pas tranchée", **U.AUTORITE}
