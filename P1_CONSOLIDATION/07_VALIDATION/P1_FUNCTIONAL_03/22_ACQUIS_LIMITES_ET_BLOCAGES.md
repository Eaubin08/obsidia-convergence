# Acquis, limites, blocages

## Acquis de cette campagne

- **Optimiser** : une seule chaîne traite quatorze domaines. P1 cherche lui-même les propositions, montre les arbitrages et refait chaque chiffre par un second chemin.
- **Construire** : un modèle de gestion devient un programme et ses cas d'essai. P1 choisit d'abord entre réutiliser, adapter, composer, faire évoluer, construire et refuser.
- **Traduire** : quatre classes de besoins en plus, dont la composition de plusieurs besoins en une mission ; retour du workflow au besoin, pertes nommées.
- **Relier** : deux logiciels de laboratoire réellement appelés (HTTP et MCP), dont les réponses servent aux étapes suivantes.
- **Durer** : arrêt réel de deux processus en plein travail, reprise par d'autres, puis trois périodes de changements.

## Défauts trouvés et corrigés en route

| Défaut | Correction |
|---|---|
| Un lien entre deux besoins pouvait être effacé sans bruit par un renvoi au contrat | refus nommé `LIEN_DANS_UN_RENVOI` |
| La qualification d'une composition métier échouait dès que ses étapes étaient renommées dans une mission composée | les noms suivent |
| Les cas tirés d'un modèle ne testaient les passages interdits que depuis le premier état (CRM : 13 défauts simples vus sur 19) | ils partent de chaque état ; tous les défauts simples des treize modèles sont vus |
| Une exécution mesurée faisait passer tout un domaine pour « démontré » | la mention ne porte plus que sur ce qui a été exécuté |

## Limites techniques

- Données, personnes et logiciels métiers **fictifs** ; seul le relevé des chantiers Obsidia est réel.
- Besoins écrits par la campagne elle-même : 35 traduits sur 35 ne dit rien d'un besoin inconnu. Aucune compréhension libre du langage.
- Gains : deux mesurés par exécution (informatique, algorithmique), les autres simulés ou estimés. Aucun gain économique, énergétique ou environnemental n'est établi.
- La recherche est exhaustive jusqu'à 4 096 combinaisons ; au-delà, elle se déclare partielle.
- Outils construits : logique seule, sans interface, sans réseau, sans données réelles, jamais installés.
- Réparation découverte : un seul défaut élémentaire.
- Durée : les périodes 3 à 5 avancent l'horloge du laboratoire ; personne n'a attendu deux mois et demi.
- Une seule personne pilote les propositions sur Obsidia : leur vérification est un second calcul, pas un second regard.
- Versions de l'incident rédigées à la main, comme des témoignages.
- Les autres connecteurs du catalogue restent documentés, non invoqués.

## Règles natives rencontrées, respectées

Ce ne sont pas des défauts : un mandat ne s'hérite pas ; un porteur retiré ne revient pas ; un accord demandé avant un changement d'organisation ne vaut plus après ; un refus humain ne se reprend pas sans révision.

## Restrictions d'autorisation (et non limites techniques)

KX108 répond HOLD partout. `FREEZE`, `RELEASE`, `VOIE_B`, `ECOM` : HOLD. Aucun effet réel, aucune allocation, aucune promotion.

## Blocages, tous hors de ce mandat

- Relecture de sécurité, témoin C26, vérification C132 : exigent des personnes ou des machines indépendantes.
- 105 dispositions : démontrées en laboratoire, 0 preuve formelle, non ratifiées.
- 5 essais échouent, déjà en échec avant FUNCTIONAL-01 ; ni corrigés ni masqués ici.
- 1 essai échoue depuis le 29/12/2026 à 07:11 : `test_current_pre_status_revalidates_the_persisted_hold_and_build_approval`. Il relit la demande PRE conservée dans `AppData\Local\Obsidia`, dossier retiré ce jour-là du portable sur consigne du Fondateur, par AGY. Le code cherche aussi la clé K1 dans ce dossier. **La qualification K1 ne peut donc plus être rejouée sur ce poste.** Le reçu déjà rendu reste dans le dépôt. AGY déclare une archive du dossier dans une version privée sur GitHub ; elle n'a pas été ouverte ici. Rien n'a été restauré ni contourné.
