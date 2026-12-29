# Dossier des actes personnels du Fondateur (LOT D07.C & D07.D)

**Aucun de ces 10 actes n'est interchangeable ni exécutable par un agent.**

| # | Acte personnel | État réel | Action nécessaire | Personne / Machine | Commande / Geste | Critère de réussite & Reçu | Conséquence si refus / absent |
|---|---|---|---|---|---|---|---|
| 1 | Authentification cryptographique | Prêt (K1 DPAPI sur poste principal) | Restaurer/vérifier l'emplacement `OBSIDIA_P1_CONFIANCE` si besoin | Fondateur / Poste principal | `python obsidia_p1_cli_v1.py fonctions fondateur k1-etat` | Sortie `CONFORME` | Impossible de signer K1 |
| 2 | Reconnaissance de l'identité civile | `ATTENTE_INTERVENTION` | Choisir l'émetteur d'identité civile hors laboratoire | Fondateur | Acte écrit désignant l'émetteur | Acte signé + référence émetteur | Identités de laboratoire uniquement |
| 3 | Reconnaissance fondatrice | `PASS` historique (K1 5/5) | Conserver le reçu `RECU_K1_FINALITE.json` | Fondateur | Aucun rejeu demandé sans défaut | Reçu K1 valide | Blocage finalité |
| 4 | Reconnaissance racine candidate | `ATTENTE_INTERVENTION` | Reconnaître la racine candidate après publication | Fondateur | Acte personnel daté | Empreinte racine signée | Chaîne de confiance non reconnue |
| 5 | Reconnaissance témoin C26 | `ATTENTE_MACHINE_EXTERNE` | Exécuter D02.C + essais 1–10 sur 2e machine, puis reconnaître | Fondateur / 2e machine | `python obsidia_p1_cli_v1.py fonctions temoin reconnaitre <ID>` | Verdict `fraicheur` positif | Restauration disque indétectable |
| 6 | Reconnaissance vérificateur C132 | `ATTENTE_INTERVENTION` | Désigner tiers indépendant et reconnaître sa clé publique | Fondateur + Tiers / Machine tiers | `admin verifier prepare` / acte personnel | Clé publique reconnue | Tout `PRE` reste `HOLD` |
| 7 | Ratification constitutionnelle V0.3 | `ATTENTE_INTERVENTION` | Ratifier après reconnaissance de la racine | Fondateur | Acte personnel daté | Acte de ratification signé | Constitution non ratifiée |
| 8 | Activation (publication candidat) | `ATTENTE_INTERVENTION` | Pousser `refs/conservation/p1-deployment-01` | Fondateur | `git push origin refs/conservation/p1-deployment-01:refs/heads/p1-deployment-01` | `git ls-remote` conforme | Candidat reste local |
| 9 | Autorisation d'exploitation (pilote) | `ATTENTE_INTERVENTION` | Choisir organisation volontaire, périmètre, accord écrit | Fondateur + Organisation | Signature accord `READ_AND_PROPOSE` | Accord écrit + 0 donnée perso | Aucun pilote externe |
| 10 | Autorisation d'application (effets réels) | `HOLD` permanent | Décision KX108 par opération après C132 + C26 | KX108 seul (`KX108_ONLY = TRUE`) | Décision KX108 authentique | `ALLOW` vérifiable | Tout effet réel reste `HOLD` |
