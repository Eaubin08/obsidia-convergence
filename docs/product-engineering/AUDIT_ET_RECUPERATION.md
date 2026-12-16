# OBSIDIA P1 — audit initial et carte de récupération

## Références produit lues

- Livre blanc V0.2 (11 décembre 2026), 92 pages : 846 paragraphes, 67 tableaux et 91 sauts de page extraits. Original conservé dans `sources/OBSIDIA_P1_LIVRE_BLANC_V0.2 (1).docx`; son SHA-256 est consigné dans `SOURCE_MANIFEST.json`.
- Document fonctionnel et commercial original du 9 décembre, extrait de `P1_R00_DOCUMENTS_ORIGINAUX.zip`, conservé dans `sources/` avec son empreinte.
- Le livre blanc est un document de travail non ratifié. Les règles produit qui en découlent gardent KX108 comme autorité finale, Sigma consultatif et les états FREEZE/RELEASE à HOLD. Les trois niveaux commerciaux décrivent une progression du même produit; CLIENT et FONDATEUR restent les deux environnements d’interface.

## Références Git et isolation

- Branche de travail : `p1-product-engineering`, créée à partir de `origin/p1-governance-console-v1` (`d9fa012efffec9d18238e56ce48b17308780a72a`).
- Source de l’interface : `assembly/g1_g2_runtime_v1/apps/p1_governance_console/`.
- Les worktrees natifs BUILD11, les campagnes des traducteurs et les travaux Brody sont hors de ce worktree; ils n’ont pas été modifiés.
- Les dossiers racines des worktrees partagés contenaient des changements indépendants. Ils ont été laissés intacts.

## Audit observable du runtime V15

### Vérifié directement par HTTP/API en lecture

- Démarrage local observé sur `http://127.0.0.1:8412/v12`; `/api/health` exposait `KX108_ONLY`, `FRONTEND_AUTHORITY=NONE`, `RELEASE=HOLD`.
- Environnement initial CLIENT; onboarding sans organisation configurée. Catalogue de 55 applications.
- Aucun serveur MCP ni service API enregistré au départ; campagnes vides, deux workflows et cinq projets préchargés.
- La sonde Ollama a réellement appelé le service local `/api/tags` et retourné les modèles présents. C’est une sonde locale de lecture, pas un connecteur fournisseur qualifié.
- Les routes de statut BUILD08, BUILD09 et BUILD10 exposaient des dépendances absentes ou `NOT_GRANTED` dans ce checkout. BUILD01–06 apparaissaient indisponibles dans l’aperçu administrateur.

### Audit d’interface limité

- L’inventaire Computer Use voit plusieurs fenêtres Chrome et l’extension « ChatGPT pour Chrome », mais le navigateur n’est pas publié comme surface automatisable (`Browsers: []`, hôte navigateur indisponible). La sélection de Chrome est refusée : « Computer Use was not approved to use Google Chrome ». Aucun parcours par clic, ni capture d’écran réelle de l’interface n’a donc été obtenu.
- `frontend_v12/app.js` fait 89 575 octets et concentre les écrans dans un script monolithique. `presentation.js` et `styles.css` sont séparés, mais la couche d’écrans n’a pas encore de séparation réutilisable suffisante. Ce choix n’est pas satisfaisant pour la trajectoire produit complète; la modernisation doit préserver les contrats backend et pouvoir se lancer sans service payant obligatoire.
- L’existence d’une route ou d’un bouton n’est pas retenue comme preuve d’une fonctionnalité. Les statuts d’interface statiques, catalogues et données d’exemple doivent être rattachés à des actions persistantes observables ou clairement marqués comme exemple.

## Matrice de récupération

| Capacité | État observé | Prochaine construction / preuve attendue |
|---|---|---|
| Organisation NOVA | Données synthétiques présentes; routes de mise à jour des collaborateurs, agents et workflows disponibles | Éditeur métier guidé; créer une organisation vide; vérifier sauvegarde, rechargement et séparation synthétique/réel dans le navigateur |
| Applications | Catalogue et logos locaux présents; la majorité des fournisseurs n’a pas de connecteur spécialisé | Centre Connexions commun CLIENT/FONDATEUR, état honnête par capacité, authentification seulement pour les fournisseurs effectivement supportés |
| API REST / OpenAPI | Client HTTP générique et parseur OpenAPI présents; l’opération n’est pas reliée aux workflows métier de façon complète | Éditeur d’opérations/paramètres, résultat réel, autorisation laboratoire bornée, sélection comme capacité de workflow |
| MCP | Client et route de négociation présents; aucune configuration enregistrée au départ | Parcours transport/auth/découverte/persistance; preuve d’échange réel stdio et appel de capacité découvert en laboratoire |
| Ollama | Sonde locale réelle en lecture, modèles détectés | Rendre le résultat de sonde visible comme tel; aucune affirmation d’inférence ou de connecteur élargi sans preuve |
| Workflow | Deux workflows de départ; éditeur et persistance existants à qualifier | Éditeur réutilisable d’étapes/liens/conditions/agents/capacités, reprise après redémarrage, décisions natives inchangées |
| Intelligence organisationnelle BUILD08 | Non présent dans le runtime de ce worktree au contrôle; route retourne l’absence | Rebrancher une interface uniquement après présence et vérification de BUILD08 dans son checkout autorisé |
| Construction BUILD09 / Obsidure | Route présente, moteur natif indisponible dans ce checkout; résultat `NOT_GRANTED` / absence | Raccorder le moteur effectif en lecture/préparation, afficher diff candidat et protections, ne jamais présenter un stub comme construction |
| Direction Fondateur | Routes d’écosystème/campagne existent, mais le statut BUILD absent limite le poste; écran non audité par clic | Poste projets/campagnes/checkpoints/import de retours, passerelles manuelles quand un exécuteur n’est pas disponible |
| Preuves et décisions | Endpoints de trace et de gouvernance présents; validité runtime complète non prouvée ici | Parcours demande/preuve à la demande; conserver reçu cryptographique intégral et montrer ACT/HOLD séparément du résultat |

## Validation exécutée dans le worktree isolé

- Tests ciblés réels : `test_90` MCP, `test_91` HTTP/OpenAPI/coffre, `test_92` disponibilité fournisseurs — **3 PASS**.
- Suite historique complète : **72 PASS, 22 FAIL**, 92,55 s. Les échecs concernent des attentes historiques sur des dépendances/artefacts hors de ce worktree (L2, BUILD07–10, corpus constitutionnel, compteurs de worktree, sources). Ils sont gardés comme signal d’indisponibilité et ne sont ni maquillés ni corrigés en fabriquant des capacités. Il faut établir un manifeste de dépendances pour une suite intégrée représentative.
- Aucune capture réelle de l’interface n’est disponible pour l’instant, l’accès navigateur ayant été refusé par l’hôte Computer Use.

## État du périmètre de récupération

Cette carte est une base de travail et non une déclaration de livraison. Les tests de laboratoire du client HTTP et de MCP ne qualifient ni KX108, ni les permissions de production, ni l’intégration métier complète. `NO_CLIENT_REAL_EFFECT=TRUE` demeure appliqué.
