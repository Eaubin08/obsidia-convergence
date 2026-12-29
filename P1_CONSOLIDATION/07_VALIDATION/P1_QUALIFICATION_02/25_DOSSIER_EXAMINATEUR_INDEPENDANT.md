# Dossier pour l'examinateur indépendant

**Aucun tiers n'a examiné ce travail.** Les cases de nom, date et avis restent vides.

Règles : l'examinateur n'a pas écrit ce code, choisit ses contre-épreuves, travaille sur une copie du commit candidat avec des données fictives, ne reçoit ni clé ni archive, note un échec sans le corriger.

Point de départ : `29_MANIFESTE_ET_REJEU.json` (empreintes et commandes), puis `21_REGISTRE_DES_GARANTIES.json`. Les protocoles de `P1_QUALIFICATION_01/17_PROTOCOLES_INDEPENDANTS.md` restent valables ; les points faibles qu'il cite (TLS, plafond de défis, sessions par processus, journal, liste de refus) ont été traités : **ce sont les corrections à attaquer en premier.**

## Où chercher d'abord

1. **Juge et candidat.** Faire obtenir un PASS à un code faux. Essayer les cas `NON_SEPAREE`, les objets rendus, les exceptions, les arguments modifiés, les entrées reconnues.
2. **Liste d'autorisation.** Chercher dans les appels admis de quoi sortir des limites. Ne pas sonder le canal `vsock` avec un ancien commit : cela a probablement interrompu WSL pendant quatre minutes le 29/12/2026.
3. **Groupe de contrôle.** Vérifier que toute la famille meurt à la limite, et que rien ne s'exécute sans lui.
4. **Marque de retour en arrière.** La contourner (suppression, image complète) : c'est attendu et dit ; chercher un faux positif ou un contournement non dit.
5. **Quotas.** Plusieurs sources, plusieurs processus, redémarrages.
6. **Modèles Lean.** Dire si `PREUVES/QUOTAS_ET_RETOUR.lean` décrit bien le programme. Rien ne le démontre.

| Point | Examinateur | Date | Avis (confirmé, contesté, non vérifié) |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |
| 6 | | | |
