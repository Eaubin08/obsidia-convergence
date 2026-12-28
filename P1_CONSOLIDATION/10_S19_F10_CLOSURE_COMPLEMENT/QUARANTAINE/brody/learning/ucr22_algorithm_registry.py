"""
UCR22 Historical Algorithm Registry.

8 algorithms documented in the UCR22 register (CSV-only source).
No Python source file found for any of these algorithms in available archives.
Status for all: SOURCE_DEFINITION_MISSING (CSV metrics only, no executable source).

Source: OBSIDIA_ALGORITHMES_METHODES_FAMILLES_CROISEMENTS_SUITE09.zip
        CSV_SOURCES/F10_HISTORY/UCR22_ALGORITHM_REGISTRY_7B5DDFB4188C.csv
"""

from __future__ import annotations

from typing import Any

UCR22_ALGORITHMS: list[dict[str, Any]] = [
    {
        "algorithm_id": "ALG-01-ACTANTIAL-LATTICE",
        "name": "Actantial Lattice Deciphering",
        "mathematical_basis": "Treillis de Galois & Grammaire Dépendancielle",
        "input_type": "str (Surface textuelle)",
        "output_type": "DependencyGraph (Arbre syntaxique & rôles actantiels)",
        "nature": "AUTHENTIFIED_SOURCE_CODE",
        "cohort_scope": "Stack Native Brody F10",
        "status": "SOURCE_DEFINITION_MISSING",
        "note": "Source file app/semantic/lattice/french_grammar.py not in writable scope",
    },
    {
        "algorithm_id": "ALG-02-AST-KWARG-PROPAGATION",
        "name": "AST Kwarg Propagation",
        "mathematical_basis": "Réécriture de Termes d'Arbres de Syntaxe Abstraite",
        "input_type": "ast.Call / ast.FunctionDef",
        "output_type": "AST Node modifié (kwarg propagé)",
        "nature": "AUTHENTIFIED_SOURCE_CODE",
        "cohort_scope": "Méthodes AST X95 (18 expériences)",
        "status": "SOURCE_DEFINITION_MISSING",
        "note": "Source file x95-isolated/run_experiments_x95.py not found in archives",
    },
    {
        "algorithm_id": "ALG-03-AST-DISJUNCTIVE-GUARD",
        "name": "AST Disjunctive Guard Extension",
        "mathematical_basis": "Logique Propositionnelle & Extension Disjonctive",
        "input_type": "ast.UnaryOp / ast.BoolOp",
        "output_type": "Clause disjonctive étendue",
        "nature": "AUTHENTIFIED_SOURCE_CODE",
        "cohort_scope": "Méthodes AST X95 (3 expériences)",
        "status": "SOURCE_DEFINITION_MISSING",
        "note": "Source file x95-isolated/run_experiments_x95.py not found in archives",
    },
    {
        "algorithm_id": "ALG-04-ACTANTIAL-PROJECTION",
        "name": "Actantial Agent Projection (G14 R25)",
        "mathematical_basis": "Morphisme de Graphes & Assignation Thématique",
        "input_type": "Graphe actantiel non orienté",
        "output_type": "Graphe orienté enrichi du rôle AGENT",
        "nature": "AUTHENTIFIED_SOURCE_CODE",
        "cohort_scope": "Codex G14 R25",
        "status": "CODE_INTEGRATED_UNTESTED",
        "note": "Implemented in brody/adapters/R25_RUN.py (ported); not standalone algo file",
    },
    {
        "algorithm_id": "ALG-05-PASSIVE-SCOPE-COMPOSITION",
        "name": "Passive Scope Composition (G14 R28)",
        "mathematical_basis": "Composition Catégorielle d'Arêtes",
        "input_type": "Paire de sous-graphes",
        "output_type": "Graphe composé avec PASSIVE_SCOPE scellé",
        "nature": "AUTHENTIFIED_SOURCE_CODE",
        "cohort_scope": "Codex G14 R28",
        "status": "CODE_INTEGRATED_UNTESTED",
        "note": "Implemented in brody/adapters/R28_RUN.py (ported); not standalone algo file",
    },
    {
        "algorithm_id": "ALG-06-BOUNDED-GOVERNOR-DERIVATION",
        "name": "Bounded Governor Derivation (G14 R29)",
        "mathematical_basis": "Vérification Formelle Bornée sous Invariants KX108",
        "input_type": "Spécification de méthode & invariant gouverneur",
        "output_type": "Méthode dérivée vérifiée sans mutation canonique",
        "nature": "AUTHENTIFIED_SOURCE_CODE",
        "cohort_scope": "Codex G14 R29",
        "status": "CODE_INTEGRATED_UNTESTED",
        "note": "Implemented in brody/adapters/R29_RUN.py (ported); not standalone algo file",
    },
    {
        "algorithm_id": "ALG-07-TENSOR-EQUILIBRIUM-21D",
        "name": "Tensor Activation & Balance Equilibrium 21D",
        "mathematical_basis": "Algèbre Linéaire en Espace Discret 21D",
        "input_type": "float[21] (Signaux de micro-arbres)",
        "output_type": "float (Score composite d'équilibre >= 0.85)",
        "nature": "AUTHENTIFIED_SOURCE_CODE",
        "cohort_scope": "Brody Cognition P1",
        "status": "CODE_INTEGRATED_UNTESTED",
        "note": "Implemented in brody/cognition/point_cloud_21d.py + balance_engine.py",
    },
    {
        "algorithm_id": "ALG-08-FRACTAL-ACTIVE-FORGETTING",
        "name": "Fractal Relational Active Forgetting",
        "mathematical_basis": "Élagage de Graphe Relationnel par Preuve Cryptographique",
        "input_type": "Store de relations (7 attributs)",
        "output_type": "Store élagué sans arêtes contradictoires",
        "nature": "AUTHENTIFIED_SPEC_AND_CODE",
        "cohort_scope": "Pépites P2/P3 & UCR-17/21",
        "status": "CODE_INTEGRATED_UNTESTED",
        "note": "Implemented in brody/memory/fractal.py (ported)",
    },
]


def get_algorithm(algorithm_id: str) -> dict[str, Any] | None:
    for algo in UCR22_ALGORITHMS:
        if algo["algorithm_id"] == algorithm_id:
            return dict(algo)
    return None


def list_algorithms(status: str | None = None) -> list[dict[str, Any]]:
    if status is None:
        return [dict(a) for a in UCR22_ALGORITHMS]
    return [dict(a) for a in UCR22_ALGORITHMS if a["status"] == status]


__all__ = [
    "UCR22_ALGORITHMS",
    "get_algorithm",
    "list_algorithms",
]
