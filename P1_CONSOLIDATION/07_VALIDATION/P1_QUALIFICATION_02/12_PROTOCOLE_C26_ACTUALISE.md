# C26 : protocole actualisé (QUALIFICATION-02)

**C26 n'est pas qualifiée.** Aucun témoin indépendant n'a été essayé ni reconnu. Le protocole de base reste `P1_QUALIFICATION_01/18_PROTOCOLE_MACHINE_EXTERNE.md` ; seul ce qui change est dit ici.

## Ce que P1 voit désormais seul

À côté de la base, P1 garde une marque : la dernière entrée vue de chaque journal et l'emplacement du dossier.

| Geste | Vu sans témoin |
|---|---|
| Ancienne base recopiée par-dessus la base courante | oui : état `A_RECONNAITRE` |
| Dossier du service copié ou déplacé ailleurs | oui : état `A_RECONNAITRE` |
| Image de tout le dossier, ou de tout le disque, remise à sa place | **non** |

Tant que l'état n'est pas reconnu : aucune écriture par les opérations, aucune session d'identité. L'exploitant local lit, peut réappliquer les révocations, puis reconnaît.

La marque n'est pas une protection contre une personne qui a accès au dossier : elle peut la supprimer. Elle vise l'accident et la restauration maladroite.

## Essais à ajouter au protocole

| # | Essai | Attendu |
|---|---|---|
| 9 | Recopier seulement l'ancienne base, service arrêté, puis redémarrer | `A_RECONNAITRE`, motif `BASE_PLUS_ANCIENNE_QUE_LA_MARQUE` |
| 10 | Remettre une image complète du dossier, puis porter un défi neuf | P1 seul ne voit rien ; le témoin répond `ROLLBACK_SUSPECTE` |

L'essai 3 (image du disque) reste le critère de résolution : il exige une réponse venue d'une autre machine.

## Ce qu'il faut de la part du Fondateur

Une seconde machine, une personne pour la tenir, et la reconnaissance de sa clé par un acte personnel.
