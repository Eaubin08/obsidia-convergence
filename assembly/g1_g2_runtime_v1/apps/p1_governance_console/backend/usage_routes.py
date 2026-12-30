"""Routes FastAPI READ_AND_PROPOSE pour P1-USAGE-02 (raccordement effectif cockpit + moteurs natifs)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_RT_DIR = str(Path(__file__).resolve().parents[3])
if _RT_DIR not in sys.path:
    sys.path.insert(0, _RT_DIR)

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import HTMLResponse

import obsidia_p1_usage_pilot_v1 as UP

COCKPIT_HTML = Path(__file__).resolve().parent.parent / "reference" / "usage_cockpit.html"


def enregistrer_usage(app: FastAPI, dossier_etat: Path) -> None:
    pilote = UP.PiloteUsage(dossier_etat)

    @app.get("/usage", response_class=HTMLResponse, include_in_schema=False)
    def p1_usage_cockpit() -> HTMLResponse:
        if COCKPIT_HTML.is_file():
            return HTMLResponse(COCKPIT_HTML.read_text(encoding="utf-8"))
        return HTMLResponse("<h1>P1 Usage Cockpit</h1><p>usage_cockpit.html absent</p>")

    @app.get("/api/p1/usage/summary")
    def p1_usage_summary() -> dict[str, Any]:
        st = pilote.etat()
        carto = UP.charger_cartographie()
        return {
            "schema": "P1_USAGE_SUMMARY_V2",
            "chantier_actif": st["chantier_actif"],
            "chantiers_cartographie": len(carto.get("projects", [])),
            "chantiers_declares_interface": len(st.get("chantiers_declares", [])),
            "dossiers_transmission_count": len(st.get("dossiers_transmission", [])),
            "invariants": UP.INVARIANTS,
            "execution_authorized": False,
        }

    @app.get("/api/p1/usage/projects")
    def p1_usage_projects() -> dict[str, Any]:
        st = pilote.etat()
        carto = UP.charger_cartographie()
        return {
            "chantier_actif": st["chantier_actif"],
            "cartographie_source": carto.get("at"),
            "projects_cartographie": carto.get("projects", []),
            "chantiers_declares": st.get("chantiers_declares", []),
            "invariants": UP.INVARIANTS,
            "execution_authorized": False,
        }

    @app.post("/api/p1/usage/projects")
    def p1_usage_add_project(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            entree = pilote.declarer_chantier(payload)
            return {"ok": True, "chantier": entree, "execution_authorized": False}
        except UP.RefusUsage as exc:
            raise HTTPException(status_code=exc.http, detail={"reason": exc.code}) from exc

    @app.post("/api/p1/usage/active-project")
    def p1_usage_active_project(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            res = pilote.changer_chantier_actif(
                str(payload.get("chantier_id") or ""),
                explicit_founder_action=bool(payload.get("explicit_founder_action", False)),
            )
            return {**res, "execution_authorized": False}
        except UP.RefusUsage as exc:
            raise HTTPException(status_code=exc.http, detail={"reason": exc.code, "frontend_authority": "NONE"}) from exc

    @app.get("/api/p1/usage/resources")
    def p1_usage_resources() -> dict[str, Any]:
        return {
            "resource_allocation_authority": "NONE",
            "mode": "CONSULTATIF_LECTURE_SEULE",
            "invariants": UP.INVARIANTS,
            "execution_authorized": False,
        }

    @app.post("/api/p1/usage/translate")
    def p1_usage_translate(besoin: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return UP.traduire_besoin_reel(besoin, evaluer_labo=bool(besoin.get("evaluer_labo", False)))

    @app.post("/api/p1/usage/optimize")
    def p1_usage_optimize(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        obs = list(payload.get("observations") or [])
        return UP.analyser_optimisation_native(obs)

    @app.post("/api/p1/usage/handoff")
    def p1_usage_handoff(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return pilote.preparer_dossier_transmission(
            str(payload.get("mission_id") or "mission:usage"),
            instruction_originale=str(payload.get("instruction_originale") or ""),
            plan_directeur=str(payload.get("plan_directeur") or ""),
            etat_reel=dict(payload.get("etat_reel") or {}),
            acquis=list(payload.get("acquis") or []),
            sources=list(payload.get("sources") or []),
            checkpoint=dict(payload.get("checkpoint") or {}),
            limites=list(payload.get("limites") or []),
            prochaine_action=str(payload.get("prochaine_action") or ""),
        )
