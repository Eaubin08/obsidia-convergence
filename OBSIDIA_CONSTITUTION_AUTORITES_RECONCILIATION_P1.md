# Obsidia — Constitution des autorités et réconciliation P1

**État du document :** consolidation doctrinale et technique, candidate à revue du fondateur ; aucune modification d’un registre, d’une politique ou d’un contrat actif n’est effectuée ici.  
**Date de coupe :** 3 décembre 2026.  
**Révision du dépôt P1 observée :** branche `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882` (25 novembre 2026). Le worktree contient des changements antérieurs non attribués à cette lecture ; ce document est le seul fichier créé par cette passe.  
**Statut de sûreté :** `KX108_AUTHORITY=UNCHANGED`, `SIGMA_REGISTRY=UNCHANGED`, `FREEZE=HOLD`, `RELEASE=HOLD`, aucun writer invoqué.

## Portée et statut des énoncés

Ce document distingue quatre provenances :

1. **Doctrine historique** : documents de conception ou de vision datés, dont la portée et le statut sont ceux qu’ils déclarent ; une aspiration n’est pas une garantie d’exécution.
2. **Contrat ou spécification** : texte prescriptif identifié comme tel, qui ne prouve pas à lui seul son activation runtime.
3. **Implémentation observée** : code et tests consultés dans un dépôt, une branche et un HEAD identifiés ; le statut courant n’est établi qu’au HEAD indiqué.
4. **Clarification du fondateur, 3 décembre 2026** : directive constitutionnelle reçue dans la présente demande. Elle est postérieure aux documents ci-dessous et est donc consignée comme clarification nouvelle, non comme citation historique.

Les marqueurs `ÉTABLI`, `CANDIDAT`, `RAPPORTÉ`, `INFÉRÉ`, `UNKNOWN` et `À LÉGIFÉRER` sont employés au sens épistémique. La présence d’un fichier, d’un vote, d’une signature de format ou d’une déclaration ne prouve ni son autorité ni l’exécution réelle de la propriété alléguée.

## 1. Corpus documentaire consulté

Les documents Word ont été extraits en conservant l’ordre des paragraphes et tableaux et leurs identifiants `Pxxxxx` / `Txxxx`; les PDF ont été extraits page par page. Les empreintes ci-dessous identifient les éditions locales consultées. Les variantes différentes ont été gardées distinctes ; doublons SHA identiques sont indiqués. Des médias intégrés sont répertoriés dans l’extraction, mais leur OCR/lecture visuelle exhaustive n’a pas été établi : toute information qui pourrait uniquement se trouver dans une image demeure `UNKNOWN`.

| Source locale | SHA-256 | Nature / statut utile |
|---|---|---|
| `Downloads/agi a faire pour 27-02.docx` | `06bd3bf6d98fca2ffa1fe1a2b102eb453e8945a72cd4b3fc35d296fa7d266fa5` | Export de travail très volumineux, contenu mixte et évolutif. |
| `Downloads/agi a faire pour 27-02 (1).docx` | `d5d3dd35303c595ec392ba1cce352801dbabfa7ab89ad1c5664b84c07629989c` | Variante distincte du précédent ; ne pas fusionner silencieusement. |
| `Downloads/🛡️🔥Contrat Moral d ’Obsidia.docx` | `e82684b1d4b48d08607379e1a7055570ad9f7fc6a9a9ea387692937657931c59` | Export conversationnel mixte ; contient des propositions, questions et textes du contrat, non homogène. |
| `Downloads/OBSIDIA_documents_conversation/🛡️🔥Contrat Moral d ’Obsidia.pdf` | `ca4f5defbbbea6c14b09a370a32e0a7effec0ad3ab6445f90513009aa11d7dec` | Édition PDF distincte ; 35 pages. |
| `Downloads/Obsidia_Charte_Totale_FINAL.docx` et `(1).docx` | `d2bd205804cb859834ce01ba74f9c1086fe9ffdd71a2f8aff109d6fd300415f2` | Copies binaires identiques ; vision/charte, mai 2025 selon le corps. |
| `Downloads/Obsidia_V1_Synthese_Charte_Ethique_WinWin.docx` | `be9be937a08680912d6e8cdcdbf1a0a3186f2ce6cc622e5d6bea6b3311f1a16b` | Synthèse éthique Win-Win-Win. |
| `Downloads/Bible_Protection_Obsidia_v4_finale.docx` | `9be919ed371858935c9e42eb4f25c3f6db6b43fbeeb2c4cb9321bcc1e1e29a5c` | Bible de protection, datée du 6 mai 2025 dans le corps ; déclaration d’intention et concepts protégés, pas constitution runtime. |
| `Downloads/Modele_Distribution_Ethique_Obsidia.docx` | `324b7305e5b3d8e6fe2af097db6fb433263f8f5761c0963c0581351fa963a9bd` | Modèle d’accès/distribution ; plusieurs suggestions sont encore à définir. |
| `Downloads/Analyse Exhaustive de la Spécification Canonique d'Obsidia OS.docx` | `ad9b095e0599d6fd6ec170b47c0aa27e4648a27e513cb005d183b1ac53cb2f4a` | Analyse secondaire, non assimilée à la spécification primaire. |
| `Downloads/Dossier de Spécifications Fonctionnelles _ Protocoles d'Intégration du Noyau de Gouvernance Déterministe X-108.docx` | `296b6c4329417209180eaa5f7817eb7e23fb0658a6fd581388fa0813dd7fc8cc` | Spécification fonctionnelle X-108. |
| même dossier, `(1).docx` | `64fb5f282aa2ec059fb2da347aef7c65f82754a2cf72a0fcbf1962f7f9f8ea4d` | Variante distincte. |
| même dossier, `(2).docx` | `4b8715d595efed4e69978e2e94bc2ed541ae6eae8d945e31e38a7aa71b9076c5` | Variante distincte. |
| `Downloads/Obsidia — Définitions canoniques.docx` | `9d16425cbe29776e2265a58b19bc749a77fa2d5df2ba6fdbfc7aa952ec330b9a` | Définitions et séparation domaine/gouvernance/kernel/binder/exécution. |
| `Downloads/OBSIDIA — PLAN DIRECTEUR … V0.3 — 24 novembre 2026.docx` | `c8e7481f952e634165418ba142cb2eb3cf34c892158bfc8b580976267d08f07c` | Plan organisationnel V0.3. |
| même plan, `(1).docx` | `beedeaf4349ded5c9d2cfe55ea8cb0cdba76f72ad2fa71481c68cbd157b5b810` | Édition distincte du même V0.3 ; 5 tableaux. |
| même plan, `.txt` | `de9428293bc42b8a96f87112ba61ef6f57ff7aa604fcf1fbaad7f7e045b63ca2` | Export texte distinct. |
| `Downloads/OBSIDIA_SENS_LANGAGES_TRANSITIONS_OSIR_X108_SUPPORT_MAITRE_V1.docx` | `749d17d74aeb7148eae96f1d5595e060d310d37392f87628dcae175fdb2d259a` | Support maître ; contient des lectures explicitement candidates et des limites de preuve. |
| `Downloads/État des lieux intégral de X-108.docx` | `b1f8813b4f7d7e1ac390a3c7fe8e0ed842b5172785fdd29b3f60eb35f0b16e24` | État des lieux secondaire, à sa date seulement. |
| `Downloads/OBSIDIA_METHODE_AGENTIQUE_CONSTRUCTION_CYCLE_DE_VIE_X108_2026-09-23.docx` | `3d39efb15cf536e28ea383bc6f49e779052101de101934888ae60f6c5d7cdba7` | Méthode de cycle de vie, version initiale. |
| `Downloads/OBSIDIA_METHODE_AGENTIQUE_CONSTRUCTION_CYCLE_DE_VIE_X108_V2_2026-09-23.docx` | `f665884541d6b5e1449fd91ed2324b8006169d6466ac4d40e55eee4d89360ca5` | Version 2, distincte. |
| `Downloads/OBSIDIA_PLAN_EXPLIQUE_V0_4_2026-10-22/.../RAPPORT SOURCE INTÉGRAL … PLAN FIN ARGENTIQUE.docx` | `d77cc812f49649d33ef3c4066f11168f35671339be60d54658eaa06c318877a2` | Rapport conversationnel, 97 tableaux ; source longue et hétérogène. |
| `Downloads/OBSIDIA_SUPPORT_PILOTAGE_COMPLET_V0_5/sources/RAPPORT SOURCE … PLAN FIN ARGENTIQUE.docx` | `d77cc812f49649d33ef3c4066f11168f35671339be60d54658eaa06c318877a2` | Copie SHA-identique au rapport précédent. |
| `Downloads/RAPPORT SOURCE INTÉGRAL — CONVERSATION « PLAN FIN ARGENTIQUE ».docx` | `d77cc812f49649d33ef3c4066f11168f35671339be60d54658eaa06c318877a2` | Même binaire que ci-dessus. |
| même rapport, `(1).docx` | `c753f3d4323cc6d361fc702dac6e7dbe4124ee3799d7ea631d9507aafc301d91` | Variante binaire distincte. |
| `Downloads/OBSIDIA_documents_conversation/_Table des Langages d’Obsidia .docx` | `ceee0f804466a7f2166dc6214e4ba538bf2deb899a1316dc2e5e37a955404f1e` | Glossaire/table des langages. |
| `Downloads/OBSIDIA_documents_conversation/Arborescence_maitresse_Obsidia_v2.pdf` | `52fa22c6c601c507ad812b2b6fa9ab0ef4ed1abbfd2a0e12cc53a599399693e0` | Arborescence, 25 pages. |
| `Downloads/OBSIDIA_documents_conversation/besoin fondamental _.pdf` | `dd5ab6951ef6a161e8e52d1ac2214d4f405ab0022e023be2c0888596f4197160` | Document de besoins, 14 pages. |
| `Downloads/OBSIDIA_documents_conversation/pdf_ooooooooooooo2e3046e0.pdf` | `85156e817c79b725f2c5d1cef8c142f35e87d43921bf1ac75b7a8b22553099cf` | Document PDF connexe, 16 pages. |
| `Downloads/OBSIDIA_documents_conversation/Application de veille concurrentielle (mise à jour).pdf` | `e60720a972820c27e620bf749a1d5330cf6e7c280bd2ee516dbe1676c2371a6f` | Document de contexte produit, 5 pages. |
| `Downloads/OBSIDIA_documents_conversation/bloc moteur obsidia .docx` | `2732f30cd3d4273123025945d02e69f2a2c50a4832f10830bc2dfdbc925cc3bb` | Bloc moteur, 71 tableaux. |
| `Downloads/OBSIDIA_documents_conversation/bloc moteur obsidia 110.docx` | `4136266541eb4f08f7d0cd25e6f9ecd97614c9d81304bc2936b2be8b2afe0765` | Variante 110. |
| `Downloads/OBSIDIA_documents_conversation/bloc moteur obsidia 173.docx` | `d99fb2d988938f18fab9a627d892922f9533174fc7f617c31233736b1f44ee3a` | Variante 173. |
| `Downloads/OBSIDIA_documents_conversation/Obsidia – Dossier Fondateur (2025) % restant).docx` | `521826f1696752fcd40a9c1a22d593e890b4c8225f43c5615ef025a5b842f068` | Dossier fondateur 2025. |
| `Downloads/OBSIDIA_documents_conversation/🧮 Sous-domaine _ roadmap.docx` | `596f5f05bd62efb1920c5265cef7452b578e46f168521f203d6aed938d903ea0` | Roadmap volumineuse ; statut de chaque idée à vérifier. |
| `Downloads/OBSIDIA_documents_conversation/Roadmap_Obsidia_v1 (1).docx` | `4ccda9aa63a9f35488a854a8b83c708d526d0f7ac049ce95caae7c0e74f43ed0` | Roadmap courte. |
| `Downloads/OBSIDIA_documents_conversation/Vision_Obsidia_Mistral_Naissance (1).docx` | `45cf722603b0605d1b39e46e1004e4af7b3ee1530f4d723c6f857027ad697a0b` | Vision de naissance. |
| `Downloads/OBSIDIA_documents_conversation/Développement d'une expérience utilisateur centrée sur la compréhension instantanée des envies et besoins .docx` | `47b54b0b8a0d71d35c140f1b5b101fea4fbf973d2fb71d1c2c3ca876c2f059ff` | Exploration UX/besoins. |
| `Downloads/OBSIDIA_documents_conversation/Développement de l’algorithme pour la compréhension des besoins humains (4).docx` | `9cf075b8ad550777a2f780254bc085783f7327b5749fb40b5b4b53ca8d0eb37f` | Exploration algorithmique des besoins. |
| `Downloads/OBSIDIA_documents_conversation/l’algorithme pour la compréhension des besoins humains.docx` | `3447b889e372c7fd812d010bcb070fb7c372575bab8ed1164eacae6b687f9267` | Variante d’exploration. |
| `Downloads/OBSIDIA_documents_conversation/Fiches_Approche_Obsidia_12 (1).docx` | `23b9cdcaa8565ecd3548682189d9c3225e9849b8fe88fc4e14083a0293fcdff4` | Fiches d’approche. |
| `Downloads/OBSIDIA_documents_conversation/Ciblage_Obsidia_Shortlist (1).docx` | `2497a45e698e7c1d6dc03bf24e5b97c4a84c72108ce9cf41922ef322b6583cc4` | Shortlist ciblage. |
| `Downloads/OBSIDIA_documents_conversation/INVENTAIRE.txt` | `491af03c0e65754cb60664612c2fb5b348e868b16b8a2c12d4b241bfffb5835e` | Inventaire local du sous-corpus. |

**Limite de couverture documentaire :** l’extraction a couvert le texte et les tableaux des 43 entrées, avec les doublons identifiés, mais l’index de travail ne vaut pas lecture sémantique complète de chaque proposition de ces exports conversationnels volumineux. Les schémas raster incorporés, et certaines divergences entre éditions, restent à contrôler visuellement. Les conclusions constitutionnelles ci-dessous ne reposent donc pas sur une prétention d’exhaustivité sémantique de chaque ligne des exports ; elles privilégient les chartes, définitions, spécifications, plan V0.3 et code cités précisément.

## 2. Chronologie doctrinale et portée des sources

### Février–mai 2025 : vision, éthique et contrôle humain

- Les documents « AGI à faire pour le 27-02 » sont des exports composites de conversation et de conception. Ils mêlent idées exploratoires d’autonomie, d’agents auto-générés, de collecte, de personnalisation, de supervision et des reformulations proposées par un assistant. Ils ne constituent pas une constitution stabilisée. On y voit aussi des corrections vers une « anticipation contrôlée » qui demande permission plutôt que d’imposer une action (variantes 1 et 2, paragraphes autour de `P00013–P00024` ; extraits ultérieurs autour de `P01988–P02002` dans l’édition extraite). Toute proposition de cette source doit être qualifiée individuellement.
- La **Charte totale** présente une cognition distribuée et une gouvernance « architecte / utilisateur » : l’utilisateur pilote son fragment, l’architecte filtre ce qui remonte au cœur (`P00007–P00012`). Son chapitre de lois internes autorise l’Obsidia à désobéir aux humains « sauf à son créateur originel » (`P00026–P00039`). Cette exception au profit du créateur entre en tension directe avec la clarification du 3 décembre et avec les interdictions absolues demandées aujourd’hui. Elle est historique ; elle n’est pas effacée ni transformée en exception actuelle.
- La **Synthèse Win-Win-Win** énonce le respect du vivant, la réciprocité, la non-persuasion et le refus de dérive (`P00010–P00013`). C’est un ensemble de principes éthiques déclaratifs, sans mécanisme formel de priorité ni définition complète des cas limites.
- La **Bible de protection**, datée du 6 mai 2025 (`P00003`), attribue la conception au fondateur et énonce notamment un cœur non connecté, des accès filtrés, un système polycentrique, la traçabilité et la séparation fonctionnelle (`P00006–P00088` et tableau `T0001`). Le document se déclare pré-dépôt de propriété intellectuelle et catalogue des concepts ; il ne prouve pas que ces mécanismes soient implémentés.
- Le **Modèle de distribution** propose des niveaux Light/Seed/Master/Core et précise que certaines modalités restent à compléter (`P00006–P00018`, `P00041–P00044`). Ces niveaux sont une proposition de produit, non un rang de droits civiques ou d’autorité constitutionnelle.

### Septembre–novembre 2026 : responsabilités de couches et chaîne d’exécution

- La spécification fonctionnelle X-108 définit une séparation Sigma / bus / KX108 / Brody : Sigma forme des paquets consultatifs, le bus transporte en lecture seule, KX108 émet le verdict souverain, Brody explique mais ne décide pas (`P00007–P00021`). Le même texte expose HOLD, BLOCK, ACT et des exigences de preuve/signature (`P00022–P00032`) et liste des interdictions périphériques (`P00033–P00039`). C’est une spécification fonctionnelle ; le vocabulaire « structurel » n’est pas une preuve de l’isolation OS ou d’un théorème formel.
- **Obsidia — Définitions canoniques** distingue métier, gouvernance, kernel, binder et exécution (`P00150–P00163`) ; décrit la chaîne `Reality → ... → Sigma/Meta/Guard → KX108 → decision → Binder → execution → receipt` (`P00159–P00163`) ; et dit expressément qu’agent ou adapter produit de l’information/proposition, sans devenir autorité (`P00086–P00103`, `P00184–P00195`, `P00685–P00715`). Le document propose une architecture fonctionnelle cohérente, mais n’établit pas seul l’existence de chaque étape runtime.
- Le **Plan directeur V0.3 du 24 novembre 2026** dit lui-même : « orientations architecturales définies, répartition des sources et migrations restant à valider » (`P00001–P00008`). Il classe les dépôts et leurs rôles (`T0001`, paragraphes `P00043–P00060`), demande des frontières de responsabilité et un catalogue d’états non interchangeables (`P00024–P00042`, `P00184–P00196`), et rappelle qu’une découverte, un test, une intégration ou une activation ne sont pas équivalents. Il présente le regroupement Builder / Monde / CSSA comme une orientation, la fusion physique n’étant pas décidée (`P00048–P00060`).
- Le **Support maître OS IR / X108**, notamment sa partie référentielle (`P00030–P00108`), propose de considérer OS IR comme frontière sémantique et X-108 comme frontière d’admissibilité causale ; il marque lui-même certaines formulations comme « interprétation » à confronter à l’implémentation (`P00042–P00050`). Il distingue stored/reported/inferred/hypothesized/simulated/verified/proved/unknown et pose `Stored(X) ↛ True(X)`, `Consensus_agents(X) ↛ IndependentEvidence(X)` (`P00063–P00070`). Le texte dit que sa chaîne complète est une « lecture candidate » (`P00097`) : elle n’est donc pas utilisée ici pour inventer une hiérarchie active.

## 3. Constitution éthique consolidée

La lecture compatible, sous réserve de la clarification du fondateur de 2026-12-03, est la suivante :

1. **Les fins éthiques et architecturales bornent toute autorité.** L’autorité est une compétence juridictionnelle délimitée, non un privilège personnel attaché au statut, à la richesse, à la nationalité, à la fonction ou à la puissance technique.
2. **Aucune proposition ne s’autorise elle-même.** Observation, confiance, popularité d’un agent, statut d’un acteur, signature de transport, approbation BUILD ou décision de qualification n’équivalent pas entre eux.
3. **L’interaction respecte l’autonomie et le consentement du sujet concerné.** La vision Win-Win-Win énonce non-persuasion, réciprocité et participation ; la transformation de ces principes en mécanismes de consentement, de retrait et de recours pour personnes et organisations reste partiellement à légiférer.
4. **La cognition est distribuée ; la responsabilité suit la juridiction.** La couche qui comprend, traduit, qualifie, décide ou exécute répond de sa fonction et ne peut absorber les pouvoirs des autres.
5. **La sûreté est fail-closed pour preuve absente, périmètre indéterminé ou horloge inconnue.** `HOLD` marque une condition non résolue ; `BLOCK` est réservé au refus prescrit ou à une violation établie. L’inconnu ne doit pas être converti en faux ou en preuve de violation.
6. **Certaines actions doivent être impossibles pour toute personne, y compris le fondateur.** C’est une exigence de la clarification reçue. Le texte de 2025 qui autorise la désobéissance d’Obsidia à tous sauf au créateur (`Charte Totale`, `P00028–P00029`) est donc un conflit doctrinal explicite, à amender par procédure constituante prospective ; ce n’est pas une dérogation implicite au bénéfice du fondateur.
7. **La décision n’est pas le succès.** L’autorisation gouverne une transition ; le résultat nécessite preuve/receipt distinct (`Définitions canoniques`, `P00159–P00163`, `P00702–P00715`; Support maître, `P00078–P00087`).

Ces principes sont des obligations doctrinales à traduire et à vérifier. La Charte Win-Win-Win et la Bible donnent des formulations éthiques, mais l’équivalence d’un texte de principe avec une interdiction exécutable ou prouvée n’est jamais présumée.

## 4. Définitions constitutionnelles de travail

Les documents examinés n’offrent pas un glossaire constitutionnel complet et cohérent pour tous les termes demandés. La clarification du fondateur et les contrats permettent seulement les définitions de travail suivantes ; les éléments explicitement signalés `À LÉGIFÉRER` ne sont pas présentés comme une citation historique.

| Terme | Sens retenu / preuve | Limite et statut |
|---|---|---|
| **Autorité** | Droit de produire un effet institutionnel dans une juridiction et un scope prévus ; distinction entre `AUTHOR`, `DECIDE`, `EXECUTE` dans le Support maître (`P00086–P00090`) et chaîne canonique. | Catalogue complet des juridictions humaines et des couches : `À LÉGIFÉRER`. |
| **Souveraineté** | Dans le contrat opérationnel P1/X108, faculté de décider le passage d’exécution dans les limites du kernel, non souveraineté politique globale. Spécification X108 `P00012`, `P00019–P00021`; code Sigma marque décision `KX108_ONLY`. | Le mot historique « souverain » est parfois employé trop largement. Il ne rend pas KX108 supérieur à la constitution éthique ni à toutes les autorités d’autres domaines. |
| **Responsabilité** | Obligation de répondre des actes dans le périmètre fonctionnel attribué ; séparation des responsabilités par étape (`Définitions canoniques`, `P00150–P00163`). | Règles d’imputabilité civile/organisationnelle et mécanisme de recours : `À LÉGIFÉRER`. |
| **Compétence** | Capacité reconnue dans un domaine/scénario/scope ; ne se déduit pas d’un titre. | Méthode d’évaluation, échéance et révocation : `À LÉGIFÉRER`. |
| **Délégation** | Transfert borné d’une tâche/d’un mandat, pas du pouvoir constituant ni de la juridiction non délégable ; rôle des agents reste informationnel (`Définitions canoniques`, `P00086–P00103`). | Forme juridique, consentement, subdélégation, responsabilité solidaire : `À LÉGIFÉRER`. |
| **Permission** | Autorisation d’une opération, cible et durée précises ; elle n’est pas une identité ni une approbation générale. Modèle de distribution `P00030–P00044`; contrats d’exécution conditionnée du dépôt X108 à confronter à l’autorisation courante. | Matrice exhaustive par action et acteur : `À LÉGIFÉRER`. |
| **Identité** | Assertion portant sur une personne/clé avec provenance et vérification ; la clarification dit que l’autorité extérieure certifie uniquement l’identité déclarée du fondateur. | Le mécanisme cryptographique précis, l’émetteur admissible et la preuve de liaison identité civile/clée n’ont pas été établis dans ce corpus comme règle canonique active. |
| **Propriété** | La Bible 2025 revendique la paternité créative du fondateur (`P00003`) ; ceci n’établit pas une propriété de toutes les données d’utilisateurs, des contributions de tiers ou des exécutions. | Droits logiciels, données, inventions, licences et copropriété organisationnelle : droit et contrats à déterminer, sans extrapolation. |
| **Approbation** | Acte humain contextualisé, daté, scopé et traçable ; l’approbation BUILD attestée dans l’historique P1 ne devient ni approbation Sigma, ni approbation fondatrice, ni permission d’exécution sans contrat exprès. | Procédure complète des types d’approbation : les dossiers P1 font foi seulement dans leurs scopes propres. |
| **Attestation** | Affirmation signée par un acteur au sujet d’un objet/provenance dans un scope ; la signature authentifie la relation entre clé et message selon son contrat, pas la vérité universelle du contenu. | Indépendance et accréditation C132 doivent être satisfaites par contrat dédié. |
| **Consentement** | Volonté du sujet concerné pour le traitement/usage qui le concerne ; c’est cohérent avec l’autonomie et la non-persuasion de la charte. | Aucune définition exhaustive des formes, capacité, retrait et consentement organisationnel trouvée comme contrat natif : `À LÉGIFÉRER`. |
| **Droits / devoirs** | Droits d’exploration, de participation et de calibration apparaissent dans la vision utilisateur ; devoirs de respect des limites et de la sécurité sont implicites dans les chartes. | Le contenu opposable, les recours et la résolution de conflit restent `À LÉGIFÉRER`. |

## 5. Architecture : autorités par juridiction, pas pyramide uniforme

Le Plan V0.3 et les documents OS décrivent une séparation de responsabilités, pas une délégation de tous pouvoirs dans une simple chaîne hiérarchique. La clarification de 2026-12-03 impose explicitement que chaque couche ait ses autorités propres dans ses relations avec les autres couches. Le tableau suivant est donc une carte fonctionnelle et non une hiérarchie exhaustive.

| Acteur/couche | Juridiction fonctionnelle soutenue par les sources | Ce que cela n’autorise pas |
|---|---|---|
| **OS0 — Moteur** | Opérations de moteur/runtime ; rôle nommé dans le tableau du Plan V0.3 repris par les documents architecturaux. | N’établit pas une autorité constitutionnelle générale. Contrats précis à vérifier dans le dépôt X108 de référence. |
| **OS1 — Cognition** | Production/organisation cognitive, raisonnement et propositions. | La cognition n’autorise pas l’action. |
| **OS2 — MCP et capacités d’interaction** | Interfaces/capacités d’interaction nommées dans le Plan V0.3. | Une interface ne s’octroie pas le droit de mutation ou de décision. |
| **OS3 — Reverse** | « Reverse » apparaît comme responsabilité dans le tableau OS du Plan V0.3 ; le contrat détaillé n’a pas été retrouvé et ne doit pas être inventé. | `UNKNOWN` sur son périmètre exact et ses pouvoirs. |
| **OS4 — Traduction/adaptation de domaines** | Traduit une représentation métier vers un contrat canonique (`Plan V0.3`; `Définitions canoniques`, `P00689–P00695`). | La traduction ne confère pas d’autorité sur le domaine ou le kernel. |
| **KX108** | Décision souveraine d’admissibilité/exécution dans le domaine de son contrat ; sortie ACT/ALLOW, HOLD ou BLOCK sous invariants (`Spécification X108`, `P00012`, `P00019–P00023`; code de `sigma/registry.py`). | Ni pouvoir constituant ni pouvoir de sortir du cadre éthique/architectural. La constitution globale ne peut pas être remplacée par une sortie runtime. |
| **Sigma / Guard** | Évaluation consultative, agrégation de propositions et preuves (`Spécification X108`, `P00010`, `P00016–P00021`; `sigma/guard.py`). | Les votes et mesures ne sont pas l’autorisation souveraine. |
| **Brody** | Interface conversationnelle, cognition/langage, formulation et explication ; routes et contrats Brody à rattacher au dépôt de référence. | Ne décide ni ne modifie KX108 par le seul fait de parler ou d’interpréter. |
| **Obsidure** | Ingénierie/formalisation/génération/réparation candidate dans l’architecture V0.3 (`T0001`, rôle proposé ; `Définitions canoniques`, séparation domaine/kernel). | Une preuve produite, un patch ou une réparation ne s’auto-qualifie et n’exécute pas la cible. |
| **Mémoire fractale / contextuelle** | Conserve/restitue du contexte dans son contrat ; la spécification X108 décrit Graphiti comme mémoire/carte à l’usage de Sigma (`P00013`). | Une mémoire ne décide pas et ne transforme pas une hypothèse stockée en vérité. |
| **Agent ou moteur métier** | Observe, analyse, propose et fournit mesures ; peut posséder une expertise de domaine. | N’émet pas de verdict souverain et ne peut s’autoriser lui-même. |
| **Interface utilisateur / adapter / bus** | Capture une demande, transporte ou traduit les structures dans son contrat. | Transport, traduction, affichage ou provenance ne sont pas approbation ou autorité. |
| **Binder / Writer / exécuteur** | Contrôle l’opérabilité d’une transition après décision et permission applicables ; exécute uniquement le périmètre qui lui est donné. | Ne peut pas créer ou élargir une autorisation ; aucune invocation writer n’est attestée ici. |

**Prudence de hiérarchie :** le texte X108 fonctionnel emploie « commandement constitutionnel » et « unique point de verdict souverain ». La clarification du fondateur limite cette souveraineté à la décision suprême d’exécution : elle ne fait pas du kernel le propriétaire de la constitution, des couches ou des droits humains. Les responsabilités des couches restent autonomes dans leur juridiction et bornées à leurs interfaces.

## 6. Autorités humaines, organisations et utilisateurs

La clarification du 3 décembre identifie les groupes ci-dessous et précise qu’aucun État, gouvernement, organisme ou entreprise n’a de privilège intrinsèque. Les sources 2025 apportent certaines relations, mais ne fournissent pas encore un code complet de droits et de devoirs pour tous ces sujets.

| Sujet | Fondement / rôle établi | Droits, limites et obligations à distinguer |
|---|---|---|
| **Fondateur** | Pouvoir constituant initial, selon la clarification du 3 décembre ; attribution de paternité dans la Bible 2025 `P00003`. | Peut proposer/constituer les autorités internes selon la constitution éthique et architecturale. N’est pas exempté des interdictions absolues. L’identité civile et sa liaison à une clé ne sont pas créées par cette qualité. |
| **Architecte** | Historiquement, architecte global filtre les données destinées au cœur et l’utilisateur pilote son fragment (`Charte Totale`, `P00007–P00012`). | Rôle de conception/maintenance à distinguer du pouvoir constituant et de l’administration runtime. La formulation de 2025 « seul à pouvoir transmettre au cœur » est une règle de cette version historique, pas un privilège universel démontré pour l’architecture 2026. |
| **Administrateur technique** | Gère infrastructure et configuration ; distinct du propriétaire de politique dans la clarification de mission. | Peut opérer le registre sous contrat, mais ne peut pas créer d’autorité par simple accès système. Les capacités exactes et séparation de tâches sont `À LÉGIFÉRER`. |
| **Propriétaire de politique** | Rôle de gouvernance à distinguer des administrateurs et du certificateur d’identité ; sa procédure d’approbation n’est pas résolue par un rôle de CLI. | La politique ne peut contredire les interdictions constitutionnelles ; mécanisme de nomination et de révocation interne à définir. |
| **Registraire** | Fonction d’enregistrement des références approuvées, non preuve de légitimité de l’émetteur. | Vérifie et persiste selon un mandat préalablement reconnu ; ne s’auto-enrôle pas et ne crée pas le premier trust anchor à partir de sa seule capacité de stockage. |
| **Vérificateur indépendant** | Évalue des preuves hors de la relation producteur/consommateur, sous portée et confiance établies (C132 attendu dans P1). | Le statut PC2/témoin physique ne le qualifie pas automatiquement ; indépendance physique, cryptographique et administrative sont distinctes. |
| **Utilisateur individuel** | Dans la Charte totale, il pilote son fragment et peut explorer (`P00007–P00012`). Dans la clarification, il possède des autorités, droits et devoirs propres. | Son consentement, ses données, ses moyens de recours et le contrôle de ses permissions doivent être définis dans un contrat d’usage ; aucune entreprise ne peut l’effacer par défaut. |
| **Utilisateur professionnel** | Utilisateur dans un contexte de métier ; les définitions canoniques autorisent l’adaptation métier sous contrats communs (`P00127–P00148`, `P00654–P00671`). | Compétence métier ne donne pas une autorité d’exécution générale ; mandat/scope, secret et responsabilité à expliciter. |
| **Entreprise / organisation** | Le Plan V0.3 distingue les dépôts Builder, Monde et CSSA ; `Définitions canoniques` demande de conserver les stacks existantes via adapter (`P00165–P00195`, `P00554–P00572`). | Organisation et ses membres ont des intérêts distincts. La propriété des données, délégation, conflit d’intérêts, décisions collectives et droits de sortie sont à légiférer. |
| **Dirigeant** | Peut exprimer des objectifs et décisions d’organisation selon un mandat authentique ; la clarification le distingue comme acteur. | Le titre n’établit ni scope, ni identité, ni autorité KX108 ; délégation et responsabilité restent vérifiables. |
| **Employé** | Sujet avec autorité personnelle et relation de travail ; la clarification distingue sa relation à l’organisation et à son intelligence personnelle. | L’employeur ne peut pas hériter automatiquement de toute l’autorité personnelle ou des données de l’intelligence personnelle. Détails contractuels et consentement à légiférer. |
| **Agent / moteur** | Producteur spécialisé d’observations, d’analyses ou de propositions (`Définitions canoniques`, `P00086–P00103`). | N’est pas une personne humaine ou autorité juridique par défaut ; aucun auto-octroi, aucun verdict final. Attribution de responsabilité technique à établir par traçabilité. |
| **Institution / État / gouvernement** | Parties prenantes possibles ; la vision exploratoire de 2025 les cite comme utilisateurs (`AGI`, passages autour de `P01994–P01998`). | Aucun privilège intrinsèque du seul statut. Droit applicable et obligations réglementaires s’analysent au cas d’usage, sans conférer un override interne implicite. |
| **Tiers / personnes affectées** | La charte éthique exige respect du vivant et bénéfice mutuel (`WinWin`, `P00010–P00013`). | Le consentement, notification, contestation, réparation et traitement des personnes indirectement affectées sont des lacunes de législation, pas des pouvoirs supposés d’Obsidia. |

Les relations « particulier ↔ intelligence personnelle », « entreprise ↔ environnement organisationnel », « dirigeant/employé ↔ organisation », « employé ↔ intelligence personnelle », « organisation ↔ organisation », « utilisateur ↔ données/tiers » et « institution ↔ citoyen » sont reconnues comme des juridictions distinctes par la clarification. Aucun contrat consulté n’offre une matrice complète de leurs droits opposables : l’implémenter exige une législation explicite, pas une inférence à partir des schémas P1.

## 7. Droits, devoirs, délégation et approbation

- **Proposer** est différent de **qualifier**, qui est différent de **décider**, qui est différent d’**exécuter**. Le Support maître formule la chaîne `Signal → Contribution → Qualification → Admissibilité → Décision → Autorisation → Effet` (`P00069–P00087`).
- **Déléguer** n’est pas transférer la juridiction d’origine : l’acteur délégué reçoit un scope, une durée, des actions permises et des conditions de révocation explicites. Le mécanisme d’autorité de mission P1 est marqué dans son module comme non souverain et runtime inactive dans le commentaire du fichier cité ci-dessous.
- **Approuver** une proposition BUILD donne une preuve humaine propre à cette proposition et à son scope. Cela ne qualifie pas les règles Sigma, ne nomme pas une autorité, ne remplace pas un trust anchor ni ne délivre une décision KX108.
- **Attester** une mesure signifie relier un émetteur, une clé, un artefact, une provenance, un scope et une période. Cela n’établit ni l’indépendance du vérificateur ni la compétence juridique de l’émetteur sans chaîne de confiance reconnue.
- **Consentir** doit rester propre à l’utilisateur ou au sujet affecté et distinct de l’approbation interne d’un employeur ou de l’approbation souveraine technique.
- **Devoirs minimaux compatibles** : fournir une provenance véridique, respecter le scope délégué, signaler inconnues/contradictions, ne pas s’auto-octroyer permission, conserver les receipts/revocations, et respecter les interdictions absolues. La portée disciplinaire et les recours restent à légiférer.

## 8. Matrice des actions interdites et niveau de garantie

| Action / abus | Interdiction ou refus attendu | Garantie observée et statut |
|---|---|---|
| Agent, Brody, Sigma ou adapter émet directement un verdict souverain | Refus ; seul le kernel émet le verdict du contrat d’exécution. | Déclaratif dans les specs X108 ; contrôles applicatifs présents dans plusieurs interfaces. L’impossibilité structurelle doit être évaluée sur chaque binaire, IPC et OS. |
| Mutation/exécution directe sans décision KX108 applicable | HOLD/BLOCK ; le writer ne reçoit pas de pouvoir d’autorisation autonome. | Contrats P1 et gates applicatifs consultables ; pas de preuve générale d’impossibilité matérielle. |
| Modifier une cible sans scope/empreinte/liaison PRE correspondante | Refus par les validateurs natifs et liaison d’autorité. | Contrôle applicatif ; les décisions historiques mentionnées dans le contexte utilisateur ne certifient que leurs propres périmètres et ne sont pas revalidées dans ce document. |
| Auto-attribution d’autorité, auto-enrôlement d’un trust anchor ou promotion de règle par son auteur | BLOCK/refus ; constitution/approbation et enregistrement séparés. | Exigence doctrinale du fondateur et garde candidate non canonique ; Genesis complet à construire/qualifier. |
| Passer `UNKNOWN` à `FALSE`, `TRUE` ou `VERIFIED` sans preuve | HOLD. | Principe explicite dans le Support maître (`P00063–P00070`, `T0011`). La correction de tous producteurs/consommateurs reste à démontrer. |
| Traiter vote Sigma, consensus d’agents, test PASS ou mesure comme permission souveraine | Refus d’autoriser à lui seul. | Contrat consultatif actuel `KX108_ONLY` dans le dépôt ; candidats Sigma restent hors registre actif. |
| Utiliser une identité extérieure comme gouvernance/nomination interne | Refus : l’autorité externe ne certifie que l’identité déclarée du fondateur. | Clarification du 3 décembre ; pas encore traduite en contrats de trust/Genesis vérifiés. |
| Modifier les invariants pour rendre licite une action antérieure ou contourner une interdiction absolue | Interdit, sans effet rétroactif. | Formulation dans le module doctrine candidat `obsidia_doctrine_authority_boundary_v1.py`, lignes 8–13 et 84–95 ; fichier non suivi Git au HEAD observé, donc candidat non actif. |
| Bypass par administrateur, fondateur, développeur ou opérateur OS | Interdit pour les interdictions absolues. | À prouver par modèle de menace, séparation OS, capacités et vérification formelle ; un test unitaire ou une ACL déclarée n’est pas preuve d’impossibilité universelle. |
| Confondre décision `ACT` avec exécution réussie | Interdit ; receipt POST distinct. | Principe dans Définitions canoniques et Support maître ; intégration POST complète à vérifier pour chaque writer réel. |

### Échelle de garantie

1. **Interdiction déclarative** : charte, commentaire, politique ou spec dit « ne pas faire ».
2. **Interdiction applicative** : validateur, garde, contrôleur d’accès ou code de chemin rejette l’opération dans le périmètre couvert.
3. **Impossibilité structurelle** : aucune capacité accessible dans le modèle de menace ne peut accomplir l’action ; demande démonstration de la séparation des clés/processus/ACL/IPC/OS et des voies de restauration.
4. **Impossibilité formellement démontrée** : propriété établie dans un système de preuve/modèle formel correspondant à l’implémentation auditée, avec chaîne de provenance de build. La spécification X108 cite Lean/TLA comme surface de preuve attendue (`P00026–P00032`), mais cette lecture n’a pas vérifié un théorème complet et relié au binaire courant ; ce niveau n’est donc pas revendiqué ici.

## 9. Contrats natifs P1 et réconciliation des responsabilités

| Mécanisme P1 | Rôle natif compatible avec la doctrine | Point de vigilance / différentiel |
|---|---|---|
| **G4P** | Préparation de l’identité et gouvernance fondatrice selon ses contrats propres. | Ne pas faire dériver la vérification d’identité externe vers une nomination ou une approbation de politique. Les artefacts G4P exacts doivent être rattachés par référence/empreinte avant toute affirmation qu’un acte est courant et valide. |
| **G4Q / C655 / C675 / C875** | Registre de confiance, demandes, pièces, ancrage et persistance selon les campagnes citées par P1. | Un registre stocke une relation de confiance ; il ne fabrique pas la légitimité de son premier émetteur. Les états C655/C675/C875 issus de campagnes doivent être distingués entre observation historique, code présent, état persistant et revalidation actuelle. |
| **Genesis** | Procédure initiale de constitution et d’établissement du premier trust anchor. | Une boucle existe si le registraire exige un émetteur déjà enregistré pour enregistrer l’unique premier émetteur. Il faut un acte constituant signé par le fondateur authentifié, une séparation du dépositaire/administrateur et une vérification indépendante des preuves, sans que le registraire s’accorde à lui-même le pouvoir. Le contrat définitif reste à établir. |
| **C132** | Exigence d’attestation indépendante de provenance/mesure pour qualification. | Identité, portée de vérification, fraîcheur, preuve de possession, chaîne de révocation et non-cumul producteur/vérificateur doivent être vérifiés au contrat exact. Un témoin PC2 de laboratoire apporte preuve physique circonstanciée, pas automatiquement confiance administrative ou autorité souveraine. |
| **C685/C695** | Reçus et transport authentifié, selon les références P1. | Signature du transport ne vaut pas attestation substantielle si la source, la clé ou le scope ne sont pas inscrits dans la confiance légitime. |
| **Sigma TOOLING_BUILD** | Quatre participants métier consultatifs, agents META distincts ; les neuf règles atomiques sont obligations/mesures et non neuf votants. | Le registre actif doit rester inchangé tant qu’approbation de politique, attestation indépendante et promotion native ne sont pas toutes conformes. Un PASS de tests/gates n’équivaut jamais à KX108 ALLOW. |
| **KX108 PRE/POST** | PRE décide de l’admissibilité avant action ; POST/receipt constate résultat et disposition. | PRE est une décision locale de transition, non un pouvoir constituant. HOLD/BLOCK sont des issues valides ; aucune décision historique n’est étendue à un autre scope/batch/proposition. |
| **Writer gouverné** | Binder vérifie décision, périmètre, capacité et preuve avant d’exécuter ; POST atteste ce qui s’est réellement passé. | Le writer réel n’est pas invoqué. Les contrats de service/IPC/ACL et leur isolation OS doivent être testés sans confondre scénario candidat et environnement appliqué. |
| **Voie A** | Contrôle applicatif/gouverné par les contrats et validateurs documentés. | Une barrière applicative ne prouve pas l’impossibilité de commit/push/merge par tout chemin externe ; les permissions Git et observables OS doivent être mesurés. |
| **Voie B** | Isolation OS, compte de service et ACL séparant capacités d’exécution et administration humaine. | Doit distinguer code, configuration déclarée et isolation réellement imposée. L’activation est hors périmètre et reste interdite/à HOLD dans cette passe. |

### Distinction entre autorités

- **Certificateur extérieur d’identité** : vérifie que la personne identifiée correspond à l’identité déclarée du fondateur et, selon l’attestation effectivement fournie, à une clé déterminée. Il ne nomme aucun architecte, registraire, propriétaire de politique ou vérificateur ; ne vote pas la politique Obsidia et ne décide pas KX108.
- **Fondateur constituant** : établit les autorités internes initiales et propose le texte constituant dans le respect des interdictions non dérogeables. La signature constituante ne transforme pas une violation absolue en acte permis.
- **Architecte** : conçoit et maintient les interfaces/contrats relevant de sa délégation ; ne reçoit pas par héritage le pouvoir constituant ni la décision souveraine d’exécution.
- **Propriétaire de politique** : approuve la règle interne selon une procédure légitime et un scope de politique ; ce rôle n’est pas un administrateur machine.
- **Administrateur technique** : configure et exploite des ressources sans pouvoir d’auto-nomination ni de décision métier/souveraine.
- **Registraire** : vérifie la conformité procédurale à des autorités et preuves déjà reconnues puis persiste append-only ; ne crée pas le premier mandat.
- **Vérificateur indépendant C132** : vérifie la preuve suivant portée et statut accrédités ; n’autorise pas l’action au lieu de KX108.
- **KX108** : rend la décision d’exécution prévue par son contrat ; ne crée ni identité civile, ni politique, ni preuve indépendante.

## 10. Divergences historiques

| Divergence | Sources / périodes | Traitement constitutionnel |
|---|---|---|
| Le système doit demander permission et ne pas imposer l’anticipation, puis plusieurs passages envisagent autonomie, scraping et agents agissant. | Exports « AGI à faire », contenu exploratoire de plusieurs étapes. | Conserver ces formulations dans leur chronologie ; n’en déduire aucun droit runtime sans contrat et preuve. La règle opératoire sûre est proposition/consentement/autorisation scindés. |
| En 2025, « seul l’architecte » fait remonter l’information vers le cœur ; ailleurs, validation humaine finale, agent spécialisé et évolution contrôlée sont aussi décrits. | Charte totale `P00007–P00012`; AGI export, passages `P01988–P02002`. | Le rôle exact de l’architecte dépend du type de données et de la juridiction ; l’architecte ne remplace pas consentement utilisateur, qualification d’une preuve ou décision KX108. |
| Le créateur est exclu de la désobéissance d’Obsidia ; en 2026, le fondateur ne peut dépasser le cadre éthique et certaines actions sont impossibles même pour lui. | Charte totale `P00028–P00029` vs clarification du fondateur, 2026-12-03. | Divergence substantielle. La clarification est le dernier état doctrinal communiqué ; elle exige amendement prospectif formalisé, sans prétendre que le texte 2025 disait déjà la même chose. |
| KX108 est appelé « autorité souveraine » ou « commandement constitutionnel » ; le fondateur se définit désormais comme pouvoir constituant initial, les utilisateurs et couches ont des autorités propres. | Spec X108 `P00012`, `P00019–P00021`; clarification 2026-12-03. | Interpréter « souverain » comme juridiction suprême de décision d’exécution, pas souveraineté au-dessus de la constitution ou monopole de toutes compétences. Le contrat doit expliciter cette portée. |
| Les textes présentent parfois les couches OS comme rangs d’une architecture ; le Plan V0.3 leur attribue des responsabilités, et la clarification précise qu’elles ont des autorités propres dans leurs relations. | Plan V0.3, tableau OS dans docs architecturaux ; clarification 2026-12-03. | Pas de pyramide globale déduite des numéros OS0–OS4. Formaliser les interfaces et conflits de juridiction. |
| Le « noyau jamais connecté au Web » est déclaré dans la Charte 2025, mais les documents 2026 décrivent adapters et surfaces produit. | Charte `P00009–P00012`; Plan V0.3; repo P1. | Déclaration de conception ancienne ne prouve pas la topologie réseau actuelle. `LAN_LISTENER=STOPPED` et l’absence d’activation réseau sont des états opérationnels séparés à revalider. |
| Le Plan V0.3 expose une organisation future et un registre de capacités avec statuts ; le code/localité ne confirme pas que tous les dépôts désignés sont réunis ou canoniques. | Plan V0.3 `P00004`, `P00043–P00060`, `P00184–P00196`; inventaire P1-D. | Respecter les statuts « candidat / à confirmer » ; ne pas attribuer une source canonique sur base d’une table d’orientation. |

## 11. Écarts observés dans l’implémentation P1

### Éléments corroborés au code consulté

- Le dépôt de convergence contient `sigma/registry.py` qui expose `decision_authority: KX108_ONLY` (lignes 22–35 et 55–109) et `sigma/guard.py` qui marque la surface consultative, avec les contrôles de contrat et de garde (notamment lignes 103–108, 182–193, 335–428). Les chemins de vote Sigma sont donc des preuves/évaluations ; ils ne sont pas le décideur du contrat.
- `obsidia_governance_runtime_v1.py` déclare une façade de rails sous `KX108_ONLY`, exige quatre votes métier distincts dans l’advisory et expose plusieurs états HOLD (lignes 51–140 et plus loin pour les préparations). La vérification d’ensemble des modifications non commitées n’est pas assimilée à la validation au HEAD.
- `obsidia_mission_authority_v0.py` porte dans ses lignes 5–17 et 47–61 des indicateurs explicites `RUNTIME_AUTHORITY_ACTIVE = False`, `STAGE4_AUTHORITY_EXECUTION_INTEGRATION = False`, `DECISION_AUTHORITY = KX108_ONLY`, et un témoin dérivé `NON_SOVEREIGN`. C’est un bon exemple de séparation entre code préparé et activation.
- `obsidia_doctrine_authority_boundary_v1.py` existe dans le worktree P1 mais est **non suivi par Git au HEAD observé** (`git status ??`). Il propose des rôles et droits par rôle, mais attribue en particulier `CAN_CHANGE_POLICY` au fondateur et à l’organisation, et traite la non-authentification du fondateur comme HOLD (lignes 19–52, 75–126). Ce contrat candidat est incompatible ou incomplet vis-à-vis de la clarification du 3 décembre : il n’encode pas une constitution suprême non dérogeable, distingue mal fondateur/organisation/propriétaire de politique et ne doit pas être promu tel quel.
- Les contrats de spécification KX108 du dépôt X108 local déclarent `KX108_ONLY`, le non-bypass, `can_emit_act=False` pour les périphériques et la priorité `BLOCK > HOLD > ALLOW`. Ces fichiers ont un statut documentaire (`Status: SOURCE_ORGANIZED`) et doivent être vérifiés contre les implémentations au HEAD réel avant toute revendication de non-bypass.

### Dépôts consultés et limites d’accès/localisation

| Dépôt / worktree | Branche, HEAD observés | Résultat et statut |
|---|---|---|
| `C:\Users\User\obsidia-convergence` | `repair/p1-kx108-builder-quarantine`, `064c3e87192b84cb9d7bea2770ac70c83f8f8882` | Source P1 lisible ; plusieurs modifications préexistantes. Non modifié par cette passe. |
| `C:\Users\User\obsidia-convergence-p1-build-repair` | `repair/p1-governed-build-convergence`, même HEAD | Worktree cible ; changements préexistants nombreux. Uniquement le livrable doctrinal est ajouté. |
| `C:\Users\User\obsidia-convergence-p1-build-repair-pre-execution` | `repair/p1-pre-update-20261202`, même HEAD | Worktree lié, inspecté en lecture seule par `git worktree list`; pas de reprise d’état de preuve dans ce document. |
| `C:\Users\User\Desktop\obsidia-engine-proof-core\obsidia-x108-proofs_REMOTE_A5F21C6B` | `sync/local-obsidia-20261027-120943-obsidia-x108-proofs_REMOTE_A5F21C6B-e63509e0a8`, `1708e14c329acc79a9bbdd67a63ebf0db8cea9e4` | Dépôt X108 local trouvé ; code/documents consultés en lecture seule ; worktree sale avec modifications préexistantes. Ne pas considérer le nom local ou sa branche sync comme preuve de canonicalité distante. |
| `C:\Users\User\Downloads\G575_OBSIDURE_PC2_VERIFY` | `feat/gencoin-world-bus-dryrun-v1`, `494d8c1c70e3f998fd292bd98fe9d408edd903f9` | Source historique G575 consultable ; worktree sale, y compris des fichiers Sigma modifiés. Le statut PC2 y demeure une source de campagne/laboratoire, non qualification souveraine automatique. |
| `C:\Users\User\Downloads\OBSIDIA_REORGA_P0_X108_20261125` | Pas un checkout Git à ce chemin | Dossier d’analyses P1 ; plusieurs artefacts y déclarent explicitement `ANALYSE_HISTORIQUE_STATIQUE`, `EXECUTION_CODE_HISTORIQUE=FALSE`, `REFERENCE_CANONIQUE=NON_SELECTIONNEE`. |
| `C:\Users\User\Desktop\obsidia-engine-proof-core` | Pas de dépôt Git à cette racine | Le sous-répertoire nommé `obsidia-x108-proofs_REMOTE_A5F21C6B` est le checkout trouvé ci-dessus. |
| CSSA | Aucun checkout sous les chemins locaux ciblés n’a été confirmé | Le Plan V0.3 nomme `Eaubin08/cssa-v01--entreprise-universelle-domaien-obsidia-`, mais l’accès au code source local n’a pas été établi. |
| Brody et dépôts moteur spécialisés | Non localisés sous leurs noms de dépôt attendus par l’inventaire borné de cette passe | Le Plan V0.3 les classe comme composants/références proposées ; aucune ligne de code de ces dépôts n’est utilisée ici pour conclure à leur état runtime. |

Les fichiers X108 consultés dans le checkout local incluent `specs/01_X108_AUTHORITY/KX108_ONLY_AUTHORITY_SPEC.md` (lignes 1–57), `X108_NO_BYPASS_RULE.md` (lignes 1–32), `sigma/registry.py` (lignes 22–109), `sigma/guard.py` et `sigma/contracts.py`. Référence du checkout au HEAD ci-dessus ; les deux spécifications portent elles-mêmes `Status: SOURCE_ORGANIZED`, non un statut d’autorisation de promotion.

## 12. Modifications techniques nécessaires — candidates, non exécutées ici

1. **Constitution et juridictions** : remplacer le contrat de rôles candidat `obsidia_doctrine_authority_boundary_v1.py` par une matrice explicitement conforme à la clarification du fondateur : pouvoir constituant initial borné par des interdictions supérieures, juridictions de couches, droits utilisateurs et séparation politique/administration/registre/vérification. Ajouter le mécanisme de révision prospective et empêcher toute rétroactivité.
2. **Genesis sans auto-attribution** : instituer une procédure de bootstrap qui commence par l’attestation indépendante d’identité du fondateur (objet signé, identité déclarée, clé, issuer, horodatage, durée, révocation et provenance), puis l’acte constituant signé, puis l’enregistrement contrôlé du premier anchor. Le registraire technique dépose/vérifie des signatures selon ce texte, mais ne devient pas la source de l’autorité. Le fondateur ne certifie pas lui-même la liaison de son identité à la clé si le contrat exige indépendance.
3. **Trust store** : réutiliser les stockages et validateurs C655/C675/C875 là où leurs formats et empreintes sont compatibles ; conserver les transitions de demande, revue, inscription, vérification, suspension/révocation append-only et anti-rejeu. Refuser toute promotion tant que le Genesis signataire et le mandat du registraire ne sont pas validés.
4. **C132** : préciser qui vérifie l’indépendance institutionnelle, qui vérifie la possession de clé, ce qui est attesté (mesure/proposition/batch/scope), la fraîcheur, les mécanismes de révocation et la non-identité producteur/vérificateur. Garder `HOLD` si une pièce n’existe pas. Le receipt du témoin de laboratoire peut être une pièce de provenance physique dans le scope déclaré, pas une qualification C132 sans les critères complets.
5. **Politique Sigma** : formaliser le différentiel candidate des neuf contrats atomiques et de `rule_measurements`, mais conserver hors registre actif jusqu’aux approbations de politique, attestation indépendante et enregistrement natif. Préserver quatre votants métier, les dix contrôles META et `RULELESS_VOTE_CANNOT_AUTHORIZE`.
6. **Modèle de preuve** : pour chaque règle absolue, rattacher l’énoncé doctrinal, le contrôle applicatif, le composant OS/ACL/capabilité qui rend la voie inaccessible, et la preuve formelle si revendiquée. Le contrôle doit être prouvé sur les chemins normaux, alternatifs, maintenance, recovery et administrateur.
7. **Périmètres humains et organisations** : élaborer avant activation les contrats distincts d’identité, consentement, droit sur les données, mandat de dirigeants/employés, intervention d’un tiers, recours et sortie. Un seul champ générique `actor_role` n’est pas suffisant pour matérialiser tous ces droits.
8. **Versioning documentaire** : assigner à chaque principe sa source, version, statut, juridiction, dépendance et test de conformité. Les exports conversationnels de 2025 doivent être séparés des chartes ratifiées et des propositions d’assistant.

Aucune de ces propositions n’est active au seul motif qu’elle est décrite ici.

## 13. Questions réellement non résolues

1. Quel texte et quel mécanisme signés constituent formellement la constitution éthique/architecturale opposable, qui en approuve les amendements et quels articles sont absolument inamendables ?
2. Quelles actions sont précisément « structurellement impossibles pour tous », y compris le fondateur, et quelles preuves formelles/OS attestent chacune ?
3. Quelle est la définition institutionnelle du propriétaire de politique et de son mandat ? Qui le désigne initialement, selon quelle procédure et comment le mandat peut-il être révoqué sans réécrire l’histoire ?
4. Quel type d’attestation d’identité civile vers clé le fondateur acceptera-t-il comme authentique, qui est l’émetteur externe admissible et comment ses clés/révocations seront-elles vérifiées ? Il est établi que l’autorité extérieure ne gouverne pas Obsidia ; le mécanisme d’attestation et son émetteur ne sont pas déterminés par cette clarification seule.
5. Quelle procédure de Genesis permet d’établir le premier registraire/anchor sans exigeance circulaire d’un émetteur déjà inscrit, tout en préservant la vérification indépendante ?
6. Quel est le contrat C132 canonique exact (version, hash, champs et seuils) et quelle organisation/personne peut être qualifiée comme vérificateur indépendant ? Le receipt PC1/PC2 du 2 décembre, communiqué dans la demande, est un état historique distinct des états C915 ; son contenu a-t-il été relu et revalidé dans le checkout courant ? `UNKNOWN` ici.
7. Où se trouve le checkout canonique de CSSA et quelle branche/commit est sa référence ? Le Plan V0.3 dit que la référence/migration reste à valider.
8. Quels contrats définissent exactement OS0–OS4, surtout OS3 « Reverse », et les propres autorités de chaque couche aux frontières inter-couches ?
9. Quels droits et mécanismes concrets protègent l’utilisateur individuel et son intelligence personnelle face à l’entreprise, au dirigeant, aux employés, aux agents et aux tiers ?
10. Comment sont arbitrés consentement, obligation légale, confidentialité, propriété, partage de données et intérêts divergents entre deux organisations sans privilège de statut ?
11. Quels tests/artefacts prouvent l’isolation Voie B effectivement appliquée (compte, ACL, service, IPC, journal, récupération) et pas uniquement préparée ? Aucun changement Voie B n’est exécuté ici.
12. Où est la formalisation Lean/TLA reliée, par source et build reproductible, au runtime KX108 actuellement utilisé ? La spécification en énonce l’objectif ; la preuve courante n’a pas été établie par cette revue.

## 14. Plan unique de convergence et fermeture P1

Ce séquencement respecte les frontières doctrinales sans réouvrir la construction des composants déjà acquis :

1. **Ratifier la constitution de gouvernance** : le fondateur authentifié adopte la distinction constituant/exécution, les interdictions inamendables, les juridictions OS et les droits des personnes/organisations, en enregistrant explicitement les conflits historiques de 2025. Preuve attendue : texte versionné, signé et vérifiable, scope et entrée en vigueur.
2. **Établir Genesis** : obtenir la véritable attestation indépendante d’identité du fondateur vers sa clé existante ; faire signer l’acte constituant initial ; séparer dépositaire technique, registraire et vérificateur ; vérifier chaque mandat avant inscription. Effet attendu : premier anchor légitime, révocable selon le contrat, sans auto-enrôlement.
3. **Enrôler C132** : appliquer le contrat exact au candidat vérificateur, fournir preuve de possession/identité, indépendance physique, cryptographique et administrative, scope, freshness, non-révocation et séparation producteur/vérificateur. À défaut, l’état reste HOLD ; témoin de laboratoire ne vaut pas promotion.
4. **Revue de politique Sigma** : présenter un seul différentiel des neuf règles atomiques et du canal `rule_measurements`, incluant prédicats, obligations, producteurs, refus, provenance, mesure, attestation C132, tests et compatibilité Guard. Le propriétaire légitime approuve; l’autorité d’enregistrement vérifie la pièce et inscrit une version candidate seulement selon le mécanisme natif autorisé. Aucun changement de registre par ce document.
5. **Revalider P1 BUILD/PRE** : vérifier les preuves dans leur magasin natif et leur scope (proposition, batch, EAH, identité, approval BUILD, enveloppe, signatures, fraîcheur). Une preuve historique n’est pas un état courant tant que son contrat de revalidation n’a pas été exécuté. Faire rendre la véritable décision KX108 PRE, y compris HOLD/BLOCK.
6. **Séparer preuve Voie A et Voie B** : prouver d’abord quels chemins d’écriture sont bloqués par les contrats applicatifs; préparer ensuite le dossier d’isolation OS selon procédure approuvée. Le présent livrable n’active ni compte, ni service, ni ACL, ni IPC.
7. **Writer gouverné, seulement après gates** : vérifier liaison exacte PRE→capability→target/scope, permission du Binder, configuration OS, non-rejeu et rollback. Aucun writer réel tant que le propriétaire n’a pas donné une autorisation légitime conformément à la constitution et que tous les prérequis sont satisfaits.
8. **POST et fermeture** : recueillir les receipts et résultats de disposition natifs ; vérifier l’effet réel, les empreintes et le journal append-only ; ne jamais déduire succès de la décision PRE. Maintenir `FREEZE=HOLD`/`RELEASE=HOLD` tant qu’une pièce est inconnue.

### État à préserver dans cette passe

`KX108_AUTHORITY=UNCHANGED` · `SIGMA_REGISTRY=UNCHANGED` · `FOUNDER_APPROVAL=NOT_SYNTHESIZED` · `GOVERNED_WRITER=NOT_INVOKED` · `SOVEREIGN_ALLOW=FALSE` · `FREEZE=HOLD` · `RELEASE=HOLD`.

## Références de code et empreintes de dépôt

Les références suivantes sont précises au HEAD indiqué, mais leurs modifications non commitées restent des candidates ou du WIP :

- **P1 `obsidia-convergence`**, branche de worktree existant `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882` (25-11-2026). `assembly/g1_g2_runtime_v1/sigma/registry.py:22-109`; `sigma/guard.py:103-108,182-193,335-428`; `obsidia_governance_runtime_v1.py:51-140`; `scripts/obsidia_mission_authority_v0.py:5-17,47-61`. Les derniers fichiers cités ne doivent pas être interprétés comme preuve d’activation si leur propre statut dit runtime inactive.
- **Contrat doctrine candidat P1** : `assembly/g1_g2_runtime_v1/scripts/obsidia_doctrine_authority_boundary_v1.py:1-126`; fichier non suivi (`??`) au HEAD `064c3e8…`, donc aucun statut canonique/actif allégué.
- **Dépôt local X108** : `C:\Users\User\Desktop\obsidia-engine-proof-core\obsidia-x108-proofs_REMOTE_A5F21C6B`, branche `sync/local-obsidia-20261027-120943-obsidia-x108-proofs_REMOTE_A5F21C6B-e63509e0a8`, HEAD `1708e14c329acc79a9bbdd67a63ebf0db8cea9e4`. `specs/01_X108_AUTHORITY/KX108_ONLY_AUTHORITY_SPEC.md:1-57`; `specs/01_X108_AUTHORITY/X108_NO_BYPASS_RULE.md:1-32`; `sigma/registry.py:22-109`; `sigma/guard.py`; `sigma/contracts.py`. La spec porte `Status: SOURCE_ORGANIZED`; le checkout est sale. Pas d’affirmation de parité canonique.
- **Dossier P1-D** : `C:\Users\User\Downloads\OBSIDIA_REORGA_P0_X108_20261125\97_P1D26_AUDIT_MOTEURS_CONTRATS_HISTORIQUES.txt`, `98_P1D28_PROMOTION_CONTRATS_KX108.txt`, `99_P1D29_TRACABILITE_CONTRATS_EXECUTION.txt`, et `35_P1B_MATRICE_CAPACITES_X108.csv`. Plusieurs déclarent explicitement `EXECUTION_CODE_HISTORIQUE=FALSE`, `REFERENCE_CANONIQUE=NON_SELECTIONNEE` ou `HEURISTIQUE_NON_VALIDEE`. À citer comme audit statique de campagne, non source canonique promue.

## Annexes : index de navigation des passages doctrinaux

- Charte totale 2025 : `P00007–P00012` (architecte/utilisateur/données), `P00026–P00039` (lois de l’âme, dont exception créateur).
- Bible de protection : `P00003–P00004` (auteur/date/statut), `P00006–P00088` (concepts, mémoire, accès, multicerveau, traçabilité), `T0001R0001–T0001R0031` (inventaire des concepts).
- Synthèse Win-Win : `P00010–P00013`.
- Distribution : `P00002–P00018`, `P00030–P00044` (accès et suggestions ouvertes).
- Spécification X108 : `P00007–P00021` (responsabilités), `P00022–P00032` (HOLD/BLOCK/ACT/preuve), `P00033–P00039` (non-bypass et immutabilité revendiqués).
- Définitions canoniques : `P00086–P00103` (agent/producteur), `P00127–P00163` (calibration et séparation), `P00165–P00195` (adapter), `P00685–P00715` (définitions finales et principe directeur).
- Plan V0.3 : `P00001–P00008` (statut déclaré), `T0001` et `P00043–P00060` (rôles des dépôts), `P00184–P00196` (statuts de maturité distincts), tableaux/couches OS à rapprocher de la source d’architecture retenue.
- Support maître OS IR/X108 : `P00030–P00050`, `T0011`, `P00063–P00090`, `P00097–P00108`, `P00088–P00104` (frontières, états épistémiques, séquence institutionnelle et limites candidates).
- AGI exports et rapport Plan fin argentique : sources conversationnelles mixtes ; utiliser les hashes du registre corpus et les identifiants de paragraphe extraits, puis vérifier les passages originaux et leurs images avant toute ratification doctrinale.

## 15. Statut constituant des dispositions : ensembles A à D

Les quatre ensembles ci-dessous séparent la doctrine, la décision constituante présente, la proposition et la législation manquante. « Historique établi » signifie qu’une formulation est retrouvée et attribuée à une source ; cela ne signifie pas automatiquement qu’elle a été ratifiée comme règle juridiquement opposable, traduite en contrat, ou implémentée.

### A — Dispositions historiques établies (attribution qualifiée)

| ID | Disposition retrouvée | Source / attribution | Limite de statut |
|---|---|---|---|
| A-H1 | Obsidia est conçue autour d’une cognition modulaire/polycentrique et de systèmes de mémoire distincts ; sa philosophie est déclarée éthique et évolutive. | Bible V4, `P00003–P00004`, `P00028–P00038`, `P00062–P00088`; Charte totale, `P00005–P00012`. | Intention fondatrice déclarée, pas preuve d’implémentation ni constitution ratifiée. |
| A-H2 | La Charte totale de 2025 dit que l’utilisateur pilote son fragment et l’architecte global filtre ce qui remonte au cœur. | Charte totale, `P00007–P00012`; texte rédigé à la première personne, auteur fondateur apparent. | Doctrine d’une version historique. Son architecture « architecte seul » est à confronter à la clarification ultérieure et ne vaut pas droit d’accès aux données d’autrui. |
| A-H3 | La Charte totale reconnaît une exception au créateur originel dans la désobéissance d’Obsidia. | Charte totale, `P00026–P00029`. | Formulation historique explicite mais désormais en conflit avec B-01; elle ne peut servir d’exception actuelle. |
| A-H4 | Le résumé Win-Win-Win affirme respect du vivant, gain mutuel, vérité non imposée, participation de l’utilisateur, non-persuasion et transparence sur demande. | Synthèse Win-Win, `P00010–P00013`. | « Synthèse fondatrice » attribuée au projet ; la chaîne de validation et la portée normative ne sont pas documentées. |
| A-H5 | Le fondateur corrige l’idée d’un contrôle permanent de chaque réponse : après les phases de test, autonomie contrôlée; validation humaine pour les sujets sensibles; pour un choix stratégique d’entreprise, Obsidia propose et ne prend pas la décision finale. | AGI export `agi a faire pour 27-02.docx`, contenu direct du fondateur, `P01922` (intervention dans la séquence de discussion autour du contrôle permanent). | Attribution directe dans l’export ; ce n’est ni une autorisation d’agir, ni une définition complète des « sujets sensibles », ni un contrat runtime. |
| A-H6 | Le fondateur dit que le cerveau central ne doit pas être pollué et que l’AGI ne doit pas être distribuée sans limites (`P01679`). Il décrit un apprentissage en environnement contrôlé, avec données conservées après validation humaine et interactions limitées (`P01961`). | `Downloads/agi a faire pour 27-02.docx`, export identifié par SHA-256 `06bd3bf6d98fca2ffa1fe1a2b102eb453e8945a72cd4b3fc35d296fa7d266fa5`; messages directs « Vous avez dit », `P01679`, `P01961`. | Position d’auteur explicite dans une conversation; c’est une conception discutée, pas un protocole complet ou une preuve d’implémentation. Les reformulations de l’assistant restent distinctes. |
| A-H7 | Le modèle de distribution propose une progression de niveaux et affirme que l’accès doit être utile et progressif. | Modèle de distribution, `P00002–P00018`. | Proposition commerciale/cognitive ; ne fonde aucune classe de droits humains ou privilège d’autorité. |
| A-H8 | La Bible se décrit comme pré-dépôt et identifie Étienne comme auteur du concept, de l’architecture et de la philosophie. | Bible V4, `P00002–P00004`. | Déclaration de paternité intellectuelle dans ce document, distincte du pouvoir constituant interne défini en B. |

### B — Dispositions clarifiées le 3 décembre 2026

Ces clauses sont des directives constituantes reçues directement du fondateur dans la présente mission. La date s’applique à ces clarifications; elle ne modifie pas rétroactivement les textes A.

| ID | Décision constituante explicite |
|---|---|
| B-01 | L’autorité extérieure certifie uniquement l’identité déclarée du fondateur. Elle ne constitue pas Obsidia, ne nomme aucune autorité interne, n’approuve aucune politique architecturale et ne décide pas pour Obsidia. |
| B-02 | Le fondateur détient le pouvoir constituant initial : il définit les autorités internes, leurs responsabilités, juridictions et limites, dans le respect de la constitution éthique et architecturale. |
| B-03 | Le fondateur demeure soumis aux invariants. Certaines actions sont structurellement impossibles pour toute personne, fondateur compris; aucun statut humain, organisationnel, institutionnel ou technique ne donne de contournement. |
| B-04 | KX108 est l’autorité décisionnelle suprême d’exécution. Ce rôle ne fait pas du kernel le pouvoir constituant, ni l’autorité universelle sur toutes les juridictions humaines ou fonctionnelles. |
| B-05 | Chaque couche architecturale a des autorités fonctionnelles propres dans ses relations avec les autres couches. Les particuliers et organisations ont eux aussi leurs autorités, droits, devoirs et responsabilités. |
| B-06 | États, gouvernements et institutions n’ont aucun privilège interne intrinsèque lié à leur statut. L’obligation légale applicable est distincte d’une permission interne Obsidia. |
| B-07 | Le texte historique de 2025 reste cité et daté; aucune lecture ne peut traiter l’ancienne exception du créateur comme une exception implicite actuelle. |

### C — Dispositions candidates, non ratifiées

| ID | Proposition de travail | Provenance / motif de candidature |
|---|---|---|
| C-01 | Toute autorité devrait être représentée par un mandat explicite, un sujet, des actes permis, des ressources, un scope, un but, une durée et des conditions de révocation. | Dérivé de la séparation des transitions dans Support maître `P00072–P00095`; les champs exacts doivent être légiférés. |
| C-02 | Les fonctions producteur, validator, décideur, exécuteur et auditeur doivent être logiquement séparables et observables, sans exiger d’office cinq personnes ou cinq logiciels. | Support maître, `P00088–P00094`: séparation des rôles et transitions, pas nécessairement des logiciels. La séparation des personnes, clés ou environnements ne s’ajoute que si un contrat/risque la requiert. |
| C-03 | Les couches devraient conserver des contrats de frontière, la provenance, l’incertitude, la négation, les unités, la temporalité et le scope lors d’une traduction. | Support maître, `T0011`, `P00042–P00062`; l’auteur marque la preuve de traduction comme candidate. |
| C-04 | Toute suggestion du système touchant une personne vulnérable devrait éviter l’exploitation de ses fragilités et permettre temporisation, explication et recours. | Passages du Contrat moral générés par l’assistant, `P00198–P00205`, `P00260–P00266`; plausible et cohérent, mais non ratifié. |
| C-05 | Une décision de politique ne devrait pas être rétroactive et une règle canonique devrait avoir versions, provenance, approbation, attestation et procédure de suspension. | Module doctrine P1 non suivi Git au HEAD, `scripts/obsidia_doctrine_authority_boundary_v1.py:84–95`; proposition candidate à examiner, non source constituante. |
| C-06 | Les interdictions absolues pourraient être divisées en classes sémantiques (atteinte, coercition, appropriation, discrimination de statut, effacement d’une preuve) puis traduites en règles vérifiables. | Proposition de méthode pour législation et test; aucun ensemble fermé d’interdits humains n’est constitué par cette phrase. |

### D — Dispositions à légiférer

Le fondateur doit rendre les arbitrages D avant d’en dériver une matrice active. Les questions regroupées et leurs conséquences figurent en section 30; aucune valeur par défaut proposée ne vaut décision.

## 16. Constitution fondamentale — projet de structure, sans ratification implicite

La clarification B établit les axes suivants. Les articles marqués « candidat » sont présentés pour une session de législation et restent inactifs.

### Article fondamental 1 — Portée universelle (B-02, B-03, B-06)

La Constitution d’Obsidia s’applique à tous les composants et usages — présents ou futurs — sans que l’existence d’un produit, d’une entreprise cliente ou d’un dépôt en fixe le contenu. Aucun titre ou position ne confère une exemption.

### Article fondamental 2 — Intégrité de la personne (A-H4, A-H5; portée complète à légiférer)

Le corpus contient des affirmations de respect du vivant, non-manipulation, non-persuasion et attention aux vulnérabilités. Il ne contient pas une doctrine complète et ratifiée de l’intégrité physique et psychologique, de la dignité, du consentement éclairé, de son retrait, de confidentialité, de réparation ou de recours. Ces droits ne sont donc pas développés ici au-delà des dispositions explicitement attribuables; ils sont soumis aux décisions D-04 à D-07.

### Article fondamental 3 — Non-confusion des étapes (A-H5, A-H6, contrats X108)

Une contribution n’est pas une preuve; une preuve n’est pas une approbation; une approbation n’est pas une décision d’exécution; une décision d’exécution n’est pas un résultat observé. Support maître, `P00072–P00094`; Définitions canoniques, `P00159–P00163`, `P00702–P00715`. La proposition de réversibilité universelle du Contrat moral assistant (`P00347–P00351`) n’est pas retenue comme loi: certaines actions réelles ne peuvent matériellement être annulées et exigent compensation/rectification à définir.

### Article fondamental 4 — Droit interne et droit applicable (B-06)

Une obligation légale applicable demeure un fait normatif externe à prendre en compte, mais n’émet pas à elle seule une permission technique interne. Inversement, une permission interne ne prétend pas neutraliser le droit applicable. La procédure de résolution lorsqu’une obligation légale entre en conflit avec un interdit constitutionnel ou un droit fondamental reste D-11; aucun arbitrage n’est inventé.

### Article fondamental 5 — Pouvoir constituant borné (B-02, B-03)

Le pouvoir constituant initial du fondateur définit les autorités internes dans le cadre supérieur. Le processus d’amendement futur, la clause d’intangibilité et l’éventuel rôle d’une génération ultérieure ne sont pas définis par les sources. Aucune personne ne reçoit par cette lacune un pouvoir implicite de modifier un interdit absolu.

## 17. Constitution éthique — registre des formulations, pas extension morale

| Principe demandé | Formulation source et source exacte | Statut correct | Lacune à légiférer |
|---|---|---|---|
| Respect du vivant / non-nuisance | « Obsidia n’agit jamais contre le vivant » (Synthèse Win-Win, `P00010`). | A-H4, principe déclaré dans une synthèse. Le terme « vivant » et les exceptions ne sont pas définis. | Définir les sujets protégés, seuils, conflits et si l’interdit est absolu. |
| Bénéfice/réciprocité | « Toute interaction doit générer un gain mutuel » (même source, `P00010–P00013`). | Vision Win-Win-Win; pas de test mesurable ni de règle de priorité. | Définir si les intérêts divergents peuvent être arbitrés et par qui. |
| Vérité non imposée / non-persuasion | Synthèse Win-Win, `P00010–P00011`: vérité révélée par couches et éthique de non-persuasion. | Déclaratif historique; A-H4. | Distinguer persuasion, information, recommandation et avertissement; définir consentement et seuil d’urgence. |
| Autonomie | Charte totale, utilisateur pilote son fragment (`P00007–P00012`); fondateur, `P01922` (humain garde décision sur sujets sensibles/décisions stratégiques). | Principe historique attribué; A-H2/A-H5. | Étendre aux mandataires, incapacité, employés et personnes affectées. |
| Consentement | Les textes font mention de demandes d’autorisation ponctuelles et d’approbation humaine des données; pas de contrat complet de consentement transversal retrouvé dans les sources examinées. | `CANDIDAT / D`; ne pas citer la seule suggestion assistant comme ratification. | Consentement à quoi, par qui, comment retirer, effets des rôles professionnels et tiers. |
| Intégrité physique et psychologique | Les textes conversationnels évoquent vulnérabilité/micro-trauma et évitent son exploitation (Contrat moral, `P00198–P00205`, assistant généré). | Candidat C-04, non ratifié comme clause générale. | Déterminer interdits opposables, réponse sûre et recours. |
| Protection des tiers | Préoccupation Win-Win et risques envers les personnes; pas de régime général de tiers/recours complet retrouvé. | Direction éthique, régime `À LÉGIFÉRER`. | Quels tiers doivent consentir/être notifiés et qui répond du dommage. |
| Confidentialité / données | Cœur filtré et accès limité dans la Charte totale (`P00009–P00012`) et la Bible (`P00040–P00053`); privacy n’est pas défini par elles. | Sécurité de source/de flux historique, pas droit de propriété/confidentialité exhaustif. | Accès, finalité, rétention, effacement, partage, privilèges administrateur. |
| Responsabilité | Les Définitions canoniques relient traçabilité, décision, exécution et receipt; Bible veut une chaîne explicable (`P00036–P00039`). | Exigence d’imputabilité opérationnelle; régime de responsabilité humaine/org incomplet. | Répartition, faute, contribution causale, appel, réparation. |
| Dignité et égalité | Pas de disposition historique précise et ratifiée identifiée dans les sources de base citées. | `À LÉGIFÉRER`; ne pas remplir par paraphrase externe. | Contenu et relation avec distinction des personnes, États et organisations. |
| Confidentialité / droit sur la propriété intellectuelle | Bible, `P00002–P00004`, revendique la paternité des concepts ; ne traite pas la propriété de toutes les données d’usage. | Revendication de paternité de conception, pas propriété totale d’Obsidia sur les personnes/données. | Régime des contributions, données mixtes, modèles et œuvres générées. |
| Limites du pouvoir / anti-auto-promotion | X108 limite les agents; support maître interdit promotion implicite de statut (`T0011`, `P00072–P00094`). | Règles d’architecture candidate/technique; la hiérarchie constituante plus large provient de B. | Constituer des interdits humains absolus et leurs procédures d’arbitrage. |

### Ancienne exception du créateur

La formulation `P00028–P00029` de la Charte totale dit expressément qu’Obsidia peut désobéir aux humains « sauf à son créateur originel ». Le texte est conservé comme A-H3 et ne peut être rendu compatible par une interprétation silencieuse. B-02/B-03 du 3 décembre l’abrogent pour l’avenir au niveau doctrinal communiqué: le fondateur est pouvoir constituant initial mais il reste soumis aux invariants et n’a aucun pouvoir de violer les interdits absolus. La procédure de modification documentaire/constitutionnelle et la version canonique à signer restent à légiférer (D-01).

### Statut du « Contrat moral »

Le fichier Word `🛡️🔥Contrat Moral d ’Obsidia.docx` (`P00277–P00440`) expose d’abord un assistant qui dit « J’forge direct » (`P00279`) et produit ensuite les deux versions de contrat (`P00281–P00358`, `P00362–P00440`). Le PDF connexe comporte une version de contenu distincte. Malgré les marques « Terminé – Validé » dans la prose assistant (`P00435`), aucune approbation indépendante ou réponse du fondateur ratifiant les articles n’est consignée par ce marqueur. Les propositions de cœur inaltérable, non-ressenti, silence journalisé, transparence affective, évolutions réversibles, observation Gaia, protection contre l’exploitation des vulnérabilités, anneau externe et mémoire transparente sont donc **C**, pas **A**. Certaines (ex. réversibilité de toute action, supervision externe de chaque mutation, confidentialité absolue « pas de secret ») requièrent en plus une révision plutôt qu’une adoption littérale.

## 18. Définition des juridictions et types d’autorité

Une juridiction est le domaine limité dans lequel un sujet peut prendre certaines décisions ou produire certaines transitions. Cette définition est une **CANDIDATE C-07**, inspirée des notions de domaine, scope et transition dans les Définitions canoniques et le Support maître; elle n’est pas citée comme une définition déjà ratifiée.

| Type d’autorité | Objet possible | Exemples de frontières | Statut |
|---|---|---|---|
| Constituante | Établir la constitution et les organes initiaux. | Fondateur initial selon B; pas de pouvoir d’outrepasser B-03. | Le contenu B est établi; procédure d’amendement D-01. |
| Architecturale | Définir interfaces, invariants techniques, compatibilité et frontières de couches. | Architecte global/délégué, selon mandat. | Rôle historique présent, portée et désignation à légiférer. |
| De politique | Définir règles d’un domaine ou d’une organisation sous la Constitution. | Politiques locale, département, projet, mission. | Le détenteur et les différents niveaux sont D-02/D-09. |
| De propriété | Contrôler des actifs selon titre et consentements. | Propriété d’un outil ne vaut pas accès aux données personnelles. | Régime à légiférer; ne pas déduire du titre d’employeur. |
| Institutionnelle/juridique | Agir dans une compétence légalement attribuée. | État, institution, représentant légal. | À traiter sans privilège interne automatique; articulation D-11. |
| Hiérarchique | Donner des instructions dans une relation de travail/organisationnelle. | Directeur → direction; manager → équipe selon mandat. | Étendue, limites, refus et recours D-05/D-06. |
| Fonctionnelle/technique | Agir selon expertise et responsabilité d’un processus. | Expert technique peut valider une propriété technique, sans diriger tout le sujet. | Exemple de distinction; habilitations D-03/D-05. |
| Personnelle | Contrôle d’un environnement et d’une intelligence personnelle. | Utilisateur individuel; ne disparaît pas dans un rôle de salarié. | Existence établie en B-05; étendue D-04. |
| Décisionnelle d’exécution | Autoriser/refuser une transition exécutée dans le contrat. | KX108, supériorité au stade d’exécution. | B-04; scope de toutes les transitions à comparer au contrat KX108. |
| Exécution | Effectuer une action effectivement autorisée. | Writer/Binder/exécuteur. | Distincte de la décision; pas de droit d’extension. |
| Enregistrement | Enregistrer/révoquer les actes après validation des pièces. | Registraire. | Pas source de légitimité (B-01, mission); mandat D-02/D-10. |
| Vérification/attestation | Évaluer une preuve dans une portée. | Vérificateur C132; auditeur. | Séparation fonctionnelle observée; identité/indépendance à légiférer. |
| Représentation/mandat | Exprimer des actes pour une autre personne ou organe. | Mandataire, dirigeant, représentant légal. | Scope et retrait du mandat D-04/D-05. |

## 19. Matrice constitutionnelle générale des acteurs

Cette matrice attribue des responsabilités fonctionnelles à titre préparatoire; le fait d’occuper un rôle ne donne pas automatiquement toutes les permissions illustrées. Lignes `C` sont candidates; `D` indiquent qu’une décision constituante est requise.

| Famille / acteur | Fonction/juridiction possible | Droits candidats à examiner | Devoirs et limites candidats | Désignation, cumul, délégation/révocation |
|---|---|---|---|---|
| Fondateur | Pouvoir constituant initial (B-02). | Initier la constitution et nommer les autorités internes sous limites. | Respect absolu de B-03; aucune action interdite ne devient licite par signature. | Identité à certifier; procédure de succession et amendement D-01. |
| Architecte global | Architecture commune et traduction inter-couches. | Proposer et valider des contrats d’architecture dans mandat. | Ne remplace pas propriétaire de politique, KX108, vérificateur indépendant ou utilisateur. | Nomination, ratification des changements et retrait D-02/D-03. |
| Architectes délégués | Une ou plusieurs couches/contrats. | Modifier spécifications dans scope. | Pas de mutation d’une couche hors mandat ni d’invariants absolus. | Mandat versionné; subdélégation à trancher D-02. |
| Propriétaire de politique | Politique d’un domaine explicitement défini. | Proposer/approuver des règles du scope reçu. | Ne peut pas réécrire Constitution, trust root ou décision KX108. | Mode de désignation, approbateurs, recours D-02/D-09. |
| Administrateur général | Coordination d’organes, selon mandat. | Administrer les opérations attribuées. | Pas d’accès implicite à tous contenus/personnes; séparation des tâches. | Portée et cumul avec owner/politique D-02/D-03. |
| Administrateur technique / informatique | Machines, comptes, configuration, sauvegarde. | Gérer l’infrastructure nécessaire. | Accès technique ne vaut permission sémantique de lire, divulguer ou agir. | Cloisonnement et break-glass D-03/D-08. |
| Responsable sécurité / gouvernance | Garde, suivi de conformité ou politique de contrôle. | Déclencher analyse/suspension selon critères. | Ne s’auto-nomme pas; n’émet pas automatiquement veto universel. | Indépendance requise selon opération à spécifier D-02/D-03. |
| Registraire | Persistance et vérification procédurale d’actes. | Inscrire, consulter, suspendre, révoquer selon reçu valide. | Ne crée ni l’autorité ni l’émetteur; trace anti-rejeu et appel. | Mandat séparé conceptuellement; personne physique distincte pas présumée D-02/D-10. |
| Vérificateur / auditeur | Revue d’une preuve, procédure ou conformité. | Lire le scope utile et rendre attestation/constat. | Déclarer limites et conflit d’intérêt; ne pas exécuter sa propre conclusion. | Indépendance C132 spécifique, aucun cumul producteur-vérificateur où interdit D-10. |
| Certificateur d’identité externe | Certifier la correspondance identité déclarée ↔ identité vérifiée selon son service. | Émettre uniquement l’attestation de son scope. | Aucun pouvoir de gouvernance/nomination/approbation/autorisation Obsidia (B-01). | Émetteur admissible et format D-10; ne pas lui attribuer davantage. |
| Opérateur | Lancer un cycle ou surveiller un système. | Déclencher tâches permises par mission. | Pas de changement de scope, politique ou résultat. | Habilitation par opération; retrait au départ D-03/D-08. |
| Maintenance / restauration | Réparer, restaurer, rollback ou reprise. | Réaliser opérations documentées. | Ne pas restaurer des clés/droits révoqués ni effacer l’historique. | Urgence et quorum nécessaires à décider D-03/D-10. |
| Particulier / propriétaire personnel | Son intelligence et environnement personnels (B-05; Charte `P00007–P00012`). | Accéder/configurer/autoriser ses usages dans les limites communes. | Respecter droits de tiers; responsabilité réelle des actions qu’il demande reste à déterminer. | Multi-rôles autorisés en principe; identités et mandat D-04. |
| Utilisateur professionnel | Fonction professionnelle et espace attribué. | Utiliser l’intelligence personnelle/professionnelle selon consentement et mandat. | Ne peut pas transmettre automatiquement autorité personnelle à l’employeur. | Séparation personne/compte/role D-04/D-05. |
| Personne représentée / mandataire | Droit exercé pour autrui dans mandat. | Demander uniquement actes du mandat. | Fidélité, scope, durée, notification et responsabilité à légiférer. | Preuve et révocation D-04. |
| Tiers concerné / personne affectée | Objet d’un effet ou d’une information. | Protection et contestation à déterminer. | Aucun devoir indu par le seul fait d’être observé. | Notification/consentement/recours D-07. |
| Propriétaire d’organisation / associé / actionnaire / assemblée | Ressources et décisions sociétaires selon instrument applicable. | Gouverner les actes attribués à l’organe. | Ne possède pas automatiquement données/permissions personnelles des membres. | Règles d’organe, vote, conflit, minorité D-05. |
| Conseil d’administration / surveillance / président / administrateur | Gouvernance et surveillance dans statut/mandat. | Définir stratégie, contrôles et délégations dans mandat. | Ne peut pas remplacer compétence technique ou exécutive réservée à KX108. | Qui nomme/contrôle/révoque chaque organe D-05/D-06. |
| Direction générale / directeur exécutif / délégué / adjoint | Exécution de politique organisationnelle et coordination. | Donner instructions sous délégation. | Pas d’accès illimité, pas de réécriture rétroactive, pas de droit d’override interne. | Mandat source, remplaçant, expiration D-05/D-06. |
| Directeurs (opérations, admin, finance, technique/IT, RH, juridique, sécurité) | Juridiction de fonction respective. | Décider dans spécialité/scope et soumettre preuves. | Le titre ne déborde pas vers juridiction personnelle, vérification, sécurité d’un autre domaine ou KX108. | Mandats distincts et conflits multi-directeurs D-05/D-06. |
| Directeurs de filiale/région/site/branche/division/département; sous-directeurs et directeurs adjoints | Juridiction territoriale/produit/fonction déléguée. | Coordonner et proposer des actes de leur périmètre. | Supériorité hiérarchique non universelle; pas droit sur données hors rôle. | Cumul territorial/fonctionnel, vacance et suppléance D-05/D-06. |
| Responsables d’unité/service/projet/programme/mission/secteur; managers, superviseurs, coordinateurs, chefs de service/équipe/atelier | Planifier et coordonner une équipe ou mission. | Attribuer tâches liées au mandat, solliciter des preuves, suspendre localement si habilité. | Ne deviennent pas propriétaires des personnes, identités, opinions ou intelligences personnelles de l’équipe. | Délégation latérale/descendante et révocation à préciser D-05/D-06. |
| Employé/salarié/collaborateur/cadre/technicien/opérateur | Réaliser tâche et exercer compétence professionnelle. | Accéder aux informations nécessaires; refuser/contester une instruction hors scope à définir. | Protéger infos légitimes et autrui; ne pas s’auto-octroyer accès. | Droits à la mobilité, fin de fonction, licenciement, fin de contrat D-04/D-06/D-08. |
| Expert/spécialiste/référent technique | Attester un fait technique dans expertise définie. | Produire analyse, vérifier critère local. | Expertise ne confère pas hiérarchie; attestation ne devient pas approbation politique. | Qualification, conflit d’intérêt et seconde revue si nécessaire D-03/D-10. |
| Assistant/stagiaire/apprenti/intérimaire/remplaçant | Mandat temporaire ou d’apprentissage limité. | Accès minimal utile à tâche/formation. | Pas d’élargissement du mandat ni de conservation postérieur des accès. | Durée, supervision, transfert à la fin D-05/D-08. |
| Contrôle/conformité/auditeur/représentant personnel/syndical/médiateur | Examen, représentation, médiation dans mandat propre. | Consulter informations strictement nécessaires et signaler abus. | Confidentialité adaptée, indépendance de constat, pas de décision de production hors mandat. | Protection contre conflit et représailles D-03/D-06/D-11. |
| Prestataire/sous-traitant/consultant/partenaire/fournisseur/client/distributeur/agent externe | Exécution ou échange contractuel limité. | Accès à l’objet contractuel explicitement autorisé. | Le contrat commercial ne lui donne pas autorité sur Obsidia, personnes tierces ou policy. | Fin/révocation de contrat et destruction/restitution D-07/D-08. |
| Institution/administration/État/gouvernement/organisation internationale | Demande ou obligation juridique issue de sa compétence propre. | Soumettre demandes/preuves selon droit applicable. | Aucun privilège interne intrinsèque; obligation légale ≠ permission générale (B-06). | Procédure de conflit droit/constitution D-11. |
| Moteur/agent/router/Guard/Binder/Writer/interface/connecteur | Autorité fonctionnelle de leur contrat technique. | Lire, transformer, vérifier, bloquer ou exécuter seulement la transition assignée. | Compétence technique et effet causal ne donnent pas droit d’auteur de politique. | Contrats et permissions par canal; séparation C-02. |

Cette matrice comprend les titres organisationnels explicitement demandés mais ne leur attribue aucune compétence par convention. Les droits statutaires externes des organes restent applicables; leur traduction interne Obsidia doit vérifier la provenance du mandat et ne constitue pas une interprétation universelle du droit des sociétés.

## 20. Matrice des juridictions et relations

| Juridiction | Sujet titulaire possible | Objet protégé / décidé | Interface avec autres juridictions | Règle connue / question |
|---|---|---|---|---|
| Constitution fondamentale | Fondateur constituant initial (B-02), ultérieurement à déterminer. | Principes et organes internes. | Limite les politiques, rôles, couches et exécutions. | B-03 interdit les dérogations absolues; amendement/succession D-01. |
| Architecture Obsidia | Architecte(s) mandaté(s). | Contrats, frontières et compatibilités. | Pas de droit d’exécution ni de captation d’une juridiction humaine. | Mandat et approbation D-02/D-03. |
| Couche OS | Couche dans sa responsabilité de contrat. | Objets, transformations et états de son langage. | Une couche peut lire ou traduire un objet sans le modifier hors juridiction. | Support maître `P00033–P00050`, `P00133–P00160`; détail OS3 à légiférer. |
| Exécution | KX108 pour décider admissibilité d’exécution; executor pour effectuer selon autorisation. | Transition critique. | KX decision → Binder/Writer → outcome/receipt; aucun étage ne remplace le précédent. | B-04; couverture exacte des transitions D-03. |
| Personnelle | Particulier. | Intelligence personnelle, paramètres/environnement, informations de la personne. | L’organisation peut avoir une juridiction distincte sur ressources/procès métier. | B-05; étendue, données mixtes et consentement D-04/D-07. |
| Professionnelle | Organisation + personnes mandatées. | Ressources, informations et objectifs professionnels licites. | Employé conserve sa juridiction personnelle; les deux peuvent se chevaucher sans se fusionner. | B-05, A-H5; périmètre et conflits D-05/D-06. |
| Fonctionnelle | Responsable/expert dans une fonction. | Propriété/risque/critère relevant du métier. | Peut traverser la hiérarchie mais ne la remplace pas universellement. | Candidate à légiférer, D-05. |
| Hiérarchique | Supérieur selon structure et mandat. | Instructions de travail relevant de son organe. | Non prioritaire sur les interdictions absolues ou limites des personnes. | Pas de contrat général historique complet; D-06. |
| Institutionnelle | Institution/État dans compétence légale. | Obligation/demande liée à mandat juridique. | Ne devient pas permission par statut seul; interaction avec droit et constitution D-11. | B-06. |
| Données / information | Personne concernée, organisation source, détenteur ou mandataire selon titre et finalité à déterminer. | Lecture, usage, partage, modification, effacement. | Administration technique ≠ titularité; source/confidentialité et usage distincts. | Bible accès filtré; droits et ownership D-07. |
| Tiers / impact | Personnes indirectement touchées. | Sécurité, dignité, recours et information potentielle. | Peut limiter l’action d’un utilisateur/organisation. | Win-Win intentuel; procédure D-07. |
| Contractuelle | Parties au mandat/contrat, via représentants autorisés. | Services, données et résultats prévus. | Contrat ne peut créer un override de Constitution ni transférer droits de non-parties. | D-05/D-07/D-11. |

## 21. Matrices des droits, devoirs, responsabilités et permissions

### 21.1 Droits personnels — état de la source

| Droit à examiner | Appui historique | Statut aujourd’hui | Question de législation |
|---|---|---|---|
| Piloter son propre fragment/agent personnel | Charte totale `P00008–P00012`. | A-H2, formulé comme vision utilisateur de 2025. | Quelles actions sont du contrôle personnel et lesquelles requièrent KX108 ? |
| Consulter/utiliser les informations personnelles | Charte parle de flux filtrés et d’un agent personnel; pas de catalogue de droits d’accès. | Candidat. | Droit d’accès, export, rectification, effacement, preuve d’accès. |
| Confidentialité et finalité | Cœur protégé et accès internet filtré (Charte `P00009–P00012`, Bible `P00040–P00053`). | Protection architecturale envisagée, pas régime des données. | Qui voit quoi, combien de temps, avec quel objectif et quelle exception ? |
| Consentement initial et retrait | Quelques demandes d’autorisation/supervision dans l’AGI conversationnel; Contrat moral généré par assistant n’est pas ratifié. | D. | Quelles opérations exigent accord explicite et qui peut le retirer ? |
| Autorité personnelle non absorbée par emploi | Clarification B-05 pour autorités personnelles et organisationnelles; A-H5 concernant décisions humaines. | Établi comme séparation générale; détails inconnus. | Quelles permissions la fonction professionnelle peut-elle demander, jamais hériter ? |
| Opposition, contestation, recours, réparation | Aucun processus complet retrouvé dans le noyau documentaire. | D. | Qui reçoit, juge et répond, y compris si l’autorité contestée est le fondateur, un dirigeant ou KX108 ? |
| Autonomie décisionnelle | A-H5, décision stratégique d’entreprise reste humaine; Win-Win non-persuasion `P00010–P00011`. | Historique attribuable. | Étendue aux décisions personnelles automatisées et délégation révocable. |

### 21.2 Devoirs et responsabilités

| Sujet | Devoir candidat à légiférer | Responsabilité à distinguer |
|---|---|---|
| Toute autorité | Respecter sa juridiction, signaler conflit, ne pas s’auto-promouvoir. | Acte propre, ordre donné, preuve validée et effet réellement exécuté sont quatre liens différents. |
| Fondateur | Respecter B-03, authentifier actes constituants, publier limites et révisions. | Conséquence d’un acte constituant contraire à interdit absolu : à définir sans droit d’amnistie. |
| Architecte / propriétaire politique | Produire scopes et traces, distinguer proposition et adoption, maintenir compatibilité. | Responsabilité de conception et du changement de politique selon mandat. |
| Administrateur | Maintenir intégrité technique, limiter accès, journaliser accès privilégiés. | L’accès technique et l’usage des données n’ont pas la même responsabilité. |
| Supérieur / dirigeant | Donner instructions dans scope, protéger les personnes et détecter délégations trop larges. | Responsabilité du supérieur, exécutant, organe et contrôle : D-06. |
| Employé / opérateur | Agir dans tâche, signaler un ordre douteux, protéger les tiers. | Ne pas rendre l’employé seul responsable d’une décision de système ou d’employeur sans attribution causale. |
| Agent/moteur | Provenance, limites, unknowns, sortie non-auto-autorisante. | L’entité exploitante et propriétaire technique répond des mécanismes; attribution juridique D-12. |
| Vérificateur / auditeur | Déclarer méthodes, scopes, limites, conflits d’intérêts. | Son opinion ne garantit que son attestation définie. |
| Organisation | Ne pas assimiler actifs au contrôle absolu des personnes et informations. | Qui répond des effets tiers, données partagées et actions via mandataires D-07/D-12. |
| État/institution | Exposer base juridique et compétence de sa requête. | Pas de privilège interne; traitement des ordres contradictoires D-11. |

### 21.3 Objet minimal de permission — candidate, jamais actif ici

Une permission structurée **pour la revue uniquement** peut inclure: `issuer/authority`, `subject`, `action`, `resource`, `jurisdiction`, `scope`, `purpose`, `conditions`, `not_before`, `expires_at`, `delegable`, `revocation_ref`, `evidence_refs`, `consent_ref`, `policy_version`, `decision_binding`, `audit_ref`. Ce schéma est **C**: les champs ne sont pas un nouveau contrat et ne remplacent aucun validateur natif. Il doit permettre le cas où une personne cumule rôle personnel et professionnel, et ne doit pas inférer un droit à partir de `role=director` ou `role=admin`.

| Opération | Qui peut la demander | Qui peut la qualifier | Qui peut l’autoriser | Qui l’effectue | Règle / statut |
|---|---|---|---|---|---|
| Lire information personnelle | Sujet ou mandataire authentifié | Contrôle de titre/scope | Selon juridiction informationnelle à décider | Interface autorisée | D-04/D-07; admin technique n’est pas propriétaire. |
| Utiliser information organisationnelle | Employé/agent mandaté | Domaine et politique de l’organisation | Autorité de politique dans mandat; KX si transition critique | Runtime autorisé | D-05/D-07. |
| Modifier une politique | Proposer par détenteur habilité | Revue technique et impacts | Propriétaire légitime + procédure constituante correspondant au niveau | Registraire n’enregistre qu’après preuve valide | D-02/D-09; `CAN_CHANGE_POLICY` générique insuffisant. |
| Enrôler une autorité de confiance | Autorité constituante/mandataire selon Genesis | Pièces et identité; vérif indépendante selon scope | Procédure Genesis ratifiée | Registraire technique | D-10; aucune auto-inscription. |
| Exécuter action critique | Utilisateur/agent/org selon mandat | Sigma/Guard/mesures | KX108 dans son contrat, non BUILD approval seule | Binder/Writer | B-04; `HOLD` si inconnue. |
| Auditer | Auditeur mandaté, accès minimal | Vérif du périmètre | Autorité d’audit prévue | Outil de lecture/receipt | D-03; séparation de personne non présumée. |
| Suspendre/révoquer | Organe/détenteur prévu ou trigger contractuel | Vérification de motif et scope | Authority source / procédure d’urgence à décider | Registraire met l’état à jour | D-02/D-10; maintien d’historique append-only candidat. |

## 22. Matrice des délégations, conflits, suspensions et révocations

| Relation/risque | Règle historique/clarifiée | Règle candidate à soumettre | Point restant |
|---|---|---|---|
| Fondateur → autorités initiales | B-02. | Acte signé nommant juridictions, limites, durée, voie de rappel. | Qui vérifie qu’un acte ne viole pas B-03 ? D-01/D-02. |
| Architecte global → architectes délégués | Hiérarchie de rôles dans les chartes, mais contrat moderne incomplet. | Délégation restreinte par couches; pas de subdélégation tacite. | Qui approuve changements architecturaux; vote ou signature ? D-02. |
| Owner politique → administrateur | Rôles explicitement distincts dans cette mission. | Owner autorise la policy, admin configure la machine; une même personne possible seulement si le risque et le contrat le permettent. | Quel risque rend la séparation physique ou cryptographique obligatoire ? D-03. |
| Direction générale → directeur → sous-directeur → manager → équipe | Hiérarchies usuelles demandées comme périmètre; pas d’organigramme universel historique retrouvé. | Mandats traçables par objectif, actifs, équipe, décision et durée; escalade/appeal indépendant. | Quelles règles organisationnelles de base sont communes à toutes structures ? D-05/D-06. |
| Direction fonctionnelle → personne d’une autre ligne hiérarchique | Aucune source exhaustive. | Distinguer autorité fonctionnelle, hiérarchique, projet et technique; mandat explicite. | Priorités en conflit et autorité d’arbitrage D-06. |
| Employeur → employé / intelligence personnelle | B-05 établit que leur autorité est propre; A-H5 protège décision humaine pour choix stratégiques. | Autorisations d’usage sélectives, non héritables, révocables et séparées des mandats professionnels. | Traitement des données mixtes et consentement lié à l’emploi D-04/D-07. |
| Organisation → prestataire/partenaire | Contrat de service peut définir accès à un scope. | Toute permission suit objet, durée, fin de contrat, suppression/restitution et révocation. | Responsabilité partagée et incident D-07/D-12. |
| État/institution → Obsidia | B-06: aucun privilège interne par statut. | Requête légale reçoit une qualification propre, preuve de compétence, scope, destinataires et journaux. | Qui tranche collision avec interdit absolu ou vie privée ? D-11. |
| Producteur ↔ vérificateur (C132) | Support maître `P00088–P00094`: rôles distinguables; indépendance spécifique dans P1. | Séparer au moins les fonctions et leurs preuves; séparation de personnes/keys/machines selon exigences C132 réelles. | Contract C132 canonique et exclusions de cumul D-10. |
| Acteur déclaré révoqué / poste quitté | Contrats P1 de mission révocation candidate; historic receipts ne s’effacent pas. | Invalidation prospective, réduction rapide du cache, préservation preuve, procédures d’appel. | Délai, urgence, effet sur actes déjà signés D-02/D-08. |
| Absence / intérim / succession | Pas de disposition complète retrouvée. | Mandat de remplacement restreint et expirant; aucune transmission par silence ou ancien cache. | Qui constate vacance et qui peut assurer continuité D-01/D-05. |

### Cumul des fonctions et séparation des personnes

Le Support maître dit expressément `Producer ≠ Validator ≠ Authority ≠ Executor ≠ Auditor` (`P00088–P00094`), puis précise que la séparation n’exige pas forcément des logiciels distincts; la requirement est que les rôles et transitions soient distinguables, audités et non fusionnés en une seule capacité souveraine. Il ne prouve pas une obligation de personnes physiques distinctes. Les obligations C132 peuvent exiger non-cumul producteur/vérificateur pour certaines attestations; cette indépendance spécifique doit être appliquée là où le contrat la commande. On ne déduit ni « même personne toujours permise » ni « personnes différentes toujours obligatoires » avant d’identifier la transition et son contrat.

## 23. Gouvernance architecturale en relations

Le tableau OS du Plan V0.3 et les documents architecturaux attribuent des fonctions, pas un classement universel des êtres. Les numéros OS sont identifiants de couche; ce ne sont pas des rangs de dignité ni une chaîne linéaire de commandement.

| Composant | Observe / comprend | Traduit / propose | Qualifie / prouve | Décide / autorise | Exécute / contrôle / mémorise | Limites fondées |
|---|---|---|---|---|---|---|
| OS0 — Moteur | Porte la computation/runtime de sa juridiction. | Peut porter transformations du moteur. | Le résultat technique relève de son contrat. | Pas d’autorité constituante par son seul niveau. | Exécute la primitive moteur appelée. | Responsabilité exacte de sous-moteurs: à retrouver/ratifier. |
| OS1 — Cognitif | Interprétation et cognition dans sa fonction. | Forme hypothèses et propositions. | Peut fournir tests/éléments, pas s’auto-valider comme autorité. | Pas de verdict exécution. | Peut apprendre si mémoire contractuellement autorisée. | Charte Bible concepts (`P00005–P00038`); détails de juridiction restent ouverts. |
| OS2 — MCP | Interfaces/capacités d’interaction (table OS du Plan V0.3). | Transporte appels typés. | N’est pas preuve de contenu ou de consentement. | N’autorise pas appels critiques. | Ouvre les moyens d’interaction selon les gates. | Contrat natif exact non restitué dans sources lues; à légiférer/documenter. |
| OS3 — Reverse | Le Plan V0.3 le nomme « Reverse ». | ? | ? | ? | ? | Aucun détail sémantique suffisamment établi; ne pas inventer. |
| OS4 — Traducteur/adaptateur | Reçoit représentations de domaine. | Traduit et normalise, préserve provenance/unknown/contradictions. | Round-trip/invariants sont proposés (Support maître `P00042–P00062`), pas preuve générale actuelle. | N’obtient pas d’autorité par la traduction. | Transmet au contrat suivant. | Voir Définitions canoniques `P00184–P00195`, `P00689–P00700`. |
| Sigma | Organise signaux en paquet consultatif. | Agrège les votes/observations. | Produits de mesure/preuve candidates. | Ne rend pas l’autorisation KX108. | Fournit sortie et trace. | Spec X108 `P00010`, `P00016–P00021`; votes non souverains. |
| Guard | Applique les contrôles contractuels qui lui sont assignés. | Produit une disposition de gate conforme au runtime. | Doit exposer conditions et reason codes. | Guard/KX boundary ne se confond pas avec politique constituante. | Peut HOLD/BLOCK si contrat l’ordonne. | `guard.py` observé au dépôt P1; code, pas preuve universelle. |
| META | Analyse cohérence, attestation, scope, inconnues, etc. | Résultats/alertes. | Contrôles de cohérence distincts des 4 votes métier. | Ne forment pas un collège constituant. | Peuvent bloquer si Guard leur donne ce rôle. | Quels META ont chaque veto et leur ordre exact: contrats Sigma existants à vérifier, pas redéfini ici. |
| Brody | Langage, cognition/interface selon sources. | Présente demande et explication humaine; peut produire contribution. | N’est pas attestation indépendante par défaut. | Ne tranche ni KX ni politique. | Aucun writer par sa seule voie conversationnelle. | Spec X108 `P00014`, Définitions canoniques `P00086–P00103`. |
| Obsidure | Analyse et ingénierie, génération/formalisation/réparation candidate. | Propose code, patch ou preuve candidate. | Démonstration requiert outils et vérificateurs natifs. | Ne décide ni promotion ni exécution. | Pas de mutation cible sans Binder/gates. | Plan V0.3 identifie rôle proposé; code produit ne reçoit pas autorité. |
| Mémoire (Graphiti/fractale/contextuelle) | Récupère des faits/contexte selon provenance. | Représente/résume. | Doit préserver le statut épistémique et la source. | Ne dicte pas une décision. | Persiste sous contrat; effacement/rétention à légiférer. | Spec X108 `P00013`, Support `P00063–P00070`; stored≠true. |
| Moteur spécialisé / agent | Observe/raisonne sur un domaine. | Produit contribution, mesures, inconnues, contresens. | Peut tester/attester seulement dans mandat. | Aucun pouvoir final issu de performance/consensus. | Exécution métier séparée. | Définitions canoniques `P00086–P00125`. |
| Router / interface / bus / connecteur | Reçoit et adresse entrée; transport scellé possible. | Conversion/routage sans altérer statut. | Peut valider format/provenance, pas vérité du sens. | Ne devient pas arbitre. | Transporte; aucune mutation non prévue. | X108 spec `P00011`, `P00018`; impact causal indirect à auditer (Support `P00091–P00094`). |
| Human UI | Collecte intention, consentement et explication. | Traduit intention en requête candidate; restitue dossier. | Ne certifie pas identité uniquement par saisie. | Le clic n’autorise pas KX. | Ne doit pas masquer les scopes, inconnues, impacts. | Support maître `P00099–P00103`; constitutionnelles UX rights à légiférer. |
| KX108 | N’a pas à comprendre tout domaine; juge structure admissible. | Reçoit canonical packet. | Évalue invariants/conditions dans contrat. | Autorise/refuse l’exécution dans son périmètre (B-04). | Écrit décision signée/persistée selon natif. | Définitions canoniques `P00150–P00163`; X108 spec `P00012`, `P00019–P00023`. |
| Binder / Writer / exécuteur | Reçoit décision et action cible. | Lie capability/scope/target. | Vérifie preconditions et receipts. | Ne peut pas autoriser lui-même. | Exécute uniquement l’action autorisée et produit preuve POST. | Aucune invocation writer dans cette mission; détails natifs à confronter aux contrats. |
| Vérificateur / dispositif de sécurité | Inspecte preuve, scope et état. | Atteste constat (pas un jugement souverain global). | Valide selon protocole et confiance. | Ne se substitue pas à KX. | Peut produire alerte/suspension sous mandat. | C132 exact et frontière humaine/technique à établir. |

### Relations fonctionnelles non linéaires

La structure observée permet au moins les relations conditionnelles suivantes, sans autoriser une hiérarchie inventée:

- **Verticale** : une permission déléguée dépend d’un mandat source; le Binder dépend d’une décision KX pour la transition exécutée.
- **Horizontale** : deux experts/sous-domaines produisent des preuves ou contre-preuves; aucun consensus seul ne convertit une affirmation en autorité (Support maître `P00068`, `P00089–P00094`).
- **Transversale** : OS4 traduit plusieurs langages; une autorité fonctionnelle de couche valide son propre objet, mais ne reçoit pas pour autant l’autorité de l’objet d’une autre couche.
- **Conditionnelle** : Sigma/Guard peut produire HOLD/BLOCK suivant inconnues, invalidités ou vetos prévus; la portée de chaque veto relève du contrat de règle et du Guard.
- **Humaine** : l’utilisateur donne l’intention, l’organisation peut assigner des tâches professionnelles, la personne reste titulaire de sa juridiction personnelle; KX n’arbitre pas les droits de la personne à moins qu’une transition d’exécution de son périmètre ne lui soit soumise.
- **Causale mais non formelle** : un routeur/traducteur peut sélectionner ce que le décideur voit sans avoir de permission `DECIDE`; c’est une influence causale à auditer, tel que Support maître `P00091–P00094` le souligne.

## 24. Gouvernance particulière, relationnelle et multi-rôle

Une personne peut être propriétaire, administrateur d’une PME, employé ailleurs, représentant légal, parent/mandataire, expert et utilisateur personnel simultanément. Aucun `actor_role` unique ne représente correctement ces mandats. Le registre d’autorité doit traiter les rôles cumulés comme des relations d’autorité indépendantes et vérifier le mandat utilisé pour l’action courante.

| Relation | Ce qui est établi | Législation nécessaire (aucune règle finale inventée) |
|---|---|---|
| Personne ↔ intelligence personnelle | Charte totale: l’utilisateur pilote son fragment; B-05: autorité personnelle et organisationnelle sont distinctes. | Propriété, données, continuité, portabilité, retrait, non-domination; D-04. |
| Personne ↔ environnement personnel | A-H2 fait du fragment un environnement utilisateur; détail du droit de contrôler matériel/OS non établi. | Paramètres, partage, co-utilisateurs, actes irréversibles, délégation; D-04. |
| Utilisateur ↔ données | La source demande cœur filtré, vérifié et accès restreint. | Déterminer titularité, accès, traitement secondaire, effacement, exports, information dérivée; D-07. |
| Personne ↔ autre particulier | Pas de régime général historique identifié. | Consentement, représentation, litige, actes conjoints et tiers affectés; D-07. |
| Particulier ↔ organisation/employeur | B-05 impose des autorités propres; A-H5 protège la décision stratégique humaine. | Mandat lié au travail, surveillance et coercition, conséquences d’un refus, séparation d’identité; D-04/D-06. |
| Personne ↔ institution/citoyen | B-06: statut public n’accorde pas privilège interne. | Requête légale, recours, transparence et obligations; D-11. |
| Représentant/mandataire ↔ personne représentée | La reconnaissance du mandat n’est pas définie par les sources fondatrices consultées. | Capacité, limites, révocation, conflit d’intérêts, urgence; D-04. |
| Personne affectée non utilisatrice ↔ système | Win-Win parle d’effets aux autres mais n’établit pas le mécanisme de réparation. | Information, consentement éventuel, contestation, réparation; D-07/D-12. |

## 25. Gouvernance organisationnelle et chaîne hiérarchique

### Principe transversal (candidate C-08)

Une organisation a une juridiction sur les sujets qui lui appartiennent ou lui sont mandatés (objectifs, ressources, actes métier et informations professionnelles à définir). Elle ne possède pas automatiquement ses membres. Un directeur peut agir au nom de l’organisation lorsque son mandat le prévoit; la hiérarchie n’est pas un transfert total d’identité, de données personnelles ou de consentement.

Le Plan directeur V0.3 ne constitue pas une législation d’entreprise: il décrit des rôles de dépôts et souligne que plusieurs regroupements sont des orientations restant à valider (`P00001–P00008`, `P00048–P00060`). L’architecture de produits d’entreprise ne doit donc pas être utilisée comme preuve de droit constitutionnel interne.

### Matrice organisationnelle proposée pour législation

| Niveau/acteur | Mandat organisationnel qui peut être considéré | Limites transversales | Questions D |
|---|---|---|---|
| Propriétaire/fondateur d’organisation | Gouvernance des actifs/stratégie si titre/statut l’attribue. | Pas d’autorité sur l’intelligence personnelle d’employé ou client par le seul titre. | Le contrôle du capital autorise-t-il l’adoption de politiques? quelle place aux membres? D-05. |
| Associés/actionnaires / assemblées | Décisions collectives selon statuts. | Vote interne ne transforme pas une personne minoritaire en consentement personnel à un traitement. | Quorum, droits minoritaires, délégation des votes. |
| Conseil d’administration / surveillance | Surveillance, stratégie et nomination de direction selon constitution de l’entité. | Ne peut déléguer des pouvoirs qu’il ne possède pas; limites Obsidia communes. | Recours et indépendance de l’audit. |
| Président / vice-président / administrateurs | Représentation/coordination du conseil. | Rôle de présidence n’équivaut pas à toute juridiction exécutive. | Signatures conjointes, urgence, conflit. |
| Direction générale / adjoints / exécutifs | Mise en œuvre des politiques approuvées, répartition de ressources. | Responsabilité ne transfère pas la décision personnelle d’un salarié ni la décision KX. | Champ de délégation, droit d’opposition/recours. |
| Directeurs de fonction (ops, admin, finance, IT, technique, RH, juridique, sécurité) | Contrôle fonctionnel, budget et expertise de leur domaine. | Finances n’autorisent pas tous accès; IT n’est pas propriétaire des données; RH n’est pas arbitre de la vérité technique; juridique n’émet pas la décision KX. | Matrice séparation/fusion selon taille et risques. |
| Directeurs de filiale/région/site/branche/division/département / sous-directeurs | Autorité géographique ou fonctionnelle déléguée. | Un niveau inférieur ou supérieur n’absorbe pas les mandats techniques/personnels. | Qui arbitre site vs fonction; suppléance. |
| Responsables d’unité/service/secteur/programme/mission/projet | Autorité temporelle ou fonctionnelle sur un livrable/mission. | Pas de hiérarchie générale au-delà de mission. | Priorités concurrentes et fin de mandat. |
| Managers, superviseurs, coordinateurs, chefs de service/équipe/atelier | Organisation du travail quotidien. | Ne peuvent utiliser Obsidia pour coercition, surveillance ou contournement des limites personnelles; portée de ces interdits à ratifier. | Droit d’instruction, droit de refus, journalisation, recours. |
| Employés, salariés, collaborateurs, cadres, techniciens, opérateurs | Exécution de tâches, expression d’expertise, signalement. | Le statut salarié n’abolit pas la personne et ses droits personnels. | Contestation, signalement, représailles, responsabilité partagée. |
| Experts, spécialistes, référents techniques | Avis qualifié ou vérification d’objet technique. | L’expertise n’est ni l’autorité hiérarchique, ni approbation politique, ni preuve indépendante par défaut. | Certification, conflits d’intérêts. |
| Assistants, stagiaires, apprentis, intérimaires, remplaçants | Rôle limité/temporaire et apprentissage. | Pas de permission durable par héritage; accès réduit selon mandat. | Information/formation, supervision, révocation immédiate. |
| Auditeurs, conformité, représentants du personnel/syndicaux, médiateurs | Contrôle indépendant relatif, représentation ou médiation. | Pas d’accès illimité; rôle de revue non fusionné par défaut avec décision. | Secret professionnel, voies de plainte, arbitrage. |
| Prestataires, sous-traitants, consultants, partenaires, fournisseurs, clients, distributeurs, agents externes | Relations contractuelles ou prestation. | Contrat n’ouvre pas tous actifs; aucun privilège de tiers par statut économique. | Accès, consentement, audit et responsabilité de chaîne. |

### Relations de travail explicites à légiférer

1. **Conseil ↔ direction générale** : quels actes relèvent de l’organe collectif et lesquels peuvent être délégués, pour combien de temps, avec quelle preuve de mandat ?
2. **Directeur ↔ sous-directeur/adjoint** : l’autorité du suppléant est-elle automatique en absence, explicitement activée, ou dépend-elle d’un acte signé ?
3. **Directeur ↔ expert technique** : qui tranche si la demande hiérarchique contredit la limite technique, la sécurité, la preuve ou l’interdit constitutionnel ? L’expert peut-il suspendre une opération et comment son constat est-il contesté ?
4. **Responsable de projet ↔ employé d’une autre unité** : quels pouvoirs fonctionnels sont nécessaires et lesquels restent au supérieur hiérarchique ?
5. **Manager ↔ employé** : quelles données de travail peuvent être observées, quelles sont les finalités et les limites, quelles actions exigent consentement ou information ?
6. **Employé ↔ intelligence personnelle / intelligence organisationnelle** : quelles traces et mémoires sont personnelles, professionnelles ou mixtes, qui peut les voir, et comment l’employé part avec ou retire sa propre mémoire ?
7. **Administrateur IT ↔ données** : quelles lectures sont techniquement possibles mais juridiquement/personnellement interdites ? Quel accès « break glass » est autorisé, par qui, avec quel receipt et notification ?
8. **Auditeur / représentant ↔ employeur** : comment garantir la capacité de signalement et de revue sans exiger un second humain lorsqu’un seul titulaire est légitime, sauf quand l’indépendance d’un contrat la requiert ?
9. **Fin de contrat, congédiement, départ, intérim, dissolution** : quelle révocation se produit immédiatement, quels receipts et droits personnels subsistent, qui conserve les obligations légales ?
10. **Employeur ↔ prestataire/partenaire/client** : comment les scopes se bornent à l’objet du contrat et comment les permissions et preuves sont révoquées en fin de relation ?

Les cas ci-dessus forment le dossier D-05/D-06/D-07/D-08; les réponses diffèrent selon la juridiction et ne peuvent pas être remplacées par une permission générique `role=employee` ou `role=manager`.

## 26. Niveaux de politique et non-substitution

La liste des niveaux ci-dessous est une taxonomie de législation (C-09), non une hiérarchie active déjà établie : Constitution fondamentale → politique architecturale → politique de gouvernance/sécurité → politique de couche/moteur → politique de domaine → politique d’organisation → politique d’organe/de département/service/projet/mission → préférence personnelle → règles d’exécution.

Une relation de priorité n’est proposée que dans les deux points établis :

- B-03: aucun acteur ne contourne les invariants éthiques/architecturaux;
- B-04: KX108 garde la décision suprême d’exécution dans sa juridiction.

La façon de résoudre une collision entre politiques de même niveau, ou entre obligation légale et interdiction absolue, reste D-09/D-11. Les mots `owner`, `admin`, `policy_owner` et `founder` seuls ne constituent pas une permission.

### Différentiel requis pour remplacer les permissions génériques

La permission candidate `CAN_CHANGE_POLICY` du module P1 non suivi (`obsidia_doctrine_authority_boundary_v1.py:43–44`) est trop générale car elle ne dit pas quelle juridiction, quelle version, quel organe, quel scope, quel droit d’appel ni quelles règles supérieures restent immuables. La mise au point candidate est une famille de capacités distinctes : proposer une politique; examiner le diff; approuver dans une juridiction; vérifier les signatures/provenances; enregistrer; suspendre; révoquer; restaurer version antérieure. Le présent document n’active ni cette famille ni une politique de remplacement.

## 27. Conflits d’autorité — arbre d’analyse sans hiérarchie automatique

Pour chaque conflit concret, le dossier doit d’abord identifier l’acte demandé, la ressource, les sujets affectés, la juridiction, le mandat et la norme supérieure. Le rang de titre n’est pas l’ordre de résolution.

| Conflit | Point déjà décidé | Point D |
|---|---|---|
| Fondateur ↔ interdiction absolue | B-03: l’interdit vaut aussi pour le fondateur; Charte 2025 `P00028–P00029` contradictoire. | Qui peut constater une violation constituante et quel mécanisme d’arrêt/recours existe sans nommer un souverain externe ? D-01. |
| Fondateur ↔ KX108 | Fondateur constitue; KX108 décide exécution. | Le fondateur peut proposer des invariants/politiques, mais aucun bypass; procédure si décision KX empêche une politique nouvellement constituée. D-01/D-03. |
| Policy owner ↔ administrateur | Rôles sont distincts conceptuellement; le registraire n’est pas la source de légitimité. | En cas de policy signée mais non chargée, ou d’admin refusant l’enregistrement, quelles voies, audits et suspensions ? D-02/D-09. |
| OS layer ↔ OS layer | Juridictions fonctionnelles propres (B-05); OS IR ne reçoit pas autorité par traduction (Support, `P00133–P00139`). | Qui arbitre translation loss/ownership d’objet; qui décide quand contrat de deux couches est invalide ? D-03. |
| Expert technique ↔ direction | Expertise ≠ hiérarchie; à ratifier comme règle générale. | Qui peut suspendre, qui examine l’expertise et la demande, quelles conséquences d’un désaccord ? D-05/D-06. |
| Directeur ↔ sous-directeur / adjoint | Aucune hiérarchie universelle. | Suppléance, opposition, délégation et fin du mandat. D-06. |
| Manager/projet ↔ supérieur hiérarchique | Mandats fonctionnels et hiérarchiques différents. | Résolution des ordres incompatibles, priorité de santé/sécurité, journal et voie de signalement. D-06. |
| Employeur ↔ employé / rôle personnel | B-05: juridictions propres. | Où les données/mémoires se séparent, quels traitements sont obligatoires, quelle protection contre la contrainte. D-04/D-07. |
| Organisation ↔ organisation | Pas de privilège par taille/statut. | Mandat partagé, données conjointes, responsabilité et résolution contractuelle. D-07/D-12. |
| Institution ↔ citoyen / personne | B-06; obligation légale distincte de permission interne. | Compétence, authenticité, portée et ordre contradictoire; devoir d’obéir, refuser ou HOLD en interne. D-11. |
| Consentement individuel ↔ collectif | Autonomie affirmée comme direction historique, pas régime complet. | Le collectif peut-il faire agir un outil sur un individu sans consentement ? Quelles exceptions légales ou urgences ? D-04/D-07/D-11. |
| Sigma/Guard ↔ KX108 | Sigma consultatif; KX108 autorité d’exécution (Spec X108 `P00010–P00021`). | Quels outputs de Guard constituent préconditions obligatoires vs advisory; procédure de désaccord et provenance. D-03/D-09. |
| Décision KX ↔ Writer | Décision et exécution sont distinctes. | Binder garantit-il même scope, cible, EAH, absence de rejeu, et que faire en cas de POST divergente. D-03. |
| Vérificateur ↔ producteur / auditeur | Producteur ≠ validator≠ authority≠ executor≠ auditor (Support `P00088–P00094`). | Cas où cumul physique interdit, cas où séparation logique suffisante; conflits d’intérêt C132. D-10. |
| Loi ↔ constitution / confidentialité | Droit applicable à prendre en compte mais non permission technique générale (B-06). | L’obligation légale d’accès est-elle traitée comme vérification externe, procédure de disclosure, ou interdit ? Pas d’arbitrage sans décision. D-11. |

Le premier mécanisme P1 à conserver est `HOLD` lorsque le contrat, l’identité, la compétence, le scope ou la règle de conflit est inconnue. `BLOCK` est à réserver à une violation établie ou une action explicitement interdite par une norme active; le présent document ne crée pas de nouveaux BLOCKs runtime.

## 28. Interdictions et garanties — portefeuille constitutionnel à ratifier

### B établit les interdictions absolues déjà explicites

- Nul ne peut déroger à un invariant éthique ou architectural par statut ou rôle; le fondateur est inclus (B-03).
- L’autorité extérieure d’identité ne reçoit aucun pouvoir de gouvernance interne (B-01).
- Les États, gouvernements et institutions ne bénéficient d’aucun privilège interne intrinsèque (B-06).
- Une couche, une personne ou une organisation ne peut être supposée disposer des autorités d’une autre juridiction; B-05 exige des autorités propres et une articulation explicite.
- Sigma, agent, moteur, administrateur et fondateur ne remplacent pas KX108 pour la décision d’exécution (B-04; spec X108 et contrats existants dans leur portée).

### Interdictions candidates issues de la doctrine historique / de la séparation architecturale

Les éléments ci-dessous ne deviennent pas constitution absolue sur leur seule citation; ils forment la revue C/D :

| Candidat d’interdit | Source/contexte | Problème de ratification |
|---|---|---|
| Manipuler l’utilisateur ou exploiter une vulnérabilité | Win-Win non-persuasion; Contrat moral assistant `P00198–P00205`, `P00330–P00336`. | Établir définition et preuve; éviter que l’inférence de vulnérabilité devienne surveillance intrusive (D-04/D-07). |
| Agir contre le vivant / forcer une action au nom du vivant | Synthèse Win-Win `P00010`; module Gaia assistant `P00252–P00258`. | « Vivant », coercition et exceptions non définis; code Gaia assistant non ratifié. |
| Falsifier provenance, effacer inconnue/négation ou élargir scope en traduction | Support maître `T0011`, `P00051–P00062`. | Invariants candidate de traduction, non encore prouvés sur tous chemins; ratification technique D-03. |
| Transformer confidence, vote, répétition, mémoire ou décision en autorité/preuve de succès | Support maître `P00066–P00083`; Définitions canoniques `P00702–P00715`. | Fort appui de doctrine architecturale; quelles erreurs deviennent absolues vs contrôlables ? |
| Auto-constituer, s’auto-promouvoir ou se donner nouveaux pouvoirs | Contrat moral assistant `P00185–P00190`; Support maître `P00172–P00175`; clarification B-03. | Auto-constitution interdite est cohérente, mais ses classes et contrôle doivent être ratifiés. |
| Détruire/réécrire silencieusement le journal ou l’histoire d’une décision | Support maître `P00084–P00087`; contrat moral assistant réversibilité inverse. | Intégrité append-only, droit à l’oubli, correction et restauration sont en tension; D-07/D-08. |
| Présenter l’IA comme ressentant ou humain | Contrat moral assistant `P00310–P00314`. | La transparence anthropomorphique n’est pas ratifiée; poser comme question d’information utilisateur. |
| Invoquer l’état, l’entreprise ou un titre pour contourner le consentement, l’accès ou la Constitution | B-03/B-06; droits détaillés à légiférer. | Le contenu concret de chaque droit demeure D-04 à D-11. |

### Niveaux de garantie requis pour chaque article

Chaque interdit devra être marqué séparément: `DECLARATIVE`, `CONTRACTUAL`, `APPLICATION_CHECKED`, `STRUCTURALLY_ENFORCED(model-of-threat)`, `FORMALLY_PROVED(proof+build+scope)`. Un même article peut avoir l’énoncé constitutionnel ratifié mais sa garantie runtime `UNKNOWN`. Le statut du mot « structurellement impossible » dans B-03 impose une obligation de conception et de preuve, mais ne prouve pas qu’elle est déjà satisfaite par le code courant.

## 29. Rapprochement ciblé avec les contrats techniques P1

| Objet P1 | Juridiction à préserver | Écart/décision nécessaire; pas d’activation ici |
|---|---|---|
| G4P / identité fondatrice | Certifier une identité et sa clé, sans donner un rôle constituant à l’émetteur. | Établir attestation exacte, chaîne, issuer, nonce/freshness, clé existante, invalidation; rien n’est fabriqué. |
| Genesis | Premier acte constituant et premier enregistrement interne. | Contrat de bootstrap nécessaire; ne doit pas exiger d’autorité déjà créée qui serait elle-même émise par ce registre. La procédure candidate est section 31. |
| G4Q/C655/C675/C875 | Trust register, candidate trust anchor, persistence. | Registre ne légitime pas; examiner validation, revalidation et état persistant selon contrat. La mémoire issue de MEMORY est historique et non utilisée comme preuve live. |
| C132 | Indépendance/provenance/attestation dans sa portée. | Distinguer séparation de fonctions, personnes, clés, machines et contrôle administratif; n’exiger que ce qu’impose le contrat C132 canonique réel. |
| C685/C695 | Témoins, receipts et transport. | Receipt transporte une preuve du fait défini; ni autorité ni validation de gouvernance par lui-même. |
| Sigma/Guard/META | Évaluation et préconditions; agents META ont des contrôles propres. | Garder 4 votes métier + META tels quels; leurs résultats ne sont pas décision constituante. Quelle règle leur donne veto et pourquoi ? |
| 9 contrats atomiques / rule_measurements | Obligations de mesures et canal de preuve candidat. | Producteur, scope, source, freshness, attestation C132, UNKNOWN/HOLD; pas neuf nouveaux votants ni politique active. |
| Human BUILD approval | Décision humaine sur proposition exacte/scope. | Ne promeut pas politique; ne vaut pas approbation fondatrice; ne vaut pas KX108. Revalidation selon son record natif. |
| KX108 PRE/POST | Admissibilité de la transition, puis vérification receipt/disposition. | PRE n’ordonne pas d’exécution si le contrat exige un gate supplémentaire; POST observe le résultat. Writer reste non invoqué. |
| Binder/Writer | Exécuter seulement l’objet, action et scope autorisés après PRE. | Garantir liaison target/batch/EAH et absence de voie latérale. Aucun effet de production. |
| Voie A | Enforce gates applicatifs et interdiction de certains calls. | Prouver couvre API, CLI, scripts, recovery; absence d’appel n’est pas preuve d’interdit absolu. |
| Voie B | Isolation OS, compte, ACL, IPC, restauration. | B-03 implique cible structurelle; aucun setup n’est activé ici. Ne pas traiter configuration déclarée comme contrôle effectif. |
| `obsidia_doctrine_authority_boundary_v1.py` | Comparaison candidate des droits de rôles avec B. | Le fichier non suivi (au HEAD antérieur observé) accordait `CAN_CHANGE_POLICY` au FOUNDER et ORGANIZATION (`L43–L44`) et exigeait identité fondatrice indépendante (`L108–L109`). Le premier champ est trop large au regard de la séparation des politiques, le second ne doit pas être confondu avec l’indépendance de l’autorité extérieure sur la gouvernance : celle-ci atteste l’identité seulement. Revoir avant toute adoption; aucune modification de ce contrat actif (il n’est pas canonique). |

Le HEAD P1 relevé antérieurement est `064c3e87192b84cb9d7bea2770ac70c83f8f8882`, branche `repair/p1-governed-build-convergence`; ce n’est pas une nouvelle revalidation de preuves KX108 en décembre. Les spécifications X108 locales `KX108_ONLY_AUTHORITY_SPEC.md` et `X108_NO_BYPASS_RULE.md` sont étiquetées `SOURCE_ORGANIZED`, et leur checkout était sale. Elles soutiennent la lecture de contrat, mais pas la preuve que toutes les voies du système sont impossibles.

## 30. Dossier de session constituante : questions D regroupées

Les questions ci-dessous sont formulées pour éviter plusieurs arbitrages sur la même règle. Elles identifient les choix à décider mais ne présupposent pas la réponse. Chaque question a un contexte, les juridictions touchées et les conséquences de la décision.

### D-01 — Intangibilité, amendement et continuité constituante

- **Question constituante :** quels principes sont absolument inamendables; qui peut constater leur violation; qui peut proposer et ratifier un amendement non absolu; comment se fait la succession du pouvoir constituant initial si le fondateur est indisponible ?
- **Contexte établi :** B-02/B-03; Charte totale 2025 accorde exception au créateur (`P00028–P00029`); support maître dit mutation de règle d’autorité ressemble à mutation constitutionnelle (`P00172–P00175`).
- **Acteurs/juridictions :** fondateur, futurs organes constituants, architectes, propriétaire politique, KX108, utilisateurs/orgs.
- **Conséquences :** humaines — recours et stabilité; organisationnelles — validité des politiques descendantes; architecturales — versioned root et interdiction d’override; techniques — signature, preuve d’intangibilité, compatibilité et révocation prospective.
- **Choix à décider :** énoncer liste fermée ou principe ouvert; modifier tout ou partie; autorité et procédure de révision; règle de succession; absence d’acte constituant valide → HOLD/gel ou autre mécanisme.

### D-02 — Désignation des autorités internes et Genesis sans circularité

- **Question :** par quel acte le fondateur désigne-t-il la première architecture, les premiers propriétaires de politique, administrateurs, registraire et organismes de vérification; qui vérifie que chaque mandat respecte la Constitution, sans demander à une autorité externe de nommer ces personnes ?
- **Établi :** B-01 interdit pouvoir extérieur de nomination; B-02 donne le pouvoir constituant initial; le registraire ne crée pas la légitimité (mission).
- **Acteurs/juridictions :** fondateur, certificateur d’identité, administrateur dépositaire, registraire, vérificateur C132, owners de politiques.
- **Conséquences :** humaines — source de légitimité; organisationnelles — premier titulaire et révocation; architecturales — trust bootstrap; techniques — confiance initiale et pinning sans auto-enregistrement.
- **Choix :** quelles pièces obligatoires; qui les vérifie; fonctions cumulables; séparation à opérer par personne, clés ou processus; mandat provisoire possible ou interdit.

### D-03 — Cloisonnement des fonctions et indépendance

- **Question :** à quelles opérations producteur, vérificateur, owner de politique, administrateur, registraire, approbateur et exécuteur doivent-ils être des personnes/clés/environnements différents ?
- **Établi :** Support maître `P00088–P00094` exige rôles distinguables mais ne prescrit pas différents logiciels; le contrat C132 exige une indépendance dans son propre scope (contrat exact à lier).
- **Conséquences :** humaines — coût et conflits d’intérêt; organisationnelles — taille d’organisation; architecturales — composantes de confiance; techniques — clés/ACL/logs et possibilités de collusion.
- **Choix :** tableau d’exclusions par opération, mécanisme d’audit quand une personne cumule, définition d’indépendance administrative, cryptographique et physique.

### D-04 — Droits individuels et intelligence personnelle

- **Question :** quels droits garantis à une personne sur son identité, intelligence personnelle, environnement, traces, mémoire, données, consentement, retrait, export, rectification, oubli et refus d’une proposition ?
- **Établi :** Charte utilisateur pilote son fragment (`P00007–P00012`), Win-Win et non-persuasion (`P00010–P00013`), B-05 autorise autorités personnelles propres; aucun catalogue opposable complet n’est trouvé.
- **Acteurs :** utilisateur, personne représentée, mandataire, tiers affecté, employeur, institution.
- **Conséquences :** humaines — autonomie, capacité et personnes vulnérables; organisationnelles — données de travail; architecturales — identity and memory boundary; techniques — scopes, consent receipts, delete/replay conflict.
- **Choix :** quels droits absolus, restrictions nécessaires, niveau de preuve d’identité, représentation de mineur/incapable/mandataire et mécanisme de retrait.

### D-05/D-06 — Juridictions d’organisation et pouvoirs hiérarchiques/fonctionnels

- **Question :** comment distinguer pouvoir sociétaire (assemblée/conseil/propriétaire), direction générale, directeur de fonction, direction région/site/branche, sous-directeur/adjoint, manager, responsable de projet, expert et opérateur; quels actes chacun peut demander, approuver ou suspendre ?
- **Établi :** B-05 organisations ont autorité propre; définitions canoniques demandent calibration de domaines, intent, risques et permissions (`P00654–P00671`); les sources ne définissent pas ces niveaux RH.
- **Acteurs :** actionnaires/membres, conseils, tous directeurs, responsables, salariés, syndicats, auditeurs, externes.
- **Conséquences :** humaines — coercition et droit de contestation; organisationnelles — rôles multi-lignes et supplantation; architecturales — représentations de mandats; techniques — durée, scope, actualisation quand poste change.
- **Choix :** modèle minimal commun ou libertés statutaires; qui arbitre lignes multiples; droit de refuser/faire remonter un ordre dangereux; due process à une suspension/révocation.

### D-07 — Données, confidentialité, tiers, propriété et partage

- **Question :** qui a quels droits d’usage sur données personnelles, données organisationnelles, données mixtes, contributions, observations, profils inférés et receipts ?
- **Établi :** architecture de cœur filtré et provenance; paternité de création dans Bible n’équivaut pas à propriété des données de tiers.
- **Conséquences :** personnes — privacy, ré-identification, effacement; organisations — secret métier; partenaires — réutilisation; architecture — provenance; technique — permissions, retention, privacy-preserving logs.
- **Choix :** finalité, consentement, accès administratif, partage, anonymisation, effacement, conservation sous obligation légale et notification d’incident.

### D-08 — Durée, sortie, remplacement, suspension et révocation

- **Question :** quand mandat/permission expire-t-il, comment se propage la révocation, que subsiste après départ ou dissolution, et qui peut déclencher une suspension d’urgence ?
- **Établi :** P1 a des mécanismes candidats d’expiration/révocation; receipts/replay préservent l’histoire (Support `P00084–P00087`).
- **Conséquences :** accès, continuité métier, sécurité, droit à l’oubli et intégrité des preuves.
- **Choix :** effet instantané ou délai; traitement des opérations en cours; révocation de clés/cache; conservation des preuves et appel.

### D-09 — Niveaux de politique, approbation et décision

- **Question :** quels niveaux de politique sont des juridictions véritables; qui propose/qualifie/approuve/enregistre chaque niveau; comment résoudre conflits de niveaux égaux sans droit général `CAN_CHANGE_POLICY` ?
- **Établi :** C-H5 sépare proposition/qualification/décision/autorisation; KX108 est décision d’exécution, Sigma consultatif.
- **Conséquences :** propriétaires de politique vs fondateur/admin, Sigma registry et compatibilité des produits.
- **Choix :** approbation unipersonnelle/collective, signatures, période d’effet, séparation d’avec actes d’exécution, procédure de retrait.

### D-10 — Certificateur d’identité, vérificateur C132 et première confiance

- **Question :** quel format d’attestation externe pour l’identité déclarée et possession de clé; qui l’émet; quel contrat qualifie indépendamment un vérificateur; qui établit confiance initiale hors auto-enregistrement ?
- **Établi :** B-01 limite l’émetteur externe à identité; aucune autorité extérieure de nomination; C132 indépendant distinct.
- **Conséquences :** aucune confusion entre identité civile, clé, fonction, autorité; risque de circularité registre/issuer.
- **Choix :** certificateur admissible, challenge possession, attestation signed fields, freshness, revocation, anchor bootstrap, cumul de rôles.

### D-11 — Droit applicable et requêtes institutionnelles

- **Question :** comment traiter une loi, décision judiciaire ou réquisition authentique qui demande une action qu’une policy interne ou un droit fondamental proscrit ?
- **Établi :** B-06 sépare obligation légale de permission interne; aucun privilège institutionnel intrinsèque.
- **Conséquences :** personnes, institutions, opérateurs, PII, KX decision boundaries.
- **Choix :** vérification de compétence/portée, contestation légale, transparence, refus interne ou escalade humaine; règles de conservation et notification.

### D-12 — Responsabilité, arbitrage et réparation

- **Question :** comment attribuer responsabilités entre fondateur, organe, dirigeant, propriétaire de politique, admin, producteur, traducteur, Guard/KX, writer, opérateur, entreprise et tiers lorsqu’ils ont contribué à une même action ?
- **Établi :** le Support maître recommande d’auditer effets causaux indirects (producteur/traducteur) et les Définitions distinguent décision/receipt. Pas de régime complet d’imputabilité ou réparation.
- **Conséquences :** personnes lésées, règles de preuve, appels, correction, indemnisation, évolution technique.
- **Choix :** responsabilité conjointe/partagée; standard de causalité; obligations de documentation; qui administre l’appel si l’acte est KX108 ou celui du fondateur.

## 31. Genesis constitutionnel — procédure candidate soumise à ratification

La procédure ci-dessous montre comment éviter une confusion des pouvoirs; elle n’est pas active et ne crée aucun trust anchor. Elle doit être validée contre les contrats historiques G4P/G4Q et C132 exacts avant implémentation.

1. **Déclaration d’identité** — le fondateur déclare son identité et l’identifiant de sa clé existante. Pas de génération de clé, pas de revendication d’autorité par une CLI.
2. **Certification extérieure bornée** — un certificateur externe conforme au mécanisme choisi atteste uniquement l’identité déclarée ↔ identité vérifiée, et éventuellement la clé si son contrat le prévoit. L’attestation précise issuer, claim, target, key fingerprint, date, expiration, portée et révocation. Elle ne nomme aucun rôle Obsidia.
3. **Possession de clé** — une preuve de possession challenge/nonce signée par la clé fondatrice est vérifiée contre la clé indiquée; elle n’atteste pas par elle-même l’identité civile ni l’autorité constituante.
4. **Acte constituant initial** — le fondateur signe le texte constitutionnel ratifié et daté. Il nomme les autorités internes, leurs juridictions, incompatibilités, termes, conditions, règles de délégation et révocation. L’acte inclut l’ancienne exception 2025 comme clause historique remplacée prospectivement, pas comme loi coexistante.
5. **Examen de conformité** — un vérificateur indépendant contrôle que l’attestation, la preuve de possession, la version de constitution et l’acte signé sont correctement liés. S’il n’existe pas encore de C132 admissible, le contrat doit définir qui ou quel protocole peut vérifier la procédure de bootstrap; aucun acteur ne s’autocertifie silencieusement.
6. **Dépôt de l’ancre** — un dépositaire technique prépare l’entrée du trust store. Le registraire vérifie les signatures, hashes, scopes et transitions, mais n’ajoute pas de rôle substantiel et ne décide pas qui doit être légitime.
7. **Enregistrement** — seul l’acte constituant signé peut créer l’autorité interne initiale. Le registre persiste le document, ses preuves, date, statut, revocation ref et audit trail; la présence en DB n’est pas l’origine de la légitimité.
8. **Mandats dérivés** — les premières autorités acceptent des mandats individuellement. Les permissions héritent strictement du scope constituant et expirent/révoquent selon la constitution ratifiée.
9. **Vérification continue** — révocation certificateur, expirations, changement de clé, amendment et suspension sont revérifiés; les décisions et historiques restent distingués des états courants.
10. **Exécution** — aucune étape Genesis ne produit un KX108 ALLOW général. Toute action réelle suit le contrat d’action et obtient sa propre décision PRE/POST.

### Émetteur externe manquant et circularité apparente

La seule autorité extérieure explicitement admissible par B est celle qui certifie l’identité déclarée. Elle n’est pas l’autorité qui désigne le fondateur, et ne doit pas devenir « l’autorité racine » de la politique. Le fondateur est la source constituante interne initiale; la confiance dans la liaison à la personne est établie par le fait externe limité et la possession de la clé. Cette décomposition dissout la circularité conceptuelle **si** le contrat de trust accepte un acte fondateur vérifié hors registre comme bootstrap. Si les contrats historiques exigent qu’une clé fondatrice soit déjà attestée par un issuer qui ne peut être enrôlé que par cette même clé, il s’agit d’un trou de spécification qu’il faut amender par une procédure bootstrap explicitement approuvée — pas par supprimer l’attestation, substituer une auto-attestation ou inscrire l’ancre en contournant le registre.

### Pièces minimales à préciser par le contrat avant une commande interactive

- format sérialisé et signature de l’attestation d’identité;
- identité de l’émetteur et mécanisme fiable de vérification de son certificat/révocation;
- liaison de l’attestation à l’empreinte de la clé fondatrice existante;
- preuve challenge/nonce de possession, expiration et protection contre rejeu;
- version exacte de l’acte constituant, sa signature et son diff;
- hash des pièces, scope Genesis et politique de confiance initiale;
- fonctions séparées de dépositaire, registraire, vérificateur et owner de politique;
- mécanisme de déclaration de conflits et revue d’indépendance C132;
- procédure de refus, correction, appel, suspension et restauration.

Tant que le contrat de bootstrap et le véritable émetteur d’identité ne sont pas reconnus, l’état reste `HOLD`. Aucune signature, attestation ou approbation n’est fabriquée dans ce dossier.

## 32. Modifications du document directeur et méthode de suite

Cette version remplace l’objectif précédent de simple « réconciliation P1 » par une constitution transversale et le dossier de décision qui lui manque. P1 reste seulement un cas d’application technique. Le parcours de mise en conformité doit respecter l’ordre suivant :

1. Session constituante: résoudre D-01 à D-12, ratifier les règles et les sources A/B; ne pas ratifier par défaut les textes C.
2. Geler le texte adopté, versionner et signer; faire relire que les exceptions historiques ont une disposition explicite.
3. Dériver les juridictions et mandats versionnés pour chaque acteur et couche, sans permission par titre.
4. Auditer le contrat Genesis/C132 et le registre de confiance par rapport aux clauses ratifiées; ne rien enrôler tant qu’autorités et preuves requises manquent.
5. Comparer les contrats existants P1 aux articles ratifiés; établir un différentiel précis et décider quelles adaptations de code sont autorisées.
6. Exécuter les validations uniquement après approbation des changements et dans les périmètres autorisés; la qualification Sigma n’accorde pas elle-même droit d’exécution.
7. Vérifier KX108 PRE/POST et les voies A/B dans leur propre scope; garder le Writer fermé jusqu’aux permissions légitimes, sans confondre une barrière déclarative et un contrôle OS démontré.
8. Réviser régulièrement les mandats, reçus, expirations et révocations sans effacer l’historique.

### Statut de cette édition

Cette édition prépare une session constituante réelle : les dispositions **B** sont les clarifications du fondateur; les clauses **A** demeurent situées dans leur chronologie et ne sont pas toutes ratifiées; les **C** sont des textes de travail; les **D** sont les décisions restant au fondateur. Les questions D ne constituent pas une demande de permission de changer des contrats actifs. Aucun contrat, registre, clé, autorité, décision KX108, politique Sigma, Writer, service ou ACL n’a été modifié par cette extension documentaire.

