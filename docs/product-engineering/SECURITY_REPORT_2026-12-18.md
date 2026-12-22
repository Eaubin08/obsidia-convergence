# Rapport de sécurité — 18 décembre 2026

## Mesures en place
- **Secrets** : clés Google et jetons GitHub/Gmail chiffrés par DPAPI Windows dans le coffre local ; jamais renvoyés à l'interface ; jamais dans une sauvegarde, un reçu, un journal ou le terminal.
- **Réseau** : le serveur n'écoute que sur 127.0.0.1. Le terminal refuse tout serveur non local.
- **Effets** : aucune écriture externe. GitHub (jeton à lecture seule), Gmail (portée `gmail.readonly`), processus (seules des lectures s'exécutent côté serveur). Opérations d'écriture, d'autorisation et d'activation de mandat refusées par le module natif (testé).
- **Gmail dans un processus** : seul un nombre est conservé dans l'historique ; objets, expéditeurs et extraits ne le sont pas.
- **Sauvegarde / restauration** : liste blanche de préfixes de clés, empreinte d'intégrité, confirmation explicite ; refus des clés de connexion, de secret ou OAuth même avec une empreinte recalculée (testé).
- **Séparation Client / Fondateur** : organisations, processus, missions, historiques et connexions distincts (testé). L'en-tête d'espace n'est pas une frontière d'authentification.
- **Erreurs** : codes techniques traduits en messages ; les raisons d'échec OAuth sont une liste blanche sans secret.
- **Noyau** : toute demande reçoit HOLD, tracée avec empreinte ; le frontend n'a aucune autorité.

## Limites et risques connus
- Aucune authentification d'utilisateur : toute personne ayant accès à la machine locale accède à l'application.
- Le dépôt public `Eaubin08/obsidia-convergence` contient, sur les branches `p1-governance-console-v1` et `p1-native-build10`, des sources du noyau K1 ; `main` n'en contient pas. Aucune clé secrète réelle n'y a été trouvée (six motifs testés, faux positifs uniquement). À traiter par le propriétaire (visibilité du dépôt). La branche `p1-product-engineering` ne doit pas y être poussée.
- Client Google en mode test : réautorisation possible environ tous les sept jours ; utilisateurs test limités.
- `window.confirm` navigateur pour la déconnexion GitHub/Gmail.
- La sauvegarde exclut volontairement les connexions : elles sont à refaire sur une autre machine.
