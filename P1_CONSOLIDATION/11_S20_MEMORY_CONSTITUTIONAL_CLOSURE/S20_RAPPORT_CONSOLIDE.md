# P1-S20 — Fermeture du raccordement mémoriel constitutionnel

Date : 10 décembre 2026. S20 reprend S19 sans modifier ni reconstruire les sources X138/X143. Le périmètre fonctionnel et commercial publié au commit `8215e4d475df5c70e7715f655bfb14eaf7d861c4` est préservé. Les 55 fichiers natifs sélectionnés, leurs origines A/B et leurs empreintes restent dans `10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV/SELECTION_MANIFEST.json`.

## Résultat exécuté

Un connecteur P1 candidat compose l'association F10 avec le résolveur natif `resolve_c875_mandate_chain` et le résolveur natif `resolve_c875_reciprocal_jurisdictions`. Il lie chaque référence de checkpoint au domaine mémoriel, à la juridiction, au contexte et à la finalité exacts; conserve la provenance; sépare les références d'identité du contenu cognitif et des contributions d'apprentissage; refuse les divergences de domaine ou de contexte; et exige une relecture des droits actuels pour consultation/réutilisation.

Le comportement est fail-closed : une chaîne C875 candidate n'est pas active et ne libère donc aucun contenu. Un couple de juridictions est résolu indépendamment, sans union de droits, transfert, préséance ni donnée transmise. La conservation technique est un état distinct qui ne consulte ni ne réutilise le contenu et n'effectue pas de persistance par ce connecteur. La réutilisation exige une politique reconnue et un examen d'anonymisation reconnu, absents ici. L'admission de connaissances reste HOLD et séparée.

Ce raccord est une construction candidate locale, non une intégration runtime ou un nouvel organe F10. Les sources historiques X143 restent inchangées. Les patrimoines individuel, professionnel, organisationnel et collectif ont des identifiants distincts; la compatibilité effective dépend toujours des droits de la juridiction correspondante. Aucun droit n'est transféré entre espaces.

## Frontières constitutionnelles observées

- **Article 18 :** la référence d'identité est tenue hors des objets cognitifs et de contribution d'apprentissage. Le contrôle structurel détecte une identité explicite dans ces objets, mais ne prouve pas l'absence de ré-identification indirecte. Aucune anonymisation, authenticité de preuve ou conformité juridique n'est déduite.
- **Article 60 :** `INDIVIDUAL`, `PROFESSIONAL`, `ORGANIZATIONAL`, `COLLECTIVE` ne sont pas interchangeables. Une demande liée à une autre juridiction ou à un autre domaine est refusée. Le résolveur C875 existant relit séparément les chaînes; ses sorties de laboratoire restent non actives.
- **Association :** checkpoint, contexte, finalité, juridiction, domaine et références de provenance sont liés ensemble. Le mauvais contexte est refusé avant consultation.
- **Droits actuels :** une absence de chaîne C655/C675/G4Q/Genesis reconnue, une expiration ou révocation, une divergence de portée ou le statut candidat non actif refuse la restauration. Le test natif S11 démontre également le cycle de restrictions/suspension/révocation et la prise en compte de l'état courant en base SQLite temporaire de laboratoire uniquement.
- **Conservation / consultation / réutilisation / admission :** quatre opérations séparées. La persistance technique F10 démontrée en S19 n'est pas une consultation ni une admission. Aucun Writer réel et aucune écriture canonique ne sont appelés ici.
- **Juridictions croisées :** le résolveur natif détecte les extrémités manquantes/divergentes et ne choisit pas de priorité. Une politique de transfert propre au cas d'usage et sa preuve reconnue restent requises.

## Qualification des sources

Les archives A et B conservent leurs SHA-256, manifestes, résultats d'intégrité et statut `LOCAL_CANDIDATE_NOT_AUTHENTICATED` dans le dossier S19. Cela établit l'intégrité par rapport aux manifestes reçus et le fonctionnement observé dans le laboratoire; cela n'établit ni l'origine Git historique, ni la reconnaissance de l'auteur/de la source, ni l'autorisation d'intégration. Voir `DOSSIER_QUALIFICATION_SOURCES.md`.

Une signature créée aujourd'hui pourrait authentifier un acte nouveau et sa portée. Elle ne prouverait pas rétroactivement que l'archive provient d'un dépôt, d'un auteur ou d'un commit historique donné.

## Dépendances et blocages exacts

- `x137_memory_store.json.original` est lu par `_historical_state()` dans `x137_memory_continuity_runtime.py`, utilisé par le contexte X137 et le bridge normal-turn; le même runtime sert aussi la restauration historique X131–X137. Il n'est pas requis par les six fonctions F10 démontrées en S19 ni par le raccord constitutionnel minimal construit en S20. C'est une dépendance du parcours historique X137, hors périmètre minimal P1. Ne pas le recréer.
- `lexicon.db`, les six modules périphériques non résolus, les serveurs UCR et Qwen n'ont pas été requis par les fonctions et consommateurs retenus. Pas de recherche ou collecte additionnelle.
- L'authentification de provenance et l'autorisation d'intégration restent distinctes de l'intégrité et de la réussite des tests.
- Consultation/réutilisation réelles restent HOLD faute d'une chaîne actuelle C655/C675/G4Q reconnue et de politiques applicables à la juridiction.
- La réutilisation pour apprentissage collectif reste HOLD faute de politique d'anonymisation et de preuve de ré-identification évaluées par un acteur reconnu.
- La formalisation constituante D10–D12 reste non établie par les artefacts T97 consultés : le dossier existant couvre `INITIAL_INTERNAL_AUTHORITY_DECLARATION`, a une échéance passée et un nonce consommé. Son reçu valide sa signature sur cette portée seulement; il ne vaut pas signature D10–D12, admission d'identité civile, autorisation ni activation.
- Aucun blocage cognitif périphérique ou effet sur réponse finale n'est promu en prérequis P1; la mesure MEMZUM est hors périmètre S20.

## Reprise indépendante et maturité

La construction de décision candidate Article 5/19/44 déjà présente a été conservée; sa suite ciblée sera incluse dans la validation consolidée. D10–D12 restent validées en conversation et non signées. Pour une formalisation, le fondateur doit examiner les octets canoniques D10–D12 dans la portée exacte, obtenir un dossier/nonce frais via le workflow constituant natif puis signer lui-même. Aucun nouveau nonce ni aucune signature n'est créé par S20. La matrice de maturité des dispositions ne change pas.

Les interventions humaines nécessaires avant une intégration future sont limitées à : (1) revue indépendante et reconnaissance de provenance par le mainteneur/autorité légitime de la source; (2) décision humaine explicite d'intégration, avec périmètre, commit cible et empreintes exactes; (3) le cas échéant, formalisation D10–D12 par le fondateur via le workflow natif, sans confondre cet acte avec une autorisation technique d'intégration; (4) fourniture/reconnaissance des mandats et politiques courants par les autorités compétentes de chaque juridiction; (5) pour une réutilisation collective, examen de confidentialité/anonymisation au regard d'une politique reconnue. Aucun de ces actes n'est exécuté dans cette passe.

## Validation et invariants

La validation S20 est consignée dans `S20_RESULT.json` et les journaux liés, après exécution des tests du connecteur, du cycle C655/C675/C875, des constructions D10–D12 et des tests X143 retenus en S19. Les 192 `CERTIFIED_PASS` historiques ne sont pas réutilisés comme résultat S20. La régression globale n'est pas présentée comme relancée.

`KX108 mère intacte`; D1–D12 préservées; registres actifs intacts; aucun Writer réel; aucune admission automatique; aucune activation souveraine; aucun commit/push; `FREEZE=HOLD`; `RELEASE=HOLD`. Aucune maturité officielle n'est promue.
