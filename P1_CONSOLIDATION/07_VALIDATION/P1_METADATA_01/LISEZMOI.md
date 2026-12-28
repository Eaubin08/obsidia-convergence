# P1-METADATA-01 : métadonnées et gouvernance du patrimoine

Référence de départ : `9c102f2`. Date : 28/12/2026. Aucune fusion, aucun push, aucune promotion. `FREEZE`, `RELEASE` et `VOIE_B` restent en HOLD ; l'autorité de KX108 est inchangée.

## Conservation (LOT 1)

Les fichiers non commités retenus sont sauvegardés dans quatre références Git **locales**, sans toucher aux branches, aux index ni aux fichiers.

| Périmètre | Référence locale | Fichiers sauvegardés et relus | Laissés en place, hors Git |
|---|---|---|---|
| P1 | `refs/conservation/metadata-01/p1` | 12 | 1 |
| Codex 1 | `refs/conservation/metadata-01/codex1` | 5 010 | 6 926 |
| Codex 2 | `refs/conservation/metadata-01/codex2` | 21 | 76 |
| Historique | `refs/conservation/metadata-01/historique` | 11 | 0 |

Ces références n'existent que sur cette machine : ce n'est pas une copie sur un autre disque. Les fichiers laissés en place sont des temporaires, archives, bases locales, éléments sensibles possibles et dépôts Git imbriqués. Leur liste est dans `LOT1_CONSERVATION/`.

## Catalogue (LOTS 2 à 4)

Construit uniquement depuis ces quatre commits, sans IA.

- 1 191 documents JSON, dont 18 illisibles
- 4 345 objets de registres (lois, contraintes, capacités, contrats, théorèmes, etc.)
- 36 548 symboles de code et 8 309 dépendances

| Relation | Nombre |
|---|---|
| Identité exacte | 17 489 |
| Dépendance | 8 438 |
| Acquisition manquante | 1 885 |
| Variante | 1 570 |
| Information insuffisante | 129 |
| Équivalence candidate | 50 |
| Complémentarité | 6 |
| Équivalence démontrée | 5 |
| Contradiction | 2 |

Seules les équivalences polynomiales recalculées sont dites démontrées. Deux fonctions de même nom et de contenu différent restent deux objets.

### Avant et après

| | Avant | Après |
|---|---|---|
| Correspondances | 748 annoncées, non reproductibles à l'identique | 21 265, chacune avec sa méthode |
| Objets de registres sans provenance P1 | non mesurés | 313, tous dans Codex 1 |
| Code absent de P1 | non mesuré | 194 symboles distincts |
| Contenus de fichiers absents de P1 | non mesurés | 830 |
| Commandes de la zone `fonctions` | 66 | 74 |

Tous les symboles de Codex 2 et de l'historique ont dans P1 un symbole identique ou une variante.

## Gouvernance (LOT 5)

`P1_METADATA_CAMPAIGN_V1.json` se rejoue avec la commande existante `campagne rejouer`. Il déclare une mission et un responsable par étape, relie les étapes de INVENTORY à FREEZE, consulte le catalogue réel, puis présente la chaîne au noyau, qui répond HOLD. Les acteurs sont fictifs.

172 lots sont proposés. INVENTORY, CLASSIFY et COMPARE sont faits ; COMPOSE, IMPLEMENT, REPAIR et VALIDATE sont des propositions non autorisées ; FREEZE est en HOLD.

## Qualification (LOT 6)

| Exigence | Contrôle |
|---|---|
| Conservation des sources | relecture des fichiers sauvegardés ; HEAD et index comparés avant et après |
| Conservation des fonctionnalités | suite existante de la CLI rejouée |
| Traçabilité | `voir UID` relit l'enregistrement dans Git et vérifie son empreinte |
| Absence de fusion destructive | homonymes différents gardés distincts ; chaque symbole source compté une fois |
| Détection des omissions | tout objet sans provenance P1 est signalé ; documents illisibles publiés |
| Détection des ambiguïtés | contradictions et identités non uniques publiées, non tranchées |
| Reproductibilité | seconde construction comparée octet à octet |
| Consultation | zone `metadonnees` de la CLI existante |

Les tests sont dans `tests/integration/test_p1_metadata_governance_v1.py`.

## Utilisation

```
python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions metadonnees synthese
python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions metadonnees omissions
python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions metadonnees lots --categorie REGISTRE_DE_METADONNEES
```

## Limites

- Le nombre 748 n'a pas été retrouvé ; l'ensemble complet a été examiné à la place.
- 221 collections JSON ne sont pas classées, 737 objets n'ont pas d'identité unique et 1 040 imports restent ambigus.
- Le contenu des dépôts Git imbriqués de Codex 1 n'est pas inventorié.
- Les preuves Lean sont retrouvées par empreinte, pas recompilées.
- « Absent de P1 » signifie absent sous cette forme exacte ; cela ne prouve pas que l'idée manque.

## Décisions attendues

1. Arbitrer les deux contradictions : obligation formelle `F-06` et capacité `Resources` (BUILD04 et BUILD05).
2. Choisir les premiers lots à composer. Proposition : les 43 registres de Codex 1, qui sont des données et non du code.
