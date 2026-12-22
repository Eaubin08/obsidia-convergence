# P1-S22 — Clôture des raccordements techniques engagés

## Constructions et connexions vérifiées

| Parcours existant | Producteur → consommateur | Entrées / sorties contractuelles | Dépendances et HOLD | Autorité / preuve attendue |
|---|---|---|---|---|
| Articles 18/60 — checkpoint natif | F10 `build_fractal_checkpoint` / `persist_fractal_checkpoint` → F10 `reload_fractal_checkpoint` / `associate_checkpoint` → gate S20 `validate_memory_binding` / `evaluate_memory_operation` | Checkpoint ID et corps F10; binding `P1_MEMORY_CONTEXT_BINDING_V1` (identité séparée, domaine, contexte, but, juridiction, cognition, contribution d’apprentissage, provenance). Sortie : binding contrôlé et décision de consultation fail-closed. | F10 S19, gate S20 et résolveur C875. HOLD sur binding invalide, espace ou contexte divergent, absence/expiration/révocation/non-activation du mandat, politique de transfert absente. | KX108 conserve l’admissibilité. Hash et rejeu testés en laboratoire; preuve de mandat actif attendue du registre reconnu, jamais inférée du checkpoint. |
| Article 65 — continuité de casquette | F10 checkpoint/association → adaptateur S21 → gate S20 et résolveur C875 demandé sous la casquette courante | Référence d’identité distincte du corps, même domaine individuel/juridiction/but, `function_ref` et opération de lecture de la casquette courante. Sortie : association de continuité candidate; état courant des droits recalculé. | Contrat S20 exact du binding conservé comme contexte source; contextes source/destination liés séparément. HOLD sur juridiction différente, identité ou opération divergente, C875 non résolu/non actif. | Aucune restitution, transmission ou admission. Le test rechargé en second processus confirme le lien; la preuve C875 active reste le blocage de consommation. |
| Article 73 — signalement interne | Caisson `forbidden_signals` → bridge `route_incident_review_to_sigma` → signal passif/Sigma en lecture seule → rapport Article 73 et revue C875 | Références de signal, sujet, preuves et requête C875 avec l’opération `ARTICLE73_REVIEW_OPERATION`. Sortie : rapport candidat lié, vérifiable et dirigé vers une revue compétente. | Fonctions natives et consumer du bridge déjà présents; HOLD si références/preuves ou droit de revue C875 manquent. | Aucun dispatch externe, HOLD actif, faute, sanction ou décision d’organisation. La preuve attendue pour effet réel est un C875 actuel d’autorité compétente et la décision humaine propre à la juridiction. |

Le test S22 exerce réellement les six frontières de stockage/rechargement pertinentes sans changer F10 : persistance technique dans `tmp_path`, restauration et validation dans un processus enfant, puis association locale. Le binding est contrôlé par le gate S20; la demande C875 est liée à la nouvelle casquette et réévaluée. Le résultat observé est `HOLD`, payload non libéré, données non transférées, connaissances non admises. Les tests de domaine refusent aussi les transferts individuels vers les espaces professionnel, organisationnel et collectif.

L’article 73 n’exige pas un nouvel organe : son producteur, bridge et consommateur existaient déjà. Les tests natifs d’intégration ont confirmé le rapport Article 73 via C875 et le refus lorsque l’opération de revue ne figure pas dans le mandat candidat.

## Réconciliation des états

La matrice R08 avait deux `IMPLEMENTED_NOT_CONNECTED` : articles 65 et 73. Leur raccordement est désormais consommé par les destinations natives et le comportement de refus est démontré. Dans le snapshot S22, ils passent à `CONNECTED_NOT_DEMONSTRATED`; les limitations de droits actuels et d’autorité empêchent une démonstration fonctionnelle complète.

| État exclusif | R08 | Delta S22 | S22 |
|---|---:|---:|---:|
| Documented only | 10 | 0 | 10 |
| Contract defined | 1 | 0 | 1 |
| Implemented not connected | 2 | -2 | 0 |
| Connected not demonstrated | 36 | +2 | 38 |
| Functionally demonstrated | 25 | 0 | 25 |
| Formally proven | 0 | 0 | 0 |
| External dependency | 9 | 0 | 9 |
| Constituent decision required | 22 | 0 | 22 |
| **Total** | **105** | **0** | **105** |

Le chiffre historique de 67 n’est pas une catégorie de maturité définie par la matrice R08. Il correspond numériquement à `105 - (36 CONNECTED_NOT_DEMONSTRATED + 2 IMPLEMENTED_NOT_CONNECTED) = 67`, c’est-à-dire au complément de ces deux classes techniques dans le snapshot R08. Ces 67 comprennent 25 dispositions fonctionnellement démontrées et 42 autres réparties entre documentation (10), contrat (1), dépendance externe (9) et décision constituante (22). Ils ne signifient donc ni 67 démonstrations, ni 67 preuves formelles, ni 67 activations. En S22, les deux lignes changent de sous-classe technique mais le total des 38 lignes non démontrées reste 38; `FUNCTIONALLY_DEMONSTRATED=25` et `FORMALLY_PROVEN=0` restent inchangés.

La matrice de consolidation distingue aussi les axes non exclusifs : texte constitutionnel présent, contrat, implémentation, connexion, démonstration, qualification de preuve, preuve formelle et activation. Un `YES` sur un axe documentaire n’est pas une promotion sur l’axe fonctionnel.

## Articles 17, 25, 26, 27 et 52 — fermeture locale et frontières externes

Les chemins locaux existants restent les seuls employés : séparation et vérification de classes de preuve G4Q/C132 (17); enveloppes d’observation/contextes (25); revue contextuelle sous politique propre à l’usage, sans détecteur ni seuil universel inventé (26); résolution séparée des juridictions et mandats via C655/C675/C875 (27); spine transactionnel et gate C132/PRE/POST (52). Aucune nouvelle preuve, identité, politique, observation ou attestation n’a été générée. Les tests de construction vérifient les frontières locales; les sorties qui demandent un acteur, mandat, politique ou témoin réel restent HOLD.

## D9, décisions signées et interventions humaines

D9 dispose d’un contrat et d’un dossier d’architecture distincts (`INTEGRATION_KX108_STANDALONE_D9.md`). Les sources le qualifient de **décision architecturale**, non de nouvel article constituant : il ne modifie ni D1–D8 signées, ni le texte de la Constitution. Aucun acte constituant séparé ni signature D9 n’est requis par la règle documentée. Sa sortie autonome reste candidate, non autorisante, et ne remplace jamais KX108. La formalisation d’une future modification constituante de la portée de D9 exigerait un acte distinct, qui n’est pas établi comme décision du fondateur dans les sources examinées.

Interventions restantes, regroupées sans les déclencher :

1. **Fondateur — D10–D12 :** relire `12_S21_CONSTITUANT_CONVERGENCE/ACTE_D10_D12_CANDIDAT.json`, vérifier son SHA-256 `2334bd6d707e152f018739f086b4d28067f15c423f588b3f380a79d67531bcad`, fournir les références d’identité et de certificat public reconnues, préparer un nonce frais avec le script/CLI indiqués dans `12_S21_CONSTITUANT_CONVERGENCE/PROCEDURE_UNIQUE_HUMAINE_ET_COMMANDES.md`, signer personnellement, puis importer et vérifier avec une base replay neuve. Aucune signature T97 ne convient; aucune signature n’est lancée.
2. **Autorité/mainteneur de source :** si les octets S19/X143 doivent être reconnus ou intégrés, reconnaître séparément leur provenance historique et leur périmètre exact. Une reconnaissance courante hash-bound ne sera pas une provenance Git rétroactive; elle ne sera pas non plus une autorisation d’intégration. Les sources restent `LOCAL_CANDIDATE_NOT_AUTHENTICATED`.
3. **Acteurs compétents propres à l’usage :** seulement avant les flux concernés, fournir ou reconnaître identité-clé/émetteur et révocation (17), capacité et provenance d’observation (25), évaluation du risque selon une politique contextualisée (26), mandat organizationnel (27), ou témoin indépendant et état anti-retour-arrière vérifiable (52). `G4Q_CIVIL_ADMISSION=HOLD`.

D9 ne crée pas une intervention de signature supplémentaire. La seule formalisation constituante déjà arbitrée encore à matérialiser dans ce périmètre est D10–D12; cela ne bloque pas la poursuite du développement produit sous le scope publié.

## Conditions de reprise du développement produit

Le périmètre publié définit la première commercialisation par la gouvernance universelle des infrastructures existantes et l’optimisation organisationnelle avec une profondeur de démonstration progressive; l’autonomie infrastructurelle constitue la trajectoire avancée. S22 conserve ce périmètre exact au commit [`8215e4d475df5c70e7715f655bfb14eaf7d861c4`](https://github.com/Eaubin08/obsidia-convergence/blob/8215e4d475df5c70e7715f655bfb14eaf7d861c4/PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md). Aucun raccordement de ce laboratoire ne vaut autorisation d’intégration opérationnelle. La poursuite du travail produit dans ce périmètre ne dépend ni de la ratification globale, ni de l’activation souveraine des sources S19, ni de la fin de cognition périphérique. Les fonctions qui requièrent identité civile admise, mandat actif, preuve d’observation, politique de confidentialité ou témoin indépendant doivent rester désactivées/HOLD jusqu’à leurs preuves propres. L’acte D10–D12 peut être formalisé en parallèle et n’est pas un prérequis technique pour développer sous le périmètre publié.

## Validation consolidée

- 43 suites P1 existantes, auxquelles s’ajoutent les gates mémoire S20 et les validations S21/S22 : **296 tests réussis, 13 sous-tests réussis, 0 échec**.
- Deux suites X143 retenues en S19 : **18 réussis, 0 échec**.
- Aucun serveur UCR/Qwen n’a été lancé; aucun test historique `CERTIFIED_PASS` n’a été compté comme nouveau résultat.
- Ces validations couvrent les constructions présentes dans le checkout; elles ne constituent pas une régression de tous les dépôts ni une preuve formelle ou souveraine.

Commandes rejouables depuis les racines indiquées :

```powershell
# assembly/g1_g2_runtime_v1
$p1TestPaths = @(Get-ChildItem tests\integration -Filter 'test_p1_*.py' | ForEach-Object { $_.FullName })
$p1TestPaths += @('..\..\P1_CONSOLIDATION\11_S20_MEMORY_CONSTITUTIONAL_CLOSURE\tests\test_p1_memory_constitutional_gate_v1.py', '..\..\P1_CONSOLIDATION\12_S21_CONSTITUANT_CONVERGENCE\tests\test_p1_s21_candidates.py')
python -m pytest $p1TestPaths -q

# P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV
python -m pytest tests/test_brody_memzum_activation_c2b_m2a.py tests/test_brody_memory_retrieval_query_c2b_m4b2b_p2a.py -q
```

Commandes rejouables depuis les racines indiquées :

```powershell
# assembly/g1_g2_runtime_v1
$p1TestPaths = @(Get-ChildItem tests\integration -Filter 'test_p1_*.py' | ForEach-Object { $_.FullName })
$p1TestPaths += @('..\..\P1_CONSOLIDATION\11_S20_MEMORY_CONSTITUTIONAL_CLOSURE\tests\test_p1_memory_constitutional_gate_v1.py', '..\..\P1_CONSOLIDATION\12_S21_CONSTITUANT_CONVERGENCE\tests\test_p1_s21_candidates.py')
python -m pytest $p1TestPaths -q

# P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV
python -m pytest tests/test_brody_memzum_activation_c2b_m2a.py tests/test_brody_memory_retrieval_query_c2b_m4b2b_p2a.py -q
```

État final : KX108 mère inchangée; aucun Writer réel; aucun registre actif modifié; aucune activation souveraine; aucune admission automatique; aucune signature exécutée; aucun commit/push. `CONSTITUTION_RATIFIED=FALSE`, `FREEZE=HOLD`, `RELEASE=HOLD`.

## C655 D4 registrar and contextual relationship validation (2026-12-11)

Etienne Aubin (`FOUNDER-ETIENNE`) remains the initial internal Obsidia registrar. The preparatory mandate allows partial or complete delegation of the registrar function to Obsidia employees with a current, independently verified organization relationship. The parent registrar mandate remains usable separately. Subdelegation is never implicit. Customer-company registrars use the same C655/C675/C875 mechanism, with their own competent authority, policy, relationship, contract and jurisdiction.

No universal fixed duration is imposed. The D4 dossier provides separate, unexecuted command variants for `FIXED_TERM` and `INDEFINITE`. An indefinite mandate omits `--expires-utc` and requires a start time and contextual basis references; it remains revocable and subject to current restrictions, suspension, revocation and required relationship evidence. Child mandates must fit inside the parent's time, rights, function, jurisdiction, organization, contract and mission bounds.

A functional gap was corrected: a personal registrar parent could require an employment relationship without binding the child to one organization. The shared mandate contract and CLI now carry `delegated_organization_ref`; C655/C875 refuses an unset reference or a child organization that does not match it. Organization-held parent mandates are also bound to their own holder reference. The canonical Obsidia organization reference is not present in the authoritative inputs reviewed; it remains missing from the D4 candidate and blocks real employee delegation until established.

The targeted functional validation passed: **69 tests, 0 failures**, across S11, S4, S12, S13, the admin CLI and the new S22 contextual cases. Synthetic lab cases cover fixed and indefinite mandates; parent/child time bounds; current, absent, expired, inactive/departed and revoked organization evidence; partial and complete delegation with parent rights retained; implicit subdelegation refusal; and strict Obsidia/client scope separation. C875 consumes the current relationship review. These results remain synthetic and non-authorizing; organization evidence and lifecycle fixtures are `LAB_ONLY`.

The personal key-generation commands are in [C655_REGISTRAR_KEY_CEREMONY_COMMANDS.md](C655_REGISTRAR_KEY_CEREMONY_COMMANDS.md). They have not been executed. No key, certificate, signature, mandate, registry entry or activation was created by this pass.

See [C655_CONTEXTUAL_VALIDATION_RESULT.json](C655_CONTEXTUAL_VALIDATION_RESULT.json), [C655_REGISTRAR_D4_MANDATE_PREPARATION.json](C655_REGISTRAR_D4_MANDATE_PREPARATION.json), and [S22_C655_RECEIPT_EMITTER_DELTA.json](S22_C655_RECEIPT_EMITTER_DELTA.json) for the machine-readable proof records. The test run did not mutate active registries and did not reopen F10 or D1-D12.


## Succession G4Q v2 et reprise des preuves civiles (2026-12-11)

La politique successeur v2 a ?t? sign?e personnellement, import?e et v?rifi?e. Le corps canonique a pour SHA-256 `a39a408f58152eb1c1fd5762941a3c5595209c5aa8029c9414fab545914e7835`; le fichier candidat sign? a pour SHA-256 `162d0f647689ce45435bc213773e09f438f9c36bd48a20d2c3f8d433040a95c5`. Les deux enveloppes v1 conserv?es restent distinctes et inchang?es; v2 ?tablit le lien de succession et pr?serve D1-D8. Le contr?le de succession est d?sormais appel? par la revue d'?vidence G4Q, le consommateur d'origine C655, le r?solveur D4, les chemins KX108 et la CLI `g4q-admit` (historique transmis par `--policy-predecessors`).

La validation cibl?e succession + Genesis passe : **21 tests, 0 ?chec**. Elle d?montre le refus d'une ?quivoque m?me policy_id/version, d'un successeur dont la signature ne v?rifie pas et d'une politique op?rationnelle pr?sent?e sans historique. Le r?solveur D4 reconna?t le mandat exact `a7e4365307401c13c73e53370ca7b275e17f8b03578a075f8b0383616e4fb81a`, la juridiction interne et la cl? registrar; son r?sultat est non autorisant et le mandat reste non enregistr?/non ancr?. La signature et le hash du r?sultat D4 fourni (`80e81ef8bf99cae8cedcbffcee3e40919c11fa8b92ffc2167ae41b4f02b0c7b9`) correspondent.

**G4Q civil reste HOLD.** La politique v2 ne reconna?t aucun issuer (`issuers=[]`). L'e-mail La Poste existant est un avis d'activation de compte num?rique (25 novembre 2026; 72 015 octets; SHA-256 `a14d6900c3d382052b52f7d2dd188a33d6c11ed6278785722c48e227719a6841`); le message n'a ni pi?ce jointe ni partie S/MIME et ne contient pas l'attestation G4Q ou la liaison identit?-cl? attendue. Genesis authentifie l'acte D4, pas l'identit? civile. G4P prouve uniquement une possession historique : cha?ne cryptographique valide, mais aucune identit? civile v?rifi?e, aucun binding G4Q ind?pendant, aucun snapshot de r?vocation courant et aucune ancre de confiance enregistr?e.

Les seules entr?es bloquantes pour une admission civile sont : (1) qualification et reconnaissance de port?e d'un issuer comp?tent dans une politique G4Q versionn?e, (2) attestation civile sign?e par cet issuer, (3) `FounderKeyBinding` sign? liant `FOUNDER-ETIENNE` au certificat existant, ? l'audience et ? un nonce frais, (4) `RevocationSnapshot` sign? et courant, puis (5) consommation native avec anti-rejeu. Les producteurs de ces preuves sont l'issuer et l'autorit? politique comp?tents; aucune commande locale ne peut les fabriquer. Apr?s r?ception et reconnaissance explicite de l'issuer, la proc?dure native existante est `founder g4q-admit --evidence-package <paquet> --policy <politique-v2-ou-successeur-admis> --policy-predecessors <liste-enveloppes-v?rifi?es> --expected-nonce <nonce-autoris?-frais> --replay-db <base-candidate-autoris?e> --output <nouveau-re?u>`. Elle n'est pas ex?cutable aujourd'hui faute de ces pr?conditions.

Le Merkle local et la progression sign?e de version ?tablissent la liaison historique disponible; **`ANTI_ROLLBACK_PROVEN=False`** reste inchang? faute de compteur monotone prot?g?, t?moin ind?pendant, r?plication ind?pendante et ancrage courant requis par D8. Aucun registre actif, droit d'ex?cution ou ?tat de ratification n'a ?t? chang?.

Artefact d'examen natif : `CANDIDATES/C655_G4Q_POLICY_V2_NATIVE_CONSUMER_AND_CIVIL_EVIDENCE_REVIEW.json`.


La validation par appels consommateurs couvre fonctionnellement le r?solveur D4, la preuve d?origine C655 et l??valuateur KX108. Le chemin du v?rificateur de preuve G4Q et la propagation de `--policy-predecessors` par la CLI `g4q-admit` sont raccord?s et fail-closed par code; aucune admission de bout en bout n?a ?t? tent?e faute d?un paquet civil d?issuer reconnu. Cela reste une limite de preuve, pas un succ?s d?admission.


La r?conciliation locale G620/G625/G628 de la campagne G633 confirme ?galement les limites de port?e : G620 est documentaire/local sans signature de re?u ni attestation ind?pendante; RFC3161 G625 atteste l?int?grit? et l?existence des octets de cl?ture ? l?instant certifi?, pas la v?rit? de l?identit?; G628 porte sur la cha?ne TSA/r?vocation historique, pas sur la cl? fondatrice. Le hash G4Q d?clar? dans G620 ne correspond pas ? la proposition publique r?cup?r?e et l?objet exact demeure absent; l??cart reste non r?solu. Ces artefacts sont conserv?s comme provenance de port?e limit?e, pas promus en preuve civile G4Q.

## Challenge natif G4Q raccord? ? g4q-admit (2026-12-11)

Le producteur `founder g4q-challenge-prepare` est ajout? au CLI natif. Il n'?met qu'apr?s v?rification de la politique constituante sign?e et de sa succession, de l'?metteur et de ses scopes `HUMAN_IDENTITY_TO_KEY`/`REVOCATION`, de sa juridiction et de sa cha?ne de certificats. Le challenge lie l'identit?, le certificat DER et le SPKI concern?s, l'?metteur et sa cl?, la juridiction, la port?e, la finalit?, l'audience, le nonce, la fen?tre temporelle, la politique/version/hash et la cha?ne de certificats. Son ?mission est enregistr?e dans le magasin local candidat. `founder g4q-admit` exige d?sormais le challenge et l'historique sign? des pr?d?cesseurs; il v?rifie les octets et contextes exacts avant la consommation unique du nonce. Le magasin est SQLite local candidat : il ne prouve pas une r?sistance ind?pendante au rollback D8.

La validation cibl?e combin?e passe : **48 tests r?ussis, 0 ?chec**, incluant les suites G4Q Genesis, succession, D5-D8 et CLI. Le parcours positif traverse les deux commandes natives avec une politique, une cha?ne d'?metteur, une attestation et des cl?s synth?tiques de laboratoire; il produit un r?sultat candidat non autorisant et consomme le nonce une seule fois. Les refus v?rifi?s couvrent challenge expir?, rejeu, substitution de cl? ou d'identit?, ?metteur absent de la politique, certificat r?voqu? et divergence de port?e. Ces r?sultats ne sont pas des preuves civiles.

La politique v2 r?ellement conserv?e contient **z?ro ?metteur**. Aucune attestation r?elle n'est admise et aucune politique v3 n'a ?t? pr?par?e. Les pi?ces ? obtenir de l'?metteur comp?tent sont d?taill?es dans [G4Q_CHALLENGE_LIFECYCLE_VALIDATION.json](CANDIDATES/G4Q_CHALLENGE_LIFECYCLE_VALIDATION.json) : preuve de comp?tence et de juridiction; cha?ne X.509 publique, r?f?rence de r?vocation et correspondance de cl? ? la politique explicitement reconnue; attestation d'identit? sign?e; `FounderKeyBinding` sign?; snapshot de r?vocation courant sign?; puis consommation native apr?s reconnaissance de l'?metteur.

L'?cart historique reste **non r?solu faute de l'objet source**. La valeur d?clar?e `7ee041686276e4ed3d2ef4876f5093c1693988ecad03de5e93742abb006b0b7b` n'a pas ?t? retrouv?e dans les 16 racines de campagnes locales cibl?es (27 243 fichiers, 53 archives). La proposition publique r?cup?r?e a le hash d'octets `23875eb32c0127508768962915addb047ec8adab62bb528fca8e5a0b7fdc19cc` et le hash JSON canonique `fff709a774c3cb7d03480edd64b384bffc6a11751f8be0f93340617ca4d2836a`; ni l'un ni l'autre ne correspond ? la d?claration. Les deux valeurs sont pr?serv?es, sans reconstruction ni substitution. Il faut retrouver la pi?ce G4Q structur?e originale ou une copie octet pour octet avec contexte de cha?ne de conservation.

`ANTI_ROLLBACK_PROVEN=False`, `G4Q_CIVIL_ADMISSION=HOLD`, `CONSTITUTION_RATIFIED=FALSE`, `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`; aucun registre actif, cl?, signature r?elle ou Writer n'a ?t? touch?.

## Reprise cibl?e C675/C875 : deux snapshots et refus du stale anchor (2026-12-11)

La suite d'int?gration existante couvre maintenant la progression C655/C675 sur deux versions de l'extension. Les deux ancres utilisent le publisher C675 natif en LAB_ONLY; la seconde lie le `previous_anchor_id`, engage un Merkle root diff?rent et devient la derni?re ancre de la cha?ne. Les deux preuves d'inclusion sont valides sur le snapshot v2 et ?chouent sur v1. Le r?solveur C875 accepte le binding local courant sans accorder d'autorit?, puis bloque l'ancien request/ancrage comme stale quand il re?oit l'?tat v2.

Validation : 9 tests P1 cibl?s r?ussis; suite native C675 `test_g4q_external_state_anchor.py` : 10 r?ussis. Le parcours courant conserve les HOLD de re?u C655 reconnu, qualification civile G4Q, Genesis/origine et activation; ces absences ne bloquent pas les v?rifications locales de continuit? et d'inclusion. `ANTI_ROLLBACK_PROVEN=False` reste inchang?. R?sultats d?taill?s : [P1_C675_C875_CONVERGENCE_TARGETED_RESULT.json](../07_VALIDATION/P1_C675_C875_CONVERGENCE_TARGETED_RESULT.json).
