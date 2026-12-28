# P1-METADATA-03 : organes natifs raccordés aux trois chaînes

Départ : `0b75d91`. Date : 28/12/2026. Commit candidat local : ni push, ni fusion, ni promotion. KX108 reste la seule autorité ; `FREEZE`, `RELEASE` et `VOIE_B` restent en HOLD.

## Ce qui fonctionne de plus

Les chaînes GOUVERNER, OPTIMISER et CONSTRUIRE appellent désormais les organes natifs de P1 avec l'option `--contexte`. Sans elle, elles se comportent comme avant et le disent.

| Organe | Chaînes | Effet constaté |
|---|---|---|
| Workflows (dépendances, cycles) | GOUVERNER, CONSTRUIRE | un cycle arrête la chaîne |
| Contrats de mission, politique d'effet, admission des ressources | GOUVERNER, CONSTRUIRE | un effet réel ou une ressource indisponible arrête la chaîne |
| Juridictions, séparation des pouvoirs, familles d'autorité, constitution | GOUVERNER (constitution : aussi CONSTRUIRE) | un refus arrête la chaîne |
| Couches OS0 à OS4, remontée externe, neutralité, offres, interfaces d'écriture, ancrage | GOUVERNER | un refus arrête la chaîne |
| Sigma | les trois | modifie le dossier de relecture, n'arrête ni n'autorise rien |
| Attente, reprise, point de continuité | les trois | un changement non déclaré arrête la chaîne |
| Mémoire fractale | GOUVERNER, CONSTRUIRE | une relation falsifiée est détectée à la relecture |
| Traduction de domaine, composition de traductions | CONSTRUIRE (composition : aussi OPTIMISER) | une contradiction ou un chemin inconnu arrête la chaîne |
| Préparation gouvernée, contrôle PRE, binder, journal | OPTIMISER, CONSTRUIRE | s'arrête avant toute exécution |
| Mesure réelle : durée, mémoire, instructions, complexité | OPTIMISER | un gain exigé et non mesuré arrête la chaîne |

Preuve d'influence : 30 contre-épreuves (`EPREUVES_ORGANES.json`). Chacune compare un passage sain et un passage où une seule donnée est altérée. Une exception n'est pas comptée comme une influence.

Le contexte d'exemple est synthétique. Une clé de laboratoire sert à l'épreuve d'ancrage : elle ne prouve aucune indépendance du témoin.

## Avant et après

| Mesure | METADATA-02 | METADATA-03 |
|---|---|---|
| Contre-épreuves d'organes influentes | 0 | 30 sur 30 |
| Fonctions commerciales exercées dans les chaînes | 10 sur 15 | 15 sur 15 |
| Capacités techniques exercées dans les chaînes | 9 sur 27 | 26 sur 27 |
| Lots qualifiés en laboratoire | 50 | 63 |
| Symboles manquants revenus | 66 sur 194 | 158 sur 194 |
| Versions réellement équivalentes parmi les 70 lots « couverts selon les noms » | non mesuré | 0 |
| Commandes de la zone `fonctions` | 86 | 89 |
| Dispositions constitutionnelles | 105 | 105 (inchangées) |

« Exercée » veut dire appelée dans une chaîne de laboratoire. Ce n'est ni une qualification client, ni une autorisation. La capacité C27 (ratification, validation juridique, autorisation de production) demande des actes humains : elle n'a rien à exécuter.

## Les 172 lots

- **70 lots couverts selon les noms** : aucun n'est équivalent. 25 gardent le même contrat avec des corps modifiés, 45 divergent. 47 sont des programmes, qualifiés un par un (`qualification`) ; 23 sont d'anciennes suites, rejouées contre P1 (`REJEU_ANCIENNES_SUITES.json`).
- **13 lots de programmes absents** : retrouvés dans l'archive d'origine et rejoués.
- **Les autres** gardent leur sort de METADATA-02.

`RETROUVEE` ne veut pas dire équivalente : lire `qualification` et `motif`.

## Programmes S35 retrouvés

METADATA-02 déclarait absents `run_s35b2a` à `run_s35b2g` et une révision de `run_s35b1`. Ils étaient dans `P1_REUNIFICATION_INTEGRALE_20261213.zip`. Les 14 harnais passent (147 tests), chacun contre la révision exacte qu'il visait. Ce sont des programmes de campagne : les correctifs qu'ils préparaient sont déjà dans P1. Sources conservées : `PROGRAMMES_S35/`. Les 36 symboles non revenus sont des outils de campagne, des sondes, des doublons et des tests remplacés ; aucun n'est une fonction du runtime.

## Garantie inactive découverte

`scripts/obsidia_governed_apply_v0.py` contient la production du reçu scellé de finalité négative C2/K1, mais derrière un `return` : ce code ne s'exécute jamais. Il est actif dans Codex 1. Dans P1, il est entré déjà inactif avec `bd04e59`.

- **Ce qui reste vrai** : après un refus, le fichier d'origine est bien restauré.
- **Ce qui manque** : le reçu qui clôt l'opération. Le journal reste à l'état `FINALIZING`.
- **Correctif candidat** : `CORRECTIF_CANDIDAT_FINALITE_NEGATIVE_C2.diff`, **non appliqué**, car ce fichier est épinglé par la qualification consolidée du 23/12.
- **Limite de l'essai** : sur une copie, dix suites voisines donnent le même résultat avec et sans correctif (33 réussis, 13 échecs, 78 ignorés). Elles ne démontrent donc pas que le reçu est produit ; il faudra un essai dédié.

## À trancher par le Fondateur

1. **Finalité négative C2/K1** : appliquer ou non le correctif candidat, puis requalifier.
2. **F-06** : scinder l'obligation en F-06-M (preuve du modèle, recompilée avec Lean 4.36.0) et F-06-I (conformité du programme, ouverte). Le programme accepte aujourd'hui une invocation marquée « disponible, non invoquée » ou « événement déclaré ».
3. **Obsidure** : reconnaître la version présente ou restaurer la version attendue, retrouvée intacte. Écart : ajout du client OS3 borné. HOLD conservé.
4. **Module d'attestation** : filiation établie (G575, puis S32 V2, puis V3), jamais reconnue. Épingler ou non `d72a0528…`. HOLD conservé.
5. **Ancien registre de composition** : le marquer remplacé, ou garder la divergence sur `CONTROL_SUCCESSOR`.
6. **Resources** : aucune planification de capacité retrouvée. La construire serait une fonction nouvelle.
7. **Sonde GObject** : P1 lit tout typelib installé ; l'ancienne version se limitait à quatre espaces de noms.

## Tests

- Nouveaux tests : 17 réussis. Suites déjà en place et touchées : 99 réussis (30, 44, 12 et 13 ; la première relance aussi les 62 tests B2H).
- Suites natives des organes raccordés (55 fichiers) : 594 réussis, 23 ignorés, 4 échecs. Ces 4 échecs (rejeu R8 et binder R12) se produisent à l'identique sur le commit de départ. Ils touchent le binder, que les chaînes appellent : à examiner.
- Un premier passage des épreuves, sous forte charge, a donné 28 sur 30 : deux passages sains s'étaient arrêtés. Le critère a été durci et le passage complet relancé : 30 sur 30.

## Ce qui n'a pas été fait

- Les 47 échecs historiques gardent leur état de référence ; les anciennes campagnes n'ont pas été relancées en entier.
- Les 124 SKIP n'ont pas été rouverts et K1 n'a pas été rejoué.
- L'essai réel navigateur et UIA échoue sur ce poste, pour l'ancienne comme pour la nouvelle version.
- Noyau, Sigma, Brody, Obsidure, manifeste de portabilité et interface : non modifiés.

## Commandes

Depuis `assembly/g1_g2_runtime_v1`, préfixe `python obsidia_p1_cli_v1.py fonctions reunification` :

- `gouverner --contexte [FICHIER] [--reprise SORTIE.json]`
- `optimiser AVANT.py APRES.py --fonctions f --objectif TEXTE --cas CAS.json --contexte --exiger duree`
- `construire --besoin BESOIN.json --mandat MANDAT.json --contexte`
- `organes [EPREUVE…]` · `programmes --archive ARCHIVE.zip` · `questions`
- `lots --qualification GARANTIE_INACTIVE_DANS_P1` · `couverture --id C16` · `portabilite`
