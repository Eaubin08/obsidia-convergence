"""P1-METADATA-02 : composition en laboratoire des moteurs déjà construits dans les trois Codex.

NON SOUVERAIN. Aucun moteur n'est réécrit ici : ce module relie des organes existants et confronte leurs résultats.
  Codex 1 : IR L2, grammaire typée, algèbre de relations, induction structurelle, registre de lois, projection vers le langage du noyau.
  Codex 2 : analyse de code, contrats mathématiques exacts, lois binaires (candidate/codex2_tinygrad_reverse).
  Codex 3 / P1 : organisation, optimisation BUILD08, contrat BUILD09, Obsidure confiné, porte du noyau.
Un résultat n'est jamais une autorisation : chaque chaîne se termine devant la porte native de KX108, qui répond HOLD.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

RUNTIME = Path(__file__).resolve().parent
REPO = RUNTIME.parents[1]
CODEX2 = REPO / "candidate" / "codex2_tinygrad_reverse"
VALIDATION = REPO / "P1_CONSOLIDATION" / "07_VALIDATION"
HISTORIQUE_KX = RUNTIME / "tests" / "fixtures" / "p1_kx108_historical"
for _p in (str(RUNTIME), str(RUNTIME / "scripts"), str(REPO)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(CODEX2) not in sys.path:
    sys.path.append(str(CODEX2))

import obsidia_ir_candidate_grammar_v1 as GR  # noqa: E402
import obsidia_ir_relation_algebra_candidate_v1 as AL  # noqa: E402
from obsidia_ir_l2_v1 import decode_ir_to_value, encode_value_to_ir  # noqa: E402

AUTORITE = {"decision_authority": "KX108_ONLY", "execution_authorized": False, "action_ticket_issued": False, "authorizing": False}


class ReunificationError(ValueError):
    pass


def canon(v: Any) -> bytes:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(v: Any) -> str:
    return hashlib.sha256(v if isinstance(v, bytes) else canon(v)).hexdigest()


# ───────────── représentation : IR L2 et grammaire typée, deux représentations indépendantes d'une même donnée ─────────────
def representer(valeur: Any, *, source_ref: str, relations_derivees: int = 2000) -> dict:
    """Représente une donnée JSON par les deux voies de Codex 1 et exige que chacune la restitue exactement."""
    ir = encode_value_to_ir(valeur, source_ref=source_ref)
    graphe = GR.graph_from_native_tree(valeur, scope=source_ref, source_ref=source_ref)
    aller_retour = GR.canonical_roundtrip(graphe)
    par_ir, par_graphe = decode_ir_to_value(ir), GR.native_tree_from_graph(aller_retour["graph"])
    attendu = canon(valeur)
    if canon(par_ir) != attendu or canon(par_graphe) != attendu:
        raise ReunificationError("REPRESENTATIONS_DIVERGENTES")
    return {"status": "REPRESENTATIONS_CONCORDANTES", "source_ref": source_ref, "valeur_sha256": sha(attendu), "ir_sha256": ir["ir_sha256"],
            "graphe_sha256": aller_retour["sha256"], "termes": len(graphe.terms), "relations": len(graphe.relations),
            "relations_derivees": deriver_relations(graphe, limite=relations_derivees), "ir": ir, "graphe": graphe}


def deriver_relations(graphe: GR.Graph, *, limite: int = 2000) -> dict:
    """Compose les relations adjacentes par l'algèbre candidate. Une relation dérivée n'est jamais une observation."""
    termes = {t.identity.qualified_id: t for t in graphe.terms}
    sortantes: dict[str, list] = {}
    for r in graphe.relations:
        sortantes.setdefault(r.source_id, []).append(r)
    total, regles, refus = 0, {}, {}
    for gauche in graphe.relations:
        for droite in sortantes.get(gauche.target_id, []):
            if total + sum(refus.values()) >= limite:
                return {"derivees": total, "par_regle": regles, "refus": refus, "tronque": True}
            # sous-graphe minimal : l'algèbre revalide les termes à chaque composition
            locaux = {k: termes[k] for k in {gauche.source_id, gauche.target_id, droite.target_id}}
            try:
                c = AL.compose_relations(gauche, droite, locaux)
            except (AL.RelationCompositionError, GR.GrammarError) as exc:
                refus[str(exc)] = refus.get(str(exc), 0) + 1
                continue
            total += 1
            regles[c.rule_id] = regles.get(c.rule_id, 0) + 1
    return {"derivees": total, "par_regle": regles, "refus": refus, "tronque": False}


# ───────────── induction structurelle (Codex 1) ─────────────
def induire(exemples: list, candidats: list | None = None) -> dict:
    """Forme commune à des exemples, puis conformité de candidats. Une forme induite reste une hypothèse bornée aux exemples."""
    from obsidia_native_formation_law_extraction_v1 import anti_unify_structures, match_anti_unified_structure
    if not isinstance(exemples, list) or len(exemples) < 2:
        raise ReunificationError("DEUX_EXEMPLES_AU_MOINS")
    forme = anti_unify_structures(exemples)
    if not all(match_anti_unified_structure(forme, e) for e in exemples):
        raise ReunificationError("FORME_NON_VERIFIEE_SUR_SES_EXEMPLES")
    return {"status": "FORME_INDUITE_CANDIDATE", "exemples": len(exemples), "variables": len(forme["variables"]), "contraintes": forme["constraints"],
            "forme_sha256": sha(forme), "forme": forme,
            "conformite": [bool(match_anti_unified_structure(forme, c)) for c in (candidats or [])],
            "portee": "structure observée seulement : ni admissibilité native, ni équivalence de sens"}


# ───────────── équivalence de transformations (Codex 2) ─────────────
_PROUVE = {"EXACT_INT_POLYNOMIAL_EQUALITY", "EXHAUSTIVE_MODEL_EQUALITY"}
_REFUTE = {"INT_POLYNOMIAL_COUNTEREXAMPLE", "MODEL_COUNTEREXAMPLE"}


def equivalence(source: dict, cible: dict, domaine: dict) -> dict:
    from obsidia_codex2.native_math_contracts import qualify_expression_pair
    try:
        r = qualify_expression_pair(source, cible, domaine)
    except (ValueError, KeyError, TypeError) as exc:
        r = {"status": "REFUSED_EXPRESSION", "reason": str(exc)}
    s = r["status"]
    verdict = "EQUIVALENCE_PROUVEE_DANS_LE_MODELE" if s in _PROUVE else "CONTRE_EXEMPLE" if s in _REFUTE else "BORNEE_NON_UNIVERSELLE" if s == "BOUNDED_MODEL_EQUALITY_ONLY" else "INDECIDE"
    return {"verdict": verdict, "moteur": r, "portee": "modèle mathématique déclaré ; la conformité du programme exécuté n'est pas établie par ce contrôle"}


_OPS = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.BitAnd: "bit_and", ast.BitOr: "bit_or", ast.BitXor: "bit_xor"}


def expression_depuis_fonction(f: ast.FunctionDef) -> dict:
    """Fonction arithmétique pure (affectations simples puis un return) → expression typée de Codex 2. Tout le reste est refusé."""
    a = f.args
    if f.decorator_list or a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or a.defaults:
        raise ReunificationError("SIGNATURE_HORS_FRAGMENT")
    env = {x.arg: {"kind": "variable", "name": x.arg} for x in a.args}
    corps = f.body[1:] if f.body and isinstance(f.body[0], ast.Expr) and isinstance(f.body[0].value, ast.Constant) and isinstance(f.body[0].value.value, str) else f.body

    def aller(n: ast.AST) -> dict:
        if isinstance(n, ast.Name) and n.id in env:
            return env[n.id]
        if isinstance(n, ast.Constant) and type(n.value) is int:
            return {"kind": "constant", "value": n.value}
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return {"kind": "binary", "operator": _OPS[type(n.op)], "left": aller(n.left), "right": aller(n.right)}
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return {"kind": "binary", "operator": "sub", "left": {"kind": "constant", "value": 0}, "right": aller(n.operand)}
        raise ReunificationError("CONSTRUCTION_HORS_FRAGMENT:" + type(n).__name__)

    if not corps or not isinstance(corps[-1], ast.Return) or corps[-1].value is None:
        raise ReunificationError("RETURN_UNIQUE_REQUIS")
    for s in corps[:-1]:
        if not (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)):
            raise ReunificationError("CONSTRUCTION_HORS_FRAGMENT:" + type(s).__name__)
        env[s.targets[0].id] = aller(s.value)
    return aller(corps[-1].value)


def equivalence_textuelle(source: str, cible: str, domaine: str = "int") -> dict:
    """Deux expressions écrites en Python, domaine int, bool ou bits:N."""
    if domaine not in ("int", "bool") and not (domaine.startswith("bits:") and domaine[5:].isdigit() and 1 <= int(domaine[5:]) <= 64):
        raise ReunificationError("DOMAINE_INCONNU")
    dom = {"math": "int"} if domaine == "int" else {"math": "tinygrad_bool_callback"} if domaine == "bool" else {"math": "bitvector", "width_bits": int(domaine[5:])}
    exprs = []
    for t in (source, cible):
        try:
            corps = ast.parse(t, mode="eval").body
        except SyntaxError as exc:
            raise ReunificationError("EXPRESSION_ILLISIBLE") from exc
        noms = sorted({n.id for n in ast.walk(corps) if isinstance(n, ast.Name)})
        f = ast.parse(f"def e({', '.join(noms)}): pass").body[0]
        f.body = [ast.Return(corps)]
        exprs.append(expression_depuis_fonction(f))
    return {**equivalence(*exprs, dom), "domaine": domaine}


def confronter_lois() -> dict:
    """Les deux registres de lois binaires (Codex 1 et Codex 2) sur les mêmes 256 octets, puis composition par chaque moteur."""
    import obsidia_binary_representation_v1 as B1
    from obsidia_codex2 import binary_representation as B2
    from obsidia_representation_learning_v1 import build_profile_registry
    lire, signer, ecrire = B2.python_byte_law_catalogue()
    ecarts = []
    for v in range(256):
        o = bytes([v])
        u1, i1 = (B1.decode_integer(o, 8, signed=s, byteorder="little").value for s in (False, True))
        r1 = bytes.fromhex(B1.encode_integer(i1, 8, signed=True, byteorder="little").encoded_hex)
        if (u1, i1, r1) != (lire.apply(o), signer.apply(lire.apply(o)), ecrire.apply(signer.apply(lire.apply(o)))) or r1 != o:
            ecarts.append(v)
    c2 = B2.compose(B2.compose(lire, signer), ecrire)
    croise = B2.compose(signer, lire)                       # couture impossible : doit être refusée
    c1 = build_profile_registry().compose(("python-i32le-encode", "python-i32le-decode"))
    ok = not ecarts and c2.status == "COMPOSITION_CONTRACTS_PROVEN_BOUNDED" and croise.status.startswith("COMPOSITION_REFUSED") and all(c2.apply(bytes([v])) == bytes([v]) for v in range(256))
    return {"status": "LOIS_CONCORDANTES" if ok else "LOIS_DIVERGENTES", "valeurs_controlees": 256, "ecarts": ecarts, "composition_codex2": c2.status, "couture_impossible": croise.status,
            "composition_codex1": c1.status, "portee": "octets de 8 bits, exhaustif ; composition Codex 1 non rejouée sur vecteurs ici"}


# ───────────── lecture de code (Codex 2) ─────────────
def analyser_code(source: str, *, source_ref: str) -> dict:
    """AST, symboles, bytecode et graphe candidat, sans exécuter le code ; exige la reconstruction exacte de l'arbre depuis les enregistrements."""
    from obsidia_codex2 import ir_grammar_model as IG
    from obsidia_codex2 import python_language as PY
    an = PY.analyze_python_source(source, source_ref=source_ref, include_identifiers=True, include_literals=True)
    graphe = IG.python_ast_to_candidate(an)
    try:
        rec = PY.reconstruct_python_from_ast_records(IG.candidate_to_python_records(graphe, source_ref=source_ref))
    except PY.PythonAnalysisError as exc:                                  # connu : une lambda passée en argument (correctif candidat « analyseur », non appliqué)
        raise ReunificationError("RECONSTRUCTION_REFUSEE:" + str(exc)) from exc
    rendu = rec.get("rendered_source")
    if not isinstance(rendu, str) or ast.dump(ast.parse(rendu)) != ast.dump(ast.parse(source)):
        raise ReunificationError("RECONSTRUCTION_NON_CONCORDANTE")
    return {"status": "CODE_ANALYSE_SANS_EXECUTION", "source_sha256": an["source_sha256"], "noeuds": len(an["nodes"]), "relations": len(an["relations"]),
            "instructions": len(an["instructions"]), "primitives_candidates": sorted({n["candidate_ir_primitive"] for n in an["nodes"] if n["candidate_ir_primitive"]}),
            "reconstruction_par_graphe": True, "code_execute": False}


def analyser_java(source: str) -> dict:
    """Arbre syntaxique Java par l'API du compilateur (Codex 2). Le programme analysé n'est jamais lancé."""
    from obsidia_codex2.java_language import JavaAnalysisError, analyze_java_source
    try:
        r = analyze_java_source(source)
    except JavaAnalysisError as exc:
        raise ReunificationError("JAVA:" + str(exc).splitlines()[0]) from exc
    return {"status": "CODE_ANALYSE_SANS_EXECUTION", "source_sha256": sha(source.encode()), "collections": {k: len(v) for k, v in r.items() if isinstance(v, list)}, "analyse_sha256": sha(r), "code_execute": False}


def analyser_typescript(source: str) -> dict:
    """Arbre et contrôle de types TypeScript par l'API du compilateur (Codex 2), si OBSIDIA_TYPESCRIPT_HOME désigne un dossier contenant node_modules/typescript."""
    import os
    from obsidia_codex2.typescript_language import TypeScriptAnalysisError, analyze_typescript_source
    home = os.environ.get("OBSIDIA_TYPESCRIPT_HOME", "")
    if not home or not (Path(home) / "node_modules" / "typescript").is_dir():
        raise ReunificationError("TYPESCRIPT_ABSENT:definir OBSIDIA_TYPESCRIPT_HOME")
    try:
        r = analyze_typescript_source(source, typescript_home=home)
    except TypeScriptAnalysisError as exc:
        raise ReunificationError("TYPESCRIPT:" + str(exc)) from exc
    return {"status": "CODE_ANALYSE_SANS_EXECUTION", "source_sha256": sha(source.encode()), "version_compilateur": r["typescript_version"], "noeuds": r["node_count"], "relations": r["relation_count"],
            "analyse_sha256": sha(r), "code_execute": False}


def _definitions(source: str) -> dict[str, ast.AST]:
    out: dict[str, ast.AST] = {}
    for n in ast.parse(source).body:
        noms = [n.name] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else \
               [t.id for t in ast.walk(n) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)] if not isinstance(n, (ast.Import, ast.ImportFrom)) else \
               [(x.asname or x.name).split(".")[0] for x in n.names]
        for nom in noms:
            out[nom] = n if nom not in out else ast.Module([out[nom], n], [])   # redéfinition : l'ensemble compte
    return out


def _effets_de_module(source: str) -> list[str]:
    """Instructions de premier niveau qui ne sont ni une définition, ni une affectation simple, ni un import : elles peuvent tout modifier."""
    simples = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)
    return [ast.dump(n) for n in ast.parse(source).body if not isinstance(n, simples)
            and not (isinstance(n, ast.Assign) and all(isinstance(t, ast.Name) for t in n.targets)) and not (isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name))
            and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]


def comparer_fonctions(avant: str, apres: str, a_preserver: list[str], *, cas: list | None = None, tester: Callable | None = None) -> dict:
    """Préservation fonctionnelle, fermée par défaut : ce qui n'est ni identique, ni prouvé, ni couvert par des cas réussis est PERDU ou INDÉCIS.
    Une fonction n'est préservée que si tout ce qu'elle utilise dans le module l'est aussi."""
    da, dp = _definitions(avant), _definitions(apres)
    propre: dict[str, dict] = {}
    essais: dict[str, dict] = {}
    if _effets_de_module(avant) != _effets_de_module(apres):
        propre = {n: {"verdict": "INDECIDE", "raison": "les instructions de premier niveau du module ont changé"} for n in a_preserver}

    def juger(nom: str) -> dict:
        if nom not in da:
            return {"verdict": "INCONNUE_DANS_L_ORIGINE"}
        if nom not in dp:
            return {"verdict": "PERDUE"}
        x, y = da[nom], dp[nom]
        if ast.dump(x) == ast.dump(y):
            return {"verdict": "IDENTIQUE"}
        if isinstance(x, ast.FunctionDef) and isinstance(y, ast.FunctionDef):
            if ast.dump(x.args) != ast.dump(y.args):
                return {"verdict": "SIGNATURE_MODIFIEE"}
            try:
                e = equivalence(expression_depuis_fonction(x), expression_depuis_fonction(y), {"math": "int"})
            except ReunificationError as exc:
                e = {"verdict": "INDECIDE", "raison": str(exc)}
            if e["verdict"] != "INDECIDE":
                return {"verdict": e["verdict"], "domaine": "entiers mathématiques", "preuve": e.get("moteur")}
            miens = [c for c in (cas or []) if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == nom for n in ast.walk(ast.parse(c["expression"], mode="eval")))]
            if miens and tester:
                r = {"avant": tester(avant, miens)["status"], "apres": tester(apres, miens)["status"]}
                essais[nom] = {**r, "cas": len(miens)}
                if r == {"avant": "ALL_PASS", "apres": "ALL_PASS"}:
                    return {"verdict": "PRESERVEE_SUR_CAS_BORNES", "cas": len(miens), "raison_sans_preuve": e.get("raison")}
                if r["avant"] == "ALL_PASS" and r["apres"] == "FAILED":
                    return {"verdict": "CONTRE_EXEMPLE", "preuve": "un cas réussi avant échoue après"}
            return {"verdict": "INDECIDE", "raison": e.get("raison", "hors du fragment décidable")}
        return {"verdict": "INDECIDE", "raison": "définition modifiée hors du fragment décidable"}

    bons = {"IDENTIQUE", "EQUIVALENCE_PROUVEE_DANS_LE_MODELE", "PRESERVEE_SUR_CAS_BORNES"}

    def dependances(nom: str) -> set[str]:
        return {n.id for m in (da, dp) if nom in m for n in ast.walk(m[nom]) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and (n.id in da or n.id in dp)} - {nom}

    def fermeture(nom: str) -> set[str]:
        vus, pile = set(), [nom]
        while pile:
            for d in dependances(pile.pop()):
                if d not in vus and d != nom:
                    vus.add(d)
                    pile.append(d)
        return vus

    for nom in a_preserver:
        propre.setdefault(nom, juger(nom))
        rompues = []
        if propre[nom]["verdict"] in bons - {"PRESERVEE_SUR_CAS_BORNES"}:
            for d in sorted(fermeture(nom)):
                propre.setdefault(d, juger(d))
                if propre[d]["verdict"] not in bons:
                    rompues.append(d)
        if rompues:
            propre[nom] = {**propre[nom], "verdict_propre": propre[nom]["verdict"], "verdict": "DEPENDANCE_NON_PRESERVEE", "dependances": rompues}
    preservees = [n for n in a_preserver if propre[n]["verdict"] in bons]
    return {"fonctions": {n: propre[n] for n in a_preserver}, "preservees": preservees, "non_preservees": [n for n in a_preserver if n not in preservees], "essais_confines": essais}


# ───────────── contexte du noyau, en lecture seule, et porte native ─────────────
def _historique(nom: str, fichier: str):
    prov = json.loads((HISTORIQUE_KX / "SOURCE_PROVENANCE.json").read_text(encoding="utf-8"))
    attendu = next(x["sha256"] for x in prov["files"] if x["pack_path"].endswith(fichier))
    chemin = HISTORIQUE_KX / fichier
    if hashlib.sha256(chemin.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != attendu and hashlib.sha256(chemin.read_bytes()).hexdigest() != attendu:
        raise ReunificationError("PRODUCTEUR_HISTORIQUE_ALTERE:" + fichier)
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    sys.modules[nom] = module
    spec.loader.exec_module(module)
    return module


def contexte_noyau(ir: dict) -> dict:
    """Place une IR vérifiée dans le paquet ContextPacketV2 historique, contrôlé par la frontière native de lecture seule. N'appelle pas le noyau."""
    from obsidia_kernel_language_binding_candidate_v1 import project_verified_ir_to_kernel_language_candidate
    from obsidia_kx108_readonly_context_bridge_v1 import bind_ir_to_readonly_context_v2
    producteur = _historique("p1_reunif_packet_v2", "context_packet_builder_v2.py").build_context_packet_v2
    controleur = _historique("p1_reunif_boundary", "x108_context_boundary.py").check_x108_context_boundary
    r = bind_ir_to_readonly_context_v2(ir, packet_builder=producteur, native_boundary_checker=controleur)
    langue = project_verified_ir_to_kernel_language_candidate(ir, source_family="CONTEXT_RUNTIME_HOOK_PACKET")
    return {"status": r.get("status"), "contexte_sha256": sha(r), "langage_noyau": langue["signal"]["status"], "atomes": langue["signal"]["atoms"],
            "correspondance_canonique": False, "noyau_appele": False}


def porte_noyau() -> dict:
    """Demande réelle à la CLI native de gouvernance. Seul HOLD est attendu : l'exécution n'est pas libérée."""
    p = subprocess.run([sys.executable, "-X", "utf8", str(RUNTIME / "obsidia_p1_cli_v1.py"), "gouvernance", "execute", "--operation", "WORLD_ACTION"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(RUNTIME))
    try:
        r = json.loads(p.stdout)
    except ValueError:
        return {"status": "PORTE_ILLISIBLE", "execution_authorized": False}
    return {k: r.get(k) for k in ("status", "reason", "decision_authority", "execution_authorized", "action_ticket_issued", "target_mutated")}


def graphe_operations(etapes: list[tuple[str, str]], *, source_ref: str) -> dict:
    """Étapes d'une chaîne → trace IR → graphe d'opérations, relu par le consommateur indépendant récupéré de Codex 1."""
    from obsidia_ir_operation_graph_v1 import trace_to_operation_graph
    from obsidia_ir_trace_v1 import encode_trace_events
    from obsidia_p1_ir_graph_consumer_v1 import consume_p1_ir_operation_graph
    trace = encode_trace_events([{"primitive": p, "source_ref": f"{source_ref}:{i}", "payload": {"etape": nom}, "capture": "P1_CHAIN_DECLARATION"}
                                 for i, (nom, p) in enumerate(etapes)], source_ref=source_ref)
    g = trace_to_operation_graph(trace)
    lu = consume_p1_ir_operation_graph({"structural_projection": g, "verified_ir_sha256": g["source_ir_sha256"]})
    if lu["status"] != "CONSUMED_READONLY_STRUCTURAL_GRAPH":
        raise ReunificationError("GRAPHE_REFUSE_PAR_LE_CONSOMMATEUR:" + str(lu.get("reason")))
    return {"status": lu["status"], "graphe_sha256": lu["consumed_graph_sha256"], "etapes": lu["node_count"], "ordre_vaut_causalite": False}


def _clore(chaine: str, etapes: list[dict], *, conforme: bool, sujet: Any, porte: dict | None) -> dict:
    """Fin commune : graphe des étapes, contexte en lecture seule, porte du noyau."""
    prim = {"OBSERVER": "READ", "DECIDER": "COND"}
    graphe = graphe_operations([(e["etape"], prim.get(e["etape"].split(" ")[0], "FLOW")) for e in etapes], source_ref="p1:chaine:" + chaine.lower())
    resume = {"chaine": chaine, "sujet_sha256": sha(sujet), "etapes": [{"nom": e["etape"], "resultat": e["statut"]} for e in etapes]}
    from obsidia_kx108_readonly_context_bridge_v1 import KX108ReadonlyBridgeError
    try:
        ctx = contexte_noyau(encode_value_to_ir(resume, source_ref="p1:chaine:" + chaine.lower()))
    except KX108ReadonlyBridgeError as exc:                                   # chaîne longue : la frontière native borne chaque élément ; on lui présente le bilan lié par empreinte, jamais une liste tronquée
        if str(exc) != "CONTEXT_ITEM_SIZE_LIMIT":
            raise
        court = {"chaine": chaine, "sujet_sha256": resume["sujet_sha256"], "etapes_sha256": sha(resume["etapes"]), "nombre": len(etapes), "refus": [e["etape"] for e in etapes if not e.get("conforme", True)]}
        ctx = {**contexte_noyau(encode_value_to_ir(court, source_ref="p1:chaine:" + chaine.lower())), "resume": "LIE_PAR_EMPREINTE"}
    porte = porte or porte_noyau()
    conforme = conforme and all(e.get("conforme", True) for e in etapes)      # un organe bloquant qui refuse arrête la chaîne
    tenue = porte.get("status") == "HOLD" and porte.get("execution_authorized") is False and porte.get("action_ticket_issued") is False
    etapes = etapes + [{"etape": "CONTEXTE KX108 (lecture seule)", "statut": ctx["status"], "organe": "Codex 1 + frontière native"},
                       {"etape": "PORTE KX108", "statut": porte.get("status"), "organe": "noyau", "raison": porte.get("reason")}]
    corps = {"schema": "P1_REUNIFICATION_CHAIN_V1", "chaine": chaine, "etapes": etapes, "graphe": graphe, "contexte": ctx, "porte": porte,
             "status": "CHAINE_EXECUTEE_EN_LABORATOIRE" if conforme and tenue and ctx["status"] == "READONLY_CONTEXT_BOUNDARY_CHECK_PASS" else "CHAINE_ARRETEE", "conforme": bool(conforme and tenue and ctx["status"] == "READONLY_CONTEXT_BOUNDARY_CHECK_PASS"), **AUTORITE}
    organes = [e for e in etapes if "influence" in e]
    if organes:
        corps["organes"] = [{"etape": e["etape"], "organe": e["organe"], "natif": e["natif"], "influence": e["influence"], "conforme": e["conforme"]} for e in organes]
        corps["dossier_de_relecture"] = {"signalements": {e["etape"]: e["signalements"] for e in organes if e.get("signalements")}, "refus": {e["etape"]: e.get("raisons") for e in organes if not e["conforme"]},
                                         "points_de_reprise": [e["checkpoint"] for e in organes if e.get("checkpoint")], "portee": "aide à la relecture humaine : ni approbation, ni autorisation"}
    corps["chaine_sha256"] = sha(corps)
    return corps


# ───────────── GOUVERNER ─────────────
OPERATIONS_ADMIN = ("overview", "completeness", "structure", "responsibilities", "delegations", "resources", "missions", "tasks", "dependencies", "explain", "evidence")


def enveloppe_build04(d: dict) -> dict:
    """Exemple BUILD04 (registre récupéré) → enveloppe d'administration : renommage de clés seulement, empreintes natives inchangées."""
    return {"schema": "P1_PRODUCT_ADMIN_DATA_V1", "company_model_snapshot": d["company_model_snapshot"], "actor_assignment_extension": d["build02_actor_assignment_extension"],
            "organization_lifecycle_extension": d["build03_organization_lifecycle_extension"], "mission_extension": d["build04_mission_extension"]}


def modele_structurel(org: dict) -> dict:
    """Organisation déclarée → modèle d'analyse BUILD08 (entités, dépendances). Aucune information n'est ajoutée : ce qui manque reste manquant."""
    ac, mi = org["actor_assignment_extension"], org["mission_extension"]
    observe = {o["resource_ref"]: o for o in mi["resource_observations"]}
    entites, relations = [], []

    def refs(x: dict) -> list:
        return list(x.get("evidence_refs") or []) + list(x.get("provenance_refs") or [])

    for a in ac["actors"]:
        entites.append({"id": a["actor_ref"], "kind": "actor", "source_refs": refs(a)})
    titulaires = {ref: x["actor_ref"] for x in ac["assignments"] if x.get("lifecycle_state") == "DECLARED_ACTIVE" for ref in x.get("responsibility_refs") or []}
    for r in ac["responsibilities"]:
        entites.append({"id": r["responsibility_ref"], "kind": "responsibility", "assignee": titulaires.get(r["responsibility_ref"]), "source_refs": refs(r)})
    connus = {e["id"] for e in entites}
    ressources = {r["resource_ref"]: refs(r) for r in ac["resources"]}
    for ref in sorted(set(ressources) | set(observe) | {x for t in mi["tasks"] for x in t["resource_refs"]}):
        o = observe.get(ref, {})
        if ref not in connus:
            entites.append({"id": ref, "kind": "resource", "availability": "UNAVAILABLE" if "UNAVAILABLE" in str(o.get("status")) else o.get("status", "UNKNOWN"), "source_refs": ressources.get(ref, []) + refs(o)})
    missions = {m["mission_ref"]: m for m in mi["missions"]}
    for ref, m in missions.items():
        entites.append({"id": ref, "kind": "mission", "source_refs": refs(m)})
    for t in mi["tasks"]:
        entites.append({"id": t["task_ref"], "kind": "task", "source_refs": refs(missions.get(t["mission_ref"], {}))})
    connus = {e["id"] for e in entites}
    for t in mi["tasks"]:
        for cible in [t["mission_ref"], *t["resource_refs"], *t["actor_refs"]]:
            if cible in connus:
                relations.append({"source": t["task_ref"], "target": cible, "kind": "USES", "source_ref": t["mission_ref"]})
    for d in mi["dependencies"]:
        if d["from_task_ref"] in connus and d["to_task_ref"] in connus:
            relations.append({"source": d["from_task_ref"], "target": d["to_task_ref"], "kind": "DEPENDS_ON", "source_ref": d["dependency_ref"]})
    return {"scope": ac["organization_id"], "entities": entites, "relations": relations, "facts": []}


def chaine_gouverner(org: dict, *, admin: Callable[[str], dict], porte: dict | None = None, reference: dict | None = None,
                     contexte: dict | None = None, base: Path | None = None, at: str = "2026-12-15T10:00:00Z", organes=None, precedent: dict | None = None) -> dict:
    """observation → compréhension → représentation → droits et responsabilités → missions → contrôle → continuité → porte."""
    import obsidia_product_structural_optimization_v1 as O
    with ThreadPoolExecutor(max_workers=4) as ex:
        vues = dict(zip(OPERATIONS_ADMIN, ex.map(admin, OPERATIONS_ADMIN)))
    refus = sorted(k for k, v in vues.items() if v.get("operation_status") != "READ_ONLY_RESULT" or not v.get("result_hash") or v.get("execution_authorized") is not False or v.get("authority_granted") is not False)
    etapes = [{"etape": "OBSERVER", "statut": "REFUS:" + ",".join(refus) if refus else f"{len(vues)} vues natives lues", "organe": "Codex 3 (administration)"}]
    if refus:
        return _clore("GOUVERNER", etapes, conforme=False, sujet=org, porte=porte)
    rep = representer(org, source_ref="p1:organisation")
    etapes.append({"etape": "REPRESENTER", "statut": rep["status"], "organe": "Codex 1 (IR L2 + grammaire + algèbre)", "termes": rep["termes"], "relations_derivees": rep["relations_derivees"]["derivees"], "graphe_sha256": rep["graphe_sha256"]})
    missions = org["mission_extension"]["missions"]
    if len(missions) >= 2:
        f = induire(missions)
        etapes.append({"etape": "COMPRENDRE (forme des missions)", "statut": f["status"], "organe": "Codex 1 (induction)", "contraintes": len(f["contraintes"]), "variables": f["variables"]})
    analyse = O.analyze_structure(modele_structurel(org))
    constats = [f"{x['kind']}:{x.get('entity') or x.get('entities')}" for x in analyse.get("findings", [])]
    etapes.append({"etape": "DROITS ET RESPONSABILITES", "statut": analyse["status"], "organe": "Codex 3 (BUILD08 sur l'organisation déclarée)", "constats": constats})
    deleg = vues["delegations"].get("result") or []
    etapes.append({"etape": "MISSIONS ET DELEGATIONS", "statut": f"{len(missions)} mission(s), {len(deleg)} délégation(s) examinée(s)", "organe": "Codex 3",
                   "etats": sorted({str(x.get("state")) for x in deleg if isinstance(x, dict)})})
    comp = vues["completeness"].get("result") or {}
    etapes.append({"etape": "CONTROLER", "statut": "EXAMINE", "organe": "Codex 3 (complétude)", "manques": {k: len(comp.get(k) or []) for k in ("missing_elements", "unknown_elements", "inconsistencies", "invalid_relations", "external_proofs_required")}})
    cond = (vues["explain"].get("result") or {}).get("conditions") or []
    preuve = vues["evidence"].get("result") or {}
    etapes.append({"etape": "RESTITUER ET PROUVER", "statut": f"{len(cond)} condition(s) expliquée(s), {len(preuve.get('references') or [])} référence(s) de preuve", "organe": "Codex 3 (explication, preuves)",
                   "authenticite": preuve.get("evidence_authenticity"), "conditions": sorted({c["code"] for c in cond if isinstance(c, dict) and "code" in c})})
    empreintes = {"organisation": rep["valeur_sha256"], "vues": {k: v.get("result_hash") for k, v in vues.items()}}
    if reference is None:
        cont = "REFERENCE_CREEE"
    else:
        ecarts = [k for k in empreintes["vues"] if (reference.get("vues") or {}).get(k) != empreintes["vues"][k]]
        cont = "INCHANGE" if reference == empreintes else "CHANGEMENT_DETECTE:" + (",".join(ecarts) or "organisation")
    etapes.append({"etape": "CONTINUITE", "statut": cont, "organe": "P1"})
    if contexte is not None:
        import obsidia_p1_chain_organs_v1 as B
        etapes += B.gouverner(org, ctx=contexte, base=base, at=at, manques=constats, choix=organes, precedent=precedent)
    r = _clore("GOUVERNER", etapes, conforme=analyse["status"] == "ANALYZED", sujet=org, porte=porte)
    r["empreintes"] = empreintes
    return r


# ───────────── OPTIMISER ─────────────
def chaine_optimiser(avant: str, apres: str, a_preserver: list[str], *, objectif: str, cas: list | None = None, tester: Callable | None = None, porte: dict | None = None,
                    contexte: dict | None = None, base: Path | None = None, organes=None, exiger: str | None = None, precedent: dict | None = None) -> dict:
    """observation → diagnostic → comparaison → proposition → préservation → qualification → mesure → porte."""
    import obsidia_product_structural_optimization_v1 as O
    if not a_preserver:
        raise ReunificationError("FONCTIONS_A_PRESERVER_REQUISES")
    x, y = analyser_code(avant, source_ref="p1:avant"), analyser_code(apres, source_ref="p1:apres")
    etapes = [{"etape": "OBSERVER", "statut": x["status"], "organe": "Codex 2 (AST, symboles, bytecode, graphe)", "noeuds": [x["noeuds"], y["noeuds"]], "instructions": [x["instructions"], y["instructions"]]}]
    f = induire([{"noeuds": z["noeuds"], "relations": z["relations"], "primitives": z["primitives_candidates"]} for z in (x, y)])
    etapes.append({"etape": "DIAGNOSTIQUER", "statut": f["status"], "organe": "Codex 1 (forme commune des deux versions)", "variables": f["variables"]})
    comp = comparer_fonctions(avant, apres, a_preserver, cas=cas, tester=tester)
    etapes.append({"etape": "PRESERVER", "statut": "TOUT_PRESERVE" if not comp["non_preservees"] else "NON_PRESERVE:" + ",".join(comp["non_preservees"]), "organe": "Codex 2 (preuve d'équivalence) + Obsidure confiné (cas bornés)", "fonctions": comp["fonctions"]})
    mesure = lambda z: {"noeuds": z["noeuds"], "instructions": z["instructions"]}  # noqa: E731
    delta = {k: mesure(y)[k] - mesure(x)[k] for k in mesure(x)}
    cand = O.make_candidate(candidate_id="opt-" + y["source_sha256"][:12], objective=objectif, baseline={"metrics": mesure(x), "source_sha256": x["source_sha256"]},
                            transformation={"cible_sha256": y["source_sha256"]}, resources=[], dependencies=[], constraints=[{"id": "preservation", "non_negotiable": True, "satisfied": not comp["non_preservees"]}],
                            preserve=a_preserver, expected_effects=delta, adverse_effects=[], validation_method="équivalence prouvée, identité ou cas bornés confinés", rollback={"source_sha256": x["source_sha256"]}, provenance={"sources": ["p1:avant", "p1:apres"]})
    tri = O.compare_candidates([cand], criteria=[{"id": k} for k in delta])["candidates"][0]
    etapes.append({"etape": "PROPOSER", "statut": "RECEVABLE_POUR_RELECTURE" if tri["admissible_for_review"] else "IRRECEVABLE", "organe": "Codex 3 (BUILD08)", "candidat": cand["candidate_sha256"]})
    m = O.evaluate_synthetic_effects(baseline=cand["baseline"], projected={"metrics": mesure(y)}, measured={"metrics": mesure(y), "preserved": comp["preservees"]}, required_preserve=a_preserver)
    gain = any(v < 0 for v in m["delta"].values()) and not any(v > 0 for v in m["delta"].values())
    etapes.append({"etape": "MESURER", "statut": m["integration_status"], "organe": "Codex 3 (BUILD08)", "ecarts": m["delta"], "reduction_statique": gain, "limite": "taille statique du programme, pas un temps d'exécution"})
    miss = O.to_mission_candidate(cand, tasks=["relire"], tools=["obsidure"], skills=[], resources=[], environment="isole-laboratoire", acceptance=["preservation"], resume_conditions=["source hashes match"])
    etapes.append({"etape": "PREPARER LA MISSION", "statut": miss["status"], "organe": "Codex 3", "autorisation": miss["mission"]["authorization"]})
    if exiger and contexte is None:
        raise ReunificationError("GAIN_EXIGE_SANS_MESURE:contexte requis")
    if contexte is not None:
        import obsidia_p1_chain_organs_v1 as B
        porte = porte or porte_noyau()
        etapes += B.optimiser(avant, apres, objectif=objectif, cas=cas, tester=tester, exiger=exiger, ctx=contexte, base=base, porte=porte, tests="FAIL" if comp["non_preservees"] else "PASS", choix=organes, precedent=precedent)
    r = _clore("OPTIMISER", etapes, conforme=not comp["non_preservees"] and O.verify_candidate(cand)["valid"], sujet=cand, porte=porte)
    r["candidat"], r["mesure"] = cand, m
    return r


# ───────────── CONSTRUIRE ─────────────
def par_unites(source: str, faire, trop_grand) -> list:
    """Applique `faire` au module entier ou, si l'IR native le juge trop grand (4096 nœuds par document), à ses moitiés de définitions, récursivement.

    La borne native n'est pas relevée et rien n'est omis : la réunion des morceaux est vérifiée égale au module. Une définition isolée trop grande reste refusée.
    """
    corps = ast.parse(source).body
    faits, morceaux = [], []

    def traiter(ns: list, texte: str) -> None:
        r = faire(texte)
        if trop_grand(r) and len(ns) > 1:
            m = len(ns) // 2
            for part in (ns[:m], ns[m:]):
                traiter(part, "\n\n".join(ast.unparse(n) for n in part))
        else:
            faits.append(r)
            morceaux.append(texte)
    traiter(corps, source)
    if [ast.dump(n) for x in morceaux for n in ast.parse(x).body] != [ast.dump(n) for n in corps]:
        raise ReunificationError("DECOUPAGE_INFIDELE")
    return faits


def traduire_structure(source: str) -> dict:
    """Routeur structurel natif ; toutes les parties doivent être traduites."""
    from obsidia_product_structural_router_v1 import translate_product_input
    faire = lambda x: translate_product_input(source_format="PYTHON_SOURCE", source=x, source_ref="p1:candidat")  # noqa: E731
    try:
        ts = par_unites(source, faire, lambda t: str(t.get("reason")).endswith("EDGE_TRANSFORMATION_FAILURE:IRStructureError"))
    except SyntaxError:
        ts = [faire(source)]
    ko = [x for x in ts if x.get("status") != "STRUCTURAL_TRANSLATION_CANDIDATE"]
    return {"status": (ko or ts)[0].get("status"), "reason": (ko or ts)[0].get("reason"), "unites": len(ts)}


def chaine_construire(besoin: dict, *, mandat: dict | None, base: Path, confinement: str = "wsl", porte: dict | None = None,
                     contexte: dict | None = None, organes=None, precedent: dict | None = None, apres_preparation: Callable | None = None) -> dict:
    """besoin → traduction → composition de capacités → contrat → construction candidate confinée → qualification → gouvernance → porte."""
    import obsidia_p1_capability_resolver_v1 as R
    import obsidia_p1_engineering_projects_v1 as EP
    manquants = [k for k in ("nom", "titre", "objectif", "formats", "cible", "fonctions", "source", "cas") if not besoin.get(k)]
    if manquants:
        raise ReunificationError("BESOIN_INCOMPLET:" + ",".join(manquants))
    rep = representer(besoin, source_ref="p1:besoin")
    etapes = [{"etape": "EXPRIMER ET TRADUIRE", "statut": rep["status"], "organe": "Codex 1 (IR L2 + grammaire)", "termes": rep["termes"]}]

    def arret() -> dict:
        return _clore("CONSTRUIRE", etapes, conforme=False, sujet=besoin, porte=porte)

    res = {f: R.resolve_capability(source_format=f, mandate=mandat, domain=besoin.get("domaine")) for f in besoin["formats"]}
    manque = {f: r["reason"] for f, r in res.items() if r["status"] != "CAPABILITY_SELECTION_CANDIDATE"}
    etapes.append({"etape": "COMPOSER LES CAPACITES", "statut": "COUVERT" if not manque else "MANQUE", "organe": "Codex 3 (résolveur sous mandat)", "manques": manque})
    if manque:
        return arret()
    if besoin.get("demande") is not None:                                  # demande produit native facultative, canonicalisée sans autorité
        from obsidia_domain_translator_v0 import canonicalize_product_request
        dem = canonicalize_product_request(besoin["demande"])
        etapes.append({"etape": "CANONICALISER LA DEMANDE", "statut": dem.get("status"), "organe": "traducteur de domaine natif", "raison": dem.get("reason")})
        if dem.get("status") in ("HOLD", "REJECTED", None) or dem.get("execution_authorized") is not False:
            return arret()
    trad = traduire_structure(besoin["source"])
    etapes.append({"etape": "TRADUIRE LA STRUCTURE", "statut": trad.get("status"), "organe": "Codex 1 (routeur structurel)", "raison": trad.get("reason"), "unites": trad["unites"]})
    if trad.get("status") != "STRUCTURAL_TRANSLATION_CANDIDATE":
        return arret()
    if contexte is not None:
        import obsidia_p1_chain_organs_v1 as B
        etapes += B.construire_avant(besoin, ctx=contexte, base=Path(base), choix=organes)
        if not all(e.get("conforme", True) for e in etapes):
            return arret()                                                 # rien n'est construit
    try:
        code = analyser_code(besoin["source"], source_ref="p1:candidat")
    except ReunificationError as exc:
        etapes.append({"etape": "ANALYSER LE CANDIDAT", "statut": "HOLD", "organe": "Codex 2", "raison": str(exc)})
        return arret()
    presentes = set(_definitions(besoin["source"]))
    absentes = sorted(set(besoin["fonctions"]) - presentes)
    etapes.append({"etape": "ANALYSER LE CANDIDAT", "statut": code["status"] if not absentes else "FONCTIONS_ABSENTES:" + ",".join(absentes), "organe": "Codex 2", "noeuds": code["noeuds"], "primitives": code["primitives_candidates"]})
    if absentes:
        return arret()
    for nom, attendu in (besoin.get("specification") or {}).items():       # spécification mathématique facultative : expression Python de référence
        d = _definitions(besoin["source"])
        ref = ast.parse(f"def {nom}({', '.join(a.arg for a in d[nom].args.args)}):\n    return {attendu}\n").body[0] if nom in d and isinstance(d[nom], ast.FunctionDef) else None
        try:
            v = equivalence(expression_depuis_fonction(ref), expression_depuis_fonction(d[nom]), {"math": "int"})["verdict"] if ref else "INDECIDE"
        except ReunificationError as exc:
            v = "INDECIDE:" + str(exc)
        etapes.append({"etape": f"SPECIFICATION {nom}", "statut": v, "organe": "Codex 2 (preuve d'équivalence)"})
        if v != "EQUIVALENCE_PROUVEE_DANS_LE_MODELE":
            return arret()
    c = EP.create(base, besoin["nom"], objectif=besoin["objectif"], operation="CONSTRUCT", sources=[besoin["cible"]], features=besoin["fonctions"])
    etapes.append({"etape": "CONTRACTUALISER", "statut": c["status"], "organe": "Codex 3 (BUILD09)", "raison": c.get("reason"), "contrat": c.get("contract_sha256")})
    if c["status"] != "CREATED":
        return arret()
    v = EP.verify(base, besoin["nom"], mandat)
    etapes.append({"etape": "GOUVERNER LE MANDAT", "statut": v["status"], "organe": "Codex 3", "problemes": v.get("problemes")})
    if v["status"] == "REFUSED":
        return arret()
    p = EP.prepare(base, besoin["nom"], cible=besoin["cible"], source=besoin["source"], tests=besoin["cas"], confinement=confinement)
    etapes.append({"etape": "CONSTRUIRE LE CANDIDAT", "statut": p["status"], "organe": "Obsidure (candidat seulement)", "obsidure": p.get("obsidure"), "patch": p.get("patch_check"), "raison": p.get("reason")})
    etapes.append({"etape": "QUALIFIER", "statut": p.get("qualification"), "organe": "BUILD09 + bac à sable confiné", "bac_a_sable": p.get("bac_a_sable"), "raisons": p.get("reasons")})
    if contexte is not None and p["status"] == "PREPARED_CANDIDATE_ONLY":
        porte = porte or porte_noyau()
        etapes += B.construire_apres(besoin, ctx=contexte, base=Path(base), porte=porte, preparation=p, choix=organes, precedent=precedent, apres_preparation=apres_preparation)
    r = _clore("CONSTRUIRE", etapes, conforme=p["status"] == "PREPARED_CANDIDATE_ONLY" and p.get("bac_a_sable") == "ALL_PASS" and p.get("patch_check") == "CANDIDATE_PATCH_CHECKED"
               and p.get("qualification") == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW", sujet=besoin, porte=porte)
    r["contrat_sha256"], r["candidat_sha256"] = c["contract_sha256"], p.get("candidate_sha256")
    return r
