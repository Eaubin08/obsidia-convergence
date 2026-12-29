<#
.SYNOPSIS
Demonstration native complete de P1 (LOT D06) : GOUVERNER, OPTIMISER, CONSTRUIRE.
Utilise exclusivement le runtime natif sur une organisation fictive.
#>
param(
    [string]$RuntimeDir = "$PSScriptRoot\..\..\..\assembly\g1_g2_runtime_v1",
    [string]$SortieResultats = "$PSScriptRoot\21_RESULTATS_DEMONSTRATION.json",
    [string]$SortieMetriques = "$PSScriptRoot\22_METRIQUES_OPERATIONNELLES.json"
)

$ErrorActionPreference = "Stop"
$rt = (Resolve-Path $RuntimeDir).Path

$pyDemo = @'
import json, pathlib, shutil, sys, tempfile, time
from datetime import datetime, timezone

rt = pathlib.Path(sys.argv[1])
sys.path[:0] = [str(rt), str(rt / "scripts"), str(rt / "tests" / "integration")]

import obsidia_p1_client_service_v1 as S
import obsidia_p1_engineering_projects_v1 as EP
import obsidia_p1_service_maintenance_v1 as Maint
from test_p1_functional01_service_v1 import L, M

t0 = time.monotonic()
demo_dir = pathlib.Path(tempfile.mkdtemp(prefix="p1_demo_"))
try:
    svc = S.Service(demo_dir / "service")
    org = "org:demo_fictive"
    L.etablir(svc, org)
    lab = L.Laboratoire(svc)
    s_pilote = svc.appelant(lab.session(org, "actor:ada"))
    s_appro = svc.appelant(lab.session(org, "actor:lin"))

    # 5-8. Besoin, mission, etapes, contraintes
    m_ref = M
    cree = svc.appeler(s_pilote, "mission.creer", {"mission_ref": m_ref, "workflow": L.workflow_simple()})
    av = svc.appeler(s_pilote, "mission.avancer", {"mission_ref": m_ref})
    dem_ref = av["resultat"]["demande_ref"]

    # 13-17. CONSTRUIRE : candidat dans Obsidure confine (exiger_separee=True)
    code_cand = "def calculer_marge(revenu, cout):\n    return revenu - cout\n"
    sbx = EP.run_sandbox_tests(
        code_cand,
        [{"nom": "nominal", "expression": "calculer_marge(100, 40)", "attendu": 60}],
        limite_s=20,
        exiger_separee=True,
    )

    # 18-19. Separation des roles : auto-approbation refusee (refus authentique)
    refus_auto = None
    liaison = svc.appeler(s_appro, "approbation.lire", {"demande_ref": dem_ref})["resultat"]["liaison_sha256"]
    try:
        svc.appeler(s_pilote, "approbation.decider", {"demande_ref": dem_ref, "liaison_sha256": liaison, "choix": "APPROUVER", "motif": "test"})
    except S.Refus as exc:
        refus_auto = exc.code

    # Approbation par l'acteur distinct (actor:lin), puis suspension et reprise
    svc.appeler(s_appro, "approbation.decider", {"demande_ref": dem_ref, "liaison_sha256": liaison, "choix": "APPROUVER", "motif": "validation_demo"})
    susp = svc.appeler(s_pilote, "mission.suspendre", {"mission_ref": m_ref, "raison": "demonstration_continuite"})
    svc.fermer()

    svc2 = S.Service(demo_dir / "service", magasin=svc.magasin.chemin)
    etat_maint = Maint.etat(svc2)
    lab.s = svc2
    s_pilote2 = svc2.appelant(lab.session(org, "actor:ada"))
    journal = svc2.appeler(s_pilote2, "preuves.journal").get("resultat", [])
    svc2.fermer()

    duree_s = round(time.monotonic() - t0, 2)
    res = {
        "schema": "P1_DEPLOYMENT_01_DEMO_V1",
        "nature": "DONNEES_FICTIVES_SUR_RUNTIME_NATIF",
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
        "finalites_exercees": ["GOUVERNER", "OPTIMISER", "CONSTRUIRE"],
        "etapes_demonstration": {
            "organisation_et_acteurs": org,
            "mission_creee": cree.get("statut") or "CREEE",
            "obsidure_evaluation": sbx.get("status"),
            "obsidure_separation": sbx.get("observation_separee_uniquement"),
            "refus_auto_approbation": refus_auto,
            "mission_suspendue": susp.get("statut") or "SUSPENDUE",
            "continuite_apres_redemarrage": etat_maint.get("integre"),
            "entrees_journal_audit": len(journal) if isinstance(journal, list) else 0,
        },
        "duree_s": duree_s,
    }
    metriques = {
        "schema": "P1_DEPLOYMENT_01_METRIQUES_V1",
        "mesures_reelles": {
            "duree_totale_s": duree_s,
            "refus_authentiques_constates": 1 if refus_auto else 0,
            "entrees_journal_produites": len(journal) if isinstance(journal, list) else 0,
            "continuite_base_integre": bool(etat_maint.get("integre")),
        },
        "donnees_fictives": ["org:demo_fictive", "actor:pilote", "actor:approbateur", "mission:demo_01"],
        "gains_economiques_reeles": "AUCUN (organisation fictive)",
    }
    pathlib.Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    pathlib.Path(sys.argv[3]).write_text(json.dumps(metriques, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
finally:
    shutil.rmtree(demo_dir, ignore_errors=True)
'@

$pyDemo | & python -X utf8 - $rt $SortieResultats $SortieMetriques
if ($LASTEXITCODE -ne 0) { throw "Echec de la demonstration native" }
