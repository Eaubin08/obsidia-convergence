from __future__ import annotations
import hashlib, json, os, re, subprocess
import platform, sys
from importlib import metadata as package_metadata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'P1_CONSOLIDATION'
RUNTIME = ROOT / 'assembly' / 'g1_g2_runtime_v1'
BASE_HEAD = '064c3e87192b84cb9d7bea2770ac70c83f8f8882'
EXCLUDE_DIRS = {'.git', '.pytest_cache', '__pycache__', '.mypy_cache', '.ruff_cache', 'node_modules'}
EXCLUDE_SUFFIXES = {'.pyc', '.pyo'}
SENSITIVE = re.compile(r'(private.?key|secret|credential|token|\.pem$|\.pfx$|\.p12$|\.key$)', re.I)

def sha(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()

def rel(path: Path) -> str: return path.relative_to(ROOT).as_posix()
def dump(name, obj):
    p=OUT/name; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf-8')
def text(name, s):
    p=OUT/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(s.rstrip()+'\n', encoding='utf-8')
def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout.strip()

def kind(p: Path):
    n=p.name.lower(); s=p.suffix.lower(); q=rel(p).lower()
    if s in {'.sqlite','.db'}: return 'Registre candidat / base locale protégée (hash seulement)'
    if 'candidate_artifacts' in q or 'proof' in n or 'receipt' in n or 'evidence' in n: return 'Preuve'
    if 'test' in n or '/tests/' in q: return 'Test'
    if 'manifest' in n: return 'Manifeste'
    if 'report' in n or 'rapport' in n or 'results' in n: return 'Rapport'
    if s in {'.py','.ps1','.sh','.cmd'}: return 'Source native' if q.startswith('assembly/g1_g2_runtime_v1/') else 'Source historique/importée'
    if 'contract' in n or 'contrat' in n or '/contracts/' in q: return 'Contrat'
    if s in {'.json','.toml','.yaml','.yml','.ini'}: return 'Configuration' if 'config' in n or 'policy' in n else 'Artefact/configuration'
    if 'imports/' in q: return 'Import vérifié à qualifier'
    if 'ephemeral' in q or 'patch_proposals' in q or 'backup_originals' in q: return 'Artefact temporaire / conservation WIP'
    return 'Source documentaire'

# Enumerate all visible regular files; do not follow links and do not read key/secret files.
files=[]
for base, dirs, names in os.walk(ROOT):
    dirs[:] = sorted(d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.venv'))
    if OUT == Path(base) or OUT in Path(base).parents:
        dirs[:] = []
        continue
    for name in sorted(names):
        p=Path(base)/name
        if p.suffix.lower() in EXCLUDE_SUFFIXES or SENSITIVE.search(name): continue
        try:
            st=p.stat(follow_symlinks=False)
            if not p.is_file(): continue
            files.append((p,st.st_size,sha(p)))
        except (OSError, PermissionError): continue
files.sort(key=lambda x: rel(x[0]).casefold())
# Determine duplicate byte groups with provenance paths retained.
byhash=defaultdict(list)
for p,size,h in files: byhash[h].append(rel(p))
duplicates=[{'sha256':h,'paths':paths,'count':len(paths),'disposition':'Identical bytes; provenance remains path-specific; no deletion.'} for h,paths in sorted(byhash.items()) if len(paths)>1]
entries=[]
tracked_paths=set(git('ls-files').splitlines())
for p,size,h in files:
    entries.append({'path':rel(p),'kind':kind(p),'bytes':size,'sha256':h,'tracked_state': 'tracked_or_indexed' if rel(p) in tracked_paths else 'untracked_or_ignored','execution_location_preserved':True})
# Imports: use each manifest as source authority, include raw manifest checksum.
imports=[]
for p in sorted((ROOT/'imports').glob('*/IMPORT_MANIFEST.json')):
    try: obj=json.loads(p.read_text(encoding='utf-8-sig'))
    except Exception as e: obj={'parse_error':str(e)}
    imports.append({'manifest':rel(p),'sha256':sha(p),'declared':obj,'status':'manifest present; byte-level source verification is in SOURCE_MANIFEST'})
# Only specifically documented local Downloads paths are checked. No disk-wide search.
external_specs=[
 ('C:/Users/User/Downloads/OBSIDIA_01_Constitution_P1_V0.3.docx','Constitution candidate V0.3; not ratified'),
 ('C:/Users/User/Downloads/OBSIDIA_02_Dossier_Consultation_Juridique_V0.3.docx','Legal consultation source; legal validation pending'),
 ('C:/Users/User/Downloads/OBSIDIA_03_Archives_Constituantes_V0.3.docx','Constituent archives source'),
 ('C:/Users/User/Downloads/G4Q_Q3_RECOVERED_G4P_PUBLIC/OBSIDURE_G4P_FIXED_CHALLENGE.json','Historical public G4P challenge'),
 ('C:/Users/User/Downloads/G4Q_Q3_RECOVERED_G4P_PUBLIC/OBSIDURE_G4P_FOUNDER_CHALLENGE_RESPONSE.json','Historical public G4P response'),
 ('C:/Users/User/Downloads/G4Q_Q3_RECOVERED_G4P_PUBLIC/OBSIDURE_G4P_FOUNDER_POSSESSION_RECEIPT.json','Historical G4P receipt'),
 ('C:/Users/User/Downloads/P1_C665001_C675000_G4Q_EXTERNAL_STATE_ANCHOR/G4Q_BOOTSTRAP_POLICY_CANDIDATE.json','G4Q lab bootstrap policy candidate'),
 ('C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x138-ucr25-integration-canonique/exact_canonical_copy/brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/persistent_fractal_memory.py','PC2 Brody F10 fractal memory source reference; transfer not available on PC1'),
]
external=[]
for raw,label in external_specs:
 p=Path(raw)
 if p.is_file(): external.append({'path':str(p),'label':label,'availability':'present_on_PC1','bytes':p.stat().st_size,'sha256':sha(p),'copied':False,'moved':False})
 else: external.append({'path':str(p),'label':label,'availability':'not_present_on_PC1','sha256':None,'copied':False,'moved':False})
# Candidate artifacts as present; SQLite replay stores are inventory-only.
proofs=[]
art=RUNTIME/'candidate_artifacts'
if art.exists():
    for p in sorted(art.rglob('*')):
        if not p.is_file() or p.suffix.lower() in {'.sqlite','.db'} or SENSITIVE.search(p.name): continue
        item={'path':rel(p),'sha256':sha(p),'bytes':p.stat().st_size,'kind':'candidate_artifact'}
        if p.suffix.lower()=='.json':
            try:
                d=json.loads(p.read_text(encoding='utf-8-sig'))
                item.update({k:d[k] for k in ('schema','status','authorizing','sovereign_activation','fresh_possession') if k in d})
            except Exception: item['parse_status']='invalid_json'
        proofs.append(item)
# Git state records pre-existing status snapshot via current status; do not claim changes as made by this pass.
status=git('status','--short')
now=datetime.now(timezone.utc).isoformat()
campaign_scope={
 'historical_C_G':{'source':'imports/pc2-governance-g1-g2/IMPORT_MANIFEST.json','status':'snapshot manifest preserved; source snapshot says SOURCE_SNAPSHOT_ONLY__FUNCTIONAL_FUSION_HOLD','related_imports':[x['manifest'] for x in imports]},
 'R01-R08':{'status':'existing P1-R06 through P1-R08 reports/matrices present; earlier R01-R05 materials are represented by existing plans, imported manifests and the 105-disposition mapping where available','paths':[rel(p) for p in sorted(ROOT.glob('P1_R*.md'))]},
 'T91-T100':{'status':'T93 declaration, T95 transition, T98B response/package, T99 verification receipt and T100 transition are explicitly indexed; no other separately named T91/T92/T94/T96/T97/T98A evidence file was found in the enumerated checkout','evidence_paths':['assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r08/genesis/genesis_g4q_transition_candidate.json','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_response.json','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_package.json','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_verification_receipt.json','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/genesis_g4q_transition_with_signature_candidate.json']},
 'T101':{'status':'no distinct T101 source/artifact found in the enumerated checkout; T101A/T101B/T101C were not resumed'},
}
source_manifest={'schema':'OBSIDIA_P1_SOURCE_MANIFEST_V1','created_utc':now,'root':str(ROOT),'reference_head':BASE_HEAD,'current_head':git('rev-parse','HEAD'),'branch':git('branch','--show-current'),'scope':'Files present under PC1 checkout; ignored caches excluded; secrets/private-key patterns excluded; active databases hashed as references only. Only historical external paths explicitly cited by P1 reports are checked.','file_count':len(entries),'files':entries,'external_local_sources':external,'duplicate_byte_groups':duplicates,'imports':imports,'campaign_scope':campaign_scope,'limitations':['PC2 files are not locally hashed or copied.','External Downloads directories are not exhaustively enumerated; only explicitly documented source paths and imported artifacts are referenced.','No private key or secret value is inventoried; SQLite content is not exported.']}
dump('06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json',source_manifest)
preserved=[
 ('G4P_PC2_REPORTED_VERIFICATION','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r06b/g4p/native_possession_result_pc2.json','6261864f7b0480ec129f634fdd72073d2646f3433f9eab9aa5a5c4e9bbdd26fe','PC2 reports cryptographic verification and fresh-at-consumption; local hash matches; current freshness not established; verifier identity unauthenticated; nonce not replayed.'),
 ('T93','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json','e1c05f2c1b17b8c83a307a91ee9c52eae945dba9e521f3426ca7e11acd82b023','Candidate declaration preserved byte-for-byte; unsigned.'),
 ('T95','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r08/genesis/genesis_g4q_transition_candidate.json','489935f42061449f501906ae412fc76daf04610b3f4b0f267e1b2c5f3095ecb5','Original transition preserved byte-for-byte; includes hash-matched historical G4P report.'),
 ('T98B','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_response.json','b71c5656fefafc5aabe1b8c44c5f0c48cb91b481568d2fc991110e315ba238e7','Human-provided signature response preserved; no new signing.'),
 ('T98B_DOSSIER','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_dossier.json','8fd7e285fcc1fec5c50edd5c7d0620661d5ccaeacfe3377be5f232cb86915f7a','Original one-hour dossier expired 2026-12-03T21:31:22.537844Z; preserved and not reused.'),
 ('T98B_PACKAGE','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_package.json','6b821fa29552b69553ecb9bccfa4b2b408a57159a316f73fdb57957c25d26997','Imported package preserved; source response is not overwritten.'),
 ('T99','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_verification_receipt.json','872c4b4692c9f4eaa71f009586cc0179db7adc2824338aed4ba00192c4a1aef9','Cryptographic signature reported valid at 2026-12-03T20:39:37Z; local candidate nonce consumed; not authority.'),
 ('T100','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/genesis_g4q_transition_with_signature_candidate.json','1f62e8ed8d3aa570041f7efd63647602bbcd86e21a4054e13a1f93f25bc6ecc3','Original transition preserved byte-for-byte; signature validity retained; blockers remain; historical G4P propagation defect fixed in transition producer for future reconstructions.'),
 ('T97_REPLAY_STORE','assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_replay.sqlite','190b2548bfc9f93143bb9b804c96fea0eaccab89ec30c143509c4974a5624bf7','Protected local anti-replay store; hash only; not opened, copied, reset, or mutated by consolidation.')]
preserved=[{'id':i,'path':p,'sha256':h,'status':s} for i,p,h,s in preserved]
dump('04_PREUVES/INDEX_DES_PREUVES.json',{'schema':'OBSIDIA_P1_EVIDENCE_INDEX_V1','created_utc':now,'items':proofs,'preservation':'Original evidence remains at source paths. Hash match establishes byte integrity only, not signer, civil identity, freshness or authority.','explicitly_preserved_references':preserved})
# Dependency graph uses concrete native modules and flows; status preserves candidate/authority distinctions.
nodes=[
('constitution','P1_CONSTITUTION_ARCHITECTURE_MAPPING.md','candidate matrix; unratified'),('genesis','assembly/g1_g2_runtime_v1/scripts/obsidia_founder_genesis_candidate_v1.py','candidate declaration/mandate'),('g4p','assembly/g1_g2_runtime_v1/scripts/obsidia_p1_genesis_g4q_v1.py','historical report + fresh challenge interface'),('g4q','assembly/g1_g2_runtime_v1/scripts/obsidia_p1_genesis_g4q_v1.py','candidate proof inspection; external issuer evidence missing'),('c655','assembly/g1_g2_runtime_v1/scripts/obsidia_p1_authority_registry_extension_v1.py','candidate registry extension; no sovereign record'),('c675','imports/pc2-governance-g1-g2','historical anchor source; local candidate references'),('c875','assembly/g1_g2_runtime_v1/scripts/obsidia_p1_vertical_convergence_v1.py','read-only peer trust; mandate resolver absent'),('sigma','assembly/g1_g2_runtime_v1/sigma','candidate rules and measurements; not promoted'),('c132','assembly/g1_g2_runtime_v1/tests/integration/test_sigma_guard_independent_attestation_v1.py','independent attestation gate; genuine attestation absent'),('pre','assembly/g1_g2_runtime_v1/scripts/obsidia_pre_execution_context.py','candidate PRE context'),('writer','assembly/g1_g2_runtime_v1/scripts/obsidia_governed_writer_v1.py','gated; no real write'),('post','assembly/g1_g2_runtime_v1/scripts/obsidia_post_execution_disposition_v0.py','post consumer; no real write receipt/effects'),('os0_os4','assembly/g1_g2_runtime_v1','native local interfaces; OS3 live producer source remains external'),('brody_fractal','PC2:C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x138-ucr25-integration-canonique/exact_canonical_copy/brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/persistent_fractal_memory.py','external dependency; not locally demonstrated'),('obsidure','assembly/g1_g2_runtime_v1/periphery/agents','local candidate interfaces present'),('transaction_spine','assembly/g1_g2_runtime_v1/scripts/obsidia_p1_vertical_convergence_v1.py','R06/R08 trace composition candidate')]
edges=[('constitution','genesis','governs candidate scope; no ratification'),('g4p','g4q','possession evidence input; historical proof cannot establish current freshness'),('genesis','g4q','declaration and signature input'),('g4q','c655','qualified mandate registration requires native extension/registrar receipt'),('c655','c675','anchor must cover candidate authority extension'),('c675','c875','consumer must resolve anchored authority mandate'),('c875','pre','authority context consumed subject to KX108'),('sigma','c132','independent verification required for relevant qualification'),('sigma','pre','candidate measures feed PRE constraints'),('pre','writer','KX108 native authorization required'),('writer','post','real receipt and observed effects required'),('os0_os4','sigma','read-only observations/candidate measures'),('brody_fractal','transaction_spine','future read-only continuity interface requires authentic producer contract'),('obsidure','pre','proposal and candidate patch feed PRE'),('transaction_spine','post','continuity references; does not create missing events')]
dump('06_SOURCES_ET_DEPENDANCES/DEPENDENCY_GRAPH.json',{'schema':'OBSIDIA_P1_DEPENDENCY_GRAPH_V1','created_utc':now,'nodes':[{'id':i,'source':s,'state':st} for i,s,st in nodes],'edges':[{'from':a,'to':b,'dependency':d} for a,b,d in edges],'authority_invariants':{'KX108_AUTHORITY':'UNCHANGED','CONSTITUTION_RATIFIED':False,'G4Q':'HOLD','FREEZE':'HOLD','RELEASE':'HOLD'}})
# Configuration: source hashes of the checked-in runtime descriptors/manifests, no secret values.
configs=[]
for pat in ('assembly/g1_g2_runtime_v1/*MANIFEST*.json','assembly/g1_g2_runtime_v1/portability_manifest_v1.json','imports/*/IMPORT_MANIFEST.json'):
    for p in sorted(ROOT.glob(pat)):
        if p.is_file():
            configs.append({'path':rel(p),'sha256':sha(p),'bytes':p.stat().st_size})
packages={}
for name in ('pytest','cryptography'):
    try: packages[name]=package_metadata.version(name)
    except package_metadata.PackageNotFoundError: packages[name]='NOT_INSTALLED'
dump('02_ARCHITECTURE/CONFIGURATION_REFERENCE_CANDIDATE.json',{'schema':'OBSIDIA_P1_CONFIGURATION_REFERENCE_CANDIDATE_V1','reference_head':BASE_HEAD,'runtime_root':'assembly/g1_g2_runtime_v1','config_manifests':configs,'environment':{'host':'DESKTOP-Q5MD7J7','os':platform.platform(),'python_command':'py -3','python_version':sys.version,'packages_observed':packages,'authority':'candidate only'},'excluded_values':['private keys','secrets','active register contents','USB protected material'],'reproducibility':'Paths, manifest hashes and the interpreter/test/crypto package versions observed during generation are captured. No dependency lockfile is present; byte-for-byte environment reconstruction is not demonstrated.'})
# Constitution matrix derives existing canonical table rather than inventing lines.
text('01_CONSTITUTION/CONSTITUTION_IMPLEMENTATION_MATRIX.md', '''# Matrice constitutionnelle P1 consolidée

Source canonique de travail : `P1_CONSTITUTION_ARCHITECTURE_MAPPING.md` et matrices R07A–R08, pour 105 dispositions. Les matrices sources ne sont ni déplacées ni réécrites; l’inventaire d’empreintes est dans `../06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json`.

## État consolidé

- 105 dispositions recensées; le rapport R08 indique 25 `FUNCTIONALLY_DEMONSTRATED` et zéro `FORMALLY_PROVEN` à son instantané. Ce sont des statuts antérieurs, pas une mesure recalculée par ce dossier.
- Les raccordements techniques candidats déjà définis sont référencés aux matrices R07A–R08. Les lignes en attente constituent principalement des choix constituants, textes sources absents à récupérer, validation juridique ou preuve/autorité externe.
- La Constitution V0.3 reste candidate et non ratifiée. Aucun statut de disposition n’est promu par cette consolidation.

| Domaine | Sources intégrées | État technique local | Dépendance de clôture |
|---|---|---|---|
| Juridictions, contrats d’autorité | R07A–R08, Genesis/C655/C675/C875 | Interfaces candidates raccordées en lecture; aucune autorité enregistrée/activée | Décisions constituantes, contrat registrar natif et preuves externes |
| Informations, mémoire | R07C/R08, flux candidat | Filtrage d’enveloppe candidate; producteur fractal Brody absent de PC1 | Transfert contrôlé de la source PC2 et contrat d’interface vérifié |
| Actions, PRE/POST, responsabilité | R06/R07C/R08 | Spine causal et contrats préparatoires; aucun Writer ni POST réel | Autorisation native KX108 par opération et preuve d’effet |
| Garanties indépendantes | Sigma/C132 candidates | Mesures et gates disponibles; pas d’attestation indépendante authentique | Vérificateur/attestation indépendante et décisions de qualification |
| Constitution et évolution | Matrices R07B/R07E | Aucun choix inventé ou clause activée | Ratification, décisions constituantes et validation juridique |

Le statut détaillé disposition par disposition reste dans les matrices R07A–R08 liées par le manifeste, sans synthèse qui effacerait les motifs d’origine.
''')
text('00_DIRECTION/PLAN_DIRECTEUR_P1.md', '''# PLAN DIRECTEUR P1-S — Consolidation et convergence

## Objet et règle de reprise

`P1_CONSOLIDATION` est l’index unique de reprise; les producteurs exécutables et les preuves restent dans leurs emplacements natifs. La branche de référence est `repair/p1-governed-build-convergence`, HEAD attendu `064c3e87192b84cb9d7bea2770ac70c83f8f8882`, runtime `assembly/g1_g2_runtime_v1`.

## Séquence

1. S1 réunifier les sources locales existantes et leurs provenances dans `SOURCE_MANIFEST.json`, sans déplacement ni suppression.
2. S2 publier le graphe réel des dépendances et la configuration candidate.
3. S3 consolider les interfaces Genesis/G4P/G4Q, registres C655/C675/C875, Sigma/C132, PRE/Writer/POST, OS0–OS4, Obsidure/Brody et mémoire.
4. S4 exécuter la régression intégrée du runtime P1 sur données synthétiques, sans rejouer les nonces ni accéder aux registres/secrets protégés.
5. S5 préparer une procédure humaine unique uniquement pour les actes réellement nécessaires, après stabilisation locale.
6. S6 publier état, blocages et checkpoint Git sélectif; aucun commit/freeze/release n’est effectué.

## État de départ protégé

Le worktree contient des modifications suivies et de nombreux fichiers non suivis avant cette passe. Ce WIP préexistant est conservé; voir `CHECKPOINT_GLOBAL.json` et les colonnes `tracked_state` du manifeste. Le worktree d’exécution distinct est hors périmètre et doit rester intact.

## Limites d’autorité invariantes

`KX108_AUTHORITY=UNCHANGED`; Constitution non ratifiée; G4Q, legal validation, freeze et release restent HOLD/PENDING. Aucun challenge réel, signature humaine, Writer réel, mutation canonique, activation Sigma ou Voie B n’est déclenché.
''')
text('00_DIRECTION/ETAT_REEL_P1.json', '')
# overwrite previous placeholder with JSON content
(OUT/'00_DIRECTION/ETAT_REEL_P1.json').write_text(json.dumps({'schema':'OBSIDIA_P1_REAL_STATE_V1','as_of_utc':now,'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),'expected_head':BASE_HEAD,'head_matches':git('rev-parse','HEAD')==BASE_HEAD,'worktree_status_lines':status.splitlines(),'worktree_preexisting_wip_preserved':True,'construction_locale':'candidate interfaces and consolidation artifacts present; integrated closure pending regression','integration_locale':'partial candidate integration; see dependency graph','functional_demonstration':'historical reports record targeted candidate suites; global regression pending','sovereign_activation':'missing and forbidden in this mandate','human_intervention':'signature/decisions only after dossier readiness; no intermediate technical check requested','external_evidence':'identity issuer, current signed revocation snapshot, authenticated source-machine provenance, independent C132 and PC2 fractal source transfer remain dependencies','constituent_decision':'ratification and specified open constitutional clauses remain pending','invariants':{'KX108_AUTHORITY':'UNCHANGED','CONSTITUTION_RATIFIED':False,'G4Q':'HOLD','LEGAL_VALIDATION':'PENDING','FREEZE':'HOLD','RELEASE':'HOLD'}},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if not (OUT/'08_INTERVENTIONS_HUMAINES/PROCEDURE_UNIQUE_INTERVENTIONS_HUMAINES.md').exists():
    text('08_INTERVENTIONS_HUMAINES/PROCEDURE_UNIQUE_INTERVENTIONS_HUMAINES.md', '''# Procédure unique — interventions humaines P1

    ## État

    Aucune action humaine n’est à solliciter pendant la construction technique. Les preuves historiques présentes ne créent pas un besoin de re-signature. Aucun challenge réel n’est émis par ce dossier. La procédure demeure préparatoire tant que les entrées externes et la constitution du paquet ne sont pas prêtes.

    ## Ordre conditionnel des actes futurs

    1. **PC1, après préparation complète** — revue humaine du paquet constituant et de son empreinte; décision explicite de ratification ou rejet. Précondition : version candidate figée pour revue, matrice 105 dispositions et avis juridique joints. Sortie : décision signée par le fondateur via son mécanisme natif, jamais par l’agent. Arrêt si hash/versions diffèrent.
    2. **PC1** — préparation d’une seule demande de signature constituante fraîche lorsque la décision précédente le requiert. Précondition : approbation humaine explicite, nonce neuf créé par la CLI native, procédure de reprise et sauvegarde prête. Sortie : réponse signée importée et reçue; vérification cryptographique et consommation unique du nonce. Arrêt à l’expiration, incohérence d’empreinte ou consommation antérieure; ne jamais réessayer avec le même nonce.
    3. **Organisme externe / PC1 import** — fournir le certificat/attestation d’identité civile, le `FounderKeyBinding` signé par un issuer reconnu et le `RevocationSnapshot` signé encore valide. Précondition : issuer, scope, chaîne et date admis par une politique ratifiée. Sortie : fichiers publics vérifiables + chaîne de provenance; aucune clé privée demandée/exportée. Arrêt si issuer inconnu, révocation périmée ou certificat hors période.
    4. **PC1** — soumettre l’extension de mandat au véritable registrar C655 et obtenir reçu; puis ancrer cet état au véritable C675 et vérifier consommation C875. Précondition : schémas natifs approuvés et autorités constituées; KX108 reste décisionnaire pour chaque opération. Sorties : reçus natifs liés par hash; arrêt si les consommateurs ne couvrent pas les versions courantes.
    5. **PC1 et PC2 en une seule fenêtre groupée** — uniquement si le transfert Brody fractal s’avère nécessaire après confirmation de l’indisponibilité PC1. PC2 fournit la source exacte et manifeste/hash; PC1 importe dans un espace candidat et effectue revue/licence/provenance. Aucune mémoire protégée ni base active ne transite. Les deux actes doivent être préparés ensemble avant ouverture de fenêtre; aucun aller-retour pour vérifications automatisables.

    ## Fichiers et commandes

    Les chemins et CLI candidates sont indexés dans `06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json`. Aucune commande de signature, d’émission de challenge, de registrar ou d’activation n’est actuellement autorisée ni suffisamment prête pour figurer comme exécutable. Après stabilisation, les commandes PowerShell exactes devront être copiées depuis l’aide de la CLI native et liées à des entrées fraîchement hachées; ne pas réutiliser les valeurs temporaires des rapports R06/R08.

    ## Conservation et reprise

    Conserver chaque entrée/sortie en nouvel emplacement horodaté, SHA-256, machine, heure UTC, version du contrat et résultat de vérification. Les preuves originales et bases anti-rejeu sont immuables; une reprise après expiration utilise un nouveau dossier et un nouveau nonce. Ne jamais restaurer une base anti-rejeu depuis une sauvegarde antérieure pour contourner une consommation.
    ''')
if not (OUT/'09_CLOTURE/BLOCAGES_REELS_RESTANTS.md').exists():
    text('09_CLOTURE/BLOCAGES_REELS_RESTANTS.md', '''# Blocages réels restants

    Un défaut purement local et reproductible ne doit pas être reporté ici avant correction. Les points ci-dessous dépendent d’une autorité, preuve, source externe ou décision qui ne peut être synthétisée localement.

    | Blocage | Catégorie | Pourquoi non résoluble localement | Dépendance précise | Transition bloquée |
    |---|---|---|---|---|
    | Constitution V0.3 non ratifiée et choix constituants ouverts | Décision constituante nécessaire | Une décision ne peut être inventée par l’intégration | Revue/ratification fondatrice et avis juridique requis | Activation constitutionnelle/souveraine |
    | G4Q : identité civile → clé | Preuve externe nécessaire | Un issuer civil reconnu, son assertion signée et statut de révocation ne sont pas présents comme preuve authentifiée | `FounderKeyBinding`, certificat/attestation, `RevocationSnapshot` signé courant | Qualification/enregistrement du mandat |
    | Provenance machine PC2 du reçu G4P importé | Preuve externe nécessaire | L’empreinte locale valide le fichier importé, pas l’identité du vérificateur ni son origine | Chaîne d’attestation de transfert vérifiable depuis PC2, si cette provenance est requise | Admission de G4P comme preuve de machine authentifiée |
    | Registre C655 souverain / ancrage C675 / résolution C875 | Contrat et autorité externe nécessaires | Les sources actuelles signalent que le schéma C655 manque le mandat interne, C675 n’ancre que le schéma courant et C875 résout le pair seulement | Extension native approuvée, reçu registrar, ancrage courant et vrai consommateur mandate | Enregistrement et résolution d’autorité |
    | Attestation indépendante C132 | Preuve externe nécessaire | Une attestation ne peut être fabriquée par les mêmes producteurs candidats | Vérificateur indépendant et attestation vérifiable sous politique adoptée | Qualification indépendante Sigma |
    | Producteur mémoire fractale Brody F10 PC2 | Source externe nécessaire | Seule la référence PC2 est localisée; code non transféré et comportement non démontré sur PC1 | Source native, manifeste/hash, licence/provenance et contrat de consommateur | Démonstration de la continuité fractale authentique |
    | Autorisation KX108 par opération | Autorisation humaine/gouvernée ultérieure | Aucune autorisation actuelle ne s’applique à une future écriture | Autorisation native KX108 fraîche, exacte et contextualisée après ratification | Writer réel / mutation gouvernée |
    | Validation juridique | Validation externe nécessaire | Droit applicable et qualification par domaine ne sont pas établis par tests logiciels | Avis juridique compétent | LEGAL_VALIDATION |

    Pas de challenge temporel, signature, activation, reset de registre ou Writer réel n’est requis pour la stabilisation candidate locale.
    ''')
text('05_TRANSACTIONS/TRANSACTION_SPINE_REFERENCE.md', '''# Référence PRE / Writer / POST

Le consommateur R08 `scripts/obsidia_p1_vertical_convergence_v1.py::build_transaction_evidence_spine` lie les événements fournis par `transaction_id` et `binding_sha256`; les étapes absentes restent `ABSENT`, doublons ou contradictions produisent HOLD. Les validateurs R06 conservent la cohérence sémantique PRE/Sigma/C132. Les sources restent dans le runtime natif et sont référencées dans le graphe.

Aucun Writer réel, effet hôte, permission hôte ou événement POST réel n’a été réalisé. Le futur flux exige décision humaine applicable, preuves indépendantes quand le contrat les impose et verdict KX108 propre à l’opération. Le spine ne produit ni approbation, ni attestation, ni effet.
''')
text('02_ARCHITECTURE/INTERFACES_NATIVES.md', '''# Interfaces natives et consommateurs

- Genesis/G4P/G4Q/C655/C675/C875 : `scripts/obsidia_p1_genesis_g4q_v1.py`, `scripts/obsidia_founder_genesis_candidate_v1.py`, `scripts/obsidia_p1_authority_registry_extension_v1.py`, `scripts/obsidia_p1_vertical_convergence_v1.py`.
- Sigma/C132 : `sigma/{contracts,guard,protocols,domains/tooling_build_agents}.py`; tests d’attestation indépendante et mesures candidates.
- PRE/Writer/POST : `scripts/obsidia_pre_execution_context.py`, `scripts/obsidia_governed_writer_v1.py`, `scripts/obsidia_post_execution_disposition_v0.py`.
- OS0–OS4 / Obsidure : runtime `scripts/`, `periphery/agents/`, adapters OS4; OS3 authentique reste documenté comme dépendance source externe dans R07C.
- Mémoire fractale : contrat de consommation futur seulement; le code F10 PC2 n’est pas copié dans P1.

Les chemins d’import Python reposent sur `assembly/g1_g2_runtime_v1` comme racine de travail pour les suites existantes; la commande de régression de clôture doit fixer explicitement ce répertoire, sans installer une deuxième copie du runtime.
''')
text('07_VALIDATION/REGRESSION_SCOPE.md', '''# Portée de régression P1

La régression finale s’exécute depuis `assembly/g1_g2_runtime_v1` sur les suites intégration et non-sovereignty du runtime avec fixtures synthétiques. Les preuves G4P existantes, signatures, stores anti-rejeu, registres protégés, endpoints live, USB et Writer ne sont pas rejoués ni mutés. Les suites qui nécessitent réseau, services ou secrets sont d’abord identifiées par leur marqueur; elles ne sont pas remplacées par de faux endpoints.

Le résultat exact de la passe finale est consigné dans `RESULTATS_REGRESSION_GLOBALE.json`. Un échec préexistant est séparé d’une régression; aucun résultat attendu ne sera assoupli.
''')
# Main state report/checkpoint last (S1/S2 are complete at this point).
phase={'phase':'S1-S2','status':'complete','completed_utc':now,'work':['Created single P1_CONSOLIDATION reference folder and required directory layout.','Inventoried local repository sources, imports, candidate artifacts, tests and reports with SHA-256 and provenance paths.','Created high-level dependency graph and candidate config reference.','Indexed historical/candidate evidence with authority limitations; did not copy/alter originals.'],'files':['P1_CONSOLIDATION/00_DIRECTION/PLAN_DIRECTEUR_P1.md','P1_CONSOLIDATION/00_DIRECTION/ETAT_REEL_P1.json','P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json','P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/DEPENDENCY_GRAPH.json','P1_CONSOLIDATION/04_PREUVES/INDEX_DES_PREUVES.json'],'sha256':{},'remaining':['Complete local technical corrections/interfaces and integrated regression.','Rebuild manifests/checkpoint after final source state.','Finalize consolidated human procedure and closure report.'],'next_action':'Inspect integration gaps against existing P1 contracts; implement bounded local repairs without touching protected WIP, then run global regression.'}
for f in phase['files']:
 p=ROOT/f
 if p.exists(): phase['sha256'][f]=sha(p)
dump('00_DIRECTION/CHECKPOINT_GLOBAL.json',{'schema':'OBSIDIA_P1_GLOBAL_CHECKPOINT_V1','updated_utc':now,'reference_head':BASE_HEAD,'current_head':git('rev-parse','HEAD'),'branch':git('branch','--show-current'),'worktree_status_snapshot':status.splitlines(),'preexisting_wip_preserved':True,'phases':[phase],'invariants':{'KX108_AUTHORITY':'UNCHANGED','CONSTITUTION_RATIFIED':False,'G4Q':'HOLD','LEGAL_VALIDATION':'PENDING','FREEZE':'HOLD','RELEASE':'HOLD','no_reset':True,'no_cleanup':True,'no_delete':True,'no_commit':True,'no_push':True,'no_private_key_export':True,'no_nonce_reuse':True,'no_host_permission_change':True,'no_canonical_mutation':True,'no_sigma_sovereign_activation':True,'no_path_b_activation':True,'no_real_writer':True}})
text('00_DIRECTION/INDEX.md', '''# Dossier directeur P1 — index de reprise

- Plan et état : `PLAN_DIRECTEUR_P1.md`, `ETAT_REEL_P1.json`
- Dernier checkpoint : `CHECKPOINT_GLOBAL.json`
- Architecture et dépendances : `02_ARCHITECTURE/`, `06_SOURCES_ET_DEPENDANCES/DEPENDENCY_GRAPH.json`
- Sources, provenance et empreintes : `06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json`
- Constitution : `01_CONSTITUTION/CONSTITUTION_IMPLEMENTATION_MATRIX.md`
- Preuves : `04_PREUVES/INDEX_DES_PREUVES.json`
- Transactions : `05_TRANSACTIONS/TRANSACTION_SPINE_REFERENCE.md`
- Validation : `07_VALIDATION/`
- Intervention humaine : `08_INTERVENTIONS_HUMAINES/PROCEDURE_UNIQUE_INTERVENTIONS_HUMAINES.md`
- Blocages et clôture : `09_CLOTURE/BLOCAGES_REELS_RESTANTS.md`, `09_CLOTURE/RAPPORT_CONSOLIDE_P1.md`

Les manifestes pointent vers les sources natives; ce dossier ne remplace ni moteur, ni registre, ni preuve originale.
''')
print(json.dumps({'files_indexed':len(entries),'duplicate_groups':len(duplicates),'proof_artifacts':len(proofs),'imports':len(imports),'checkpoint':str(OUT/'00_DIRECTION/CHECKPOINT_GLOBAL.json')},ensure_ascii=False))
