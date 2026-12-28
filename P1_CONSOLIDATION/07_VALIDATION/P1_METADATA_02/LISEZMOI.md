# P1-METADATA-02 : réunification fonctionnelle des trois Codex

Départ : `1c031f1`. Date : 28/12/2026. Commit candidat local : ni push, ni fusion, ni promotion. KX108 reste la seule autorité ; `FREEZE`, `RELEASE` et `VOIE_B` restent en HOLD.

## Ce que P1 sait faire de plus

| Acquisition | Commande `fonctions reunification …` | Preuve |
|---|---|---|
| Chaîne GOUVERNER : organisation, responsabilités, missions, contrôle, preuves, continuité | `gouverner` | `CHAINE_GOUVERNER.json` |
| Chaîne OPTIMISER : comparer deux versions, prouver la préservation, mesurer, proposer | `optimiser` | `CHAINE_OPTIMISER.json` |
| Chaîne CONSTRUIRE : du besoin au candidat qualifié en bac à sable | `construire` | `CHAINE_CONSTRUIRE.json` |
| Preuve ou contre-exemple d'égalité entre deux calculs | `equivalence` | tests |
| Double représentation d'une donnée et relations dérivées | `representer` | tests |
| Forme commune d'exemples et contrôle de candidats | `induire` | tests |
| Lecture de code Python, Java et TypeScript sans l'exécuter | `analyser` | tests Python ; essais Java et TypeScript 5.9.3 |
| Lois binaires de Codex 1 et de Codex 2 confrontées sur 256 octets | `lois` | tests |
| Rejeu des 43 registres récupérés contre les moteurs | `registres` | `REJEU_REGISTRES.json` |
| Contrôle des dépendances épinglées | `portabilite` | HOLD actuel, voir plus bas |
| Consommateur de graphe d'opérations de Codex 1, repris à l'identique | utilisé par les trois chaînes | empreinte vérifiée par test |
| Trois suites B2H récupérées | pytest | 62 tests réussis sur le programme actuel |

Correction au passage : le lanceur WSL échouait parfois au démarrage et bloquait la qualification d'un candidat. Il est relancé une fois ; sans résultat, la réponse reste un refus.

## Avant et après

| Mesure | Avant | Après |
|---|---|---|
| Chaînes GOUVERNER, OPTIMISER, CONSTRUIRE reliant les trois Codex | 0 | 3 |
| Commandes de la zone `fonctions` | 74 | 86 |
| Registres Codex 1 présents dans P1 | 0 sur 43 | 43 sur 43 (313 objets) |
| Règles de registre rejouées et conformes | 0 | 164 |
| Symboles manquants revenus | 0 sur 194 | 66 sur 194 |
| Collections JSON classées | 0 sur 221 | 221 sur 221 (nature seulement) |
| Lots dont le sort est établi | 0 sur 172 | 172 sur 172 |
| Fonctions commerciales exercées dans ces trois chaînes | 0 sur 15 | 10 sur 15 |
| Capacités techniques exercées dans ces trois chaînes | 0 sur 27 | 9 sur 27 |
| Dispositions constitutionnelles démontrées en laboratoire | 105 | 105 (non modifiées, non ratifiées) |

« Exercée dans ces chaînes » ne signifie pas prête pour un client. Aucun statut de la matrice canonique n'a été relevé.

## Les 172 lots

| Sort | Lots |
|---|---|
| Version de P1 déjà plus complète (noms comparés, pas les comportements) | 70 |
| Registres récupérés : 22 entièrement conformes, 4 en partie, 17 à lire seulement | 43 |
| Copies d'un ancien module portant le même consommateur, repris une seule fois | 22 |
| Suites de tests récupérées, et leurs doublons | 6 |
| Harnais dont le programme cible ou la bonne révision n'a pas été retrouvé | 13 |
| Outils d'emballage et de rapport, sans fonction produit | 13 |
| Sondes jetables | 4 |
| Test remplacé par son successeur | 1 |

États : 50 qualifiés en laboratoire, 6 exécutés, 17 récupérés, 99 retrouvés sans apport à intégrer. **Zéro autorisé.** Les 50 comprennent 24 répétitions (21 copies du consommateur et 3 doublons de tests) : cela fait 26 acquisitions distinctes. Détail et dépendances : `ETAT_LOTS.json`.

## Symboles non revenus (128 sur 194)

81 visent des programmes `run_s35b2*` absents de P1 et de Codex 1 ; 24 sont des outils de campagne ; 11 visent une révision perdue de `run_s35b1.py` ; les 12 autres sont des sondes, des doublons ou des tests remplacés.

## À trancher par le Fondateur

Les textes et contrôles sont dans `CONTRADICTIONS.json`. Rien n'a été arbitré.

1. **F-06** : le modèle est prouvé (source Lean recompilée), la conformité du programme reste ouverte. Faut-il deux obligations distinctes ?
2. **Resources** : la lecture des ressources existe, la planification de capacité et le budget n'existent pas. Est-ce le statut courant à retenir ?
3. **Chemin de contrôle** : un ancien registre conclut à « successeur immédiat », le moteur seulement à « atteignable ». Faut-il confirmer le moteur ?

## Blocages réels

- **Portabilité : HOLD.** `periphery.agents.agent_obsidure` diffère de son empreinte épinglée et `periphery.ecom_attestation` n'est pas épinglé. Non modifié : zone protégée.
- **Non reliés aux chaînes** : avis Sigma, workflows, binder, suspension et reprise, mémoire fractale, adaptateurs HTTP/OpenAPI, traces Linux et interface Windows.
- **Extérieur à cette campagne** : attestation indépendante (C07), offres (C22), témoin hors du poste (C26), ratification (C27). Décisions H2 à H10 et infrastructures X1 à X3 inchangées.
- **Tests historiques en échec sur ce poste, avant tout changement** : 47 sur les cinq suites mesurées (`RECU.json`). Causes vues : `tinygrad` et `tree_sitter_language_pack` absents, TypeScript 6.0.2 absent de son dossier temporaire, délais dépassés au démarrage de WSL ou de GCC. Les causes n'ont pas toutes été établies, notamment pour LLVM ; ces suites n'ont pas été relancées en entier ensuite.

## Limites

- Une égalité prouvée vaut dans le modèle mathématique déclaré, pas pour tout le programme. Une preuve Lean porte aussi sur le modèle.
- La mesure de la chaîne OPTIMISER est une taille de code, pas une durée.
- 51 entrées de registre sont documentaires et une n'est pas rejouable.
- L'ancienne sonde GObject se limitait à quatre espaces de noms ; celle de P1 lit tous ceux installés. Signalé, non modifié.
- Le bac à sable WSL n'est pas un confinement complet (décision H9).

Résultats des tests et empreintes : `RECU.json`.
