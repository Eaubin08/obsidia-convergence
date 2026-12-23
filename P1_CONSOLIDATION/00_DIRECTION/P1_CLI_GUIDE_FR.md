# Guide simple : utiliser P1 au terminal

Tout part d'un seul fichier : `assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py`. Python 3.11 ou plus, Windows. Aucun serveur, aucune interface, aucun effet chez un client.

## Les 3 réflexes
1. **Voir ce qui existe** : `python obsidia_p1_cli_v1.py zones` (les 9 zones) puis `python obsidia_p1_cli_v1.py commandes` (les 15 fonctionnalités, avec leurs commandes réelles et leurs états).
2. **Voir P1 fonctionner** : `python obsidia_p1_cli_v1.py demo` (36 étapes, ≈ 10 minutes, travaille sur une copie jetable, rien n'est modifié). Ajoutez `--pause` pour avancer étape par étape.
3. **Comprendre un refus** : un résultat **HOLD** n'est pas une panne. Il veut dire : « il manque une preuve, je n'agis pas ». C'est voulu. La décision appartient uniquement au noyau KX108 ; ni la CLI, ni Sigma, ni l'interface ne décident.

## Les zones
| Zone | À quoi elle sert | Exemple |
|---|---|---|
| `admin` | Fondateur, confiance, vérificateurs, PRE/POST, transactions | `admin pre status` |
| `organisation` | Organisation, acteurs, rôles, affectations (lecture seule) | `organisation --help` |
| `gouvernance` | Noyau de gouvernance : état, domaines Sigma, preuves | `gouvernance status` |
| `approbation-pre` | Confirmation humaine d'une demande PRE | `approbation-pre --help` |
| `produit` | Parcours produit (serveur local requis) | voir `START_P1_PRODUCT.ps1` |
| `qualification` | Fiches des 27 fonctions et rejeu de leurs tests | `qualification fiche C04`, `qualification verifier C04` |
| `rejeu-consolide` | Qualification S34 contre le runtime consolidé | `rejeu-consolide --suites g4o` |
| `rejeu-s34` | Qualification historique S34 dans ses conditions d'origine | `rejeu-s34 --sources <dossier>` |

## Les 6 états d'une fonctionnalité
Disponible · Qualifié en sandbox · Appelable en CLI · Autorisation requise · Refus légitime observé · Non construit. Ils s'affichent avec `commandes`.

## Rejouer les preuves (≈ 10 minutes, sans toucher au dépôt)
`python obsidia_p1_cli_v1.py rejeu-consolide` : copie le runtime dans un dossier jetable, vérifie 56 empreintes, rejoue D7 (+ régression D5), D6 et 14 scénarios G4O. Résultats attendus : D7 30/30, D5 63, D6 16, G4O 14.

## Ce que seul le Fondateur peut faire
- Rejouer le test qui relit **votre** enregistrement PRE avec **votre** clé K1 : voir `P1_FOUNDER_REPLAY_COMMANDS.md`. Ne copiez jamais votre clé.
- Décider de la promotion dans `main` : voir `P1_FINAL_RECEIPT.json` (commande préparée, jamais exécutée par l'assistant).

## Ce qui n'est pas construit
Six capacités (C16 raccordement, C19, C20, C22, C26 indépendante, C27) : voir `P1_SIX_CAPABILITIES_RESEARCH.md`.
