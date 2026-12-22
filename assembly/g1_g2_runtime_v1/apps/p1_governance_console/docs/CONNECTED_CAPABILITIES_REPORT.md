# Rapport des Capacités Réellement Raccordées

| Organe / Capacité | Statut | Mode | Source native |
|---|---|---|---|
| ObsidiaGovernanceRuntime (`META`) | `AVAILABLE_READONLY` | Lecture seule | `obsidia_governance_runtime_v1.py` |
| CLI Gouvernance (`KX108_ONLY`) | `AVAILABLE_READONLY` | Lecture seule | `obsidia_governance_cli_v1.py` |
| Sigma (`GuardX108`) | `AVAILABLE_READONLY` | Consultatif uniquement | `sigma/guard.py`, `sigma_registry_descriptor_v1.py` |
| C675 — Merkle (`4A1`) | `AVAILABLE_READONLY` | Calcul racine lecture seule | `proofs/audit_merkle_readonly_4a1.py` |
| C875 — Juridictions | `AVAILABLE_READONLY` | Lecture constantes/contrats | `scripts/obsidia_constitutional_jurisdiction_v1.py` |
| Company Model (`C1`) | `AVAILABLE_READONLY` | Lecture schémas/relations | `periphery/company_model_v0.py` |
| IR L2 (`OS Trad`) | `AVAILABLE_READONLY` | Encodage/Décodage réversible | `obsidia_ir_l2_v1.py` |
| Translation Composition | `AVAILABLE_READONLY` | Inspection contrats | `obsidia_translation_composition_v1.py` |
| Kernel Language (`Lean4`) | `AVAILABLE_READONLY` | Présence contrat vérifiée | `contracts/ObsidiaKernelLanguageBoundaryV1_1.lean` |
| OS Reverse Canon | `AVAILABLE_READONLY` | Présence canon vérifiée | `contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1` |
| Writer (`APPLY / UPDATE`) | `AVAILABLE_HOLD_ONLY` | Bloqué (`RELEASE = HOLD`) | `scripts/obsidia_governed_writer_v1.py` |
| Ragnarok | `NOT_CONNECTED` | Explicitement non raccordé | — |
| Ollama / Claude / Hermes / Qwen / MCP | `NOT_CONNECTED` (sauf binaire local présent) | Sans connexion payante | `adapters/agent_adapters.py` |
