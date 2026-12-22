# S21 — Formalisation constituante, reconnaissance de source et conditions externes

État : dossier candidat préparé, aucune signature, reconnaissance, admission, intégration ni activation exécutée.

## D10–D12 : acte exact et signature personnelle

`ACTE_D10_D12_CANDIDAT.json` reprend sans réécriture les paragraphes D10, D11 et D12 du registre de décisions constituantes. Son SHA-256 est `2334bd6d707e152f018739f086b4d28067f15c423f588b3f380a79d67531bcad`. Il lie l’acte à la Constitution V0.3 (`1fe919245d4cab07273060c509d3866f3bc621be3d7a5b13b210072b4b9e53dd`) et au fichier source de décisions (`SHA-256` dans l’acte). Le contenu ne ratifie pas la Constitution et n’établit aucune autorité opérationnelle.

Le fondateur compétent doit, dans cette procédure unique :

1. Relire l’acte et confirmer que ses octets reproduisent les décisions voulues.
2. Faire établir séparément, par les voies reconnues, son identité, la possession de clé, la liaison identité-clé et sa compétence constituante actuelle. Ces preuves ne sont pas établies par le candidat S21. L’argument `--public-key-id` doit être le SHA-256 du certificat public DER qui sera effectivement reconnu par le CLI, pas un alias arbitraire.
3. Créer un dossier et un nonce frais avec la commande native ci-dessous, puis signer lui-même le payload exact par le dispositif autorisé.
4. Importer la réponse de signature et faire vérifier l’acte avec un fichier replay neuf isolé. Conserver le reçu et les erreurs; ne pas consommer ce reçu comme mandat ni comme permission d’intégration.
5. Soumettre séparément la reconnaissance du périmètre de sources épinglé à l’autorité compétente et documenter sa base de compétence et l’admissibilité constitutionnelle de cette reconnaissance.

N’utiliser aucun dossier, nonce ou reçu T97 : ceux consultés portent une autre portée, sont échus et leur nonce a été consommé. Ne jamais signer au nom du fondateur.

```powershell
$root = (Get-Location).Path
$cli = Join-Path $root 'assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py'
$actDir = Join-Path $root 'P1_CONSOLIDATION\12_S21_CONSTITUANT_CONVERGENCE'
python (Join-Path $actDir 'prepare_d10_d12_declaration.py') `
  --declared-identity-id '<identifiant déclaré par le fondateur>' `
  --public-key-id '<identifiant de clé publique reconnu>' `
  --output '<dossier humain isolé>\d10_d12_declaration.json'
python $cli founder signature-prepare `
  --declaration '<dossier humain isolé>\d10_d12_declaration.json' `
  --constitution (Join-Path $root 'P1_CONSOLIDATION\01_CONSTITUTION\SOURCES_REFERENCE_V03\OBSIDIA_01_Constitution_P1_V0.3.docx') `
  --output '<dossier humain isolé>\d10_d12_signature_dossier.json' `
  --lifetime-seconds 3600
# Le fondateur signe ensuite le payload exact avec le mécanisme autorisé.
python $cli founder signature-import `
  --dossier '<dossier humain isolé>\d10_d12_signature_dossier.json' `
  --response '<réponse signée par le fondateur>' `
  --output '<dossier humain isolé>\d10_d12_signed_package.json'
python $cli founder signature-verify `
  --declaration '<dossier humain isolé>\d10_d12_declaration.json' `
  --constitution (Join-Path $root 'P1_CONSOLIDATION\01_CONSTITUTION\SOURCES_REFERENCE_V03\OBSIDIA_01_Constitution_P1_V0.3.docx') `
  --package '<dossier humain isolé>\d10_d12_signed_package.json' `
  --replay-db '<dossier humain isolé>\d10_d12_replay.sqlite' `
  --output '<dossier humain isolé>\d10_d12_verification_receipt.json'
```

Les chemins entre chevrons sont à fournir par la personne; aucune commande de cette procédure n’a été exécutée dans S21. L’exécution ultérieure de `signature-verify` consomme le nonce du nouveau dossier. Sa réception ne vaut que pour la portée D10–D12 et ne ratifie pas la Constitution.

## Sources S19–S20 : intégrité, reconnaissance et intégration séparées

`SOURCE_SCOPE_S19_S20_CANDIDATE.json` épingle les 55 fichiers sélectionnés de S19, les manifestes de sélection, les résultats S19 et les éléments S20 utiles (59 fichiers locaux). Il conserve les empreintes des archives A/B et déclare explicitement `LOCAL_CANDIDATE_NOT_AUTHENTICATED`.

Le script `CANDIDATE/p1_s21_source_recognition_candidate.py` permet de recalculer les empreintes et de préparer une demande visant ce seul digest. Un résultat de hash positif établit uniquement l’intégrité actuelle des octets vérifiés. La reconnaissance éventuelle est une décision actuelle, limitée au périmètre exact, conditionnée par la compétence de son auteur et l’admissibilité selon les règles constitutionnelles existantes. Elle ne prouve pas l’origine historique Git, ne reconnaît aucun auteur de commits, n’active pas les sources et n’autorise pas leur intégration. L’admissibilité de cette forme de reconnaissance n’étant pas établie par les preuves consultées, elle reste `HOLD` jusqu’à examen compétent.

Une intégration ultérieure exige encore une autorisation humaine distincte et limitée aux chemins, empreintes, dépôt/base/HEAD cible, transitions et tests. Reconnaissance et autorisation d’intégration ne sont pas fusionnées.

## Regroupement des conditions externes

| Dispositions | Construction locale réutilisable | Condition externe précise avant l’usage affecté |
|---|---|---|
| Article 17 | G4Q, séparation identité civile / liaison identité-clé / autorité / admissibilité et contrôles de révocation | Attestations courantes provenant d’émetteurs reconnus, chaîne et révocation vérifiables, liaison identité-clé dans le périmètre requis. `G4Q_CIVIL_ADMISSION=HOLD`. |
| Article 25 | Registres de preuves, provenance explicite et traitement candidat | Origine/capacité de la source et finalité reconnues pour le contexte concret; la présence d’une observation ne prouve pas sa capacité. |
| Article 26 | Sigma, D9/C132 et séparation des mesures des décisions | Politique de risque/re-identification reconnue et revue par un acteur compétent avant usage de données sensibles ou diffusion. Pas de seuil universel inventé. |
| Article 27 | C655/C675/C875, contrats de rôle et résolveurs de mandat | Mandat organisationnel actuel d’un registrar compétent, enregistrement/ancrage/consommation vérifiables et droits applicables à l’opération. |
| Article 52 | C132, PRE/POST, spine transactionnel et structures de preuve | Témoin indépendant admis, preuves courantes et anti-retour-arrière hors stockage local restaurable. Aucun témoin ou état externe disponible n’est déclaré acquis. |

Ces exigences sont conditionnelles aux opérations et juridictions concrètes. Elles ne constituent pas une condition générale à toute première commercialisation P1 : le parcours produit reste borné au périmètre publié et doit refuser les usages qui nécessitent une preuve absente. `G4Q_CIVIL_ADMISSION=HOLD`; `FREEZE=HOLD`; `RELEASE=HOLD`.

## Article 65 et familles techniques

Le candidat S21 relie un checkpoint F10 synthétique à une demande de continuité personnelle entre contextes de rôle. Il préserve identité, payload cognitif et contribution d’apprentissage séparément; il conserve la provenance. Il refuse la libération du payload faute de droits C875 actifs et de liaison du contexte courant. Il refuse également tout franchissement individuel/organisationnel sans politique de transfert reconnue. Cela construit le consommateur candidat et ses refus, mais la continuité restaurable n’est pas encore acquise : le gate S20 lie le binding au contexte exact et le raccord de continuité inter-casquettes n’a pas de contrat C875 actif permettant une consommation.

La chaîne Article 2/6 Caisson → bridge natif est déjà présente et testée dans les artefacts R07D/R07E. S21 ne la duplique pas et ne lui attribue aucun verdict ni pouvoir. Les autres mécanismes (C655/C675/C875, Sigma, Brody, Obsidure, Caisson, PRE/POST) sont réutilisés comme résolveurs et contrôles candidats; aucune écriture de registre ni transition PRE/POST réelle n’est lancée.
