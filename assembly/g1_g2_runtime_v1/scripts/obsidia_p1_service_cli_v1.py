"""Zone `fonctions service` (P1-FUNCTIONAL-01) : le service client depuis le poste. Mêmes fonctions, mêmes droits et mêmes quotas que l'API.

La CLI est tenue par l'opérateur du poste : elle agit au nom d'un acteur inscrit et le journal porte OPERATEUR_LOCAL. Code 0 : fait ; 2 : refus. Aucun effet réel.
"""
from __future__ import annotations

import json
from pathlib import Path


def enregistrer(top, F) -> None:
    out = F.out

    def ouvrir(a):
        import obsidia_p1_client_service_v1 as S
        import obsidia_p1_canonical_runtime_v1 as CR  # noqa: F401 (enregistre besoin.soumettre, resultat.*)
        d = Path(a.base) / "service"
        return S, S.Service(d, magasin=a.base_de_donnees or None)

    def protege(f):
        def g(a) -> int:
            from obsidia_p1_service_store_v1 import Refus
            try:
                return f(a)
            except Refus as exc:
                out(f"Refus : {exc.code}" + (f" — {json.dumps(exc.detail, ensure_ascii=False, default=str)}" if exc.detail else ""))
            except (OSError, ValueError) as exc:
                out(f"Refus : {type(exc).__name__}: {str(exc)[:200]}")
            return 2
        return g

    def inscrire(a) -> int:
        _, s = ouvrir(a)
        r = s.inscrire(a.organisation, a.principal, a.acteur, [x for x in a.droits.split(",") if x], actif=not a.retirer)
        out(f"{a.principal} → {a.acteur} : {r['corps']['etat']}, droits {', '.join(r['corps']['droits']) or 'aucun'} (droits du service, aucune autorité).")
        return 0

    def confiance(a) -> int:
        _, s = ouvrir(a)
        rev = json.loads(Path(a.revocations).read_text(encoding="utf-8"))
        s.faire_confiance(json.loads(Path(a.emetteur).read_text(encoding="utf-8")), rev) if a.emetteur else s.actualiser_revocations(rev)
        out(f"Émetteur de laboratoire enregistré ; {len(rev['revoked_principal_refs'])} identité(s) révoquée(s) ; liste valable jusqu'au {rev['expires_utc']}.")
        return 0

    def quotas(a) -> int:
        _, s = ouvrir(a)
        try:
            v = {k: int(n) for k, n in (x.split("=", 1) for x in a.valeur or [])}
        except ValueError:
            out("Refus : écrire --valeur nom=nombre.")
            return 2
        r = s.fixer_quotas(a.organisation, **v)["corps"] if v else s.espace(a.organisation, "operateur:local").quotas()
        for k, n in r.items():
            out(f"  {k} : {n}")
        return 0

    def operations(a) -> int:
        import obsidia_p1_client_service_v1 as S
        import obsidia_p1_canonical_runtime_v1 as CR  # noqa: F401
        for k, (_, d, r, p) in S.OPERATIONS.items():
            out(f"  {k} [{d}] {' '.join(r)}" + (f" (facultatif : {' '.join(p)})" if p else ""))
        out(f"{len(S.OPERATIONS)} opérations, identiques dans l'API : POST /api/p1/client/op/<operation>.")
        return 0

    def appeler(a) -> int:
        _, s = ouvrir(a)
        e = json.loads(Path(a.entree).read_text(encoding="utf-8")) if a.entree else {}
        for x in a.champ or []:
            k, _, v = x.partition("=")
            e[k] = v
        r = s.appeler(s.operateur(a.organisation, a.acteur), a.operation, e)
        if a.sortie:
            f = Path(a.sortie)
            if f.exists():
                out(f"Refus : {f} existe déjà.")
                return 2
            f.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            out(json.dumps(r["resultat"], ensure_ascii=False, indent=1, default=str))
        out(f"Journal {r['journal'][:16]}… ; aucune autorisation d'exécution (KX108 seul).")
        return 0

    def modele(a) -> int:
        """Organisation et workflow FICTIFS, pour essayer."""
        import obsidia_p1_service_lab_v1 as L
        d = Path(a.dossier)
        d.mkdir(parents=True, exist_ok=True)
        for n, v in (("organisation.json", {"organisation": L.organisation(a.organisation)}), ("workflow.json", {"mission_ref": "mission:relecture", "workflow": L.workflow_simple()})):
            if (d / n).exists():
                out(f"Refus : {d / n} existe déjà.")
                return 2
            (d / n).write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
        out(f"Données fictives écrites dans {d}.")
        return 0

    z = top.add_parser("service").add_subparsers(dest="cmd", required=True)

    def cmd(nom, f):
        x = z.add_parser(nom)
        x.set_defaults(fn=protege(f))
        x.add_argument("--base-de-donnees", dest="base_de_donnees", help="base SQLite de l'API (sinon : --base/service/service.db)")
        return x
    x = cmd("inscrire", inscrire); x.add_argument("organisation"); x.add_argument("principal"); x.add_argument("acteur"); x.add_argument("--droits", default="LIRE"); x.add_argument("--retirer", action="store_true")
    x = cmd("confiance", confiance); x.add_argument("--emetteur"); x.add_argument("--revocations", required=True)
    x = cmd("quotas", quotas); x.add_argument("organisation"); x.add_argument("--valeur", action="append")
    cmd("operations", operations)
    x = cmd("appeler", appeler); x.add_argument("operation"); x.add_argument("--organisation", required=True); x.add_argument("--acteur", required=True); x.add_argument("--entree"); x.add_argument("--champ", action="append"); x.add_argument("--sortie")
    x = cmd("modele", modele); x.add_argument("--organisation", default="org:alpha"); x.add_argument("--dossier", required=True)
