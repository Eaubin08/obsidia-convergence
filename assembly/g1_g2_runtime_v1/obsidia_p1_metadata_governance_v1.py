#!/usr/bin/env python3
"""P1-METADATA-01 — Catalogue commun des métadonnées du patrimoine (P1, Codex 1, Codex 2, historique). NON SOUVERAIN.

Lit UNIQUEMENT des commits Git immuables (refs/conservation/metadata-01/*), jamais les worktrees des autres agents ; ne fusionne rien.
Un objet = un enregistrement de registre, un symbole de code ou un document, désigné par (blob Git, pointeur) : la source reste la seule copie complète.
Méthodes : empreintes, AST, structures, registres, preuves déclarées, historique Git. Aucune analyse par IA. Une information absente est déclarée absente.

    python obsidia_p1_metadata_governance_v1.py construire --depot . --sortie DOSSIER
"""
from __future__ import annotations

import argparse
import ast
import collections
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

PERIMETRES = ("P1", "CODEX1", "CODEX2", "HISTORIQUE")
REF = "refs/conservation/metadata-01/"
RELATIONS = ("IDENTITE_EXACTE", "VARIANTE", "COMPLEMENTARITE", "EQUIVALENCE_DEMONTREE", "EQUIVALENCE_CANDIDATE", "CONTRADICTION", "DEPENDANCE",
             "ACQUISITION_MANQUANTE", "INFORMATION_INSUFFISANTE")
CHAINE = ("INVENTORY", "CLASSIFY", "COMPARE", "COMPOSE", "IMPLEMENT", "REPAIR", "VALIDATE", "FREEZE")

# Contrat commun : champ commun <- champs natifs REELLEMENT rencontrés. Un champ natif sans correspondance reste listé dans `champs_specifiques`.
CONTRAT = {
    "nom": ("nom", "name", "title", "titre", "law", "capacite", "fr"),
    "version": ("version", "schema_version", "revision", "grammar_abi"),
    "objectif": ("objectif", "resume", "objet", "statement", "claim", "proposition", "role", "description", "mission", "definition", "distinction"),
    "fonction": ("fonction_native", "fonctions_natives", "native_function", "function", "operation", "operator", "native_op", "rule", "predicate", "module", "component", "native_operation"),
    "entrees": ("entrees", "inputs", "parametres", "parameters", "parameter_types", "domain", "domain_type", "input_type", "domain_json"),
    "sorties": ("sorties", "sortie", "resultat", "outputs", "codomain", "codomain_type", "result", "result_math", "effects", "effet"),
    "dependances": ("dependances", "dependencies", "dependency", "component_owner", "technologies", "native_source", "native_native_source"),
    "relations": ("relation", "relations", "composition", "composition_candidates", "members", "profile_ids", "from", "to", "sources", "source", "native_mapping", "consumers_json", "observation_identities"),
    "lois_contraintes": ("preconditions", "preconditions_json", "postconditions", "constraints", "conditions", "conditions_required", "condition", "predicate_json", "contract", "articles", "limites", "limite", "limits",
                         "limitations", "losses", "invalidation_json", "refus_et_erreurs", "erreurs", "argument_constraint", "refusal", "restrictions"),
    "garanties": ("garantie", "garanties", "invariants", "preserves", "equivalence_contract", "guarantee"),
    "tests": ("tests", "tests_relies", "historical_or_targeted_invocation_test_refs", "lab_test", "validation", "holdout_support"),
    "preuves": ("preuves", "preuve", "evidence", "proof_refs", "source_refs", "formal_proof", "lean_theorem", "axioms", "proof_status", "qualification_json", "counterexamples_json", "sources", "observe"),
    "autorite": ("autorite", "authority", "authority_level", "authority_activated", "limites_d_autorite", "autorisation_operationnelle", "jurisdiction", "execution_authorized", "permissions_required"),
    "statut": ("statut", "statut_P1", "status", "real_status", "qualification", "qualification_status", "capitalization_status", "state", "stage", "etats", "construction_state", "observed_state", "mapping_status"),
    "historique": ("historique", "history", "origin", "created_utc", "historical_statuses", "provenance", "source_sha256"),
}
ID_CHAMPS = ("canonical_id", "constraint_id", "identity", "equivalence_id", "pair_class_id", "organ_id", "layer_id", "rule_id", "app_id", "decision_id", "gap_id", "capability_id", "id", "law", "native_op", "module", "rule", "nom", "name", "title", "n",
             "family", "organ", "kind", "group_id", "canonical_result_shape", "obligation", "capability", "component", "operator", "opcode", "observation_identity", "concept", "build", "callback_id", "path")

# (motif du nom de fichier, clé de collection) -> nature. Table EXPLICITE : ce qui n'y figure pas est publié comme non classé, jamais deviné.
NATURES = [
    (r"", r"laws|law_entries|law_registry|existing_qualified_pipeline_laws|new_native_laws|formation_relations|external_Codex1_structural_law_records|structural_laws", "LOI"),
    (r"", r"rules|grammar_v2_rules|formation_rules_extracted|native_rules|candidate_c132_measurement_rules|required_rule_measurements|knowledge_items|regles", "REGLE"),
    (r"", r"constraints|candidate_rules|new_native_constraints|observed_constraints|constraint_handoff_contracts", "CONTRAINTE"),
    (r"", r"mathematical_invariants|invariants|BUILD07_runtime_invariants", "INVARIANT"),
    (r"", r"capabilities|fonctionnalites_commerciales|fonctionnalites|fonctions_matrice|features|technologies|target_capabilities", "CAPACITE"),
    (r"", r"commandes|zone_fonctions|zones|zones_natives|historical_checkpoint_functions", "FONCTION_CLI"),
    (r"", r"organs|layers|shared_organs_consumed", "ORGANE"),
    (r"CONSTITUTION|DISPOSITION", r"entries|mappings|dispositions", "ARTICLE"),
    (r"", r"garanties|guarantees", "GARANTIE"),
    (r"", r"contracts|codex1_archived_contracts|codex2_envelopes", "CONTRAT"),
    (r"", r"qualification_rows", "MOTIF_NATIF"),
    (r"tinygrad_ops", r"operations", "OPERATION_NATIVE"),
    (r"transformation_catalog", r"entries", "TRANSFORMATION"),
    (r"", r"end_to_end_qualified_transfers|existing_end_to_end_transfers", "TRANSFORMATION"),
    (r"EQUIVALENCE", r"classes|cross_engine_law_classes|groups|typed_groups|syntax_groups", "EQUIVALENCE"),
    (r"", r"equivalence_classes|expression_pair_classes", "EQUIVALENCE"),
    (r"", r"obligations|continuation_open_obligations|theorems", "OBLIGATION_FORMELLE"),
    (r"", r"structures", "STRUCTURE"),
    (r"", r"gaps|elements|raccordees_le_24_12", "ECART"),
    (r"DEPENDENCY_GRAPH", r"nodes", "NOEUD_DEPENDANCE"),
    (r"", r"external_dependencies|available_and_qualified|travaux_annonces_confrontes", "DEPENDANCE_EXTERNE"),
    (r"", r"adaptateurs_natifs", "ADAPTATEUR"),
    (r"", r"apps|apps_sample|providers|client_connector_families", "CONNECTEUR"),
    (r"", r"decisions", "DECISION"),
    (r"", r"trees", "ARBRE_COGNITIF"),
    (r"COUNTEREXAMPLE", r"cases", "CONTRE_EXEMPLE"),
    (r"", r"modeles", "MODELE"),
    (r"", r"concepts", "CONCEPT"),
    (r"", r"classes", "CLASSE_DECLAREE"),
    (r"PATTERN_DEDUPLICATION", r"groups", "MOTIF_NATIF"),
    (r"", r"active_corpus_generic_qualification_candidates|qualifications", "LOI"),
    (r"LAW_FAMILIES", r"families", "LOI"),
    (r"", r"historical_candidate_families", "CONTRAINTE"),
    (r"", r"transition_contracts|native_contract_bindings", "CONTRAT"),
    (r"", r"phase2_capabilities|capabilities_matrix|baseline_builds", "CAPACITE"),
    (r"", r"operators|qualified_subset", "OPERATION_NATIVE"),
    (r"", r"generated_obligations", "OBLIGATION_FORMELLE"),
    (r"", r"reused_compositions|composition", "COMPOSITION"),
    (r"", r"runtime_components|native_organs|native_authority_components|native_cognitive_bindings", "MECANISME"),
    (r"", r"candidate_relations|relations", "TYPE_DE_RELATION"),
    (r"", r"candidate_concepts", "CONCEPT"),
    (r"", r"explicit_partial_mappings|correspondences", "CORRESPONDANCE_NATIVE"),
    (r"", r"dependances_reelles_de_P1|not_installed|resolved_dependencies", "DEPENDANCE_EXTERNE"),
    (r"", r"commercial_levels|niveaux", "NIVEAU_COMMERCIAL"),
    (r"", r"mecanismes_trouves_dans_le_patrimoine|native_components|components", "MECANISME"),
]
TRACE = re.compile(r"(?i)(record|row|attempt|profile|step|checkpoint|event|result|outcome|file|artifact|artefact|campaign|scenario|node|edge|tree|check|sample|count|summary|fingerprint|duplicate|failure|error|refusal|pair|replay|trace|domain|manifest|history|"
                   r"reference|package|observation|mutation|witness|source_location|included|excluded|item|language|test|sources|passed|skip|entries|journal|obsidia_|^p1_|^product1_|example|evidence|graph|root_|operation|refinement)")
POSITIF = re.compile(r"(?i)\b(PROVED|PROVEN|QUALIFIED|QUALIFIEE?|PASS|CONSTRUITE?|ACTIVE|ESTABLISHED|SUPPORTED|COMPLETE|DEMONTREE?)\b")
NEGATIF = re.compile(r"(?i)(NOT_|\bno proof\b|remains candidate|UNQUALIFIED|REFUS|\bOPEN\b|ABSENT|\bFAIL|NON[_ ]|UNRESOLVED|BLOCKED|NOT PROVED|INCOMPLET|PARTIAL)")


def canon(v) -> bytes:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8", "surrogatepass")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def famille(chemin: str) -> str:
    """Nom de document débarrassé des dates et numéros de version : sert à distinguer une variante d'un simple homonyme."""
    return re.sub(r"(_?20\d{6}|[_.]V\d+(?=[_.])|_FINAL|_CANDIDATE)", "", chemin.rsplit("/", 1)[-1], flags=re.I).upper()


# ───────────── lecture Git ─────────────
def _git(depot, *a) -> bytes:
    return subprocess.run(["git", "-C", str(depot), *a], capture_output=True, check=True).stdout


def lire_blobs(depot, oids: list[str], voies: int = 6) -> dict[str, bytes]:
    def lot(part):
        b = subprocess.run(["git", "-C", str(depot), "cat-file", "--batch"], input="".join(o + "\n" for o in part).encode(), capture_output=True, check=True).stdout
        r, i = {}, 0
        for o in part:
            j = b.index(b"\n", i)
            n = int(b[i:j].split()[2])
            r[o] = b[j + 1:j + 1 + n]
            i = j + 2 + n
        return r
    res = {}
    with ThreadPoolExecutor(voies) as ex:
        for r in ex.map(lot, [oids[i::voies] for i in range(voies) if oids[i::voies]]):
            res.update(r)
    return res


# ───────────── extraction ─────────────
def _valeur(v):
    c = canon(v)
    return v if len(c) <= 600 else {"renvoi_source": True, "sha256": sha(c), "octets": len(c)}


def champ_identite(elements: list) -> str | None:
    """Un champ n'identifie que s'il est présent partout ET unique dans sa collection ; `kind: formal` répété cinq fois n'est pas une identité."""
    for k in ID_CHAMPS:
        v = [x.get(k) for x in elements if isinstance(x, dict)]
        if v and all(isinstance(z, (str, int)) and not isinstance(z, bool) for z in v) and len(set(map(str, v))) == len(v):
            return k
    return None


def vers_contrat(nature: str, natif: dict, cle: str | None, champ_id: str | None) -> dict:
    ident = natif.get(champ_id) if champ_id else cle
    commun, utilises = {}, set()
    for champ, natifs in CONTRAT.items():
        pris = {k: _valeur(natif[k]) for k in natifs if k in natif and natif[k] not in (None, "", [], {})}
        utilises |= {k for k in natifs if k in natif}
        if pris:
            commun[champ] = pris
    return {"nature": nature, "id": None if ident is None else str(ident), **commun, "champs_specifiques": sorted(set(natif) - utilises - set(ID_CHAMPS)),
            "absents": [c for c in CONTRAT if c not in commun], "empreinte": sha(canon(natif))}


def classer(nom: str, cle: str) -> str | None:
    return next((n for f, c, n in NATURES if re.search(f, nom, re.I) and re.fullmatch(c, cle)), None)


def extraire_json(tache):
    oid, nom, contenu = tache
    doc = {"blob": oid, "sha256": sha(contenu), "octets": len(contenu), "schema": None, "cles": [], "collections": [], "lisible": True}
    if contenu.startswith(b"version https://git-lfs"):
        return {**doc, "lisible": False, "motif": "POINTEUR_LFS"}, []
    v = None
    for enc in ("utf-8-sig", "utf-16"):
        try:
            v = json.loads(contenu.decode(enc))
            break
        except (UnicodeError, ValueError):
            continue
    if v is None:
        return {**doc, "lisible": False, "motif": "JSON_INVALIDE"}, []
    objets = []

    def collection(cle, pointeur, val):
        paires = [(None, i, x) for i, x in enumerate(val)] if isinstance(val, list) else [(k, k, x) for k, x in val.items()]
        if not paires or not isinstance(paires[0][2], dict):
            return
        nature = classer(nom, cle)
        if nature is None and not (isinstance(val, list) or len(val) >= 3 and all(isinstance(x, dict) for x in val.values())):
            return
        doc["collections"].append({"cle": cle, "pointeur": pointeur, "nombre": len(paires), "classement": nature or ("TRACE_OU_PREUVE" if TRACE.search(cle or "racine_record") else "NON_CLASSEE"), "champs": sorted(paires[0][2])[:20]})
        if nature:
            champ_id = champ_identite([x for _, _, x in paires])
            for k, i, x in paires:
                if isinstance(x, dict):
                    objets.append({**vers_contrat(nature, x, k, champ_id), "blob": oid, "pointeur": f"{pointeur}/{i}"})
    if isinstance(v, dict):
        s = v.get("schema") or v.get("$schema") or v.get("schema_version")
        doc["schema"] = s if isinstance(s, str) else None
        doc["cles"] = list(v)[:40]
        for k, x in v.items():
            if isinstance(x, (list, dict)):
                collection(k, "/" + k, x)
            if isinstance(x, dict):                       # un second niveau : registres imbriqués (ex. automatic_law_registry_transfer/law_registry)
                for k2, x2 in x.items():
                    if isinstance(x2, (list, dict)) and classer(nom, k2):
                        collection(k2, f"/{k}/{k2}", x2)
    elif isinstance(v, list):
        collection("", "", v)
    return doc, objets


def extraire_py(tache):
    oid, contenu = tache
    try:
        arbre = ast.parse(contenu)
    except (SyntaxError, ValueError) as e:
        return oid, {"erreur": type(e).__name__, "symboles": [], "imports": []}
    imports = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            imports |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            imports.add(n.module)
        elif isinstance(n, ast.ImportFrom) and n.level:
            imports |= {"." * n.level + (n.module or "") + ("" if n.module else a.name) for a in n.names}
    syms, docs, doc_module = [], {}, (ast.get_docstring(arbre) or "").strip().split("\n\n")[0][:400] or None
    for x in ast.walk(arbre):                             # l'empreinte ne dépend pas des docstrings ; leur texte est conservé à part
        if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            d = ast.get_docstring(x)
            docs[id(x)] = (d or "").strip().split("\n\n")[0][:400] or None
            if d is not None:
                x.body = x.body[1:] or [ast.Pass()]

    def visiter(corps, prefixe, classe):
        for n in corps:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nom, d = n.name, ast.dump(n)
                n.name = "_"
                corps_nu = ast.dump(n)
                n.name = nom
                est_classe = isinstance(n, ast.ClassDef)
                s = {"q": prefixe + n.name, "type": "CLASSE" if est_classe else ("METHODE" if classe else "FONCTION"), "ligne": n.lineno, "ast": sha(d.encode("utf-8", "surrogatepass")),
                     "corps": sha(corps_nu.encode("utf-8", "surrogatepass")), "noeuds": sum(1 for _ in ast.walk(n)), "doc": docs[id(n)]}
                if est_classe:
                    s["bases"] = [ast.unparse(b) for b in n.bases]
                else:
                    s["entrees"] = ast.unparse(n.args)[:500]
                    s["sorties"] = ast.unparse(n.returns)[:200] if n.returns else None
                syms.append(s)
                if est_classe:
                    visiter(n.body, prefixe + n.name + ".", True)
    visiter(arbre.body, "", False)
    return oid, {"symboles": syms, "imports": sorted(imports), "doc": doc_module}


# ───────────── preuves d'équivalence relues ─────────────
def _poly(n):
    if isinstance(n, ast.Expression):
        return _poly(n.body)
    if isinstance(n, ast.Constant) and type(n.value) is int:
        return {(): n.value} if n.value else {}
    if isinstance(n, ast.Name):
        return {(n.id,): 1}
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return {k: -v for k, v in _poly(n.operand).items()}
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult)):
        a, b = _poly(n.left), _poly(n.right)
        r = collections.Counter()
        if isinstance(n.op, ast.Mult):
            for x, i in a.items():
                for y, j in b.items():
                    r[tuple(sorted(x + y))] += i * j
        else:
            for x, i in a.items():
                r[x] += i
            for y, j in b.items():
                r[y] += j if isinstance(n.op, ast.Add) else -j
        return {k: v for k, v in r.items() if v}
    raise ValueError("hors de la grammaire polynomiale")


def polynomes_egaux(membres) -> bool | None:
    """Revérification indépendante : formes normales de polynômes entiers. None si un membre sort de la grammaire."""
    try:
        formes = [_poly(ast.parse(m, mode="eval")) for m in membres]
    except (SyntaxError, ValueError, TypeError):
        return None
    return all(f == formes[0] for f in formes)


# ───────────── construction ─────────────
def construire(depot: Path, sortie: Path, refs: dict[str, str] | None = None) -> dict:
    refs = refs or {p: REF + p.lower() for p in PERIMETRES}
    commits = {p: _git(depot, "rev-parse", r + "^{commit}").decode().strip() for p, r in refs.items()}
    arbres = {}
    for p, c in commits.items():
        arbres[p] = {}
        for l in _git(depot, "ls-tree", "-r", "-z", c).decode("utf-8").split("\0"):
            if l:
                meta, chemin = l.split("\t", 1)
                if meta.split()[1] == "blob":
                    arbres[p][chemin] = meta.split()[2]
    occ = collections.defaultdict(lambda: collections.defaultdict(list))      # blob -> périmètre -> chemins
    for p, a in arbres.items():
        for chemin, o in a.items():
            occ[o][p].append(chemin)
    histo_p1 = {l.split(" ", 1)[0] for l in _git(depot, "rev-list", "--objects", commits["P1"]).decode("utf-8", "replace").splitlines()}

    def premier(o):
        return next(occ[o][p][0] for p in PERIMETRES if occ[o].get(p))
    js = sorted(o for o in occ if premier(o).endswith(".json"))
    pys = sorted(o for o in occ if premier(o).endswith(".py"))
    leans = sorted(o for o in occ if premier(o).endswith(".lean"))
    blobs = lire_blobs(depot, js + pys + leans)
    with ProcessPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
        dj = list(ex.map(extraire_json, [(o, premier(o).rsplit("/", 1)[-1], blobs[o]) for o in js], chunksize=8))
        dp = dict(ex.map(extraire_py, [(o, blobs[o]) for o in pys], chunksize=24))

    occurrences = lambda o: {p: sorted(c) for p, c in sorted(occ[o].items())}
    documents = [{**d, "chemins": occurrences(d["blob"])} for d, _ in dj]
    # objets de registres : mêmes nature, identité ET empreinte = un seul objet, toutes provenances conservées
    objets = {}
    for _, obs in dj:
        for ob in obs:
            cle = (ob["nature"], ob["id"], ob["empreinte"], famille(premier(ob["blob"])))
            e = objets.setdefault(cle, {k: v for k, v in ob.items() if k not in ("blob", "pointeur")} | {"uid": "OBJ-" + sha(canon(list(map(str, cle))))[:20], "famille": cle[3], "provenance": []})
            e["provenance"].append({"blob": ob["blob"], "pointeur": ob["pointeur"], "chemins": occurrences(ob["blob"])})
    for o in leans:
        txt = blobs[o].decode("utf-8", "replace")
        for m in re.finditer(r"^(?:private |protected )?(theorem|lemma)\s+([^\s:({\[]+)([\s\S]*?):=", txt, re.M):
            cle = ("THEOREME_LEAN", m.group(2), sha(m.group(0).encode()), famille(premier(o)))
            e = objets.setdefault(cle, {"nature": cle[0], "id": cle[1], "objectif": {"enonce": _valeur(" ".join(m.group(3).split()))}, "statut": {"declare": "SOURCE_LEAN_PRESENTE ; compilation non rejouée ici"}, "champs_specifiques": [],
                                        "absents": [c for c in CONTRAT if c not in ("objectif", "statut")], "empreinte": cle[2], "uid": "OBJ-" + sha(canon(list(cle)))[:20], "famille": cle[3], "provenance": []})
            e["provenance"].append({"blob": o, "pointeur": f"ligne {txt[:m.start()].count(chr(10)) + 1}", "chemins": occurrences(o)})
    objets = sorted(objets.values(), key=lambda e: (e["nature"], str(e["id"]), e["uid"]))

    # symboles de code
    symboles = {}
    par_chemin = {p: {} for p in PERIMETRES}                                     # (chemin, q) -> symbole
    for o in pys:
        for s in dp[o]["symboles"]:
            for p, chs in occ[o].items():
                for ch in chs:
                    cle = (ch, s["q"], s["ast"])
                    e = symboles.setdefault(cle, {"uid": "SYM-" + sha(canon(list(cle)))[:20], "chemin": ch, **s, "test": bool(re.search(r"(^|/)test_[^/]*\.py$", ch)), "blobs": {}})
                    e["blobs"][p] = o
                    par_chemin[p][(ch, s["q"])] = e

    # dépendances : imports résolus dans le même périmètre
    aretes, imports_ambigus = collections.defaultdict(set), collections.defaultdict(set)
    for p, a in arbres.items():
        index = collections.defaultdict(list)
        for ch in a:
            if ch.endswith(".py"):
                parts = ch[:-3].split("/")
                index[parts[-2] if parts[-1] == "__init__" and len(parts) > 1 else parts[-1]].append(ch)
        for ch, o in a.items():
            if o not in dp:
                continue
            for m in dp[o]["imports"]:
                mod = m.lstrip(".").replace(".", "/")
                if not mod:
                    continue
                c = [x for x in index.get(mod.rsplit("/", 1)[-1], []) if (x[:-3].removesuffix("/__init__") == mod or x[:-3].removesuffix("/__init__").endswith("/" + mod)) and x != ch]
                if not c:
                    continue
                score = lambda x: len(os.path.commonprefix([x.split("/"), ch.split("/")]))
                haut = max(map(score, c))
                top = [x for x in c if score(x) == haut]
                if len(top) == 1:
                    aretes[(ch, top[0])].add(p)
                else:
                    imports_ambigus[(ch, m)].add(p)
    testes = collections.defaultdict(set)
    for (a, b), _ in aretes.items():
        if re.search(r"(^|/)test_[^/]*\.py$", a):
            testes[b].add(a)

    # ───── réconciliation ─────
    corr = []

    def lier(rel, portee, de, vers, methode, preuve, **x):
        corr.append({"relation": rel, "portee": portee, "de": de, "vers": vers, "methode": methode, "preuve": preuve, **x})

    def logique(ch):                                                              # nom de module sans le dossier de livraison ni le préfixe d'empreinte
        return re.sub(r"^[0-9a-f]{64}__", "", ch.rsplit("/", 1)[-1])
    index_logique = {p: collections.defaultdict(list) for p in PERIMETRES}
    for p in PERIMETRES:
        for (ch, q), s in par_chemin[p].items():
            index_logique[p][(logique(ch), q)].append(ch)
    index_ast, index_corps, index_nom = ({p: collections.defaultdict(list) for p in PERIMETRES} for _ in range(3))
    for p in PERIMETRES:
        for (ch, q), s in par_chemin[p].items():
            index_ast[p][(q, s["ast"])].append(ch)
            index_corps[p][s["corps"]].append((ch, q))
            index_nom[p][q.rsplit(".", 1)[-1]].append((ch, q))
    PAIRES = (("CODEX1", "P1"), ("CODEX2", "P1"), ("HISTORIQUE", "P1"), ("CODEX1", "CODEX2"))
    bilan = {}
    for x, y in PAIRES:
        b = collections.Counter()
        fichiers = collections.defaultdict(collections.Counter)
        for (ch, q), s in sorted(par_chemin[x].items()):
            de = {"perimetre": x, "uid": s["uid"], "symbole": f"{ch}::{q}"}
            cible = par_chemin[y].get((ch, q))
            deja = s["blobs"][x] in histo_p1 if y == "P1" else None
            if cible and cible["ast"] == s["ast"]:
                b["IDENTITE_EXACTE"] += 1                                       # dénombrée ; la ligne détaillée est portée au niveau fichier
                fichiers[ch]["identique"] += 1
                continue
            if cible:
                b["VARIANTE"] += 1
                fichiers[ch]["variante"] += 1
                lier("VARIANTE", "SYMBOLE", de, {"perimetre": y, "uid": cible["uid"], "symbole": f"{ch}::{q}"}, "AST", {"ast_de": s["ast"], "ast_vers": cible["ast"], "signature_identique": s.get("entrees") == cible.get("entrees")},
                     version_source_dans_historique_P1=deja, test=s["test"])
                continue
            if index_ast[y].get((q, s["ast"])):
                b["IDENTITE_EXACTE"] += 1
                b["dont_deplacee"] += 1
                fichiers[ch]["identique_ailleurs"] += 1
                lier("IDENTITE_EXACTE", "SYMBOLE", de, {"perimetre": y, "symbole": f"{index_ast[y][(q, s['ast'])][0]}::{q}"}, "AST (autre chemin)", {"ast": s["ast"], "emplacements": len(index_ast[y][(q, s["ast"])])}, test=s["test"])
                continue
            jumeaux = [t for t in index_corps[y].get(s["corps"], []) if s["noeuds"] >= 30]
            if jumeaux:
                b["EQUIVALENCE_CANDIDATE"] += 1
                fichiers[ch]["equivalent_candidat"] += 1
                lier("EQUIVALENCE_CANDIDATE", "SYMBOLE", de, {"perimetre": y, "symbole": "::".join(jumeaux[0])}, "corps AST identique, nom différent", {"corps": s["corps"], "limite": "l'environnement global peut différer : non démontrée"}, test=s["test"])
                continue
            meme_module = sorted(index_logique[y].get((logique(ch), q), []), key=lambda c: (not c.startswith("assembly/"), len(c), c))
            if meme_module and logique(ch) != "__init__.py":
                b["VARIANTE"] += 1
                b["dont_version_livree_ailleurs"] += 1
                fichiers[ch]["variante"] += 1
                cible = par_chemin[y][(meme_module[0], q)]
                lier("VARIANTE", "SYMBOLE", de, {"perimetre": y, "uid": cible["uid"], "symbole": f"{meme_module[0]}::{q}", "autres_emplacements": len(meme_module) - 1}, "même module et même symbole dans un autre dossier, AST différent",
                     {"ast_de": s["ast"], "ast_vers": cible["ast"], "signature_identique": s.get("entrees") == cible.get("entrees")}, version_source_dans_historique_P1=deja, version_livree_ailleurs=True, test=s["test"])
                continue
            if y != "P1":                                                       # deux moteurs distincts : une fonction propre à l'un n'est pas un manque de l'autre
                b["PROPRE_A_" + x] += 1
                continue
            homonymes = index_nom[y].get(q.rsplit(".", 1)[-1], [])
            fichiers[ch]["absent"] += 1
            b["ACQUISITION_MANQUANTE"] += 1
            lier("ACQUISITION_MANQUANTE", "SYMBOLE", de, {"perimetre": y, "symbole": None}, "absence (chemin, nom, AST)", {"ast": s["ast"], "homonymes_non_rapproches": len(homonymes), "exemple_homonyme": "::".join(homonymes[0]) if homonymes else None},
                 version_source_dans_historique_P1=deja, test=s["test"])
            if homonymes and s["noeuds"] >= 30 and "." not in q and not q.startswith(("test_", "_", "main")):
                b["INFORMATION_INSUFFISANTE"] += 1
                lier("INFORMATION_INSUFFISANTE", "SYMBOLE", de, {"perimetre": y, "symbole": "::".join(homonymes[0]), "autres": len(homonymes) - 1}, "même nom, contenu et chemin différents", {"regle": "un nom commun ne suffit pas : aucun rapprochement"}, test=s["test"])
        noms_y = collections.defaultdict(set)
        for (ch, q) in par_chemin[y]:
            noms_y[ch].add(q)
        for ch, c in fichiers.items():
            if c["absent"] and noms_y.get(ch):
                propres = noms_y[ch] - {q for (c2, q) in par_chemin[x] if c2 == ch}
                if propres:
                    b["COMPLEMENTARITE"] += 1
                    lier("COMPLEMENTARITE", "FICHIER", {"perimetre": x, "chemin": ch, "symboles_propres": c["absent"]}, {"perimetre": y, "chemin": ch, "symboles_propres": len(propres)}, "ensembles de symboles",
                         {"exemples_vers": sorted(propres)[:8]}, test=ch.rsplit("/", 1)[-1].startswith("test_"))
        # niveau fichier, tous types
        fb = collections.Counter()
        for ch, o in sorted(arbres[x].items()):
            autre = arbres[y].get(ch)
            if autre == o:
                fb["IDENTITE_EXACTE"] += 1
            elif occ[o].get(y):
                fb["IDENTITE_EXACTE_AUTRE_CHEMIN"] += 1
            elif autre:
                fb["VARIANTE"] += 1
                lier("VARIANTE", "FICHIER", {"perimetre": x, "chemin": ch, "blob": o}, {"perimetre": y, "chemin": ch, "blob": autre}, "empreintes différentes, même chemin", {}, version_source_dans_historique_P1=(o in histo_p1) if y == "P1" else None)
            elif y != "P1":
                fb["PROPRE_A_" + x] += 1
            else:
                fb["ACQUISITION_MANQUANTE"] += 1
                lier("ACQUISITION_MANQUANTE", "FICHIER", {"perimetre": x, "chemin": ch, "blob": o}, {"perimetre": y, "chemin": None}, "absence (chemin et empreinte)", {}, version_source_dans_historique_P1=(o in histo_p1) if y == "P1" else None)
        bilan[f"{x}->{y}"] = {"fichiers": dict(sorted(fb.items())), "symboles": dict(sorted(b.items()))}

    # registres : même nature + même identité
    groupes = collections.defaultdict(list)
    for ob in objets:
        if ob["id"] is not None:
            groupes[(ob["nature"], ob["id"])].append(ob)
    rb = collections.Counter()
    per = lambda ob: sorted({p for pr in ob["provenance"] for p in pr["chemins"]})
    for (nature, ident), g in sorted(groupes.items()):
        for ob in g:
            if len(per(ob)) > 1:
                rb["IDENTITE_EXACTE"] += 1
                lier("IDENTITE_EXACTE", "OBJET", {"uid": ob["uid"], "objet": f"{nature}:{ident}"}, {"perimetres": per(ob)}, "empreinte canonique de l'enregistrement", {"empreinte": ob["empreinte"]})
        ref0 = g[0]
        for ob in g[1:]:
            opp = next((z for z in g[:g.index(ob)] if oppose(z, ob)), None)            # contradiction recherchée contre TOUTES les versions précédentes
            ref0 = opp or g[0]
            de, vers = ({"uid": z["uid"], "objet": f"{nature}:{ident}", "famille": z["famille"], "perimetres": per(z)} for z in (ref0, ob))
            if ob["empreinte"] == ref0["empreinte"]:
                rb["IDENTITE_EXACTE"] += 1
                lier("IDENTITE_EXACTE", "OBJET", de, vers, "empreinte canonique (documents différents)", {"empreinte": ob["empreinte"]})
                continue
            sa, sb = texte_statut(ref0), texte_statut(ob)
            meme_doc = ref0["famille"] == ob["famille"]
            parlant = len(str(ident)) >= 8 or nature in ("ARTICLE", "ORGANE")       # identifiants courts (C01, 3…) : numérotations locales, jamais rapprochées entre documents
            if opp and (meme_doc or parlant):
                rel, meth, pv = "CONTRADICTION", "statuts de polarité opposée pour la même identité", {"statut_de": sa[:200], "statut_vers": sb[:200], "a_arbitrer": True, "limite": "peut refléter deux dates ou deux portées : aucune version n'est écartée"}
            elif meme_doc or parlant:
                rel, meth, pv = "VARIANTE", "même identité, contenu différent", {"empreintes": [ref0["empreinte"], ob["empreinte"]]}
            else:
                rel, meth, pv = "INFORMATION_INSUFFISANTE", "identifiant court partagé par des documents de familles différentes", {"regle": "aucun rapprochement"}
            rb[rel] += 1
            lier(rel, "OBJET", de, vers, meth, pv)
    connus_p1 = {(ob["nature"], ob["id"]) for ob in objets if ob["id"] is not None and "P1" in per(ob)}
    for ob in objets:                                                            # enregistrement de registre jamais arrivé dans P1
        if "P1" not in per(ob):
            rb["ACQUISITION_MANQUANTE"] += 1
            pr = ob["provenance"][0]
            lier("ACQUISITION_MANQUANTE", "OBJET", {"uid": ob["uid"], "objet": f"{ob['nature']}:{ob['id']}", "perimetres": per(ob), "document": next(iter(pr["chemins"].values()))[0]}, {"perimetre": "P1", "objet": None},
                 "absence (empreinte de l'enregistrement)", {"identite_connue_de_P1_avec_un_autre_contenu": (ob["nature"], ob["id"]) in connus_p1})
    lus = []
    lean_sha = {sha(blobs[o]): premier(o) for o in leans}
    vus = set()
    for o in js:
        try:
            v = json.loads(blobs[o].decode("utf-8-sig"))
        except (UnicodeError, ValueError):
            continue
        if not isinstance(v, dict):
            continue
        lus.append((premier(o), v))
        for bloc in [v] + [x for x in v.values() if isinstance(x, dict)]:
            for cle in ("classes", "cross_engine_law_classes", "equivalence_classes", "groups"):
                for c in bloc.get(cle, []) if isinstance(bloc.get(cle), list) else []:
                    if not isinstance(c, dict):
                        continue
                    membres = c.get("members") or c.get("profiles")
                    if not isinstance(membres, list) or len(membres) < 2:
                        continue
                    k = sha(canon([c.get("domain"), membres, c.get("proof_status"), c.get("equivalence_kind")]))
                    if k in vus:
                        continue
                    vus.add(k)
                    de, vers = {"document": premier(o), "blob": o, "collection": cle}, {"membres": _valeur(membres), "nombre": len(membres)}
                    refait = polynomes_egaux(membres) if all(isinstance(m, str) for m in membres) and c.get("equivalence_kind") else None
                    lp = bloc.get("lean_proof") if isinstance(bloc.get("lean_proof"), dict) else {}
                    lean_ok = str(c.get("proof_status", "")).startswith("LEAN_THEOREM") and lp.get("exit_code") == 0 and lp.get("sorryAx_absent") is True and lp.get("source_sha256") in lean_sha
                    if refait or lean_ok:
                        rb["EQUIVALENCE_DEMONTREE"] += 1
                        lier("EQUIVALENCE_DEMONTREE", "EXPRESSION", de, vers, "forme normale polynomiale recalculée ici" if refait else "théorème Lean déclaré compilé ; source retrouvée par empreinte",
                             {"domaine": c.get("domain"), "source_lean": lean_sha.get(lp.get("source_sha256")), "portee": "égalité mathématique dans le domaine indiqué ; ne prouve pas la sémantique des moteurs"})
                    else:
                        rb["EQUIVALENCE_CANDIDATE"] += 1
                        lier("EQUIVALENCE_CANDIDATE", "EXPRESSION", de, vers, "classe déclarée par un registre natif", {"domaine": c.get("domain"), "statut_declare": c.get("status") or c.get("proof_status"), "recalcul": refait})
        for cle in ("constraint_handoff_contracts", "shared_organs_consumed"):
            for i, c in enumerate(v.get(cle, []) if isinstance(v.get(cle), list) else (v.get(cle) or {}).values()):
                rb["COMPLEMENTARITE"] += 1
                lier("COMPLEMENTARITE", "OBJET", {"document": premier(o), "blob": o, "pointeur": f"/{cle}/{i}"}, {"perimetres": ["CODEX1", "CODEX2"]}, "contrat inter-moteurs déclaré par un registre natif", {"declaration": _valeur(c)})
        if premier(o).endswith("DEPENDENCY_GRAPH.json"):
            for e in v.get("edges", []):
                rb["DEPENDANCE"] += 1
                lier("DEPENDANCE", "OBJET", {"noeud": e.get("from"), "document": premier(o)}, {"noeud": e.get("to")}, "arête déclarée", {"dependance": e.get("dependency")})
    bilan["registres"] = dict(sorted(rb.items()))
    dependances = [{"de": a, "vers": b, "perimetres": sorted(p)} for (a, b), p in sorted(aretes.items())]
    for i, c in enumerate(corr):
        c["cid"] = "COR-" + sha(canon(c))[:20]
    corr.sort(key=lambda c: (c["relation"], c["portee"], c["cid"]))
    syms = [{**s, "testes_par": sorted(testes.get(s["chemin"], ()))[:12]} for _, s in sorted(symboles.items())]

    lots = preparer_lots(corr, arbres)
    ambig = {"schema": "P1_METADATA_AMBIGUITES_V1", "regle": "Rien n'est deviné : chaque élément attend une qualification humaine ou une analyse ciblée.",
             "contradictions": [c for c in corr if c["relation"] == "CONTRADICTION"], "homonymes_et_identifiants_non_rapproches": sum(c["relation"] == "INFORMATION_INSUFFISANTE" for c in corr),
             "collections_non_classees": sorted(({"document": premier(d["blob"]), "cle": c["cle"], "nombre": c["nombre"], "champs": c["champs"]} for d in documents for c in d["collections"] if c["classement"] == "NON_CLASSEE"), key=canon),
             "documents_illisibles": sorted(({"document": premier(d["blob"]), "motif": d["motif"]} for d in documents if not d["lisible"]), key=canon),
             "python_non_analysables": sorted(({"fichier": premier(o), "erreur": dp[o]["erreur"]} for o in pys if "erreur" in dp[o]), key=canon),
             "invariants_d_autorite": confronter_invariants(lus), "imports_ambigus": sorted(({"fichier": a, "import": m, "perimetres": sorted(p)} for (a, m), p in imports_ambigus.items()), key=canon),
             "objets_sans_identite": sum(ob["id"] is None for ob in objets)}
    sortie.mkdir(parents=True, exist_ok=True)
    fichiers = {"DOCUMENTS.jsonl.gz": documents, "OBJETS.jsonl.gz": objets, "SYMBOLES.jsonl.gz": syms, "DEPENDANCES.jsonl.gz": dependances, "CORRESPONDANCES.jsonl.gz": corr}
    for nom, lignes in fichiers.items():
        (sortie / nom).write_bytes(gzip.compress(b"".join(canon(l) + b"\n" for l in lignes), mtime=0))
    contrat = contrat_commun(objets)
    for nom, v in (("LOTS_REUNIFICATION.json", lots), ("AMBIGUITES.json", ambig), ("CONTRAT_COMMUN.json", contrat)):
        (sortie / nom).write_text(json.dumps(v, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    couv = {c: sum(c in ob for ob in objets) for c in CONTRAT}
    synthese = {"schema": "P1_METADATA_SYNTHESE_V1", "sources": {p: {"reference": refs[p], "commit": commits[p], "fichiers": len(arbres[p])} for p in PERIMETRES},
                "contenus_uniques": len(occ), "documents_json": len(documents), "documents_lisibles": sum(d["lisible"] for d in documents), "schemas_distincts": len({d["schema"] for d in documents if d["schema"]}),
                "objets_de_registres": len(objets), "objets_par_nature": dict(sorted(collections.Counter(ob["nature"] for ob in objets).items())), "couverture_du_contrat": couv,
                "symboles": len(syms), "symboles_par_perimetre": {p: len(par_chemin[p]) for p in PERIMETRES}, "dependances_de_code": len(dependances),
                "correspondances": len(corr), "correspondances_par_relation": {r: sum(c["relation"] == r for c in corr) + (len(dependances) if r == "DEPENDANCE" else 0) for r in RELATIONS}, "bilan": bilan,
                "collections": dict(collections.Counter(c["classement"] if c["classement"] in ("NON_CLASSEE", "TRACE_OU_PREUVE") else "CLASSEE" for d in documents for c in d["collections"])),
                "acquisitions_manquantes_distinctes": {"objets_de_registres": dict(sorted(collections.Counter(c["de"]["objet"].split(":")[0] for c in corr if c["relation"] == "ACQUISITION_MANQUANTE" and c["portee"] == "OBJET").items())),
                                                       "symboles": len({(logique(c["de"]["symbole"].split("::")[0]), c["de"]["symbole"].split("::")[1], c["preuve"]["ast"]) for c in corr if c["relation"] == "ACQUISITION_MANQUANTE" and c["portee"] == "SYMBOLE"}),
                                                       "fichiers_contenus": len({c["de"]["blob"] for c in corr if c["relation"] == "ACQUISITION_MANQUANTE" and c["portee"] == "FICHIER"})},
                "invariants_divergents": {k: v["divergentes"] for k, v in ambig["invariants_d_autorite"].items() if v["divergentes"]}, "lots": len(lots["lots"]), "lots_par_categorie": dict(sorted(collections.Counter(l["categorie"] for l in lots["lots"]).items())), "invariants": {"KX108_ONLY": True, "KX108_AUTHORITY": "UNCHANGED", "FREEZE": "HOLD", "RELEASE": "HOLD", "VOIE_B": "HOLD", "fusion_effectuee": False, "analyse_IA": False},
                "fichiers": {n: sha((sortie / n).read_bytes()) for n in [*fichiers, "LOTS_REUNIFICATION.json", "AMBIGUITES.json", "CONTRAT_COMMUN.json"]}}
    (sortie / "SYNTHESE.json").write_text(json.dumps(synthese, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    return synthese


DEFINITIONS = {
    "IDENTITE_EXACTE": "même empreinte canonique (enregistrement), même AST hors docstring (symbole) ou même blob (fichier)",
    "VARIANTE": "même identité ou même module et symbole, contenu différent ; aucune des versions n'est écartée",
    "COMPLEMENTARITE": "chaque côté porte des éléments propres, ou un registre natif déclare un contrat entre les deux moteurs",
    "EQUIVALENCE_DEMONTREE": "preuve relue : forme normale recalculée ici, ou théorème Lean déclaré compilé dont la source est retrouvée par empreinte ; portée toujours indiquée",
    "EQUIVALENCE_CANDIDATE": "corps identique sous un autre nom, ou classe déclarée sans théorème",
    "CONTRADICTION": "statuts de polarité opposée pour une même identité ; à arbitrer, jamais tranchée automatiquement",
    "DEPENDANCE": "import Python résolu sans ambiguïté, ou arête déclarée dans un graphe natif",
    "ACQUISITION_MANQUANTE": "présent dans la source, absent de P1 par chemin, nom de module, AST et empreinte (code, fichiers) ou par empreinte (enregistrements de registres)",
    "INFORMATION_INSUFFISANTE": "un nom ou un identifiant court est partagé, rien ne permet de rapprocher ni de séparer"}


def contrat_commun(objets: list[dict]) -> dict:
    """Contrat commun et correspondance avec les champs natifs effectivement rencontrés, nature par nature. Les champs propres à chaque moteur sont nommés, pas supprimés."""
    par = {}
    for ob in objets:
        e = par.setdefault(ob["nature"], {"objets": 0, "familles_de_documents": set(), "champs_natifs": collections.defaultdict(collections.Counter), "champs_specifiques": collections.Counter()})
        e["objets"] += 1
        e["familles_de_documents"].add(ob["famille"])
        for c in CONTRAT:
            for k in ob.get(c, {}):
                e["champs_natifs"][c][k] += 1
        e["champs_specifiques"].update(ob["champs_specifiques"])
    return {"schema": "P1_METADATA_CONTRACT_V1", "autorite": "NON_SOVEREIGN ; un enregistrement de métadonnées ne décide rien et n'autorise rien ; KX108 seul décide",
            "champs": {"identite": "uid (contenu) + nature + id natif, unique dans sa collection", "provenance": "blob Git, pointeur dans le document, chemins par périmètre", "empreinte": "sha256 du JSON canonique de l'enregistrement natif, ou de l'AST",
                       **{c: {"champs_natifs_acceptes": list(v)} for c, v in CONTRAT.items()}, "champs_specifiques": "champs natifs sans correspondance ; leur valeur reste lisible à la source par `metadonnees voir`", "absents": "champs du contrat que la source ne fournit pas ; jamais complétés"},
            "relations": DEFINITIONS, "chaine_de_gouvernance": list(CHAINE),
            "correspondances_de_schemas": {n: {"objets": e["objets"], "familles_de_documents": sorted(e["familles_de_documents"]), "champs_natifs": {c: dict(sorted(v.items())) for c, v in sorted(e["champs_natifs"].items())},
                                               "champs_specifiques": dict(sorted(e["champs_specifiques"].items()))} for n, e in sorted(par.items())}}


def texte_statut(ob: dict) -> str:
    return " ".join(str(v) for v in ob.get("statut", {}).values() if not isinstance(v, (dict, list)))


def oppose(a: dict, b: dict) -> bool:
    pa, pb = ("-" if NEGATIF.search(t) else "+" if POSITIF.search(t) else None for t in (texte_statut(a), texte_statut(b)))
    return bool(pa and pb and pa != pb)


def preparer_lots(corr: list[dict], arbres: dict) -> dict:
    """Une proposition de lot par module dont une version source n'est ni dans P1 ni dans l'historique de P1. Aucune modification n'est autorisée ici."""
    mods = collections.defaultdict(lambda: collections.Counter())
    for c in corr:
        if c["portee"] == "SYMBOLE" and c["vers"].get("perimetre") == "P1" and c.get("version_source_dans_historique_P1") is False and c["relation"] in ("VARIANTE", "ACQUISITION_MANQUANTE"):
            mods[(c["de"]["perimetre"], c["de"]["symbole"].split("::")[0])][c["relation"]] += 1
    lots = []
    etapes = {e: "FAIT" if i < 3 else "HOLD" if e == "FREEZE" else "PROPOSITION_NON_AUTORISEE" for i, e in enumerate(CHAINE)}
    registres = collections.defaultdict(collections.Counter)
    for c in corr:
        if c["relation"] == "ACQUISITION_MANQUANTE" and c["portee"] == "OBJET":
            registres[(c["de"]["perimetres"][0], c["de"]["document"])][c["de"]["objet"].split(":")[0]] += 1
    for (p, ch), n in sorted(registres.items()):
        lots.append({"lot": "LOT-" + sha(f"registre:{p}:{ch}".encode())[:10], "perimetre_source": p, "module": ch, "present_dans_P1": ch in arbres["P1"], "symboles_variants": 0, "symboles_absents": 0, "objets_absents": dict(sorted(n.items())),
                     "nature_proposee": "QUALIFIER_ACQUISITION", "test": False, "categorie": "REGISTRE_DE_METADONNEES", "zone_protegee": False, "chaine": dict(etapes)})
    for (p, ch), n in sorted(mods.items()):
        exact = ch in arbres["P1"]
        test = ch.rsplit("/", 1)[-1].startswith("test_") or bool(re.search(r"/[0-9a-f]{64}__test_", ch))
        categorie = ("BAC_A_SABLE_EPHEMERE" if "_EPHEMERAL_" in ch else "ANCIENNE_VERSION_LIVREE" if not exact and not n["ACQUISITION_MANQUANTE"] else "TEST_DE_LABORATOIRE" if test
                     else "MODULE_RUNTIME" if ch.startswith("assembly/") else "MODULE_LIVRE_AVEC_SYMBOLES_PROPRES" if n["VARIANTE"] else "SCRIPT_OU_SOURCE_DE_CAMPAGNE")
        lots.append({"lot": "LOT-" + sha(f"{p}:{ch}".encode())[:10], "perimetre_source": p, "module": ch, "present_dans_P1": exact, "symboles_variants": n["VARIANTE"], "symboles_absents": n["ACQUISITION_MANQUANTE"],
                     "nature_proposee": "COMPARER_PUIS_COMPOSER" if exact else "QUALIFIER_ACQUISITION", "test": test, "categorie": categorie,
                     "zone_protegee": bool(re.search(r"(^imports/|kx108|brody/|sigma/|obsidure)", ch, re.I)),
                     "chaine": dict(etapes)})
    return {"schema": "P1_METADATA_LOTS_V1", "chaine": list(CHAINE), "regle": "INVENTORY, CLASSIFY et COMPARE sont en lecture seule et faits. COMPOSE, IMPLEMENT, REPAIR et VALIDATE restent des propositions tant que leurs autorisations ne sont pas réunies ; FREEZE = HOLD.",
            "zone_protegee": "KX108, Brody, Sigma, Obsidure et imports/ : comparaison seulement, aucune reconstruction.", "lots": lots}


def confronter_invariants(docs: list[tuple[str, dict]]) -> dict:
    """Relève, dans tous les documents, les valeurs publiées pour les invariants d'autorité. Une valeur divergente est signalée, jamais corrigée."""
    attendu = {"KX108_ONLY": (True, "TRUE", "True"), "KX108_AUTHORITY": ("UNCHANGED",), "SIGMA_AUTHORITY": ("CONSULTATIVE_ONLY",), "FRONTEND_AUTHORITY": ("NONE",), "FREEZE": ("HOLD",), "RELEASE": ("HOLD",), "VOIE_B": ("HOLD",)}
    vus = {k: collections.defaultdict(list) for k in attendu}

    def marcher(v, ch):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in attendu and not isinstance(x, (dict, list)):
                    vus[k][json.dumps(x, ensure_ascii=False)].append(ch)
                marcher(x, ch)
        elif isinstance(v, list):
            for x in v:
                marcher(x, ch)
    for ch, v in docs:
        marcher(v, ch)
    return {k: {"attendu": str(attendu[k][0]), "valeurs": {x: {"occurrences": len(c), "documents": len(set(c)), "exemples": sorted(set(c))[:5]} for x, c in sorted(w.items())},
                "divergentes": sorted(x for x in w if json.loads(x) not in attendu[k])} for k, w in vus.items()}


# ───────────── consultation ─────────────
def lire(dossier: Path, nom: str):
    with gzip.open(dossier / nom, "rt", encoding="utf-8") as f:
        for l in f:
            yield json.loads(l)


def source_native(depot: Path, blob: str, pointeur: str):
    """Relit l'enregistrement natif complet à la source (blob Git immuable) : preuve de traçabilité."""
    b = lire_blobs(depot, [blob])[blob]
    try:
        v = json.loads(b.decode("utf-8-sig"))
    except UnicodeDecodeError:
        v = json.loads(b.decode("utf-16"))
    reste = pointeur.split("/")[1:]
    while reste:
        if isinstance(v, list):
            v = v[int(reste.pop(0))]
            continue
        n = next(n for n in range(len(reste), 0, -1) if "/".join(reste[:n]) in v)       # une clé peut contenir « / »
        v, reste = v["/".join(reste[:n])], reste[n:]
    return v


def verifier(dossier: Path, depot: Path) -> tuple[bool, list[str]]:
    """Contrôle : empreintes du catalogue, commits de conservation présents, blobs cités présents dans Git."""
    s = json.loads((dossier / "SYNTHESE.json").read_text(encoding="utf-8"))
    pb = [f"EMPREINTE_NON_CONFORME:{n}" for n, h in s["fichiers"].items() if not (dossier / n).is_file() or sha((dossier / n).read_bytes()) != h]
    for p, v in s["sources"].items():
        r = subprocess.run(["git", "-C", str(depot), "rev-parse", "-q", "--verify", v["reference"] + "^{commit}"], capture_output=True, text=True)
        if r.stdout.strip() != v["commit"]:
            pb.append(f"SOURCE_DE_CONSERVATION_ABSENTE_OU_DEPLACEE:{p}")
    if not pb:
        cites = {d["blob"] for d in lire(dossier, "DOCUMENTS.jsonl.gz")} | {b for x in lire(dossier, "SYMBOLES.jsonl.gz") for b in x["blobs"].values()}
        r = subprocess.run(["git", "-C", str(depot), "cat-file", "--batch-check"], input="".join(b + "\n" for b in sorted(cites)), capture_output=True, text=True)
        n = r.stdout.count(" missing")
        if n or r.returncode:
            pb.append(f"BLOBS_ABSENTS:{n}")
    return not pb, pb


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    x = ap.add_subparsers(dest="cmd", required=True).add_parser("construire")
    x.add_argument("--depot", default=str(Path(__file__).resolve().parents[2]))
    x.add_argument("--sortie", required=True)
    a = ap.parse_args()
    s = construire(Path(a.depot), Path(a.sortie))
    print(json.dumps(s, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
