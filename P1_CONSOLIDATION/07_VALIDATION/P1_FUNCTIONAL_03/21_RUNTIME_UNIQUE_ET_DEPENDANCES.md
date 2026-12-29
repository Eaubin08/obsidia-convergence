# Un seul runtime

Toute la campagne passe par le service, la base et l'ordonnanceur existants. Les nouveautés sont des **étapes** du registre commun ou des **classes** du traducteur commun ; aucune n'ouvre de base durable ni ne lance de fil d'exécution propre.

| Organe unique | Module | Changement |
|---|---|---|
| Service, missions, accords | `obsidia_p1_client_service_v1.py` | aucun |
| Base | `obsidia_p1_service_store_v1.py` | aucun |
| Ordonnanceur | `obsidia_p1_scheduler_v1.py` | aucun |
| Registre des étapes | `obsidia_p1_workflow_functions_v1.py` | inscription des étapes ci-dessous |
| Traducteur | `obsidia_p1_need_translation_v1.py` | quatre classes ajoutées, cinq conservées ; retour du workflow au besoin |
| Métiers | `obsidia_p1_business_domains_v1.py` | lecteur SQL factorisé, réemployé par l'optimisation |
| Gouvernance | `obsidia_p1_governance_depth_v1.py` | l'examen d'incident existant devient une étape |

## Étapes ajoutées

| Étape | Module | S'appuie sur |
|---|---|---|
| `optimisation.etape` | `obsidia_p1_domain_optimization_v1.py` | lecteur SQL natif en lecture seule |
| `outil.comparer` | même module | comparaison mesurée de METADATA-04 |
| `construction.choisir` | `obsidia_p1_business_apps_v1.py` | chaîne CONSTRUIRE existante pour la fabrication |
| `connecteur.appeler`, `evenements.comparer`, `identite.rapprocher` | `obsidia_p1_interoperability_v1.py` | clients HTTP et MCP de la console |
| `incident.examiner` | `obsidia_p1_governance_depth_v1.py` | organe d'incident et neutralité de Brody |

`obsidia_p1_functional03_data_v1.py`, `…_campaign_v1.py`, `…_runs_v1.py` et `…_state_v1.py` portent les données fictives, les besoins, le déroulement et la relecture des preuves. Ce ne sont pas des moteurs.

## Dépendances

- Python 3.13 ; WSL Ubuntu pour le bac à sable ; module `mcp` pour le client MCP ; FastAPI pour l'API. Rien n'a été installé.
- Commandes ajoutées : `fonctions metiers optimiser`, `fonctions metiers inverser`. L'API n'a pas de route nouvelle : les étapes passent par les opérations de mission existantes.
- Non touchés : KX108, `imports/`, `scripts/obsidia_governed_apply_v0.py` (module couvert par le reçu de finalité), les interfaces, les autres chantiers.
