"""Zone `fonctions reunification` : moteurs des trois Codex composés, chaînes GOUVERNER / OPTIMISER / CONSTRUIRE (P1-METADATA-02), organes natifs raccordés (P1-METADATA-03).

NON SOUVERAIN. Code 0 : contrôle ou chaîne conforme ; code 2 : refus, divergence ou chaîne arrêtée. La porte KX108 répond HOLD.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path


def _U():
    import obsidia_p1_reunification_v1 as U
    return U


def _j(p: str):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def enregistrer(top, F) -> None:
    out = F.out
    DOSSIER = F.REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_METADATA_03"

    def protege(f):
        def g(a) -> int:
            try:
                return f(a)
            except (_U().ReunificationError, OSError, json.JSONDecodeError, KeyError, SyntaxError, ValueError, zipfile.BadZipFile) as exc:
                out(f"Refus : {type(exc).__name__}: {str(exc)[:200]}")
                return 2
        return g

    def montrer(r: dict, a) -> int:
        for i, e in enumerate(r["etapes"], 1):
            out(f"  {i}. {e['etape']} : {e['statut']}  [{e['organe']}]")
            for k in ("constats", "manques", "problemes", "raisons", "raison", "ecarts", "signalements", "mesures"):
                if e.get(k):
                    out(f"       {k} : {json.dumps(e[k], ensure_ascii=False)}")
            for n, v in (e.get("fonctions") or {}).items():
                out(f"       {n} : {v['verdict']}" + (f" ({v.get('raison') or v.get('dependances')})" if v.get("raison") or v.get("dependances") else ""))
        if "organes" not in r:
            out("Organes natifs non consultés : ajoutez --contexte (sans valeur : contexte synthétique d'exemple).")
        out(f"Chaîne {r['chaine']} : {r['status']}. Aucune exécution autorisée ; KX108 répond {r['porte'].get('status')}.")
        rc = F._sortie_scellee(a, r)
        return rc or (0 if r["conforme"] else 2)

    def organes(a) -> dict:
        """Paramètres des organes natifs. Un point de reprise vient d'une sortie scellée, jamais d'un fichier libre."""
        if not a.contexte:
            if a.reprise or getattr(a, "exiger", None):
                raise ValueError("CONTEXTE_REQUIS:--reprise et --exiger supposent --contexte")
            return {}
        import obsidia_p1_chain_organs_v1 as B
        precedent = None
        if a.reprise:
            ok, corps = F._relire_scelle(a.reprise)[:2]
            points = (corps.get("candidate", {}).get("dossier_de_relecture") or {}).get("points_de_reprise") if ok else None
            if not points:
                raise ValueError("POINT_DE_REPRISE_ABSENT_OU_ALTERE")
            precedent = points[-1]
        return {"contexte": B.contexte(None if a.contexte == "EXEMPLE" else Path(a.contexte)), "precedent": precedent}

    def gouverner(a) -> int:
        org = _j(a.entree)
        if "build04_mission_extension" in org:
            out("Refus : exemple BUILD04 brut ; utilisez une enveloppe P1_PRODUCT_ADMIN_DATA_V1.")
            return 2
        ref = F._relire_scelle(a.reference) if a.reference else None
        if ref and not ref[0]:
            out("Refus : référence altérée.")
            return 2
        return montrer(_U().chaine_gouverner(org, admin=lambda op: F._admin(op, Path(a.entree), a.at), reference=ref[1]["candidate"]["empreintes"] if ref else None, base=Path(a.base), at=a.at, **organes(a)), a)

    def confine(src: str, cas: list) -> dict:
        import obsidia_p1_engineering_projects_v1 as EP
        return EP.run_sandbox_tests(src, cas)

    def optimiser(a) -> int:
        lire = lambda p: Path(p).read_text(encoding="utf-8")  # noqa: E731
        return montrer(_U().chaine_optimiser(lire(a.avant), lire(a.apres), a.fonctions.split(","), objectif=a.objectif, cas=_j(a.cas) if a.cas else None, tester=confine, base=Path(a.base), exiger=a.exiger, **organes(a)), a)

    def construire(a) -> int:
        return montrer(_U().chaine_construire(_j(a.besoin), mandat=_j(a.mandat) if a.mandat else None, base=Path(a.base), **organes(a)), a)

    def eprouver(a) -> int:
        import obsidia_p1_organ_trials_v1 as T
        noms = a.epreuve or None
        if noms and set(noms) - set(T.EPREUVES):
            out("Refus : épreuve inconnue. Épreuves : " + ", ".join(T.EPREUVES))
            return 2
        r = T.eprouver(noms)
        for x in r["epreuves"]:
            out(f"  {x['epreuve']:<20} {x['influence']:<30} {x['alteration']}")
        out(f"{r['influents']} organes influents sur {r['nombre']} épreuves ; {r['autorisations']} autorisation. Influence démontrée en laboratoire, pas en production.")
        return F._sortie_scellee(a, r) or (0 if r["influents"] == r["nombre"] and not r["autorisations"] else 2)

    def programmes(a) -> int:
        import obsidia_p1_s35_programs_v1 as P
        r = P.rejouer(Path(a.archive))
        for x in r:
            out(f"  {'CONFORME' if x['conforme'] else 'NON CONFORME'}  {x['programme']} — {x['resultat']}")
        return 0 if all(x["conforme"] for x in r) else 2

    def questions(a) -> int:
        import obsidia_p1_structural_obligations_v1 as Q
        for x in Q.etat()["elements"]:
            out(f"  {x['id']} — à décider : {x['decision_requise']}")
            for o in x.get("obligations_preparees", ()):
                out(f"       {o['id']} ({o['objet']}) : {o['statut_propose']}" + "".join(f" ; {e}" for e in o.get("controle", {}).get("ecarts", ())))
        out("Aucune loi canonique n'est modifiée : ces éléments sont préparés pour décision.")
        return 0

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
        for e in _j(DOSSIER / "PORTABILITE_PROVENANCE.json")["elements"]:
            out(f"  {e['module']} : {e['explication']} À décider : {e['decision_requise']}.")
        out(f"{r['status']}" + (f" : {r['reason']}" if r["reason"] else "") + " — une empreinte épinglée n'est pas une autorisation.")
        return 0 if r["portable_closure_verified"] else 2

    def lots(a) -> int:
        d = _j(DOSSIER / "ETAT_LOTS.json")
        for l in d["lots"]:
            if (not a.etat or l["etat"] == a.etat) and (not a.qualification or l.get("qualification") == a.qualification) and (not a.id or l["lot"] == a.id):
                out(f"  {l['lot']} [{l['etat']}{' · ' + l['qualification'] if 'qualification' in l else ''}] {l['module'].split('07_VALIDATION/')[-1]} — {l['motif']}")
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

    def _m04():
        import obsidia_p1_metadata04_state_v1 as E
        return E

    def campagne(a) -> int:
        """Rejeu : cinq périodes d'une organisation fictive et quinze altérations."""
        import obsidia_p1_organization_campaign_v1 as K
        r = K.derouler(alterations=not a.sans_alterations)
        for p in r["periodes"]:
            out(f"  {p['periode']} {p['titre']} : {p['status']}, {p['etapes']} étapes" + (f" ; refus {json.dumps(p['refus'], ensure_ascii=False)}" if p["refus"] else ""))
        for x in r["alterations"]:
            out(f"  {'ARRETEE ' if x['arret'] else 'NON ARRETEE '} {x['alteration']:<26} {x['etape_attendue']}")
        out(f"{r['periodes_conformes']}/5 périodes conformes ; {r['alterations_arretees']}/{len(r['alterations'])} altérations arrêtées ; {r['autorisations']} autorisation. Données fictives.")
        return F._sortie_scellee(a, r) or (0 if r["periodes_conformes"] == 5 and r["alterations_arretees"] == len(r["alterations"]) and not r["autorisations"] else 2)

    def propositions(a) -> int:
        import obsidia_p1_optimization_depth_v1 as K
        r = K.etude(confine)
        out(f"  origine : {json.dumps(r['origine'])}")
        for n, x in r["propositions"].items():
            out(f"  {n:<14} {json.dumps(x['mesures'])}" + (f" REFUSEE {x['refus']}" if x["refus"] else f" dominée par {x['dominee_par']}" if x["dominee_par"] else " non dominée") + f" ; gains annoncés : {json.dumps(x['gains_annonces'], ensure_ascii=False)}")
        out("Aucun classement : le choix entre critères vous appartient.")
        return F._sortie_scellee(a, r)

    def composer(a) -> int:
        import obsidia_p1_chain_organs_v1 as B
        import obsidia_p1_native_assembly_v1 as K
        if a.nom not in K.COMPOSITIONS:
            for n, c in K.COMPOSITIONS.items():
                out(f"  {n:<26} {c['objectif']}")
            return 0 if a.nom is None else 2
        b, p = K.besoin(a.nom)
        ecarts = K.verifier(b["source"], p["provenance"])
        out(f"  {p['fragments']} fragments natifs ({p['lignes_natives']} lignes) + {p['lignes_de_liaison']} lignes de liaison, depuis {', '.join(x.split('/')[-1] for x in p['origines'])} ; fidélité : {ecarts or 'identique aux sources'}")
        if ecarts:
            return 2
        return montrer(_U().chaine_construire(b, mandat=_j(B.N.CONTEXTE.parent / "MANDAT.json"), base=Path(a.base), contexte=B.contexte()), a)

    def essai(a) -> int:
        import obsidia_p1_candidate_trials_v1 as K
        r = K.eprouver(a.essai, suites=K.SUITES[a.essai] if a.suites else ())
        for v in r["versions"].values():
            out(f"  {v['version']:<10} {v['reussis']} réussis, {v['echecs']} échecs")
        if a.suites:
            out(f"  suites natives : actuel {r['suites_natives']['actuel']}, candidat {r['suites_natives']['candidat']}, changements {len(r['suites_natives']['changements'])}")
        out(f"Candidat {'conforme' if r['candidat_conforme'] else 'NON CONFORME'} ; essai sans effet sur le fichier du runtime ; correctif {'INTÉGRÉ (« actuel » = version d’avant, reconstituée)' if r['applique_au_canonique'] else 'NON appliqué'}.")
        return F._sortie_scellee(a, r) or (0 if r["candidat_conforme"] and not r["regressions_du_candidat"] else 2)

    def decisions(a) -> int:
        d = _m04().lire("OPTIONS_DE_DECISION.json")
        for x in d["correctifs_candidats"]:
            out(f"  {x['id']} ({x['fichier']}) : {x['effet']}. À savoir : {x['a_savoir']}.")
        for x in d["portabilite"]:
            out(f"  {x['id']} — recommandation : {x['recommandation']}")
            for o in x["options"]:
                out(f"       {o['option']} : {o['effet']}")
        for x in d["autres_decisions"]:
            out(f"  {x['id']} — {x['question']}")
        out("Décisions reçues du Fondateur le 28/12/2026 (aucune signature fournie ni fabriquée) :")
        for y in _j(F.REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_FUNCTIONAL_01/DECISIONS_FONDATEUR.json")["decisions"]:
            out(f"  {y['decision']}. {y['objet']} : {y['choix']} — {y['portee']}")
        out("Les HOLD sont conservés.")
        return 0

    def fermeture(a) -> int:
        d = _m04().lire("FERMETURE_DES_LOTS.json")
        for x in d["lots"]:
            if (not a.ouverts or x["fermeture"] == "OUVERT") and (not a.id or x["lot"] == a.id):
                out(f"  {x['lot']} [{x['fermeture']} · {x['sort']}] {x['module'].split('07_VALIDATION/')[-1]} — {x['motif']}")
        out(f"{d['examines']} lots examinés : {d['fermes']} fermés, {d['ouverts']} ouverts. {d['lecture']}")
        return 0

    def matrice(a) -> int:
        d = _m04().lire("MATRICE_15_27.json")
        for x in d["fonctions"] + d["capacites"]:
            if a.id and str(x["id"]) != a.id:
                continue
            out(json.dumps(x, ensure_ascii=False, indent=1) if a.id else f"  {x['id']:<4} {x['qualification_fonctionnelle']['niveau']:<12} {x['nom'][:60]:<60} {len(x['influence']['contre_epreuves'])} contre-épreuve(s), {x['execution']['contextes_sains']} contexte(s)")
        out(f"{json.dumps(d['bilan'], ensure_ascii=False)} ; intégralement qualifiées : 0 ; autorisées : 0.")
        return 0 if not d["defauts"] else 2

    def controle(a) -> int:
        """Succession, atteignabilité et garde sur un texte LLVM (projection textuelle récupérée, sans outil LLVM)."""
        import obsidia_p1_control_relations_v1 as K
        g = K.lire(Path(a.fichier).read_text(encoding="utf-8") if a.fichier else K.EXEMPLE, a.fonction)
        out(f"  {len(g['blocs'])} blocs, {len(g['successions'])} successions immédiates, entrée {g['entree']}")
        for b in g["blocs"]:
            r = K.atteignabilite(g, g["entree"], b)
            out(f"  {b:<16} " + ("entrée" if b == g["entree"] else "chemin témoin " + " → ".join(r["temoin"]) if r["vraie"] else "jamais atteint"))
        rc = 0
        if a.garde and a.effet:
            r = K.garantie_gardee(g, a.garde, a.effet)
            out(f"  « {a.effet} » {'toujours derrière' if r['conforme'] else 'PAS toujours derrière'} « {a.garde} » {r['non_gardes'] or ''}")
            rc = 0 if r["conforme"] else 2
        out("Structure lue dans le texte : ni exécution, ni cause, ni vérification par LLVM.")
        return rc

    def _m05(nom: str) -> dict:
        import obsidia_p1_metadata05_state_v1 as E
        return E.lire(nom)

    def conjointe(a) -> int:
        """Rejeu : une mission fictive qui traverse les trois chaînes, six altérations, retrait de chaque Codex."""
        import obsidia_p1_joint_qualification_v1 as K
        r = K.qualifier()
        for n, x in r["mission"]["chaines"].items():
            out(f"  {n:<18} {x['etapes']} étapes")
        for n, x in r["mission"]["liaisons"].items():
            out(f"  {'VRAIE ' if x else 'FAUSSE'} {n}")
        for n, x in r["alterations_arretees_au_bon_endroit"].items():
            out(f"  {'ARRETEE    ' if x else 'NON ARRETEE'} {n}")
        out("Dépendances observées : " + json.dumps(r["dependances_observees"], ensure_ascii=False))
        out(f"Mission {'conforme' if r['conforme'] else 'NON CONFORME'} ; {r['autorisations']} autorisation ; porte KX108 : {r['porte'].get('status')}. Données fictives.")
        return F._sortie_scellee(a, r) or (0 if r["conforme"] and not r["autorisations"] else 2)

    def approfondir(a) -> int:
        import obsidia_p1_function_depth_v1 as K
        inconnues = [x for x in a.epreuve if x not in K.EPREUVES]
        if inconnues:
            out(f"Refus : épreuve inconnue {inconnues}. Disponibles : {', '.join(K.EPREUVES)}")
            return 2
        r = K.eprouver(a.epreuve or None)
        for x in r["epreuves"]:
            out(f"  {'INFLUENTE' if x['influent'] else 'SANS EFFET'} {x['epreuve']:<28} {x['altere']['etape']}")
        out(f"{r['influents']}/{r['nombre']} contre-épreuves influentes ; {r['autorisations']} autorisation.")
        return F._sortie_scellee(a, r) or (0 if r["influents"] == r["nombre"] and not r["autorisations"] else 2)

    def ressources(a) -> int:
        """Sans fichier : étude fictive et ses contrôles. Avec fichier : {organisation, besoins, a, allocations?}. Rien n'est alloué."""
        import obsidia_p1_resources_v1 as K
        if not a.fichier:
            r = K.etude()
            for n, x in r["controles"].items():
                out(f"  {'CONFORME ' if x else 'NON CONFORME'} {n}")
            out(f"Plan fictif : {r['plan']['duree_totale_h']} h, borne inférieure {r['plan']['borne_inferieure_h']} h. Aucune ressource réservée ni allouée.")
            return F._sortie_scellee(a, r) or (0 if r["conforme"] else 2)
        d = _j(a.fichier)
        p = K.placer(d["organisation"], d["besoins"], d["a"])
        for t, (x, y) in p["plan"].items():
            out(f"  {t:<32} de {x:g} h à {y:g} h")
        c = K.conflits(d["organisation"], d["besoins"], {"plan": p["plan"]}, d["a"]) if p["plan"] else []
        for x in [*p["refus"], *c]:
            out(f"  À RÉGLER : {x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)}")
        r = {"plan": p, "conflits": c, "comparaison": K.comparer(d["organisation"], d["besoins"], d["a"], d["allocations"]) if d.get("allocations") else None}
        for n, x in ((r["comparaison"] or {}).get("candidats") or {}).items():
            out(f"  allocation {n} : {json.dumps(x['mesures'], ensure_ascii=False)} {'; '.join(x['refus'])}")
        out(f"Plan {p['etat']} ; suppositions : {', '.join(p['suppositions']) or 'aucune'}. Proposition seulement : aucune allocation.")
        return F._sortie_scellee(a, r) or (0 if p["etat"] == "PROPOSE" and not c else 2)

    def candidat(a) -> int:
        """Les quatre correctifs : ce qu'ils changent, ce qu'ils ne prouvent pas, et les commandes. N'applique rien."""
        import obsidia_p1_lab_candidate_v1 as K
        ok = K.integres()
        for x in _m05("CORRECTIFS.json")["correctifs"]:
            e = x["essais"]
            out(f"  {x['id']} — {x['fichier'].split('/')[-1]} : {x['effet']}")
            out(f"      essais réussis / échoués : actuel {e['actuel'][0]}/{e['actuel'][1]}, candidat {e['candidat'][0]}/{e['candidat'][1]} ; régressions : {len(e['regressions'])}")
            out(f"      limite : {x['limite']}")
            out(f"      dans le runtime : {'intégré' if ok[x['id']] else 'ABSENT'} ; revenir en arrière : {x['revenir']}")
        b = _m05("CANDIDAT_LABORATOIRE.json")
        out(f"Runtime avec les quatre correctifs réunis : {len(b['regressions_fonctionnelles'])} régression fonctionnelle. {sum(ok.values())}/4 intégrés par décision du Fondateur ; aucun HOLD levé.")
        return 0 if all(ok.values()) and not b["regressions_fonctionnelles"] else 2

    def arbitrages(a) -> int:
        d = _m05("LOTS_ET_DECISIONS.json")
        if a.lot and not any(a.lot in x["lots"] for x in d["decisions"]):
            out(f"Refus : {a.lot} n'est pas un lot ouvert.")
            return 2
        for x in d["decisions"]:
            if a.lot and a.lot not in x["lots"]:
                continue
            out(f"  {x['decision']} ({', '.join(x['lots'])}) [{x['etat']}]")
            out(f"      problème : {x['probleme']}")
            for o in x["options"]:
                out(f"      - {o['option']} : {o['consequence']} ; garanties : {o['garanties']}" + (f" ; commande : {o['commande']}" if o.get("commande") else ""))
            out(f"      recommandation : {x['recommandation']}")
        out(f"{d['clotures']}/{d['total']} lots clos ; {d['ouverts']} ouverts. Documenter une décision ne ferme pas un lot.")
        return 0

    def dossier(a) -> int:
        d = _m05("DOSSIER_FINAL_REUNIFICATION.json")
        if a.json:
            out(json.dumps(d, ensure_ascii=False, indent=1))
            return 0
        out(f"  lots : {d['lots']['clotures']}/{d['lots']['total']} clos, {d['lots']['ouverts']} ouverts")
        out(f"  fonctions et capacités : {json.dumps(d['matrice']['apres'], ensure_ascii=False)}")
        out(f"  constitution : {d['constitution']['entrees']} entrées, non ratifiée")
        out(f"  mission conjointe : {'conforme' if d['mission_conjointe']['conforme'] else 'NON CONFORME'}, {d['mission_conjointe']['alterations_arretees']}/{d['mission_conjointe']['alterations']} altérations arrêtées")
        out(f"  correctifs : {len(d['correctifs'])} éprouvés, {sum(__import__('obsidia_p1_lab_candidate_v1').integres().values())} intégrés")
        for x in d["limites"]:
            out(f"  limite : {x}")
        for x in d["decisions_humaines"]:
            out(f"  décision à prendre : {x}")
        out("FREEZE, RELEASE et VOIE_B : HOLD.")
        return 0

    z = top.add_parser("reunification").add_subparsers(dest="cmd", required=True)

    def cmd(nom, f, sortie=False):
        x = z.add_parser(nom)
        x.set_defaults(fn=protege(f))
        if sortie:
            x.add_argument("--sortie")
        return x

    def organique(x) -> None:
        x.add_argument("--contexte", nargs="?", const="EXEMPLE")
        x.add_argument("--reprise")

    x = cmd("gouverner", gouverner, True); x.add_argument("--entree", default=str(F.DEFAULT_INPUT)); x.add_argument("--at", default="2026-12-15T10:00:00Z"); x.add_argument("--reference"); organique(x)
    x = cmd("optimiser", optimiser, True); x.add_argument("avant"); x.add_argument("apres"); x.add_argument("--fonctions", required=True); x.add_argument("--objectif", required=True); x.add_argument("--cas"); x.add_argument("--exiger", choices=["duree", "memoire", "instructions_executees", "complexite"]); organique(x)
    x = cmd("construire", construire, True); x.add_argument("--besoin", required=True); x.add_argument("--mandat"); organique(x)
    x = cmd("organes", eprouver, True); x.add_argument("epreuve", nargs="*")
    x = cmd("programmes", programmes); x.add_argument("--archive", required=True)
    cmd("questions", questions)
    x = cmd("representer", representer, True); x.add_argument("fichier")
    x = cmd("induire", induire, True); x.add_argument("exemples"); x.add_argument("--candidats")
    x = cmd("equivalence", equivalence); x.add_argument("--source", required=True); x.add_argument("--cible", required=True); x.add_argument("--domaine", default="int")
    x = cmd("analyser", analyser); x.add_argument("fichier"); x.add_argument("--langage", choices=["python", "java", "typescript"], default="python")
    cmd("lois", lois)
    x = cmd("registres", registres, True); x.add_argument("--lean", action="store_true"); x.add_argument("--detail", action="store_true")
    cmd("portabilite", portabilite)
    x = cmd("lots", lots); x.add_argument("--etat"); x.add_argument("--qualification"); x.add_argument("--id")
    x = cmd("couverture", couverture); x.add_argument("--id")
    x = cmd("campagne", campagne, True); x.add_argument("--sans-alterations", action="store_true")
    cmd("propositions", propositions, True)
    x = cmd("composer", composer, True); x.add_argument("nom", nargs="?")
    x = cmd("essai", essai, True); x.add_argument("essai", choices=["finalite", "rejeu", "grammaire", "analyseur"]); x.add_argument("--suites", action="store_true")
    cmd("decisions", decisions)
    x = cmd("fermeture", fermeture); x.add_argument("--ouverts", action="store_true"); x.add_argument("--id")
    x = cmd("matrice", matrice); x.add_argument("--id")
    x = cmd("controle", controle); x.add_argument("fichier", nargs="?"); x.add_argument("--fonction", default="payer"); x.add_argument("--garde"); x.add_argument("--effet")
    cmd("conjointe", conjointe, True)
    x = cmd("approfondir", approfondir, True); x.add_argument("epreuve", nargs="*")
    x = cmd("ressources", ressources, True); x.add_argument("fichier", nargs="?")
    cmd("candidat", candidat)
    x = cmd("arbitrages", arbitrages); x.add_argument("--lot")
    x = cmd("dossier", dossier); x.add_argument("--json", action="store_true")
