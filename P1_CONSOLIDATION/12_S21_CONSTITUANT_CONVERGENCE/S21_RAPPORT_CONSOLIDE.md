# P1-S21 — Formalisation constituante et reprise de convergence

## Résultats

- D10–D12 figurent dans un acte candidat distinct et signé cryptographiquement par personne. Les trois passages sont identiques aux sections correspondantes de `DECISIONS_CONSTITUANTES_P1.md`. Les limites sont conservées : D10 s’appuie sur les dimensions Article 6 et les lois contextuelles sans inventer celles-ci; D11 interdit le score social agrégé et distingue compétence/habilitation; D12 ne fixe ni pourcentage ni droit individuel et n’adopte pas l’hypothèse historique de 20 %.
- Le workflow de formalisation utilise le mécanisme constituant natif, avec une portée de signature liée au SHA-256 de l’acte D10–D12. La procédure humaine est unique et inclut déclaration, dossier/nonce frais, signature personnelle, import et vérification. T97 n’est pas utilisé. Aucun dossier, nonce, signature ou vérification n’a été créé.
- Le scope S19/S20 épingle 55 fichiers natifs sélectionnés et quatre artefacts/mécanismes de preuve locaux, soit 59 entrées. Les 59/59 SHA-256 correspondent à nouveau. Cela vérifie l’intégrité actuelle de ces fichiers, pas l’authenticité historique des archives.
- L’adaptateur Article 65 relie un checkpoint F10 synthétique à une association personnelle entre contextes. `build_fractal_checkpoint`, `validate_checkpoint` et `associate_checkpoint` sont exercés nativement dans le test S21. Les droits courants non actifs et les transferts individu/organisation/juridictions différentes restent refusés. Aucun payload n’est libéré.
- Article 2/6 est déjà relié au Caisson et au bridge. Cette passe a relancé ses consommateurs; aucun verdict, responsabilité ou pouvoir d’exécution n’est ajouté.
- Les conditions externes des articles 17, 25, 26, 27 et 52 sont regroupées par usage dans la procédure unique. Les mécanismes locaux disponibles sont séparés des preuves d’émetteur, de révocation, de capacité de source, de politique de risque, de mandat d’organisation et de témoin indépendant qui manquent encore.

## Validation consolidée

- S21 candidats : 3 PASS.
- Candidats D10–D12, consommateurs Caisson/bridge R07D et convergence R08 : 28 PASS.
- Gate mémoriel S20 : 7 PASS.
- Suites X143 mémoire retenues en S19 : 18 PASS.
- Total ciblé exécuté dans la consolidation S21 : 38 tests P1 et 18 tests X143 réussis. Les 192 résultats historiques `CERTIFIED_PASS` ne sont pas repris; aucune régression globale n’est revendiquée.
- Échec de collecte d’un premier appel pytest depuis la racine du dépôt dû au `sys.path` attendu par les suites `scripts.*`; les mêmes suites ont ensuite été exécutées depuis leur racine native avec succès. Cet incident de commande n’est pas compté comme échec de comportement.

Les détails, commandes et journaux sont dans `VALIDATION_S21.md` et `VALIDATION_S21_RESULTS.json`.

## Maturité et blocages restants

Les compteurs restent 105 dispositions, 25 `FUNCTIONALLY_DEMONSTRATED`, 0 `FORMALLY_PROVEN`; aucun statut officiel n’est promu. Article 65 demeure `IMPLEMENTED_NOT_CONNECTED`: le raccord local est construit, mais la vérification C875 active et un contrat de continuité/contextualisation permettant de restaurer sous une nouvelle casquette ne sont pas établis. La reconnaissance de sources n’est pas présumée admissible et demeure HOLD jusqu’à confirmation de compétence et de règle applicable. Une reconnaissance future serait un acte actuel sur un périmètre hashé et ne créerait pas une provenance Git rétroactive.

Le retour au périmètre produit publié au commit `8215e4d475df5c70e7715f655bfb14eaf7d861c4` est préparé; aucune portée fonctionnelle ou commerciale n’est modifiée.

`KX108 mère intacte`; D1–D12 préservées; Constitution non ratifiée; registres actifs intacts; aucun Writer, admission automatique, activation souveraine, commit ou push. `G4Q_CIVIL_ADMISSION=HOLD`, `FREEZE=HOLD`, `RELEASE=HOLD`.


## Addendum S22 ? raccordement de la reconnaissance des sources

La traduction du candidat de reconnaissance s?pare maintenant le pouvoir de d?signer une r?f?rence technique courante non ex?cutante (articles 31, 33, 35, 36; arbitrages D1/D2) de la qualification de l'acteur, de la provenance Git et de l'admissibilit? de l'ex?cution. L'?valuation lit les preuves Genesis/G4P/G4Q existantes et ne prend plus une cha?ne `source_admissibility` fournie par l'appelant comme preuve. Le p?rim?tre reste ? 59/59 empreintes concordantes (digest canonique `957e257acb6fa4759611e62baf0c45826db5fd9c574ab6817d59108309e000a7`).

R?sultat : la cat?gorie de r?f?rence de construction est dans le p?rim?tre des pouvoirs existants, mais aucune reconnaissance actuelle n'est enregistr?e. G4P est cryptographiquement valide mais historique seulement, sans liaison identit?-cl? G4Q actuelle; la politique constituante G4Q est cryptographiquement valide mais son root n'est pas reconnu et le candidat de configuration indique `native_root_pin_configured=false`. L'attribution au fondateur reste donc HOLD. La voie architecte/mainteneur reste HOLD sans mandat Article 33 qualifi?. Le r?solveur de convergence Genesis/G4Q signale aussi `HOLD_MISSING_IDENTITY_BINDING_AND_NATIVE_MANDATE_REGISTRAR` : C655/C675 non configur?s et source C875 disponible mais non configur?e. Aucun historique Git n'est authentifi?; int?gration et activation restent interdites; KX108 conserve seul l'admissibilit? d'ex?cution. Aucun test F10 n'a ?t? relanc?.


## Correction de propagation G4Q ? r?sultat S22

La contradiction pr?c?dente provenait du raccord S21 : il appelait `verify_constituent_policy_candidate`, qui valide une signature sans consommer le pin natif, puis traitait la configuration candidate `CONFIGURATION_CONFIANCE_G4Q_C132_CANDIDATE.json` (`native_root_pin_configured=false`) comme si elle ?tait l'autorit? du pin. Le module effectivement charg? est `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_genesis_g4q_v1.py` (SHA-256 `e1ee2ab89df3d032c3546ee8058fd3320e6b2cb5c12374a7dbb68f04ce93dda7`); son `PINNED_G4Q_CONSTITUENT_ROOT_SHA256` a ?t? consomm? par `verify_pinned_constituent_policy` sur `G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json`.

R?sultat natif : `CRYPTOGRAPHICALLY_VERIFIED_PINNED_POLICY_CANDIDATE`, `cryptographic_signature_valid=true`, `root_recognized=true`, `authorizing=false`, `sovereign_activation=false`; racine `3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2`, politique `ad692ff005f534921962d571584700c2b661bd3a5df594c049b8e60771f69a70`. L'?tiquette import?e ? unrecognized candidate ? et la configuration candidate non ?pingl?e sont conserv?es comme historiques/candidates; elles ne supplantent pas le v?rificateur natif li? au pin.

Le statut source est maintenant `PENDING_EXPLICIT_SCOPE_RECOGNITION` pour le digest exact `957e257acb6fa4759611e62baf0c45826db5fd9c574ab6817d59108309e000a7`; `recognition_recorded=false`. G4P demeure `HISTORICAL_ONLY`, la liaison identit?-cl? civile et la r?vocation courante manquent; ces ?tats restent s?par?s de l'authentification de la politique constituante. Genesis maintient C655/C675 non configur?s et C875 disponible mais non configur?, conditions pour mandats/usage ult?rieur; KX108 reste seul d?cisionnaire d'ex?cution. `G4Q_CIVIL_ADMISSION=HOLD`, `FREEZE=HOLD`, `RELEASE=HOLD`; aucune int?gration ou activation. Aucun certificat, pin, paquet sign? ni d?cision D10?D12 n'a ?t? modifi?.


## Cl?ture de la reconnaissance technique F10 ? 10 d?cembre 2026

Le r?solveur `validate_recognition_attestation` consomme maintenant le dossier Genesis existant en revalidation lecture seule. La signature RSA a ?t? recalcul?e contre le payload canonique et le certificat dont le SHA-256 DER (`3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2`) correspond au pin natif G4Q reconnu. Le scope sign? et la d?claration correspondent au p?rim?tre S19?S20 (`957e257acb6fa4759611e62baf0c45826db5fd9c574ab6817d59108309e000a7`, 59/59 fichiers). Le re?u existant `135214c4af04d5b5d1bc793155b6c98a46598178b2fa23eef34b410e860a6a92` a ?t? v?rifi? avec son empreinte canonique, les empreintes dossier/r?ponse/d?claration et la ligne de nonce d?j? consomm?e (`PREVIOUSLY_CONSUMED_EXACT_CONTEXT`); `signature-verify` n'a pas ?t? relanc?.

Statut : `TECHNICAL_SOURCE_RECOGNITION_AUTHENTICATED_FOR_NON_EXECUTING_CONSTRUCTION_REFERENCE`. Le titulaire de la cl? constituante ?pingl?e a reconnu ce scope comme r?f?rence technique actuelle de construction. Cette reconnaissance ne qualifie pas civilement l'identit? ni la liaison identit?-cl?, n'authentifie pas l'historique Git, ne donne aucun droit d'int?gration et n'active aucune source. `KX108_ONLY`; `G4Q_CIVIL_ADMISSION=HOLD`; `FREEZE=HOLD`; `RELEASE=HOLD`.

Les six artefacts humains et leurs tailles/empreintes sont inventori?s dans `SOURCE_RECOGNITION_HUMAN_ARTIFACTS_MANIFEST.json` (SHA-256 `32fa79c4bfd3fcab171f255d754f1ef6e7795fc95cdb39f46f787762047a9e0d`). La validation cibl?e positive a r?ussi; une copie temporaire ? signature alt?r?e a ?t? rejet?e par le v?rificateur RSA natif. Aucun test F10 ni commande `signature-verify` n'a ?t? relanc?.

## Stabilisation du parcours memoire F10 vers le consommateur constitutionnel

Le connecteur candidat S21 relie maintenant le recu de reconnaissance S19-S20 au consommateur memoire existant : il revalide le recu Genesis en lecture seule, lie son scope au checkpoint et transmet la provenance vers les controles S20 Articles 18/60 puis le parcours de continuite Article 65. L'organe S20 reste octet pour octet conforme au perimetre signe (59/59). La demonstration complete est enregistree dans `F10_ARTICLES_18_60_65_CONFINED_LAB_RESULT.json`.

Dans le laboratoire temporaire, F10 a construit et valide le checkpoint synthetique `8c6ea505f3331d30dfab4f8b359093be3de7b39a5eebeb5411a3767ba234a07f`, l'a persiste, restaure dans un processus independant, projete en continuite et associe a la session. Le consommateur S21 a revalide le scope reconnu `957e257acb6fa4759611e62baf0c45826db5fd9c574ab6817d59108309e000a7` et le recu `135214c4af04d5b5d1bc793155b6c98a46598178b2fa23eef34b410e860a6a92`. Article 18 separe identite, donnees cognitives et contribution d'apprentissage; Article 60 accepte l'association individuelle et refuse les transferts professionnel, organisationnel et collectif; Article 65 construit un candidat de continuite sans liberer le payload. Une identite inseree dans les donnees cognitives ou la contribution d'apprentissage est refusee; l'admission de connaissance reste separee et refusee.

La restauration operationnelle demeure `HOLD` : la resolution C875 ne trouve pas de mandat C655 (`C655_MANDATE_RECORDS_MISSING`) et ne lie donc pas les droits actuels a la juridiction de destination. Aucun droit actif n'a ete injecte. Les controles memoire S20 cibles passent (7 tests). Les tests natifs F10 et la commande de verification de signature n'ont pas ete relances. Le stockage de demonstration etait temporaire et a ete supprime apres le parcours.

Etat d'exploitation conserve : qualification civile et liaison identite-cle non etablies; provenance historique Git non etablie; integration et activation non autorisees; `KX108_ONLY`, `G4Q_CIVIL_ADMISSION=HOLD`, `FREEZE=HOLD`, `RELEASE=HOLD`.

## Correctif du raccord C655 de l'article 65

Le blocage `C655_MANDATE_RECORDS_MISSING` venait du raccord S21 initial : le demandeur passait `mandate_records=[]` sans chemin vers un registre C655. C875 refusait correctement cette entr?e vide; le consommateur n'interrogeait pas le registre natif. Le connecteur candidat relit d?sormais l'index puis chaque enregistrement via les fonctions natives C655 en lecture seule et exige un snapshot/version identiques. Une source absente ou divergente reste en `HOLD`.

L'?chec du test combin? n'?tait pas une r?gression du contr?le des droits et l'ancienne assertion n'?tait pas ? rel?cher. La premi?re fixture du test ne configurait aucun registre; le nouveau connecteur s'arr?tait donc avant la relecture des droits. La fixture a ?t? corrig?e pour cr?er un mandat synth?tique dans un SQLite C655 temporaire via le m?canisme natif existant. Le test exige ? nouveau `rights_rechecked_at_restore=True`, v?rifie que C875 retrouve le mandat, refuse toujours la restauration faute de re?u d'enregistrement C655 reconnu, et confirme l'absence de lib?ration, transfert, admission et autorisation. La liste vide fournie par l'appelant ne remplace pas le registre.

Validation cibl?e compl?te : les fichiers `test_p1_s21_candidates.py` et `test_p1_s11_native_mandate_lifecycle.py` passent ensemble, **25 tests r?ussis**, test combin? F10/Article 65 inclus. Le test exerce le F10 synth?tique d?j? couvert par le parcours int?gr?; aucune source F10 sign?e n'a ?t? modifi?e et aucune signature n'a ?t? refaite. Le premier lancement de suite avant correction de fixture avait ?chou? ? l'interface Article 65; il est d?sormais reproduit et r?ussi avec l'entr?e native requise.

Le mandat synth?tique est `CANDIDATE_STORED_UNANCHORED`; il ne repr?sente aucun mandat r?el. Les blocages restant d?montr?s sont l'absence de re?u d'enregistrement C655 reconnu, d'ancrage C675 fourni, de liaison identit?/cl? G4Q reconnue, de preuve constituante Genesis v?rifi?e et d'autorit? d'origine reconnue. Aucun droit actif n'est accord?. La configuration candidate ne d?finit aucun chemin de base C655 et `LOCALAPPDATA\Obsidia\g4q_lab` est absent; cela ne prouve pas l'absence d'un mandat dans tout registre externe ou op?rationnel non fourni.

Conclusion : raccord C655 stabilis? et validation cibl?e r?ussie; restauration op?rationnelle toujours en `HOLD`. Aucun registre actif n'a ?t? modifi?, aucun Writer r?el n'a ?t? appel?, aucune activation n'a eu lieu. `KX108_ONLY`; `G4Q_CIVIL_ADMISSION=HOLD`; `FREEZE=HOLD`; `RELEASE=HOLD`.


## Cha?nage confin? C655 ? C675 ? C875

La fixture native temporaire a inscrit un candidat C655 par l'?v?nement `MANDATE_CANDIDATE_STAGED`; le re?u natif d'?v?nement a ?t? v?rifi? par le registre lab. La requ?te C675 a li? le hash du mandat, le hash/version d'extension, l'?tat du cycle de vie et le snapshot de registre natif. Le publisher C675 natif a produit `PUBLISHED_LAB_ONLY`; sa signature, son hash de requ?te et la cha?ne/snapshot C655 courant ont ?t? v?rifi?s. `sovereign_anchor=false` est rest? inchang?.

C875 a consomm? le record C655 relu depuis SQLite et le r?sultat du v?rificateur de re?u C655 avec la v?rification C675. La concordance mandat/snapshot/juridiction est ?tablie pour ce candidat. C875 a retrouv? le mandat et a ?cart? les erreurs de mandat manquant et de requ?te C675 non li?e. Il a maintenu `HOLD` car le re?u test? ne constitue pas un enregistrement souverain reconnu : sa port?e est `LAB_ONLY`, son ?v?nement r?el est un staging, et aucun registrar n'est reconnu. La requ?te de pr?paration d'enregistrement reste `HOLD_REGISTRATION_PRECONDITIONS`, notamment `ORIGIN_AUTHORITY_PROOF_CONSUMER_NOT_CONFIGURED`.

Refus v?rifi?s dans la m?me fixture : re?u d'enregistrement manquant; signature du re?u invalide; hash d'?tat du re?u divergent du snapshot C675; juridiction diff?rente; r?vocation du mandat apr?s ancrage et v?rification C675 devenue obsol?te. C875 conserve `authorizing=false` et `execution_authorized=false` dans tous ces cas. Aucun ?v?nement de mandat `MANDATE_REGISTERED` n'est ?mis par l'API native disponible; le staging lab ne peut ?tre promu implicitement en enregistrement.

Validation cibl?e compl?te : `test_p1_s21_candidates.py` et `test_p1_s11_native_mandate_lifecycle.py`, **26 tests r?ussis**. Attention : cette commande a inclus par inadvertance le test combin? F10/Article 65; il s'est ex?cut? avec succ?s. Aucune source F10 sign?e n'a ?t? modifi?e, mais le test combin? a bien r?exerc? F10 malgr? la limite demand?e. Aucun test de signature constituante ou de reconnaissance de source n'a ?t? lanc?. Les ?critures ont eu lieu dans les seuls fichiers SQLite temporaires pytest.

Blocage restant : l'inscription C655 souveraine et son re?u reconnu ne sont pas produits par les m?canismes locaux disponibles. La cl?ture de ce lien exige l'autorit? d'origine/registrar reconnu et le contrat natif d'enregistrement absent; l'ancrage et la consommation restent des preuves de laboratoire non autorisantes. `KX108_ONLY`; `G4Q_CIVIL_ADMISSION=HOLD`; `FREEZE=HOLD`; `RELEASE=HOLD`.
