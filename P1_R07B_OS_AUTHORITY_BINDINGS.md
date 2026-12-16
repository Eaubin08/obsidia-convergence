# P1-R07B — Liaisons d’autorité OS0–OS4

## Méthode

Les noms OS0–OS4 sont les responsabilités architecturales rapportées dans le Plan V0.3 et les documents de réconciliation; ils ne suffisent pas à définir des contrats exécutables. L’inspection R07B utilise l’AST sur les chemins runtime et vérifie les symboles déclarés sans importer les modules. Les anciens arbres `imports/pc2-governance-g1-g2` restent des sources distinctes; leur README précise que la fusion contractuelle reste HOLD.

Le producteur candidat `scripts/obsidia_os_authority_bindings_v1.py::inspect_native_bindings` produit le statut d’inventaire réel. `bind_candidate_artifact` lie origine/juridiction, ne transfère aucun droit, et bloque toute classe `EXECUTE`, `AUTHORIZE`, `PROMOTE`, `GRANT_PERMISSION` ou `OVERRIDE_KX108`.

| Couche | Responsabilité de référence | Interface réellement trouvée | Entrée → sortie / consommateur | État du raccordement | Frontière |
|---|---|---|---|---|---|
| OS0 | Moteur | `scripts/obsidia_build.py::cmd_plan`, `cmd_execute` | Objectif/état de build → plan / résultat de pipeline. Les chemins d’exécution réutilisent les gates natifs. | `RUNTIME_INTERFACE_CANDIDATE` et symboles présents. Le lien de décision effectif reste le PRE KX108 du contrat build. | Le moteur réalise une primitive permise; il ne constitue pas sa propre autorité et ne peut pas contourner PRE. |
| OS1 | Cognition | `scripts/obsidia_cognitive_runtime_bridge_v1.py::run_isolated_cognitive_p1_pipeline`; `SigmaReadonlySignal` | Observation non fiable → caisson, cognition isolée, proposition et signaux read-only; le gate R07B peut refuser l’ingestion en amont. | `RUNTIME_INTERFACE_CANDIDATE`, intégré facultativement au contrat de juridiction. | Proposition/contexte seulement; pas d’écriture mémoire native, verdict ni acte. |
| OS2 | Interfaces et capacités MCP | Aucun module/path MCP identifié sous `assembly/g1_g2_runtime_v1` dans cette passe. Le CLI P1 ne constitue pas par lui-même une interface MCP. | Contrat d’interface/runtime MCP non établi; pas de producteur/consommateur identifié pour raccordement natif. | `INTERFACE_NOT_IDENTIFIED_IN_RUNTIME`; pas une conclusion sur l’ensemble de l’écosystème Obsidia. | Une capacité d’interface éventuelle ne vaut ni consentement ni permission de mutation/décision. |
| OS3 | Reverse | `periphery/agents/agent_obsidure.py::OSTradClient`; il référence historiquement la route `apps/obsidia_api/routes/os_trad_ir_reverse.py`. Cette route n’a pas été trouvée dans le runtime P1. L’arbre importé V01 contient des tests de preview/replay mais la recherche bornée n’a pas retrouvé le producteur runtime raccordable. | Appel client → réponse reverse non fiable dans le chemin de proposition Obsidure. | `CLIENT_PRESENT_ENDPOINT_NOT_BOUND`; route/producteur et contrat exact restent UNKNOWN. | L’entrée OS3 est non fiable jusqu’à qualification; ne produit ni approbation ni verdict. Aucun OS3 de remplacement créé. |
| OS4 | Traduction | `obsidia_domain_translator_v0.py::translate_domain_observation`; `obsidia_os4_registry_sigma_bridge_v1.py::evaluate_os4_registry_sigma_readonly`; registre `obsidia_os4_mapping_registry_v1.py` | Observation métier → objet canonique inconnu/non vérifié → bridge Sigma read-only. | `READONLY_SIGMA_BRIDGE_CANDIDATE`; tests OS4 existants couvrent les refus de boundary. | Traduire/normaliser ne prouve pas l’observation, la règle ou l’autorité du domaine/kernel. |

## Raccordements Obsidure, mémoire, Sigma et noyau

| Composant | Interface native | Sortie admise | Liaison R07B |
|---|---|---|---|
| Brody | `apps/obsidia_api/brody_code_state.py`, `brody_desired_state_planner.py` | État souhaité / proposition | Conservé comme proposal producer; aucune autorité exécutive attribuée. |
| Obsidure | `periphery/agents/obsidure_native_decomposer.py`, `obsidure_native_semantic_compiler.py`, `obsidure_native_repair_proposal.py`; client `agent_obsidure.py` | CandidatePatchSpec / proposition bornée | Raccordé au traitement d’observation non fiable; proposition ne devient pas approbation. |
| Mémoire fractale | `scripts/obsidia_caisson_vide_v1.py::ProvisionalExperienceStore`; `scripts/obsidia_cognitive_runtime_bridge_v1.py` | Expérience provisoire confinée; signaux de contexte Sigma en lecture seule | Le gate R07B précède l’ingestion si le demandeur fournit le contexte de juridiction. Promotion et écriture mémoire native restent bloquées. |
| Sigma | `sigma/guard.py`, `sigma/contracts.py`, `build_sigma_readonly_signal` | Qualification, mesures et objection consultative | Quatre votes, neuf contrats et dix META restent séparés; aucune promotion de règle. `RULELESS_VOTE_CANNOT_AUTHORIZE` conservé. |
| KX108 | PRE natif / store | Verdict authentifié d’admissibilité d’exécution ou refus | Non modifié; autorité d’exécution exclusive. |
| Writer / POST | Writer gouverné et classification POST natifs | Mutation bornée après PRE valide; reçu POST consécutif | Aucun writer réel activé, aucune mutation canonique. |

## Historique et limites de recherche

Les archives V0.3 attribuent OS0 au moteur, OS1 à la cognition, OS2 à MCP, OS3 à Reverse, OS4 à la traduction. Le mapping R01 dit déjà que le détail d’OS3 doit rester UNKNOWN; la réconciliation indique que les contrats OS précis sont à vérifier dans les dépôts de référence. L’import PC2 README décrit les arbres 4A1, X108-CREATE et V01 comme isolés et dit que la fusion contractuelle est encore HOLD. R07B n’a ni copié leurs sources dans le runtime P1, ni considéré leurs seuls tests comme interface fonctionnelle.

Les status affichés sont ceux du code P1 examiné. Ils ne concluent pas à l’absence des contrats OS dans d’autres dépôts Obsidia; ils identifient les prochaines interfaces dont la source précise doit être récupérée et raccordée sous contrat.
