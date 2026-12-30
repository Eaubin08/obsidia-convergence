"""Routes FastAPI READ_AND_PROPOSE pour P1-USAGE-01 (raccordement progressif sans autorité UI)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException

import obsidia_p1_usage_pilot_v1 as UP


def enregistrer_usage(app: FastAPI, dossier_etat: Path) -> None:
    pilote = UP.PiloteUsage(dossier_etat)

    @app.get("/api/p1/usage/summary")
    def p1_usage_summary() -> dict[str, Any]:
        st = pilote.etat()
        return {
            "schema": "P1_USAGE_SUMMARY_V1",
            "chantier_actif": st["chantier_actif"],
            "traductions_count": len(st["traductions"]),
            "dossiers_transmission_count": len(st["dossiers_transmission"]),
            "invariants": UP.INVARIANTS,
            "execution_authorized": False,
        }

    @app.get("/api/p1/usage/projects")
    def p1_usage_projects() -> dict[str, Any]:
        st = pilote.etat()
        return {
            "chantier_actif": st["chantier_actif"],
            "invariants": UP.INVARIANTS,
            "execution_authorized": False,
        }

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
        return pilote.enregistrer_traduction(besoin, evaluer_labo=False)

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
