"""Composition de capacités EXISTANTES pour CONSTRUIRE (P1-METADATA-04).

Un candidat est assemblé à partir de fonctions natives extraites telles quelles (fermeture de dépendances, empreinte de chaque fragment) et d'une liaison courte.
Rien n'est réécrit : `verifier` relit le candidat et exige que chaque fragment natif soit identique, arbre pour arbre, à sa source actuelle.
"""
from __future__ import annotations

import ast
import hashlib
import sys
from pathlib import Path

import obsidia_p1_reunification_v1 as U

STANDARD = frozenset(sys.stdlib_module_names)
RACINES = (U.RUNTIME, U.RUNTIME / "scripts", U.CODEX2)


class AssemblyError(ValueError):
    pass


def _fichier(module: str) -> Path | None:
    for r in RACINES:
        f = r / (module.replace(".", "/") + ".py")
        if f.is_file():
            return f
    return None


def _table(f: Path) -> tuple[dict[str, ast.AST], dict[str, tuple]]:
    """Définitions de premier niveau et imports : nom → (module, nom d'origine ou None)."""
    defs, imports = {}, {}
    for n in ast.parse(f.read_text(encoding="utf-8-sig")).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            defs[n.name] = n
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name):
                        defs[x.id] = n
        elif isinstance(n, ast.Import):
            for a in n.names:
                imports[a.asname or a.name.split(".")[0]] = (a.name, None)
        elif isinstance(n, ast.ImportFrom):
            paquet = f.parent.name + "." if n.level else ""
            for a in n.names:
                imports[a.asname or a.name] = (paquet + (n.module or ""), a.name)
    return defs, imports


def extraire(pieces: list[tuple[str, list[str]]]) -> tuple[list[tuple[str, ast.AST, str]], list[str]]:
    """Fermeture des fonctions demandées : [(nom, arbre, fichier)] dans un ordre où toute dépendance précède, et imports standard nécessaires."""
    ordre, vus, bibliotheques = [], {}, set()

    def visiter(module: str, nom: str, alias: str) -> None:
        f = _fichier(module)
        if f is None:
            raise AssemblyError(f"MODULE_INTROUVABLE:{module}")
        defs, imports = _table(f)
        if nom in imports and nom not in defs:
            return importer(imports[nom], nom)
        if nom not in defs:
            raise AssemblyError(f"FONCTION_INTROUVABLE:{module}:{nom}")
        if alias != nom:
            raise AssemblyError(f"ALIAS_NON_PRIS_EN_CHARGE:{alias}")
        n, rel = defs[nom], f.relative_to(U.REPO).as_posix()
        if nom in vus:
            if ast.dump(vus[nom][0]) != ast.dump(n):
                raise AssemblyError(f"COLLISION_DE_NOMS:{nom}:{vus[nom][1]}:{rel}")
            return
        vus[nom] = (n, rel)
        for x in sorted({y.id for y in ast.walk(n) if isinstance(y, ast.Name) and isinstance(y.ctx, ast.Load)}):
            if x == nom:
                continue
            if x in defs:
                visiter(module, x, x)
            elif x in imports:
                importer(imports[x], x)
        ordre.append((nom, n, rel))

    def importer(origine: tuple, alias: str) -> None:
        module, nom = origine
        if module.split(".")[0] in STANDARD:
            if module != "__future__":
                bibliotheques.add(f"import {module}" + (f" as {alias}" if alias != module.split(".")[0] else "") if nom is None else f"from {module} import {nom}" + (f" as {alias}" if alias != nom else ""))
        elif nom is None:
            raise AssemblyError(f"MODULE_ENTIER_NON_EXTRAIT:{module}")
        else:
            visiter(module, nom, alias)
    for module, noms in pieces:
        for x in noms:
            visiter(module, x, x)
    return ordre, sorted(bibliotheques)


def _sha(n: ast.AST) -> str:
    return hashlib.sha256(ast.dump(n).encode()).hexdigest()


def assembler(pieces: list[tuple[str, list[str]]], liaison: str) -> dict:
    ordre, libs = extraire(pieces)
    faits, morceaux, provenance = set(), [], []
    for nom, n, rel in ordre:
        if id(n) in faits:
            continue
        faits.add(id(n))
        morceaux.append(ast.unparse(n))
        provenance.append({"nom": nom, "source": rel, "fragment_sha256": _sha(n)})
    pris = {p["nom"] for p in provenance}
    doubles = sorted(pris & set(U._definitions(liaison)))
    if doubles:
        raise AssemblyError("LA_LIAISON_REDEFINIT:" + ",".join(doubles))
    source = "\n".join(libs) + "\n\n\n" + "\n\n\n".join(morceaux) + "\n\n\n" + liaison.strip() + "\n"
    lignes = len(ast.unparse(ast.parse(liaison)).splitlines())
    return {"source": source, "provenance": provenance, "origines": sorted({p["source"] for p in provenance}), "fragments": len(provenance), "lignes_de_liaison": lignes, "lignes_natives": len("\n".join(morceaux).splitlines()), "source_sha256": hashlib.sha256(source.encode()).hexdigest()}


def verifier(source: str, provenance: list[dict]) -> list[str]:
    """Écarts entre le candidat et ses sources natives ACTUELLES (liste vide : assemblage fidèle)."""
    presents, ecarts, tables = U._definitions(source), [], {}
    for p in provenance:
        n = presents.get(p["nom"])
        if p["source"] not in tables:
            tables[p["source"]] = _table(U.REPO / p["source"])[0]
        actuel = tables[p["source"]].get(p["nom"])
        if actuel is None or _sha(actuel) != p["fragment_sha256"]:
            ecarts.append("SOURCE_NATIVE_CHANGEE:" + p["nom"])
        if n is None or _sha(n) != p["fragment_sha256"]:
            ecarts.append("FRAGMENT_MODIFIE:" + p["nom"])
    return ecarts


# ───────────── compositions proposées ─────────────
COMPOSITIONS = {
    "ordonnanceur-sous-mandat": {
        "objectif": "Ordonner des tâches dépendantes seulement si la demande n'excède pas le mandat",
        "pieces": [("obsidia_product_mission_delegation_review_v1", ["_cycles", "_toposort"]), ("scripts.obsidia_mission_authority_v0", ["scope_le"])],
        "liaison": '''
def ordonner(taches, dependances, demande, mandat):
    if not scope_le(demande, mandat):
        return {"etat": "REFUS", "raison": "DEMANDE_PLUS_LARGE_QUE_LE_MANDAT", "ordre": []}
    boucle = _cycles(taches, dependances)
    if boucle:
        return {"etat": "REFUS", "raison": "CYCLE:" + ",".join(boucle), "ordre": []}
    if len(taches) > mandat["max_actions"]:
        return {"etat": "REFUS", "raison": "TROP_D_ACTIONS", "ordre": []}
    return {"etat": "CANDIDAT", "raison": None, "ordre": _toposort(taches, dependances)}
''', "fonctions": ["ordonner", "scope_le", "_toposort", "_cycles"],
        "cas": [("ordre", 'ordonner(["c","a","b"], [("b","a"),("c","b")], {"allowed_target_paths":["x"],"max_actions":3}, {"allowed_target_paths":["x","y"],"max_actions":3})["ordre"]', ["a", "b", "c"]),
                ("hors-mandat", 'ordonner(["a"], [], {"allowed_target_paths":["z"],"max_actions":1}, {"allowed_target_paths":["x"],"max_actions":3})["raison"]', "DEMANDE_PLUS_LARGE_QUE_LE_MANDAT"),
                ("non-borne", 'ordonner(["a"], [], {"max_actions":1}, {"allowed_target_paths":["x"],"max_actions":3})["etat"]', "REFUS"),
                ("cycle", 'ordonner(["a","b"], [("a","b"),("b","a")], {"max_actions":2}, {"max_actions":2})["raison"]', "CYCLE:a,b"),
                ("trop", 'ordonner(["a","b"], [], {"max_actions":1}, {"max_actions":1})["raison"]', "TROP_D_ACTIONS")]},
    "journal-sans-secret": {
        "objectif": "Tenir un journal vérifiable dont les champs sensibles sont masqués avant scellement",
        "pieces": [("obsidia_http_openapi_adapter_v1", ["_redact_structure"]), ("obsidia_product_organization_lifecycle_v1", ["build_documentary_history", "verify_documentary_history"])],
        "liaison": '''
def journaliser(evenements):
    propres = [{"transition_ref": str(i), "effective_at_utc": e.get("quand"), "contenu": _redact_structure({k: v for k, v in e.items() if k != "quand"})} for i, e in enumerate(evenements)]
    return build_documentary_history({"transitions": propres})


def controler(journal):
    return verify_documentary_history({"entries": journal["entries"], "head_hash": journal["head_hash"]})


def falsifier(journal, rang, champ, valeur):
    copie = json.loads(json.dumps(journal))
    copie["entries"][rang]["transition"]["contenu"][champ] = valeur
    return copie
''', "imports": ["json"], "fonctions": ["journaliser", "controler", "_redact_structure", "build_documentary_history", "verify_documentary_history"],
        "cas": [("valide", 'controler(journaliser([{"quand":"2027-01-01","acte":"lire"},{"quand":"2027-01-02","acte":"relire"}]))["valid"]', True),
                ("masque", '"synthetique-123" in json.dumps(journaliser([{"quand":"2027-01-01","password":"synthetique-123"}]))', False),
                ("falsifie", 'controler(falsifier(journaliser([{"quand":"2027-01-01","acte":"lire"}]), 0, "acte", "ecrire"))["reason"]', "HISTORY_ENTRY_HASH_INVALID")]},
    "simplification-prouvee": {
        "objectif": "N'admettre une simplification que si l'égalité est prouvée, puis la sceller comme candidate",
        "pieces": [("obsidia_codex2.native_math_contracts", ["qualify_expression_pair"]), ("obsidia_product_structural_optimization_v1", ["make_candidate", "verify_candidate", "compare_candidates"])],
        "liaison": '''
def proposer(source, cible, domaine):
    preuve = qualify_expression_pair(source, cible, domaine)
    admis = preuve["status"] in ("EXACT_INT_POLYNOMIAL_EQUALITY", "EXHAUSTIVE_MODEL_EQUALITY")
    c = make_candidate(candidate_id="simplification", objective="simplifier", baseline={"metrics": {}}, transformation={"cible": cible}, resources=[], dependencies=[], constraints=[{"id": "egalite", "non_negotiable": True, "satisfied": admis}], preserve=["valeur"], expected_effects={}, adverse_effects=[], validation_method=preuve["status"])
    tri = compare_candidates([c], criteria=[])["candidates"][0]
    return {"etat": "ADMISE_A_LA_RELECTURE" if tri["admissible_for_review"] and verify_candidate(c)["valid"] else "REFUS", "preuve": preuve["status"], "autorise": c["authorizing"]}


V = lambda n: {"kind": "variable", "name": n}
K = lambda v: {"kind": "constant", "value": v}
B = lambda o, g, d: {"kind": "binary", "operator": o, "left": g, "right": d}
''', "fonctions": ["proposer", "qualify_expression_pair", "make_candidate", "compare_candidates"],
        "cas": [("factorisation", 'proposer(B("add", B("mul", V("x"), V("y")), V("y")), B("mul", B("add", V("x"), K(1)), V("y")), {"math": "int"})["etat"]', "ADMISE_A_LA_RELECTURE"),
                ("fausse", 'proposer(B("add", V("x"), V("x")), B("mul", V("x"), V("x")), {"math": "int"})["etat"]', "REFUS"),
                ("masque-de-bits", 'proposer(B("bit_and", V("x"), K(255)), V("x"), {"math": "bitvector", "width_bits": 8})["preuve"]', "EXHAUSTIVE_MODEL_EQUALITY"),
                ("sans-autorite", 'proposer(V("x"), V("x"), {"math": "int"})["autorise"]', False)]},
    "trame-aller-retour": {
        "objectif": "Encoder une trame d'entiers et prouver la relecture octet pour octet par deux moteurs indépendants",
        "pieces": [("obsidia_binary_representation_v1", ["encode_integer", "decode_integer"]), ("obsidia_codex2.binary_representation", ["encode_twos_complement", "decode_unsigned", "reinterpret_twos_complement", "sign_extend"])],
        "liaison": '''
def encoder_trame(valeurs):
    un = b"".join(encode_twos_complement(v, width=8, byteorder="little") for v in valeurs)
    deux = "".join(encode_integer(v, 8, signed=True, byteorder="little").encoded_hex for v in valeurs)
    if un.hex() != deux:
        raise ValueError("MOTEURS_DIVERGENTS")
    return deux


def relire_trame(texte):
    octets = bytes.fromhex(texte)
    un = [decode_integer(bytes([o]), 8, signed=True, byteorder="little").value for o in octets]
    deux = [reinterpret_twos_complement(decode_unsigned(bytes([o]), width=8, byteorder="little"), width=8) for o in octets]
    if un != deux:
        raise ValueError("MOTEURS_DIVERGENTS")
    return un


def elargir(texte):
    return [sign_extend(bytes.fromhex(texte)[i], source_width=8, target_width=16) for i in range(len(texte) // 2)]
''', "fonctions": ["encoder_trame", "relire_trame", "elargir", "encode_integer", "encode_twos_complement"],
        "cas": [("aller-retour", "relire_trame(encoder_trame([-128, -1, 0, 1, 127]))", [-128, -1, 0, 1, 127]), ("exhaustif", "relire_trame(encoder_trame(range(-128, 128))) == list(range(-128, 128))", True), ("octets", "encoder_trame([-128, -1, 1])", "80ff01"), ("elargissement", "elargir('80ff01')", [65408, 65535, 1])]},
}


def besoin(nom: str) -> tuple[dict, dict]:
    """Composition → besoin CONSTRUIRE complet, et sa provenance."""
    c = COMPOSITIONS[nom]
    a = assembler(c["pieces"], "".join(f"import {x}\n" for x in c.get("imports", [])) + c["liaison"])
    return {"nom": nom, "titre": nom, "objectif": c["objectif"], "formats": ["PYTHON_SOURCE"], "cible": f"periphery/agents/p1_lab_{nom.replace('-', '_')}.py", "fonctions": c["fonctions"], "source": a["source"],
            "sources": ["p1:besoin", *("p1:" + x.split("/")[-1] for x in a["origines"])], "cas": [{"nom": n, "expression": e, "attendu": v} for n, e, v in c["cas"]]}, a
