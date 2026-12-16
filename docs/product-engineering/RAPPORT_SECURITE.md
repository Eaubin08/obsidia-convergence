# Rapport sécurité initial — périmètre connexions V15

## Constats corrigés dans le candidat isolé

- Les identifiants API/MCP sont chiffrés par DPAPI Windows et liés cryptographiquement à l’identifiant du service, à la destination et au mode d’authentification. Aucun secret clair n’est retourné par les routes de liste.
- Un ancien coffre JSON contenant des identifiants en clair provoque un refus fermé; il n’est pas consommé silencieusement. Une migration explicite et vérifiée des installations historiques reste à concevoir avant d’utiliser un coffre existant.
- L’API ne reçoit plus le secret à chaque appel; elle ne peut invoquer que les opérations déclarées pour un service enregistré.
- Les destinations sont analysées et résolues avant l’appel; les destinations metadata/link-local sont bloquées. Boucle locale et réseaux privés restent possibles pour les laboratoires légitimes.
- Les méthodes mutantes API requièrent un consentement laboratoire explicite et une destination privée; elles ne constituent pas une autorisation client. `NO_CLIENT_REAL_EFFECT=TRUE` demeure l’invariant.
- MCP stdio exige un exécutable autorisé et un script situé sous les racines admises; les secrets sont refusés en stdio. Les outils MCP doivent avoir été découverts sur un serveur enregistré et leurs arguments sont validés contre leur schéma avant invocation.
- Une configuration fournisseur est présentée comme candidate; un client HTTP générique ne devient pas un connecteur fournisseur. OAuth Gmail/Drive/Calendar/Meta/TikTok reste indisponible tant qu’un flux officiel et qualifié n’existe pas.

## Tests de sécurité/connexion effectués

`test_90` négocie réellement avec un serveur MCP de laboratoire, découvre puis invoque un outil; refus vérifiés avant autorisation et pour outil non découvert. `test_91` utilise un serveur HTTP local réel, observe un GET et un POST explicitement autorisé en laboratoire, teste les refus de destination/opération et vérifie que le jeton n’apparaît pas en clair dans le coffre et qu’il est lié à sa destination. Les deux tests ciblés passent.

## Limites restantes

- Windows/DPAPI est la seule protection de coffre implémentée dans ce candidat. Définir les backends de coffre adaptés aux autres plateformes avant d’annoncer leur support.
- La migration historique des coffres en clair nécessite un outil explicite, journalisé et non destructif; aucun mécanisme de migration automatique n’est activé.
- La sûreté du DNS et des redirections doit rester vérifiée au moment de la connexion; aucun suivi de redirection HTTP n’est autorisé par le client de test. L’adresse résolue peut évoluer après validation et doit être revalidée contre les changements de destination.
- L’invocation en réseau privé est prévue pour les laboratoires et serveurs locaux. Le consentement de test ne prouve ni permission native ni admissibilité constitutionnelle.
- La validation de l’interface par navigation humaine/outillée reste bloquée par le refus de l’hôte Computer Use dans cette session.
- Ce rapport couvre la nouvelle frontière API/MCP de ce worktree uniquement; ce n’est ni une certification complète du produit ni une revue de l’ensemble des organes natifs.
