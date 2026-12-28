# 16 — Chaînes dormantes et manquantes

« Dormant » veut dire : construit et essayé, mais sans appelant dans le produit. Le relevé est statique (`donnees/dependances_runtime.json`) : 77 modules sur 371 n'ont pas d'appelant. La plupart sont des points d'entrée, des scripts ou des outils de campagne : c'est normal. Restent les chaînes suivantes.

## Construites, à raccorder

| # | Chaîne | Modules | Raccord proposé |
|---|---|---|---|
| D1 | Lectures du noyau | 23 des 30 méthodes de `obsidia_governance_runtime_v1` (PRE/POST, reçus C2, journal d'intention, identités machine, R9, R12, C278) | Commande de lecture, puis page Gouvernance |
| D2 | Admissibilité constitutionnelle | `evaluate_constitutional_admissibility`, `build_pre_admissibility_binding`, règles contextuelles | La placer avant PRE, en laboratoire, sans toucher KX108 |
| D3 | Captures d'observation | `obsidia_http_openapi_adapter_v1`, `obsidia_linux_system_trace_adapter_v1`, `obsidia_windows_ui_dom_adapter_v1` | Déclarer comme capacités du routeur structurel |
| D4 | Modèles du traducteur | `obsidia_ir_relation_algebra_candidate_v1`, `obsidia_ir_model_comparison_v1`, `obsidia_representation_learning_v1`, `obsidia_kernel_language_binding_candidate_v1` | Consultation seulement ; ce sont des candidats |
| D5 | Révocation HMA combinée | `obsidia_hma_revocation_checkpoint_combined_candidate_v1` | Lecture dans `admin`, clé d'essai seulement |
| D6 | Portabilité | `obsidia_portability_contract_v1` | Contrôle au démarrage de P1 |
| D7 | Preuve d'interface gouvernée | `obsidia_p1_governed_interface_evidence_v1` | Collecte dans la qualification |
| D8 | Lois apprises | Registres de `candidate/codex2_tinygrad_reverse/` et de Codex 1 | Lire comme données versionnées, jamais comme autorité |
| D9 | Accueil des attestations extérieures | `scripts/s33_external_intake.py` : rôles de producteur, vérificateur, témoin et émetteur, signatures Ed25519, hors ligne | Porte d'entrée de C132 et C26, sans valoir qualification |

## Présentes seulement dans les preuves

Ce code n'est pas dans le runtime. Il faut l'examiner avant toute reprise : une copie de preuve n'est pas une source de travail.

| # | Acquis | Où, sous `P1_CONSOLIDATION/` | Intérêt |
|---|---|---|---|
| E1 | Banc complet d'une transaction C2 : application, POST, reprise, échec terminal | `05_TRANSACTIONS/D6_D7_CONVERGENCE/` | Base directe de l'étape B4 |
| E2 | Barrières de mémoire constitutionnelle et de restauration | `10_S19…/CANDIDATE/`, `11_S20…/CANDIDATE/` | Mémoire de session, C16 |
| E3 | Continuité personnelle et reconnaissance de source | `12_S21_CONSTITUANT_CONVERGENCE/CANDIDATE/` | Identités, C08 et C10 |
| E4 | Moteurs et mémoire de Brody en quarantaine | `10_S19…/QUARANTAINE/`, `SOURCE_B/` | **Ne pas importer** : organe extérieur |
| E5 | Moteur de lois de Codex 2 (27 modules) | `candidate/codex2_tinygrad_reverse/obsidia_codex2/`, à la racine du dépôt | Recherche ; voir D8 |

## Manquantes à l'intérieur de P1

| # | Manque | Conséquence |
|---|---|---|
| M1 | Un contrat d'opération unique, de l'intention au reçu | Chaque maillon a son propre format d'entrée |
| M2 | Liaison entre demande et proposition Obsidure (limite de C14) | La personne recopie le besoin |
| M3 | Un parcours client complet : 0 sur 15 au 14/12 selon C18 | Les fonctions restent isolées |
| M4 | Consolidation du noyau en laboratoire (T6) | Reprise autonome et confinement incomplets |

## Manquantes hors de P1

| # | Manque | Dépend de |
|---|---|---|
| X1 | Attestation C132 par un tiers | Vérificateur reconnu ; l'accueil existe déjà (D9) |
| X2 | Témoin extérieur anti-retour arrière (C26) | Décision H3 |
| X3 | Identité attestée par un fournisseur | Décision H5 |
| X4 | Confinement complet des candidats | Décision H9 |
| X5 | Ratification, validation juridique, production | Décision H4 |

Les 124 SKIP historiques sont déjà clos par une qualification de remplacement. Ils ne sont pas rouverts.
