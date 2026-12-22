"""Structured seed definitions for P1 Governance Console V1.

Every record is explicitly tagged with a provenance_class:
- REAL_NATIVE: derived from native G1/G2 runtime modules
- INDICATIVE_UNCONSOLIDATED: founder-communicated provisional figures (not certified)
- FIXTURE_LAB: laboratory demonstration fixture (non-sovereign)
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_sha256(obj: Any) -> str:
    encoded = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


BRODY_PROVISIONAL_METRICS: list[dict[str, Any]] = [
    {"id": "initial_occurrences", "label": "Occurrences initiales", "value": "117 000", "numeric_approx": 117000, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "fingerprint_groups", "label": "Regroupements par empreinte", "value": "25 000", "numeric_approx": 25000, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "ast_symbols_total", "label": "Symboles AST (historique + cible)", "value": "65 000", "numeric_approx": 65000, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "ast_symbols_runtime", "label": "Symboles AST du runtime actuel", "value": "30 000", "numeric_approx": 30000, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "structural_gaps", "label": "Écarts structurels historiques", "value": "35 000", "numeric_approx": 35000, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "core_sources_v1_v2", "label": "Sources Core V1/V2 disponibles", "value": "6 800", "numeric_approx": 6800, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "same_path_identical", "label": "Correspondances identiques au même chemin", "value": "3 000 à 4 000", "numeric_approx": 3500, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "other_path_syntactic", "label": "Correspondances syntaxiques à un autre chemin", "value": "9 300", "numeric_approx": 9300, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "historical_variations", "label": "Variations historiques", "value": "3 500", "numeric_approx": 3500, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "unmatched_paths", "label": "Éléments sans correspondance de chemin", "value": "1 900", "numeric_approx": 1900, "status": "INDICATIVE_UNCONSOLIDATED"},
    {"id": "common_review_queue", "label": "File commune à examiner", "value": "~12 500", "numeric_approx": 12500, "status": "INDICATIVE_UNCONSOLIDATED"},
]

BRODY_REUNIFICATION_RULES: list[dict[str, str]] = [
    {"code": "R01", "rule": "Aucune perte fonctionnelle", "enforcement": "KX108_GATE_REQUIRED"},
    {"code": "R02", "rule": "Aucune suppression implicite", "enforcement": "UNAUTHORIZED_SOURCE_DELETION = FALSE"},
    {"code": "R03", "rule": "Aucune fusion fondée uniquement sur le nom", "enforcement": "SEMANTIC_PROOF_REQUIRED"},
    {"code": "R04", "rule": "Aucune fusion fondée uniquement sur le chemin", "enforcement": "PATH_NOT_SUFFICIENT"},
    {"code": "R05", "rule": "Aucune équivalence comportementale déduite uniquement d'une empreinte ou d'un AST", "enforcement": "BEHAVIORAL_ATTESTATION_REQUIRED"},
    {"code": "R06", "rule": "Conservation des objectifs distincts", "enforcement": "MISSION_SCOPE_PRESERVED"},
    {"code": "R07", "rule": "Conservation des fonctionnalités complémentaires", "enforcement": "CAPABILITY_UNION_PRESERVED"},
    {"code": "R08", "rule": "Conservation des sources historiques", "enforcement": "ARCHIVE_IMMUTABLE"},
    {"code": "R09", "rule": "Conservation des relations de provenance", "enforcement": "MERKLE_AND_LINEAGE_REQUIRED"},
    {"code": "R10", "rule": "Implémentation avant réparation non bloquante", "enforcement": "BUILD_FIRST_REGISTER_DEVIATIONS"},
    {"code": "R11", "rule": "Réparations enregistrées séparément", "enforcement": "SEPARATE_REPAIR_LEDGER"},
    {"code": "R12", "rule": "HOLD localisé en cas d'incertitude", "enforcement": "FAIL_CLOSED_LOCAL_HOLD"},
]


def get_seed_missions() -> list[dict[str, Any]]:
    brody_contract = {
        "mission_id": "MISSION-BRODY-REUNIFICATION-V1",
        "title": "BRODY — RÉUNIFICATION SENS / COGNITION / LINGUISTIQUE",
        "status": "ACTIVE_REMOTE_PC2_READONLY_ON_PC1",
        "provenance_class": "INDICATIVE_UNCONSOLIDATED",
        "decision_authority": "KX108_ONLY",
        "release_authorized": False,
        "merge_execution_authorized": False,
        "version": 1,
        "objective": "Unifier les briques Sens, Cognition et Linguistique de Brody sans perte fonctionnelle ni suppression implicite.",
        "finality": "Préparer un contrat de réunification auditable et réversible sous autorité KX108_ONLY.",
        "scope": "Sources Core V1/V2, symboles AST runtime/historique, manifestes et checkpoints PowerShell PC2.",
        "method": "Inventaire non destructif -> Regroupement structurel -> Qualification sémantique -> Contrat KX108 -> HOLD avant fusion.",
        "phases": [
            {"id": "P1", "name": "Inventaire & Empreintes (PC2 PowerShell)", "status": "ACTIVE_ON_PC2"},
            {"id": "P2", "name": "Import & Consolidation des Manifestes", "status": "READY_FOR_IMPORT"},
            {"id": "P3", "name": "Qualification sémantique & Écarts", "status": "PENDING"},
            {"id": "P4", "name": "Validation KX108 & Contrat de fusion", "status": "HOLD"},
        ],
        "constraints": [
            "Ne jamais interrompre la campagne PC2 active",
            "Ne jamais lancer de nouvelle réunification Brody depuis PC1",
            "Aucune mutation directe depuis le frontend",
        ],
        "invariants": [
            "KX108_AUTHORITY = UNCHANGED",
            "KX108_ONLY = TRUE",
            "BRODY_ACTIVE_RUN_INTERRUPTED = FALSE",
            "UNAUTHORIZED_SOURCE_DELETION = FALSE",
            "RELEASE = HOLD",
        ],
        "success_criteria": [
            "100% des sources historiques conservées",
            "Preuves de provenance et empreintes SHA-256 vérifiables",
            "Zéro suppression implicite",
        ],
        "competent_authorities": ["KX108_SOVEREIGN_GATE", "FOUNDER_CONSTITUENT"],
        "enabled_agents": ["powershell-pc2-runner", "obsidia-native-readonly", "python-brody-inspector"],
        "authorized_resources": ["manifests_dir (READ_ONLY)", "checkpoints_dir (READ_ONLY)", "p1_console_registry.db"],
        "closure_conditions": [
            "Tous les éléments de la file commune examinés",
            "Approbation explicite KX108 + Fondateur",
        ],
        "rules": BRODY_REUNIFICATION_RULES,
    }
    brody_contract["fingerprint_sha256"] = compute_sha256(brody_contract)

    p1_console_mission = {
        "mission_id": "MISSION-P1-CONSOLE-PILOTAGE-V1",
        "title": "P1 — CONSOLE UNIVERSELLE DE GOUVERNANCE V1",
        "status": "ACTIVE",
        "provenance_class": "REAL_NATIVE",
        "decision_authority": "KX108_ONLY",
        "release_authorized": False,
        "merge_execution_authorized": False,
        "version": 1,
        "objective": "Fournir une interface de pilotage générique raccordée en lecture aux organes natifs G1/G2.",
        "finality": "Observer, auditer, rejouer et préparer les décisions sans aucune autorité souveraine frontend.",
        "scope": "assembly/g1_g2_runtime_v1/apps/p1_governance_console/ (isolé des campagnes Codex).",
        "method": "4 couches séparées (UI -> API P1 -> Adaptateurs natifs -> Registre) sous KX108_ONLY.",
        "phases": [
            {"id": "P1", "name": "Découverte des organes natifs", "status": "DONE"},
            {"id": "P2", "name": "Construction UI + API + Adaptateurs", "status": "IN_PROGRESS"},
            {"id": "P3", "name": "Tests intégrés & Portabilité PC1/PC2", "status": "PENDING"},
        ],
        "constraints": ["Coactivité Codex préservée", "KX108_ONLY", "Aucune connexion payante requise"],
        "invariants": ["KX108_ONLY = TRUE", "CODEX_PARALLEL_RUNS_INTERRUPTED = FALSE", "RELEASE = HOLD"],
        "success_criteria": ["15 critères de validation Section 9 démontrés"],
        "competent_authorities": ["KX108_SOVEREIGN_GATE"],
        "enabled_agents": ["obsidia-native-readonly", "python-inspector"],
        "authorized_resources": ["assembly/g1_g2_runtime_v1 (READ_ONLY)"],
        "closure_conditions": ["Tests passés", "Commit isolé validé"],
        "rules": [],
    }
    p1_console_mission["fingerprint_sha256"] = compute_sha256(p1_console_mission)

    fixture_suspended = {
        "mission_id": "MISSION-LAB-TRADUCTION-IR-00",
        "title": "OBSERVATION CONTRATS IR / OS TRAD (LECTURE SEULE)",
        "status": "SUSPENDED",
        "provenance_class": "FIXTURE_LAB",
        "decision_authority": "KX108_ONLY",
        "release_authorized": False,
        "merge_execution_authorized": False,
        "version": 1,
        "objective": "Observer les représentations IR L2 disponibles sans interférer avec les campagnes Codex actives.",
        "finality": "Vérification structurelle réversible.",
        "scope": "obsidia_ir_l2_v1.py, obsidia_translation_composition_v1.py",
        "method": "Inspection lecture seule des contrats publiés.",
        "phases": [{"id": "P1", "name": "Lecture contrats IR", "status": "SUSPENDED"}],
        "constraints": ["Ne pas modifier les fichiers Codex"],
        "invariants": ["CODEX_PARALLEL_RUNS_INTERRUPTED = FALSE"],
        "success_criteria": ["Zéro interférence"],
        "competent_authorities": ["KX108_SOVEREIGN_GATE"],
        "enabled_agents": ["obsidia-ir-observer"],
        "authorized_resources": ["obsidia_ir_l2_v1 (READ_ONLY)"],
        "closure_conditions": ["Fin campagne Codex"],
        "rules": [],
    }
    fixture_suspended["fingerprint_sha256"] = compute_sha256(fixture_suspended)

    return [brody_contract, p1_console_mission, fixture_suspended]


def get_seed_workflows() -> list[dict[str, Any]]:
    return [
        {
            "workflow_id": "WF-P1-GOVERNED-PIPELINE",
            "name": "Chaîne Gouvernée P1 (Planifié vs Exécuté)",
            "provenance_class": "REAL_NATIVE",
            "planned_nodes": [
                {"id": "n1", "label": "Intention / Intake", "kind": "INPUT", "agent": "product-intake", "contract": "C1_COMPANY_MODEL", "status": "DONE"},
                {"id": "n2", "label": "Traduction IR L2", "kind": "TRANSFORM", "agent": "obsidia-translator", "contract": "IR_L2_STRUCTURAL_V1", "status": "DONE"},
                {"id": "n3", "label": "Avis Sigma (4 votes)", "kind": "PROPOSAL", "agent": "sigma-advisory", "contract": "SIGMA_TOOLING_V1", "status": "DONE"},
                {"id": "n4", "label": "Garde KX108 (PRE)", "kind": "DECISION", "agent": "kx108-gate", "contract": "KX108_ONLY", "status": "HOLD"},
                {"id": "n5", "label": "Exécution / Writer", "kind": "EXECUTION", "agent": "governed-writer", "contract": "WRITE_CAPABILITY_V1", "status": "BLOCKED_HOLD"},
                {"id": "n6", "label": "Preuve & Merkle (POST)", "kind": "RESULT", "agent": "merkle-auditor", "contract": "AUDIT_MERKLE_4A1", "status": "READY_READONLY"},
            ],
            "planned_edges": [
                {"from": "n1", "to": "n2", "condition": "schema_valid"},
                {"from": "n2", "to": "n3", "condition": "ir_reversible"},
                {"from": "n3", "to": "n4", "condition": "quorum_4"},
                {"from": "n4", "to": "n5", "condition": "kx108_allow_and_ticket"},
                {"from": "n5", "to": "n6", "condition": "post_receipt"},
            ],
            "executed_trace": [
                {
                    "step": 1, "node_id": "n1", "outcome": "OK",
                    "note": "Intake lu en lecture seule",
                    "provenance_class": "REAL_NATIVE",
                    "provenance_source": "obsidia_organization_admin_intake_v1.py",
                    "provenance_mode": "READ_ONLY_OBSERVATION",
                },
                {
                    "step": 2, "node_id": "n2", "outcome": "OK",
                    "note": "IR L2 encodé/décodé sans perte",
                    "provenance_class": "REAL_NATIVE",
                    "provenance_source": "obsidia_ir_l2_v1.py",
                    "provenance_mode": "READ_ONLY_OBSERVATION",
                },
                {
                    "step": 3, "node_id": "n3", "outcome": "ADVISORY_ONLY",
                    "note": "Sigma consultatif uniquement",
                    "provenance_class": "REAL_NATIVE",
                    "provenance_source": "sigma/guard.py",
                    "provenance_mode": "ADVISORY_NO_TICKET",
                },
                {
                    "step": 4, "node_id": "n4", "outcome": "HOLD",
                    "note": "KX108_ONLY maintient HOLD sur toute mutation",
                    "provenance_class": "REAL_NATIVE",
                    "provenance_source": "obsidia_governance_runtime_v1.py",
                    "provenance_mode": "KX108_ONLY_HOLD",
                },
            ],
            "exceptions": ["n5 non exécuté : rail d'écriture coupé (RELEASE = HOLD)"],
            "retries": 0,
        },
        {
            "workflow_id": "WF-BRODY-PC2-IMPORT",
            "name": "Pipeline Brody PC2 -> Console P1 (Lecture Seule)",
            "provenance_class": "FIXTURE_LAB",
            "planned_nodes": [
                {"id": "b1", "label": "Run PowerShell PC2", "kind": "INPUT", "agent": "powershell-pc2", "contract": "READONLY_INVENTORY", "status": "ACTIVE_REMOTE"},
                {"id": "b2", "label": "Manifestes JSON/CSV/SQLite", "kind": "TRANSFORM", "agent": "brody-importer", "contract": "IMPORT_SCHEMA_V1", "status": "READY"},
                {"id": "b3", "label": "Contrôle 12 Règles Brody", "kind": "DECISION", "agent": "kx108-gate", "contract": "BRODY_12_RULES", "status": "HOLD"},
                {"id": "b4", "label": "Registre Local Console", "kind": "RESULT", "agent": "p1-registry", "contract": "SQLITE_LEDGER", "status": "READY"},
            ],
            "planned_edges": [
                {"from": "b1", "to": "b2", "condition": "checkpoint_emitted"},
                {"from": "b2", "to": "b3", "condition": "no_implicit_delete"},
                {"from": "b3", "to": "b4", "condition": "provenance_preserved"},
            ],
            "executed_trace": [
                {
                    "step": 1, "node_id": "b1", "outcome": "RUNNING_ON_PC2",
                    "note": "PC1 n'interrompt pas PC2",
                    "provenance_class": "FIXTURE_LAB",
                    "provenance_source": "pc2:powershell_brody_campaign",
                    "provenance_mode": "REMOTE_DECLARED_UNTOUCHED",
                },
                {
                    "step": 2, "node_id": "b2", "outcome": "AWAITING_IMPORT",
                    "note": "Prêt pour import JSON/JSONL/CSV/SQLite",
                    "provenance_class": "REAL_NATIVE",
                    "provenance_source": "adapters/brody_importer.py",
                    "provenance_mode": "READ_ONLY_IMPORTER_READY",
                },
            ],
            "exceptions": [],
            "retries": 0,
        },
    ]


def get_seed_exceptions() -> list[dict[str, Any]]:
    return [
        {
            "id": "EXC-001",
            "category": "HOLD_AUTORITE",
            "title": "Rail d'écriture métier volontairement en HOLD",
            "source": "obsidia_governance_runtime_v1",
            "provenance_class": "REAL_NATIVE",
            "sovereign_verdict": "KX108_ONLY:HOLD",
            "is_presentation_category_only": True,
            "detail": "Les opérations CREATE / UPDATE / APPLY / WORLD_ACTION sont bloquées en mode lecture seule jusqu'à clôture canonique.",
        },
        {
            "id": "EXC-002",
            "category": "DEPENDANCE_MANQUANTE",
            "title": "Ragnarok non connecté dans le runtime G1/G2",
            "source": "ObsidiaGovernanceRuntime.capabilities()",
            "provenance_class": "REAL_NATIVE",
            "sovereign_verdict": "UNAVAILABLE",
            "is_presentation_category_only": True,
            "detail": "Le moteur rapporte explicitement ragnarok = NOT_CONNECTED.",
        },
        {
            "id": "EXC-003",
            "category": "HOLD_VALIDATION",
            "title": "Brody : chiffres fondateur non consolidés",
            "source": "BRODY_PROVISIONAL_METRICS",
            "provenance_class": "INDICATIVE_UNCONSOLIDATED",
            "sovereign_verdict": "HOLD_PENDING_PC2_MANIFEST",
            "is_presentation_category_only": True,
            "detail": "Les 117 000 occurrences et 12 500 éléments en file sont indicatifs tant que les manifestes PC2 ne sont pas importés.",
        },
        {
            "id": "EXC-004",
            "category": "MUTATION_REFUSEE",
            "title": "Auto-modification de contrat de mission par un agent interdite",
            "source": "P1_CONSOLE_POLICY",
            "provenance_class": "REAL_NATIVE",
            "sovereign_verdict": "KX108_ONLY:DENIED",
            "is_presentation_category_only": True,
            "detail": "Un agent ne peut pas modifier son propre contrat de mission sans autorisation compétente.",
        },
    ]
