"""Zone `fonctions reunification` : moteurs des trois Codex composés, chaînes GOUVERNER / OPTIMISER / CONSTRUIRE (P1-METADATA-02).

NON SOUVERAIN. Code 0 : contrôle ou chaîne conforme ; code 2 : refus, divergence ou chaîne arrêtée. La porte KX108 répond HOLD.
"""
from __future__ import annotations

import json
from pathlib import Path


def _U():
    import obsidia_p1_reunification_v1 as U
    return U


def _j(p: str):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def enregistrer(top, F) -> None:
    out = F.out
    DOSSIER = F.REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_METADATA_02"

    def protege(f):
        def g(a) -> int:
            try:
                return f(a)
            except (_U().ReunificationError, OSError, json.JSONDecodeError, KeyError, SyntaxError) as exc:
                out(f"Refus : {type(exc).__name__}: {str(exc)[:200]}")
                return 2
        return g

    def montrer(r: dict, a) -> int:
        for i, e in enumerate(r["etapes"], 1):
            out(f"  {i}. {e['etape']} : {e['statut']}  [{e['organe']}]")
            for k in ("constats", "manques", "problemes", "raisons", "raison", "ecarts"):
                if e.get(k):
                    out(f"       {k} : {json.dumps(e[k], ensure_ascii=False)}")
            for n, v in (e.get("fonctions") or {}).items():
                out(f"       {n} : {v['verdict']}" + (f" ({v.get('raison') or v.get('dependances')})" if v.get("raison") or v.get("dependances") else ""))
        out(f"Chaîne {r['chaine']} : {r['status']}. Aucune exécution autorisée ; KX108 répond {r['porte'].get('status')}.")
        rc = F._sortie_scellee(a, r)
        return rc or (0 if r["conforme"] else 2)

    def gouverner(a) -> int:
        org = _j(a.entree)
        if "build04_mission_extension" in org:
            out("Refus : exemple BUILD04 brut ; utilisez une enveloppe P1_PRODUCT_ADMIN_DATA_V1.")
            return 2
        ref = F._relire_scelle(a.reference) if a.reference else None
        if ref and not ref[0]:
            out("Refus : référence altérée.")
            return 2
        return montrer(_U().chaine_gouverner(org, admin=lambda op: F._admin(op, Path(a.entree), a.at), reference=ref[1]["candidate"]["empreintes"] if ref else None), a)

    def confine(src: str, cas: list) -> dict:
        import obsidia_p1_engineering_projects_v1 as EP
        return EP.run_sandbox_tests(src, cas)

    def optimiser(a) -> int:
        lire = lambda p: Path(p).read_text(encoding="utf-8")  # noqa: E731
        return montrer(_U().chaine_optimiser(lire(a.avant), lire(a.apres), a.fonctions.split(","), objectif=a.objectif, cas=_j(a.cas) if a.cas else None, tester=confine), a)

    def construire(a) -> int:
        return montrer(_U().chaine_construire(_j(a.besoin), mandat=_j(a.mandat) if a.mandat else None, base=Path(a.base)), a)

    def representer(a) -> int:
        r = _U().representer(_j(a.fichier), source_ref="fichier:" + Path(a.fichier).name)
        d = r["relations_derivees"]
        out(f"{r['status']} : IR {r['ir_sha256'][:16]}… · graphe {r['graphe_sha256'][:16]}… · {r['termes']} termes, {r['relations']} relations, {d['derivees']} dérivées{' (tronqué)' if d['tronque'] else ''}")
        return F._sortie_scellee(a, {k: v for k, v in r.items() if k != "graphe"})

    def induire(a) -> int:
        r = _U().induire(_j(a.exemples), _j(a.candidats) if a.candidats else None)
        out(f"{r['status']} : {r['exemples']} exemples, {r['variables']} variable(s), contraintes {[c['kind'] for c in r['contraintes']]}")
        for i, ok in enumerate(r["conformite"]):
            out(f"  candidat {i} : {'conforme à la forme observée' if ok else 'NON CONFORME'}")
        return F._sortie_scellee(a, r) or (0 if all(r["conformite"]) else 2)

    def equivalence(a) -> int:
        r = _U().equivalence_textuelle(a.source, a.cible, a.domaine)
        out(f"{r['verdict']} ({r['moteur']['status']}, domaine {a.domaine})")
        if r["moteur"].get("environment"):
            out(f"  contre-exemple : {r['moteur']['environment']}")
        out("Portée : " + r["portee"])
        return 0 if r["verdict"] == "EQUIVALENCE_PROUVEE_DANS_LE_MODELE" else 2

    def analyser(a) -> int:
        src = Path(a.fichier).read_text(encoding="utf-8")
        r = _U().analyser_java(src) if a.langage == "java" else _U().analyser_typescript(src) if a.langage == "typescript" else _U().analyser_code(src, source_ref="fichier:" + Path(a.fichier).name)
        out(json.dumps({k: v for k, v in r.items() if k != "analyse"}, ensure_ascii=False))
        return 0

    def lois(a) -> int:
        r = _U().confronter_lois()
        out(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if r["status"] == "LOIS_CONCORDANTES" else 2

    def registres(a) -> int:
        import obsidia_p1_registry_replay_v1 as R
        r = R.rejouer(lean=a.lean)
        for x in r["registres"]:
            for y in x["regles"]:
                if a.detail or y["verdict"].split(":")[0] not in ("CONFORME", "DOCUMENTAIRE"):
                    out(f"  [{y['verdict']}] {x['registre'].split('/')[-1]} · {y['regle']} — {y.get('note', '')}")
        out(f"{r['nombre']} registres rejoués : " + ", ".join(f"{k} {v}" for k, v in r["bilan"].items()) + ". Une divergence est montrée, jamais tranchée.")
        return F._sortie_scellee(a, r) or (2 if r["bilan"].get("DIVERGENCE") else 0)

    def portabilite(a) -> int:
        import obsidia_portability_contract_v1 as P
        r = P.inspect_portability(P.load_manifest(), runtime_root=F.RUNTIME)
        for e in r["entries"]:
            out(f"  {e['status']:<26} {e['module']}")
        out(f"{r['status']}" + (f" : {r['reason']}" if r["reason"] else "") + " — une empreinte épinglée n'est pas une autorisation.")
        return 0 if r["portable_closure_verified"] else 2

    def lots(a) -> int:
        d = _j(DOSSIER / "ETAT_LOTS.json")
        for l in d["lots"]:
            if (not a.etat or l["etat"] == a.etat) and (not a.id or l["lot"] == a.id):
                out(f"  {l['lot']} [{l['etat']}] {l['module'].split('07_VALIDATION/')[-1]} — {l['motif']}")
        out(f"{len(d['lots'])} lots : " + ", ".join(f"{k} {v}" for k, v in d["bilan"].items()))
        return 0

    def couverture(a) -> int:
        d = _j(DOSSIER / "COUVERTURE_15_27_105.json")
        for x in d["fonctions_commerciales"] + d["capacites_techniques"]:
            if a.id and str(x["id"]) != a.id:
                continue
            out(f"  {x['id']} {x['nom']} — " + " · ".join(f"{k} : {v}" for k, v in x["reponses"].items()) if a.id else f"  {x['id']:<4} {x['nom'][:70]:<70} {x['synthese']}")
        out(d["lecture"])
        return 0

    z = top.add_parser("reunification").add_subparsers(dest="cmd", required=True)

    def cmd(nom, f, sortie=False):
        x = z.add_parser(nom)
        x.set_defaults(fn=protege(f))
        if sortie:
            x.add_argument("--sortie")
        return x

    x = cmd("gouverner", gouverner, True); x.add_argument("--entree", default=str(F.DEFAULT_INPUT)); x.add_argument("--at", default="2026-12-15T10:00:00Z"); x.add_argument("--reference")
    x = cmd("optimiser", optimiser, True); x.add_argument("avant"); x.add_argument("apres"); x.add_argument("--fonctions", required=True); x.add_argument("--objectif", required=True); x.add_argument("--cas")
    x = cmd("construire", construire, True); x.add_argument("--besoin", required=True); x.add_argument("--mandat")
    x = cmd("representer", representer, True); x.add_argument("fichier")
    x = cmd("induire", induire, True); x.add_argument("exemples"); x.add_argument("--candidats")
    x = cmd("equivalence", equivalence); x.add_argument("--source", required=True); x.add_argument("--cible", required=True); x.add_argument("--domaine", default="int")
    x = cmd("analyser", analyser); x.add_argument("fichier"); x.add_argument("--langage", choices=["python", "java", "typescript"], default="python")
    cmd("lois", lois)
    x = cmd("registres", registres, True); x.add_argument("--lean", action="store_true"); x.add_argument("--detail", action="store_true")
    cmd("portabilite", portabilite)
    x = cmd("lots", lots); x.add_argument("--etat"); x.add_argument("--id")
    x = cmd("couverture", couverture); x.add_argument("--id")
