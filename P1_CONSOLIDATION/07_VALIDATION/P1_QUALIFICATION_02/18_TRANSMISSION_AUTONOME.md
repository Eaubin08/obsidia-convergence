# Transmission : ce qu'une personne nouvelle doit savoir en plus

Les guides d'OPERATIONAL-01 (`15_GUIDE_EXPLOITANT.md`, `16_GUIDE_ADMINISTRATION.md`) restent la base. Voici ce qui a changé. **Aucune personne extérieure n'a encore suivi ces guides.**

## Prérequis ajoutés

- Pour éprouver un candidat : WSL2 avec `systemd` actif pour l'utilisateur, `unshare`, `pivot_root`, `setpriv`, `prlimit`, `python3`. Sinon P1 répond `REFUSED_NO_CONFINEMENT` et n'exécute rien.
  Vérifier : `wsl --exec systemctl --user is-system-running` doit répondre `running`.

## Résultats d'un essai de candidat

| Réponse | Sens | Que faire |
|---|---|---|
| `observation: SEPAREE` | la valeur a été obtenue hors du processus du candidat | rien |
| `observation: NON_SEPAREE` | évaluée chez le candidat : un candidat hostile pourrait la falsifier | pour un code inconnu, réécrire le cas en appel de fonction |
| `NOM_INTEGRE_MASQUE` | le candidat redéfinit un nom comme `all` ou `len` employé par le cas | renommer dans le candidat |
| `SANDBOX_RESOURCE_LIMIT` | mémoire, tâches ou écritures dépassées | réduire le besoin ; la limite ne se relève pas seule |

## Incidents nouveaux

| Message | Cause | Conduite |
|---|---|---|
| `ETAT_RESTAURE_NON_RECONNU` au démarrage sans restauration voulue | ancienne base recopiée, ou dossier déplacé | retrouver la base courante ; sinon réappliquer les révocations, puis reconnaître |
| `QUOTA_DEPASSE:journal` | journal de l'organisation au plafond | lire et archiver les preuves, puis relever `journal_entrees` ; **ne jamais supprimer de trace** |
| `QUOTA_DEPASSE:defis_par_source` | trop de demandes de connexion d'une même adresse | attendre une minute, chercher la source |
| `QUOTA_DEPASSE:sessions` après un redémarrage | les places restent prises jusqu'à l'échéance des sessions (15 min au plus) | attendre, ou relever `sessions` |

## Écoute sur un réseau

Sur ce poste seulement : rien à faire. Hors de ce poste, le serveur refuse de démarrer sans `--clients-seulement --tls-cert … --tls-cle …`.
Renouvellement : remplacer les deux fichiers, redémarrer. Les dates ne sont vérifiées qu'au démarrage ; un avertissement paraît 14 jours avant l'échéance.
**Aucune écoute réseau réelle n'a été essayée** : seule la boucle locale l'a été.

## Quatre niveaux d'installation

| Niveau | Atteint |
|---|---|
| Dossier isolé sur ce poste | oui |
| Autre profil ou autre poste, même personne | non |
| Autre poste, autre personne, avec les seuls guides | non |
| Exploitation avec données réelles | non |
