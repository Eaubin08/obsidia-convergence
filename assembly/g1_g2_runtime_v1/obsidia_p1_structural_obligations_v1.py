"""Questions structurelles préparées pour décision (P1-METADATA-03) : F-06 en deux obligations, Resources, relations de contrôle.

Rien n'est modifié ici : ni la grammaire, ni l'algèbre, ni une obligation constitutionnelle. Les contrôles s'exécutent sur le programme réel et disent ce qu'il fait.
"""
from __future__ import annotations

import obsidia_ir_candidate_grammar_v1 as G
import obsidia_ir_relation_algebra_candidate_v1 as A

LEAN = "P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215/formal/IR_APPLICATION_GRAMMAR_CANDIDATE_V1.lean"


def conformite_des_phases() -> dict:
    """Pour chaque statut épistémique du programme : une invocation, une déclaration, sont-elles acceptées ?"""
    objet = G.Term(G.Identity("s:objet", "o"), "STATE", G.TermSort.ENTITY, G.Epistemic.DECLARED_NOT_EXECUTED, "f")
    t = {}
    for e in G.Epistemic:
        t[e.value] = {}
        for nom, genre in (("invocation", G.OperatorKind.METHOD_INVOCATION), ("declaration", G.OperatorKind.METHOD_DECLARATION)):
            op = G.Operator(genre, "Run", (), target_id=objet.identity.qualified_id) if nom == "invocation" else G.Operator(genre, "Run", ())
            try:
                G.validate_graph(G.Graph((objet, G.Term(G.Identity("s:" + nom, "x"), "CALL", G.TermSort.OPERATION, e, "f", operator=op))))
                t[e.value][nom] = "ACCEPTEE"
            except G.GrammarError as exc:
                t[e.value][nom] = "REFUSEE:" + str(exc)
    interdits = [k for k in ("DECLARED_NOT_EXECUTED", "AVAILABLE_NOT_INVOKED", "EVENT_DECLARED") if t[k]["invocation"] == "ACCEPTEE"]
    decl = [k for k, v in t.items() if k != "DECLARED_NOT_EXECUTED" and v["declaration"] == "ACCEPTEE"]
    return {"matrice": t, "ecarts": [f"une invocation portant le statut {k} est acceptée" for k in interdits] + [f"une déclaration portant le statut {k} est acceptée" for k in decl], "conforme": not (interdits or decl)}


def f06() -> dict:
    c = conformite_des_phases()
    return {"id": "F-06", "obligation_courante_inchangee": "Model epistemic distinctions declaration/availability/invocation/observation — candidate implementation tested; proof open",
            "obligations_preparees": [
                {"id": "F-06-M", "objet": "preuve du modèle", "enonce": "Dans le modèle Lean, un terme déclaré n'est ni invoqué ni observé, et une cause exige deux extrémités observées.",
                 "critere": "les théorèmes nommés compilent, avertissements en erreurs, sans axiome ajouté", "source": LEAN,
                 "theoremes": ["declaration_is_not_invocation", "declared_event_is_not_observed", "cause_relation_requires_observed_endpoints"],
                 "non_couvert": "aucun théorème ne porte sur la phase « disponible »", "statut_propose": "DEMONTREE_DANS_LE_MODELE si la compilation est rejouée"},
                {"id": "F-06-I", "objet": "conformité de l'implémentation", "enonce": "Le programme refuse tout terme dont le statut contredit sa nature (déclaration, disponibilité, invocation, observation).",
                 "critere": "matrice exhaustive statut × nature sans écart, puis correspondance démontrée entre les statuts du programme et les phases du modèle", "controle": c,
                 "non_couvert": "aucune preuve ne relie le programme Python au modèle Lean", "statut_propose": "OUVERTE" if not c["conforme"] else "TESTEE_NON_PROUVEE"}],
            "decision_requise": "scinder F-06, et décider si le programme doit refuser les écarts listés (modification de la grammaire candidate)"}


def controle() -> dict:
    def t(n):
        return G.Term(G.Identity("r", n), "FLOW", G.TermSort.OPERATION, G.Epistemic.DECLARED_NOT_EXECUTED, "f")

    def r(a, b, preuve):
        return G.Relation(a.identity.qualified_id, b.identity.qualified_id, G.RelationKind.CONTROL_SUCCESSOR, G.Epistemic.DECLARED_NOT_EXECUTED, (preuve,))
    a, b, c = map(t, "abc")
    termes = {x.identity.qualified_id: x for x in (a, b, c)}
    d = A.compose_relations(r(a, b, "cfg:1"), r(b, c, "cfg:2"), termes)
    try:
        A.compose_relations(r(a, b, "cfg:1"), r(a, c, "cfg:2"), termes)
        rupture = "ACCEPTEE"
    except A.RelationCompositionError as exc:
        rupture = "REFUSEE:" + str(exc)
    essais = {"compose_vaut_atteignabilite": d.derived_kind == "CONTROL_REACHABILITY_CANDIDATE", "aucune_arete_immediate_creee": d.result_kind is None, "preuves_des_deux_aretes_conservees": set(d.evidence_refs) == {"cfg:1", "cfg:2"},
              "aucune_cause": d.causal_claim is False, "chemin_discontinu": rupture.startswith("REFUSEE")}
    return {"id": "RELATIONS_DE_CONTROLE", "contrats": [
        {"relation": "CONTROL_SUCCESSOR", "sens": "arête immédiate du graphe de contrôle, déclarée ou observée", "transitive": False, "produite_par": "adaptateurs (LLVM, WebAssembly, analyse de code)", "preuve_exigee": "référence à l'arête source",
         "usages": ["obsidia_ir_candidate_grammar_v1 : profil d'extrémités (opération, événement, état)", "obsidia_codex2/ir_grammar_model.py : relation du modèle Codex 2", "candidate/codex2_tinygrad_reverse/tests/test_ir_sufficiency.py"]},
        {"relation": "CONTROL_REACHABILITY_CANDIDATE", "sens": "il existe un chemin d'arêtes immédiates ; ne dit ni qu'il est emprunté, ni qu'il est immédiat", "transitive": True, "produite_par": "obsidia_ir_relation_algebra_candidate_v1.compose_relations seulement", "preuve_exigee": "les preuves de toutes les arêtes composées",
         "usages": ["algèbre de relations de P1 et copie de référence dans Codex 2", "obsidia_p1_registry_replay_v1 : rejeu des registres"], "limite": "l'algèbre compose deux arêtes ; un chemin plus long n'est pas composé par elle, car la relation dérivée n'est pas un genre de la grammaire"}],
        "controles": essais, "conforme": all(essais.values()),
        "divergence_conservee": "le registre IR_RELATION_COMPOSITION_CANDIDATE (15/12) annonce CONTROL_SUCCESSOR ; le moteur et le registre ultérieur annoncent l'atteignabilité",
        "decision_requise": "marquer l'ancien registre comme remplacé, ou le garder comme divergence ouverte"}


def ressources() -> dict:
    return {"id": "Resources", "statut_retenu": "lecture disponible, planification non retrouvée",
            "recherche": {"references_git": ["codex1", "codex2", "historique", "p1", "HEAD"], "motifs": ["budget de ressources", "allocation", "réservation de capacité", "planification de capacité", "capacity plan", "class …Budget"], "resultat": "aucun mécanisme d'allocation ou de planification"},
            "mecanismes_voisins_retrouves": [
                {"ou": "obsidia_product_mission_delegation_review_v1 (BUILD04)", "fait": "accepte capacity_value et capacity_unit dans une observation ; aucune comparaison à une demande, aucune réservation"},
                {"ou": "obsidia_product_resource_admission_v1 (BUILD11)", "fait": "refuse une ressource indisponible, sinon HOLD sans mandat natif ; désormais appelé par GOUVERNER et CONSTRUIRE"},
                {"ou": "scripts/obsidia_bounded_mission_v0", "fait": "budget d'ACTIONS par mission (max_actions, remaining_action_budget, refus PLAN_EXCEEDS_REMAINING_ACTION_BUDGET)"},
                {"ou": "scripts/obsidia_mission_authority_v0", "fait": "refus DAAW_BUDGET_EXCEEDED pour le même budget d'actions"},
                {"ou": "scripts/obsidia_build", "fait": "budget de TEMPS pour une commande de test"}],
            "lecture": "Ces budgets bornent des actions ou une durée ; aucun ne planifie la capacité d'une ressource partagée.", "decision_requise": "construire ou non une planification de capacité : ce serait une fonction nouvelle, pas une récupération"}


def etat() -> dict:
    return {"schema": "P1_METADATA_03_STRUCTURAL_OBLIGATIONS_V1", "loi_canonique_modifiee": False, "elements": [f06(), ressources(), controle()]}
