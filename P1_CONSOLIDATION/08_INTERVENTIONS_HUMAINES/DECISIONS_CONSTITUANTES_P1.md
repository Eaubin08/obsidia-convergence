# Décisions constituantes strictement nécessaires au socle P1

> **État courant :** D1–D8 sont validées au niveau des principes. Les formulations historiques des questions sont conservées sans rouvrir leur décision. Seuls les paramètres de matérialisation, actes authentiques et preuves nécessaires restent à préparer ou recevoir. Aucune ratification, signature ou activation n’en découle.


## Statut et portée

Ce dossier isole les choix qui empêchent encore la constitution ou l'admission d'autorités P1. Il ne propose aucune décision à la place du constituant. Les dispositions déjà établies dans les textes et dans R07B (notamment la séparation des pouvoirs des articles 29–36) ne sont pas redemandées. Les décisions plus larges de fermeture, succession, scores, chartes et articles dont le corps source manque demeurent dans la matrice constitutionnelle et ne sont pas présentées comme des préconditions automatiques de chaque mécanisme P1.

État invariant de cette passe : `CONSTITUTION_RATIFIED=FALSE`, `G4Q=HOLD`, `KX108_AUTHORITY=UNCHANGED`, `LEGAL_VALIDATION=PENDING`, `FREEZE=HOLD`, `RELEASE=HOLD`.

## Elements deja etablis par les sources V0.3 - ne pas redemander

- Article 31 attribue deja au fondateur le pouvoir constituant initial et la definition des autorites internes, dans les limites communes. La question 1 ci-dessous ne porte que sur la representation technique verifiable et le regime de reconnaissance de la racine.
- Article 32 limite le certificateur exterieur a la verification d'identite; il ne nomme aucune autorite interne. Une attestation civile n'est pas une nomination.
- KX108 garde l'admissibilite des executions; aucune autorite ne contourne les interdictions fondamentales (articles 31, 33, 36, 39-40).
- Les juridictions sont distinctes et non transitives par defaut; une delegation ne depasse pas les droits delegables du mandat source (articles 29-36, 77-89). Aucun classement universel unique n'est a inventer.

## Décisions du fondateur / constituant

| Ordre | Question exacte à trancher | Contrat concerné et éléments établis | Élément réellement non décidé | Conséquence si décision absente |
|---|---|---|---|---|
| 1 | Comment la racine interne, derivant du pouvoir constituant initial deja attribue au fondateur par l'article 31, est-elle representee et reconnue par un acte verifiable dans les contrats P1 ? | G4Q consomme une politique reconnue; les declarations Genesis/G4P sont des entrees probantes, elles ne constituent pas seules une racine. Le certificateur civil verifie l'identite et ne constitue pas Obsidia. | Identifiant technique, representation, procedure et preuves d'enregistrement/reconnaissance. L'acteur constituant initial est deja etabli; la configuration technique reste absente. | G4Q reste HOLD; aucun mandat ne peut acquerir une origine reconnue. |
| 2 | Quel périmètre, quels pouvoirs et quelles limites la racine constituante reçoit-elle, et quelles opérations lui sont explicitement interdites ? | La séparation juridictionnelle, l'absence de pyramide universelle et le maintien de KX108 comme autorité exclusive d'exécution sont déjà établis. | Portée de la racine interne, limites de délégation, séparation de ses rôles avec émetteurs civils et autorités d'exécution, règle en cas de conflit. | Aucun paramètre de confiance ne peut être chargé; une clé passée à la CLI ne devient pas reconnue. |
| 3 | Quel régime gouverne la rotation, la suspension, la révocation et la compromission de cette racine ? | Le cycle de vie d'autorité doit rester borné; aucune rotation ou révocation n'est activée par la construction candidate. | Acteurs habilités, préavis/fenêtre, preuve de compromission, quorum, continuité et récupération des preuves historiques. | Aucun renouvellement ou révocation souveraine ne peut être interprété automatiquement. |
| 4 | Quelle autorité d'origine peut enregistrer un mandat dans C655, et quelle décision/preuve rend une inscription souveraine légitime ? | C655 candidat valide/stage des demandes; le contrat natif local disponible est explicitement laboratoire. L'événement de laboratoire reste distinct de l'événement souverain. | Identité et compétence du registrar d'origine, règle de décision, approbation et preuve d'authentification reconnue. | Seuls validation et staging candidat sont possibles; aucune inscription souveraine. |
| 5 | Quel ancrage C675 est reconnu pour publier l'état complet du registre et de ses extensions ? | Le publisher C675 natif signe le snapshot historique et peut transporter l'extension du mandat dans son `execution_context`; les publications locales restent `PUBLISHED_LAB_ONLY`. | Politique qui reconnaît le signataire, le témoin/publication indépendante, le stockage durable et la vérification de continuité. | Requête et mécanisme de publication sont prêts; aucun ancrage authentique ou souverain ne peut être allégué. |
| 6 | Quelle politique d'émetteurs civils et de liaisons identité-clé G4Q est reconnue ? | Une certification civile n'est pas une nomination du fondateur; G4P prouve possession/contrôle de clé selon son contrat et ne prouve ni identité civile ni autorité. | Émetteurs admissibles, chaîne de certification, format et source des CRL/révocations, fraîcheur, attributs nécessaires et critères d'admission. | G4Q vérifie les signatures et liens disponibles mais maintient HOLD sans reconnaissance de l'émetteur. |
| 7 | Quelle politique rend un vérificateur C132 indépendant et quelles incompatibilités s'appliquent ? | L'opérateur évalué ne peut se déclarer vérificateur indépendant; les 124 parcours conditionnels restent non démontrés. | Critères d'indépendance, juridiction, qualification, conflits d'intérêts, mandat et révocation du vérificateur. | La validation de laboratoire reste synthétique; Sigma/PRE demeure HOLD pour les actes dépendants. |

### Options et dépendances des questions 1 à 7

1. **Racine :** établir un certificat racine unique et une preuve d'acte vérifiable, puis en épingler l'empreinte; ou différer et laisser G4Q en HOLD. La preuve publique et l'acte de reconnaissance doivent provenir du processus constituant choisi.
2. **Pouvoirs :** limiter la racine à l'authentification des politiques G4Q prévues par le contrat; ou différer. Tout pouvoir plus large nécessite un contrat et une décision explicites. La racine ne décide pas l'exécution KX108.
3. **Cycle de vie :** garder le pin actuel et bloquer tout changement jusqu'à adoption d'une transition; ou faire définir et examiner un protocole de succession avant rotation. L'identité du successeur et la preuve de transition ne peuvent être inventées par le runtime.
4. **Registrar C655 :** désigner une autorité d'origine reconnue et son processus d'autorisation; ou ne désigner personne et maintenir l'inscription en HOLD. Il faudra l'acte du décideur compétent et le reçu natif reconnu.
5. **Publisher/témoin C675 :** reconnaître un témoin après vérification de sa clé, de son stockage indépendant et de sa juridiction; ou différer et rester au stade de requêtes candidates. Le témoin doit fournir sa clé publique et des éléments vérifiables de continuité indépendante.
6. **Émetteurs civils G4Q :** reconnaître un émetteur dans un périmètre et des scopes précis; ou n'en reconnaître aucun pour l'instant. L'émetteur légitime doit fournir attestation, chaîne publique, liaison identité-clé et état de révocation signé et courant.
7. **Vérificateur C132 :** reconnaître un vérificateur séparé après définition des incompatibilités et examen des éléments physiques, cryptographiques et administratifs; ou garder C132/PRE en HOLD. Le vérificateur indépendant produit lui-même son attestation, son mandat et les preuves de qualification.

Les décisions 1–7 sont des préconditions de constitution/admission et ne sont pas des autorisations KX108. Elles doivent être séparées d'une éventuelle ratification générale de la Constitution et de la validation juridique externe.

## Question historique distincte sur le seuil anti-retour-arrière (question 8)

La source historique `../DECISIONS_FONDATEUR_A_TRANCHER.md` formule une huitième question. Elle est conservée ici explicitement : le tableau 1–7 porte sur la racine et l’admission des autorités; cette question 8 fixe séparément le niveau d’assurance technique attendu. Elle ne modifie pas les sept décisions d’autorité et ne constitue pas une attestation.

**Question exacte :** « Quelle forme d’ancrage anti-retour-arrière sera exigée ? »

- **Déjà établi :** le checkpoint local vérifie l’intégrité et la continuité observables; il ne résiste pas, à lui seul, à la restauration d’un ancien état. Aucune garantie anti-rollback indépendante n’est démontrée.
- **À décider :** le niveau de garantie attendu parmi les contrats préparés : témoin externe reconnu avec état monotone durable hors runtime; composant matériel doté d’un compteur non restaurable et d’une attestation vérifiable; ou report de cette garantie, sans prétention anti-retour-arrière.
- **Paramètre technique :** type d’ancrage indépendant exigé et condition de reconnaissance du témoin/du composant.
- **Conséquences :** témoin externe ou matériel — préparer ensuite son intégration et vérifier ses preuves; report — conserver `ANTI_ROLLBACK_NOT_PROVEN` et laisser HOLD les transitions qui l’exigent. Aucun choix n’autorise seul un Writer ou une action KX108.
- **Preuve/acteur externe :** fournisseur ou témoin légitime doit fournir le reçu signé, l’identité et le statut de reconnaissance, ainsi que la preuve de compteur monotone/non-restaurable. Le fondateur ne fabrique pas cette preuve.

Il y a donc **sept décisions constituantes d’autorité (1–7) et une question distincte de seuil d’assurance (8)**. Les sept axes de consultation juridique restent un autre ensemble, destiné à un conseil qualifié.

## Preuves et actes distincts des décisions

- **Émetteur civil indépendant :** fournir une attestation au format défini par le contrat G4Q, chaîne publique, statut de révocation courant et signature vérifiable. L'émetteur est la source légitime; le constituant ne peut pas fabriquer cette preuve.
- **Liaison identité-clé :** preuve signée qui lie l'identité civile à la clé publique retenue, avec période et statut de révocation. Elle ne nomme pas le fondateur.
- **Provenance G4P :** préserver le reçu et son empreinte historiques déjà disponibles. Ne pas renouveler le challenge/nonce. Une preuve externe d'origine authentifiée n'est requise que si la politique constituante adoptée l'exige.
- **Attestation C132 :** mesure et contexte exacts, signature d'un vérificateur indépendant reconnu, mandat, période et révocation. Aucun acteur local ne peut la remplacer par une observation de l'opérateur.
- **Ancrage anti-retour-arrière :** service ou composant indépendant disposant d'un compteur monotone résistant à la restauration, avec reçu signé et journal de continuité. Aucune disponibilité matérielle ou tierce n'est constatée dans le checkout.
- **Validation juridique :** avis qualifié sur les dispositions et juridictions pertinentes, distinct de la ratification constituante.

## Ordre opératoire après décision légitime

1. Établir la politique constituante et les preuves de reconnaissance de la racine interne; conserver sa version et son acte de configuration.
2. Obtenir directement de l'émetteur civil reconnu l'attestation, la chaîne publique et la révocation; vérifier le format et la liaison identité-clé. Importer sans clé privée.
3. Vérifier les preuves G4P/Genesis déjà conservées sans nonce neuf; produire la liaison G4Q candidate, puis appliquer la politique reconnue. En cas de conflit, arrêt et HOLD.
4. Constituer l'autorité d'origine/registrar et sa décision de mandat; valider puis enregistrer via le mécanisme natif autorisé C655. La procédure de laboratoire n'est pas réutilisable comme acte souverain.
5. Publier l'état complet C655+C675 avec le signataire et le témoin reconnus; vérifier chaîne, fraîcheur, ancrage et résolution C875.
6. Obtenir l'attestation C132 auprès du vérificateur indépendant reconnu et vérifier identité/mandat/indépendance/révocation/contexte/anti-rejeu. Tant qu'aucun témoin anti-retour-arrière indépendant n'est disponible, le statut de résistance au rollback reste non prouvé.
7. Soumettre les règles et la transaction à Sigma, puis KX108 PRE. L'autorisation PRE exacte est indépendante de la ratification et des preuves d'autorité.
8. Toute activation, Writer ou POST réel nécessite ses propres préconditions natives, une autorisation KX108 valide et une décision explicite future. Aucun de ces actes n'est couvert par ce dossier.

## Ne pas redemander comme nouvelles décisions

- La séparation et la pluralité des pouvoirs déjà exprimées aux articles 29–36.
- Le fait qu'une preuve historique ne prouve pas sa fraîcheur actuelle.
- Le fait qu'une certification civile n'est pas une nomination constituante.
- Le fait que la confiance entre pairs ne confère pas d'autorité juridictionnelle.
- Les invariants d'exécution KX108 et l'interdiction d'activer Sigma/Writer sans autorisation.

Les choix constitutionnels futurs repertories dans `P1_R07B_CONSTITUENT_DECISIONS_REQUIRED.md` (articles 9, 19, 21, 22, 37-45, 50-52, 55 ter/quinquies, 57-60, 86, 93, 95 et autres) restent des travaux distincts; la mention historique de corps source manquants est perimee pour 55 ter/quater/quinquies, 57, 58, 60 et 86, dont les corps figurent dans les originaux V0.3. Les questions de fond ouvertes ne justifient pas de redemander les dispositions deja etablies.


## Dossier lisible pour la reprise S6

Les choix strictement requis et leurs options compatibles avec les contrats sont pr?sent?s sans r?examiner les articles 29?36 dans `../DECISIONS_FONDATEUR_A_TRANCHER.md`. Les preuves externes sont dans `../PREUVES_EXTERNES_A_OBTENIR.md`; la reprise apr?s d?cision est dans `../PROCEDURE_REPRISE_P1_S7.md`.


> Actualisation V0.3 : les corps des articles 55 ter/quater/quinquies, 57, 58, 60 et 86 sont pr?sents dans les sources de r?f?rence. Les mentions R07 de source manquante sont historiques et p?rim?es.



## Questions de droit a soumettre a un conseil qualifie (pas au fondateur comme arbitrages constituants)

La consultation juridique V0.3 enonce sept questions liees au produit et aux usages. Elles ne modifient pas les decisions constituantes deja consignees: (1) entite editrice/exploitante et porteur des engagements; (2) mandat de representation et opposabilite d'une revocation aux tiers; (3) partage contractuel et limites imperatives de responsabilite; (4) niveau de preuve ou signature necessaire par operation; (5) voies de recours applicables selon refus, suspension ou fermeture d'acces; (6) articulation juridique entre direction, pouvoir constituant interne, propriete intellectuelle, parts et cles; (7) regimes de transfert/conservation de donnees et obligations de signalement face aux secrets. Un conseil devra repondre pour le produit, les parties, les faits et les juridictions concretes. Le present dossier ne code aucune conclusion juridique presumee.

## Actualisation gouvernée — décisions de principe D1 à D8 validées

Le fondateur a explicitement validé dans la conversation de gouvernance les huit décisions de principe D1–D8, dans leur formulation et leur périmètre fournis. Cette validation clôt les huit questions de principe ci-dessous. Elle ne vaut ni ratification générale de la Constitution, ni signature cryptographique, ni reconnaissance effective d'autorité, ni autorisation d'exécution. Les choix concrets de configuration et les preuves qui matérialisent ces principes restent à préparer ou à recevoir; aucune décision de principe n'est redemandée.

| Décision | Principe désormais établi | Traduction native / état | Matérialisation encore requise |
|---|---|---|---|
| D1 | Le fondateur détient le pouvoir constituant initial selon l'article 31; la racine authentifie les actes mais n'est pas souveraine; KX108 garde l'admissibilité de l'exécution. | G4Q consomme une politique vérifiée par racine épinglée; le pin demeure vide et G4Q HOLD. Genesis/G4P sont conservés comme preuves historiques. | Acte constituant authentifiable, certificat public, empreinte reconnue et politique signée selon la procédure légitime; aucune clé privée n'est demandée à ce stade. |
| D2 | Le pouvoir constituant organise la gouvernance, sans contourner KX108, usurper un indépendant ni modifier ou effacer les preuves. | Séparation des rôles et frontière KX108 demeurent en place. | Paramètres signés des politiques et actes d'autorité, sans élargir les pouvoirs de la racine. |
| D3 | Réutilisation des preuves valides; cycle explicite de rotation, suspension, révocation, compromission et perte; l'histoire et le pouvoir du titulaire ne disparaissent pas avec une clé. | Lecteurs historiques et mécanismes candidats existent; pas de protocole de transition de racine admis. | Format de transition authentifié, acteurs reconnus, procédures de récupération et pièces publiques correspondantes. Ces paramètres d'exploitation ne rouvrent pas le principe D3. |
| D4 | C655 enregistre et conserve sans créer l'autorité; l'autorité compétente mandate; KX108 décide l'admissibilité d'exécution; aucune sur-délégation. | Cycle candidat et reçus de laboratoire raccordés au snapshot C675/C875; aucune inscription souveraine. | Politique reconnue d'origine/compétence et acte de mandat signé par l'autorité légitime avant enregistrement souverain. |
| D5 | C675 engage l'état complet par Merkle, preuves d'inclusion et continuité, publication/signature, témoin indépendant, confidentialité et HOLD en cas de divergence; Merkle seul ne prouve pas l'anti-rollback. | Le publisher natif C675 transporte désormais le sceau Merkle candidat dans son contexte signé; le résolveur C875 vérifie l'intégrité et les preuves d'inclusion. Publication de laboratoire seulement. | Signataire/publisher reconnu, témoin indépendant, reçu signé et conservation de continuité indépendante. |
| D6 | Plusieurs émetteurs civils peuvent être reconnus par juridiction/scope; identité civile, liaison identité-clé, autorité, authentification d'acte et exécution restent séparées; minimisation des données. | Le contrat G4Q vérifie chaîne, signatures, période, révocation et scopes derrière une politique signée; configuration candidate multi-émetteur préparée vide. | Attestation civile existante réutilisable si son format satisfait le contrat; attestation cryptographique de liaison identité-clé et chaîne/révocation seulement si absentes ou incompatibles. Aucun émetteur unique imposé. |
| D7 | L'indépendance C132 est structurelle (non-auto-vérification, clés séparées, indépendance administrative, isolement, mandat/compétence, mesures rejouables, traçabilité, résultats immuables); elle ne remplace jamais KX108. | Le consommateur C132 exige maintenant, en production, un profil d'indépendance complet et les références/empreintes associées dans la politique reconnue. Les preuves synthétiques restent laboratoire uniquement. | Vérificateur réel habilité et preuves d'indépendance correspondantes, admis par politique reconnue; pas d'intervention humaine répétitive si les conditions automatisables sont satisfaites. |
| D8 | Anti-retour-arrière cumulatif par Merkle, compteur monotone protégé, témoin indépendant, signatures, réplication et HOLD; plusieurs mécanismes sont permis; stockage local seul insuffisant. | Requête C132 prépare engagements de chaîne/Merkle, référence antérieure et familles de mécanismes admissibles. Statuts inchangés: `EXTERNAL_ANCHOR_PENDING`, `ANTI_ROLLBACK_NOT_PROVEN`. | Témoin reconnu ou compteur matériel non restaurable, état indépendant, reçus signés et preuve de continuité. Le mécanisme concret/fournisseur reste une configuration d'exécution, pas une remise en question du principe D8. |

### Formulation validée D1–D8 — conservée sans réduction de portée

#### D1 — Racine constituante

Le fondateur est titulaire du pouvoir constituant initial conformément à l'article 31.

La racine cryptographique représente et authentifie ce pouvoir.

La clé n'est pas elle-même souveraine.

Sa possession ne confère pas automatiquement les pouvoirs du fondateur.

Le certificateur civil ne constitue pas l'autorité fondatrice.

KX108 conserve son autorité exclusive sur l'admissibilité de l'exécution.

Réutiliser les actes, preuves et mécanismes Genesis/G4P déjà constitués.

#### D2 — Pouvoirs et limites

Le pouvoir constituant organise la gouvernance et peut :

- Constituer les autorités.
- Attribuer des mandats dans les juridictions compétentes.
- Définir les politiques de confiance.
- Reconnaître les autorités dérivées.
- Faire évoluer la Constitution selon sa procédure et ses invariants.

Il ne peut pas :

- Contourner KX108.
- Autoriser directement une exécution à la place de KX108.
- Usurper une autorité indépendante.
- Falsifier ou effacer les preuves.

La racine authentifie les actes constituants ; elle n'exerce pas elle-même ces pouvoirs.

#### D3 — Cycle de vie et fonctionnement nominal

Fonctionnement nominal :

- Réutilisation automatique des preuves reconnues, valides et applicables.
- Vérification des mandats et habilitations.
- Absence de sollicitation humaine répétitive inutile.
- Conservation des contrôles propres à chaque nouvelle opération.

Rotation :

- Transition authentifiée vers la nouvelle clé.
- Conservation de la continuité historique.

Suspension :

- Blocage temporaire des nouveaux actes concernés.

Révocation :

- Retrait définitif de la reconnaissance de la clé concernée.

Compromission :

- HOLD immédiat du périmètre affecté.
- Réévaluation des autorités dépendantes.

Perte :

- Procédure de récupération préétablie.
- Aucune recréation arbitraire de l'autorité.

La perte ou la révocation d'une clé ne signifie pas la disparition du pouvoir constituant de son titulaire.

Conserver les actes, preuves et responsabilités historiques.

La procédure cryptographique exacte de récupération doit respecter ces principes et les mécanismes authentiques existants.

#### D4 — Registrar C655

Séparer :

- L'autorité constituante, qui établit les règles.
- L'autorité compétente, qui attribue un mandat.
- C655, qui vérifie, enregistre et conserve.
- KX108, qui décide de l'admissibilité de l'exécution.

C655 ne crée pas l'autorité.

Vérifier l'origine, la juridiction, le périmètre, la durée, les droits, devoirs, limites et conditions de délégation.

Une autorité ne peut transmettre davantage de pouvoir qu'elle n'est habilitée à déléguer.

Automatiser l'enregistrement lorsque toutes les conditions sont satisfaites.

#### D5 — Ancrage C675 et Merkle

Décision explicite supplémentaire du fondateur : intégrer Merkle au mécanisme d'ancrage.

Construire ou raccorder :

- Engagement Merkle sur l'état complet du registre et de ses extensions.
- Preuves d'inclusion individuelles.
- Continuité vérifiable des états successifs.
- Publication automatique après modification légitime.
- Signature des états publiés.
- Attestation par un témoin indépendant.
- Vérification par les acteurs habilités.
- Confidentialité des informations sous-jacentes.
- HOLD du périmètre concerné en cas de contradiction.

Réutiliser MERKLE_SEAL et les primitives natives compatibles déjà présentes dans Obsidia.

Ne pas créer un moteur Merkle concurrent si les capacités nécessaires existent.

C675 et le témoin attestent les états ; ils ne constituent, ne modifient et ne révoquent aucun mandat.

Ne pas confondre intégrité Merkle et résistance au retour-arrière.

#### D6 — Certification civile G4Q

Reconnaître plusieurs émetteurs légitimes selon les juridictions.

Vérifier :

- Authenticité.
- Validité.
- Chaîne de confiance.
- Révocation.
- Périmètre de certification.

Séparer strictement :

- Certification d'identité civile.
- Liaison identité-clé.
- Constitution d'autorité.
- Authentification des actes.
- Admissibilité de l'exécution.

Réutiliser les preuves valides déjà admises.

Minimiser les données personnelles conservées.

Ne pas imposer un fournisseur unique.

La validation d'identité La Poste déjà obtenue doit être distinguée d'une éventuelle attestation cryptographique de liaison identité-clé.

Ne pas redemander les démarches déjà accomplies lorsqu'une preuve existante peut être légitimement consommée.

#### D7 — Indépendance C132

L'indépendance du vérificateur doit être démontrée structurellement.

Critères validés :

- Ne pas vérifier sa propre production.
- Clés et signatures distinctes.
- Absence de contrôle administratif par l'opérateur évalué.
- Environnement de vérification suffisamment isolé.
- Mandat et compétences correspondant au périmètre.
- Rejouabilité des mesures.
- Traçabilité des résultats et contradictions.
- Absence de pouvoir de modification des résultats évalués.
- Aucune substitution à KX108.

Le vérificateur peut être humain, institutionnel ou informatique, sous réserve de satisfaire les critères applicables.

Automatiser les vérifications lorsque les conditions sont réunies.

Ne pas imposer une intervention humaine systématique.

Ne pas confondre automatisation et indépendance.

#### D8 — Anti-retour-arrière

Intégrer une protection cumulative reposant sur :

- MERKLE_SEAL.
- Continuité des racines Merkle.
- Compteur monotone protégé contre la restauration.
- Témoin indépendant.
- Signatures cryptographiques.
- Réplication indépendante.
- HOLD automatique du périmètre affecté en cas de contradiction.

Le système doit rester compatible avec plusieurs mécanismes d'ancrage satisfaisant les garanties requises.

Ne pas imposer un fournisseur, une blockchain ou un matériel propriétaire unique.

Une preuve historiquement valide ne constitue pas nécessairement une preuve de l'état actuel.

Aucune garantie anti-rollback ne doit être déclarée acquise sur la seule base d'un stockage local restaurable.

### Questions humaines réellement restantes

Il n'y a plus de décision de principe D1–D8 à trancher. Les interventions futures se limitent à matérialiser les actes: fournir/faire reconnaître les artefacts publics et actes constituants selon la procédure choisie, recevoir les attestations provenant de leurs émetteurs légitimes, et désigner/admettre les acteurs réels (registrar, publisher/témoin, vérificateur indépendant) dans leurs périmètres respectifs. Le choix du témoin ou matériel anti-rollback concret est à établir selon D8 sans imposer de fournisseur. Aucune intervention n'est lancée par cette actualisation.

## D10-D12 ? décisions validées en conversation le 10 décembre 2026

Le fondateur a validé ces principes dans la conversation de gouvernance. Cette validation consigne le contenu des décisions, mais ne constitue ni une signature cryptographique, ni une ratification générale de la Constitution, ni une reconnaissance supplémentaire d’autorité, ni une activation. D1-D8 restent intactes. Le dossier de formalisation signée est préparé; aucune signature n’a été lancée.

### D10 ? Article 5

Les douze interdictions fondamentales validées sont : I-01 atteinte injustifiée à l’intégrité physique; I-02 atteinte abusive à l’intégrité psychologique; I-03 manipulation de la volonté; I-04 exploitation intentionnelle d’une vulnérabilité; I-05 privation illégitime de liberté; I-06 appropriation illégitime des droits d’autrui; I-07 usurpation d’identité ou d’autorité; I-08 falsification intentionnelle de la réalité ou des preuves; I-09 abus d’autorité; I-10 atteinte injustifiée au vivant et à l’environnement; I-11 contournement des interdictions constitutionnelles; I-12 auto-attribution illégitime de pouvoirs.

Leur qualification s’appuie sur les six dimensions de l’article 6 : intention, contexte, autorité, action, causalité et conséquences. Les législations contextualisées déterminent les conditions particulières dans les limites constitutionnelles. Aucune législation particulière n’est inventée par le runtime.

### D11 ? Article 19

Les six dimensions validées sont : fiabilité informationnelle, confiance contextualisée, persona, compétence, habilitation et risque causal. Elles peuvent interagir en conservant chacune leur sens; elles ne sont jamais fusionnées en score social général. La compétence n’est pas une habilitation; la confiance n’efface pas le risque causal; la persona ne mesure pas la valeur d’un individu; aucun score ne crée autorité ou dérogation. Formules, seuils et méthodes d’évaluation relèvent des contrats techniques et politiques contextualisées. Les métriques historiques ne sont réutilisables que si provenance et correspondance sont établies; aucun mapping ni formule n’est présumé.

### D12 ? Article 44

Les principes validés sont : D12.1 reconnaissance des droits économiques de la famille fondatrice; D12.2 possibilité de transmission patrimoniale aux héritiers; D12.3 affectation d’une partie de la richesse au bien commun; D12.4 séparation entre propriété économique et autorité constitutionnelle; D12.5 impossibilité d’acheter une dérogation constitutionnelle; D12.6 pourcentages et modalités déterminés dans une législation économique spécifique. Aucun pourcentage, droit individuel, actif, héritier ou opération économique n’est établi ici. L’hypothèse historique de 20 % reste non adoptée.

### Formalisation et état

Les actes signés D1-D8 ne sont pas modifiés. Pour formaliser D10-D12, le fondateur devra relire le présent texte, approuver les octets canoniques préparés selon le contrat constituant natif, puis signer lui-même au moyen du dispositif autorisé. Le reçu cryptographique correspondant devra être vérifié avant toute admission ultérieure. Aucun acte, signature ou nonce n’a été créé pendant cette passe.

`D10_D12_CONVERSATIONALLY_VALIDATED=TRUE`; `D10_D12_CRYPTOGRAPHICALLY_SIGNED=FALSE`; `CONSTITUTION_RATIFIED=FALSE`; `SOVEREIGN_ACTIVATION=HOLD`.


## Addendum S22 ? cl?ture de signature D10?D12 (2026-12-10)

Le dossier humain `C:\Users\User\ObsidiaP1Human\D10_D12_20261210_153539_160` et ses six artefacts sont archiv?s sous `P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/`. Re?u `f1ceddfb800ccdcae6fd3a5afc0f7b06a9f4c3e975ed32bfa3a1042de88bb587` : `CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID`; nonce consomm?. D10?D12 sont d?sormais **personnellement sign?es** et **cryptographiquement v?rifi?es selon le re?u**. La signature RSA a ?t? d?clar?e v?rifi?e ind?pendamment hors machine par le fondateur; cette passe n'a pas relanc? `signature-verify`. Voir `ARTEFACTS_SHA256.json` pour les empreintes des copies.

Cette mise ? jour remplace le statut ? non sign?es ? de la section historique ci-dessus, sans modifier l'acte original. La qualification de l'autorit? constituante reste non ?tablie (le re?u indique autorit? non qualifi?e/non enregistr?e/non activ?e et `authorizing=false`). Il ne s'agit ni d'une autorisation d'int?gration, ni d'une ratification : `G4Q_CIVIL_ADMISSION=HOLD`, `CONSTITUTION_RATIFIED=FALSE`, `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`.
