# Dossier de sécurité pour une relecture extérieure

Revue interne contradictoire, pas une certification. Rien n'a été transmis ; le relecteur est choisi par le Fondateur.

## Périmètre
| Élément | Fichier (`assembly/g1_g2_runtime_v1/`) | Rôle |
|---|---|---|
| Service | `obsidia_p1_client_service_v1.py`, `obsidia_p1_service_store_v1.py` | droits, missions, approbations, stockage par organisation |
| Ordonnanceur | `obsidia_p1_scheduler_v1.py` | choisit et avance les missions confiées |
| Porteurs | `obsidia_p1_resource_holders_v1.py` | machines et ressources déclarées |
| Sauvegarde | `obsidia_p1_service_backup_v1.py` | copie, contrôle, restauration |
| Témoin | `obsidia_p1_witness_registry_v1.py`, `p1_temoin_portable_v1.py` | ancrage externe de l'état |
| Pilote | `obsidia_p1_internal_pilot_v1.py` | lecture des chantiers Git |
| Entrées | `scripts/obsidia_p1_service_cli_v1.py`, `scripts/obsidia_p1_exploitation_cli_v1.py`, API `/api/p1/client/…` | mêmes opérations par les deux voies |

Hors périmètre : noyau KX108 (seule autorité, non modifié), Sigma, Brody, Obsidure, interface Rust.

## Menaces, parades et essais
| Menace | Parade | Essai |
|---|---|---|
| L'ordonnanceur approuve à la place d'une personne | son identité n'est pas humaine : décision refusée | `test_l_ordonnanceur_n_approuve_rien_et_attend_une_personne` |
| Mandat expiré ou retiré entre le choix et l'action | mandat relu dans l'opération elle-même | `test_mandat_retire_entre_le_choix_et_l_execution` |
| Deux travailleurs prennent la même étape | bail exclusif en transaction | `test_quatre_travailleurs_une_seule_prise_par_etape` |
| Un travailleur figé revient et écrit | écriture refusée sans bail valable | `test_travailleur_ressuscite_ne_peut_plus_ecrire` |
| Ressource réservée deux fois | tout ou rien, somme vérifiée en transaction | `test_reservations_atomiques_jamais_au_dela_de_la_capacite` |
| Un appelant se donne un bail ou une identité | champs refusés par l'opération | `test_un_appelant_ne_se_donne_pas_un_bail_ni_une_identite` |
| Sonder les missions d'une autre organisation | même réponse que si elle n'existait pas | `test_dependance_vers_une_autre_organisation` |
| Organisation modifiée après l'accord | l'accord ne vaut plus, nouvelle demande | `test_bout_en_bout_missions_concurrentes_processus_reels` |
| Restaurer un ancien état pour effacer un refus | lecture seule jusqu'à reconnaissance ; témoin plus avancé : refus | `test_sauvegarde_ancienne_refusee_par_le_temoin` |
| Sauvegarde changée, incomplète ou enrichie | manifeste sha256 fichier par fichier | `test_sauvegardes_refusees` |
| Journal réécrit avec des empreintes cohérentes | invisible localement, vu grâce à l'ancre | `test_historique_reecrit_vu_grace_a_l_ancre` |
| Déclaration de témoin fausse, rejouée, révoquée | signature, compteur, état du témoin | `test_declarations_refusees` |
| Le pilote modifie un chantier | cinq commandes Git de lecture admises, le reste lève une erreur | `test_pilote_ne_dispose_d_aucune_commande_git_modifiante` |
| Effet réel approuvé par une personne | porte KX108 : HOLD | `test_bout_en_bout_missions_concurrentes_processus_reels` |

## Constats de la revue interne
| Constat | Traitement |
|---|---|
| Le pilote ne lisait que 400 fichiers par chantier et déclarait « indépendants » des chantiers en conflit | corrigé ; une lecture partielle interdit cette conclusion |
| Une demande rendue caduque par un changement d'organisation s'affichait comme une attente normale | corrigé ; `demande_perimee` et la suite à donner sont affichées |
| Le choix d'une mission relisait toute l'organisation à chaque mission | corrigé ; le droit reste relu au moment d'agir |
| Un doublon apparent pouvait cacher une dépendance différente (réunification) | corrigé pendant le développement, essai dédié |

## Hypothèses et risques ouverts
- **Qui a accès au compte du poste a accès à la base.** Il peut réécrire le journal ; seul un témoin sur une autre machine le révélerait.
- La CLI se fie à l'exploitant du poste (`OPERATEUR_LOCAL`), y compris pour agir au nom d'un acteur inscrit.
- Le reçu de finalité K1 n'est pas signé : il dit ce qui a été lancé, pas par qui.
- L'identité vient d'un émetteur de laboratoire ; pas de TLS ni d'hébergement.
- La sauvegarde n'est pas chiffrée : la ranger comme la base elle-même.
- La recherche de secrets dans une sauvegarde reconnaît quatre formes connues, pas toutes.

## Rejouer
Depuis `assembly/g1_g2_runtime_v1`, avec `PYTHONUTF8=1` :
```
python -m pytest -q -p no:cacheprovider tests/integration/test_p1_functional02_continuity_v1.py tests/integration/test_p1_functional02_end_to_end_v1.py
python -m pytest -q -p no:cacheprovider tests/integration/test_p1_functional02_scheduler_v1.py tests/integration/test_p1_functional01_service_v1.py
```
Certains essais de `test_p1_functional02_needs_v1.py` demandent WSL.

## Questions au relecteur
1. Existe-t-il un chemin où une étape s'exécute sans mandat valable ou sans l'accord qu'elle exige ?
2. Un travailleur dont le bail a expiré peut-il encore laisser une écriture ?
3. Une réponse d'erreur ou un temps de réponse révèle-t-il l'existence d'une autre organisation ?
4. Un état ancien peut-il redevenir l'état courant alors qu'un témoin reconnu a vu plus loin ?
5. Que peut faire l'exploitant du poste sans laisser de trace, et est-ce acceptable avant un vrai client ?
