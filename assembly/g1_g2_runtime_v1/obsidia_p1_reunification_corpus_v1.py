"""P1-FUNCTIONAL-02 : corpus de la classe RÉUNIFICATION. Un corpus ANNOTÉ (vérité connue, écrite avant l'essai) et un corpus RÉEL lu dans l'historique Git (sans vérité)."""
from __future__ import annotations

import subprocess
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
CODEX1 = "refs/conservation/metadata-01/codex1"

_NORD = {"montants.py": '''TAUX = 20


def ttc(ht):
    """Montant avec taxe, en centimes."""
    return ht + ht * TAUX // 100


def remise(prix, taux):
    if taux < 0 or taux > 100:
        raise ValueError("taux")
    return prix - prix * taux // 100


def double(x):
    return x + x


def arrondir(v):
    return (v + 5) // 10 * 10


def total(lignes):
    return sum(ttc(x) for x in lignes)
''', "textes.py": '''import re


def reference(texte):
    m = re.search(r"REF-(\\d+)", texte)
    return m.group(1) if m else None


def initiales(nom):
    return "".join(p[0] for p in nom.split())
'''}
_SUD = {"calculs.py": '''TAUX = 10


def ttc(ht):
    """Montant avec taxe, en centimes."""
    return ht + ht * TAUX // 100


def remise(prix, taux):
    return prix - prix * taux // 100


def deux_fois(n):
    return 2 * n


def arrondir(v):
    return v // 10 * 10


def marge(vente, achat):
    return vente - achat


def score(x):
    return poids(x) * 2
''', "textes.py": '''import re


def reference(document):
    trouve = re.search(r"REF-(\\d+)", document)
    return trouve.group(1) if trouve else None


def initiales(nom, separateur):
    return separateur.join(p[0] for p in nom.split())


def compter(mots):
    n = 0
    for _ in mots:
        n += 1
    return n
'''}
_NORD2 = {**_NORD, "montants.py": _NORD["montants.py"].replace("(v + 5) // 10 * 10", "(v + 5) // 10 * 10 if v >= 0 else -((-v + 5) // 10 * 10)") + '''

def compter(mots):
    return len(list(mots))
'''}
CAS = {"ttc": [{"nom": "cent", "expression": "ttc(100)", "attendu": 120}, {"nom": "zero", "expression": "ttc(0)", "attendu": 0}],
       "remise": [{"nom": "moitie", "expression": "remise(100, 50)", "attendu": 50}],
       "arrondir": [{"nom": "sept", "expression": "arrondir(17)", "attendu": 20}, {"nom": "negatif", "expression": "arrondir(-15)", "attendu": -20}],
       "reference": [{"nom": "trouvee", "expression": "reference('x REF-42')", "attendu": "42"}, {"nom": "absente", "expression": "reference('x')", "attendu": None}],
       "compter": [{"nom": "trois", "expression": "compter(['a', 'b', 'c'])", "attendu": 3}, {"nom": "vide", "expression": "compter([])", "attendu": 0}],
       "total": [{"nom": "deux", "expression": "total([100, 200])", "attendu": 360}], "marge": [{"nom": "simple", "expression": "marge(5, 3)", "attendu": 2}], "double": [{"nom": "trois", "expression": "double(3)", "attendu": 6}], "deux_fois": [{"nom": "trois", "expression": "deux_fois(3)", "attendu": 6}]}
N1, S1, N2 = "nord@1", "sud@1", "nord@2"
# vérité écrite à la main : (unité, unité) → relation attendue après comparaison
VERITE = {
    (f"{N1}:montants.py:ttc", f"{S1}:calculs.py:ttc"): "CONTRADICTION", (f"{N1}:montants.py:remise", f"{S1}:calculs.py:remise"): "CONTRAT_DIFFERENT", (f"{N1}:montants.py:double", f"{S1}:calculs.py:deux_fois"): "EQUIVALENCE_DEMONTREE",
    (f"{N1}:montants.py:arrondir", f"{S1}:calculs.py:arrondir"): "CONTRADICTION", (f"{N1}:montants.py:arrondir", f"{N2}:montants.py:arrondir"): "CONTRADICTION", (f"{N1}:textes.py:reference", f"{S1}:textes.py:reference"): "STRUCTURE_IDENTIQUE",
    (f"{N1}:textes.py:initiales", f"{S1}:textes.py:initiales"): "SIGNATURE_DIFFERENTE", (f"{N1}:montants.py:ttc", f"{N2}:montants.py:ttc"): "EMPREINTE_IDENTIQUE", (f"{N1}:montants.py:total", f"{N2}:montants.py:total"): "EMPREINTE_IDENTIQUE",
    (f"{N2}:montants.py:compter", f"{S1}:textes.py:compter"): "MEME_COMPORTEMENT_OBSERVE", (f"{N1}:montants.py:TAUX", f"{S1}:calculs.py:TAUX"): "INCONNUE"}


def annote() -> dict:
    return {"sources": [{"ref": "nord", "version": "1", "perimetre": "facturation", "fichiers": _NORD, "preuves": [{"fonction": "ttc", "type": "essai", "ref": "essai:nord-ttc"}]}, {"ref": "sud", "version": "1", "perimetre": "facturation", "fichiers": _SUD}, {"ref": "nord", "version": "2", "perimetre": "facturation", "fichiers": _NORD2, "remplace": N1}],
            "proteger": ["ttc", "remise", "marge", "reference", "total"], "cas": CAS, "contraintes": ["aucun chantier modifié"], "divergences_connues": [{"nom": "initiales", "motif": "deux usages voulus"}], "conditions_de_qualification": ["tous les cas gardent leur résultat"], "conditions_d_arret": ["fonction protégée absente", "comportement changé sans décision"]}


def _git(ref: str, chemin: str) -> str:
    return subprocess.run(["git", "--no-optional-locks", "show", f"{ref}:{chemin}"], cwd=RACINE, capture_output=True, check=True).stdout.decode("utf-8-sig")


def reel() -> dict:
    """Quatre générations réelles du langage de représentation binaire et de ses lois : Codex 1 (référence conservée), runtime actuel, Codex 2. Lecture Git seulement."""
    rt, c2 = "assembly/g1_g2_runtime_v1/", "candidate/codex2_tinygrad_reverse/obsidia_codex2/"
    return {"sources": [{"ref": "codex1", "version": "conserve", "fichiers": {f: _git(CODEX1, rt + f) for f in ("obsidia_binary_representation_v1.py", "obsidia_representation_learning_v1.py")}},
                        {"ref": "p1", "version": "actuel", "fichiers": {f: _git("HEAD", rt + f) for f in ("obsidia_binary_representation_v1.py", "obsidia_representation_learning_v1.py")}},
                        {"ref": "codex2", "version": "actuel", "fichiers": {f: _git("HEAD", c2 + f) for f in ("binary_representation.py",)}}],
            "proteger": [], "cas": {}, "conditions_de_qualification": ["fragments identiques à la source"], "conditions_d_arret": ["dépendance absente"]}


def mesurer(r: dict, verite: dict) -> dict:
    rel = {frozenset((x["a"], x["b"])): x["relation"] for x in r["comparaison"]["relations"]}
    att = {frozenset(k): v for k, v in verite.items()}
    faux = [{"paire": sorted(k), "attendu": v, "obtenu": rel.get(k)} for k, v in att.items() if rel.get(k) != v]
    # erreur grave : déclarer sûre une paire que la vérité dit différente
    from obsidia_p1_functional_reunification_v1 import SURES
    graves = [x for x in faux if x["obtenu"] in SURES]
    return {"paires_annotees": len(att), "justes": len(att) - len(faux), "ecarts": faux, "rapprochements_faux": len(graves)}
