"""P1-METADATA-05 : fermeture de la réunification, candidat commun, mission conjointe, ressources, relations de contrôle et dossier final."""
import copy
import hashlib
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "scripts"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_control_relations_v1 as R  # noqa: E402
import obsidia_p1_function_depth_v1 as D  # noqa: E402
import obsidia_p1_functional_matrix_v1 as M  # noqa: E402
import obsidia_p1_functions_cli_v1 as F  # noqa: E402
import obsidia_p1_gobject_exposure_v1 as G  # noqa: E402
import obsidia_p1_lab_candidate_v1 as L  # noqa: E402
import obsidia_p1_metadata05_state_v1 as E  # noqa: E402
import obsidia_p1_organization_campaign_v1 as C  # noqa: E402
import obsidia_p1_resources_v1 as K  # noqa: E402
import obsidia_portability_contract_v1 as P  # noqa: E402


@pytest.fixture(scope="module")
def etat():
    return E.construire()


def test_les_syntheses_se_recalculent_a_l_identique(etat):
    for nom, x in etat.items():
        assert json.dumps(x, ensure_ascii=False, sort_keys=True) == json.dumps(E.lire(nom), ensure_ascii=False, sort_keys=True), nom


# ── correctifs ──
def test_les_quatre_correctifs_eprouves_sont_ceux_qui_sont_integres(etat):
    assert L.integres() == dict.fromkeys(L.CORRECTIFS, True)
    for x in etat["CORRECTIFS.json"]["correctifs"]:
        assert x["empreintes"][0] != hashlib.sha256((L.REPO / x["fichier"]).read_bytes()).hexdigest() == x["empreintes"][1], x["id"]
        assert x["essais"]["actuel"][1] > 0 == x["essais"]["candidat"][1] and x["essais"]["regressions"] == [] and x["limite"]


def test_le_candidat_commun_n_a_aucune_regression_ni_echec_inexplique():
    c = E.lire("CANDIDAT_LABORATOIRE.json")
    assert c["regressions_fonctionnelles"] == [] == c["echecs_communs_inexpliques"] and c["canonique_inchange"] and not c["applique_au_canonique"]
    assert len(c["regressions"]) == len(c["constats_de_l_etat_actuel"])


def test_un_ecart_inconnu_n_est_jamais_masque():
    q = L.qualifier_ecarts(["m::test_neuf", "m::" + L.CONSTATS[0]], {"m::test_autre": "ECHEC:x"})
    assert q["regressions_fonctionnelles"] == ["m::test_neuf"] and q["echecs_communs_inexpliques"] == ["m::test_autre"]


# ── lots et décisions ──
def test_les_neuf_lots_restent_ouverts_et_documentes(etat):
    d = etat["LOTS_ET_DECISIONS.json"]
    assert (d["clotures"], d["ouverts"], d["fermes_par_cette_campagne"]) == (163, 9, 0) and sum(len(x["lots"]) for x in d["decisions"]) == 9
    for x in d["decisions"]:
        assert x["etat"] == E.ATTENTE and x["probleme"] and x["sources"] and x["essais"] and len(x["options"]) >= 2
        assert all(o["consequence"] and o["garanties"] for o in x["options"])


@pytest.mark.parametrize("nom", ["obsidure", "gobject"])
def test_les_deux_correctifs_facultatifs_sont_conformes_et_integres(nom):
    r = E.lire({"obsidure": "EPREUVE_OBSIDURE", "gobject": "EPREUVE_GOBJECT"}[nom] + "/RESULTAT.json")
    assert r["candidat_conforme"] and not r["applique"] and len(r["essais_natifs_a_adapter"]) == 1
    L._git(L.REPO, "apply", "-R", "--check", L.FACULTATIFS[nom]["correctif"])


def test_la_portabilite_reconnait_obsidure_et_reste_en_attente_pour_ecom(etat):
    r = P.inspect_portability(P.load_manifest(), runtime_root=ROOT)
    e = {x["module"]: x["status"] for x in r["entries"]}
    assert r["status"] == "HOLD" and e["periphery.agents.agent_obsidure"] == P.AVAILABLE_PINNED and r["blocking_modules"] == ["periphery.ecom_attestation"] and e["periphery.ecom_attestation"] == P.UNPINNED_PRESENT
    a = etat["ATTESTATION_ECOM.json"]
    assert a["HOLD"] == "CONSERVE" and a["epingle"] is False and a["contrat"]["reussis"] == a["contrat"]["nombre"] == 13


def test_l_exposition_gobject_nomme_chaque_espace():
    x = E.lire("GOBJECT_EXPOSITION.json")
    assert x["nombre"] == len(x["espaces"]) and set(G.PAR_DEFAUT) <= {e["espace"] for e in x["espaces"]}


# ── relations de contrôle ──
def test_domination_conforme_a_llvm(etat):
    r = etat["RELATIONS_DE_CONTROLE.json"]
    assert r["conforme"] and r["ecarts"] == [] and r["paires_confrontees_a_llvm"] > 500


SWITCH = """define i32 @f(i32 %x) {
entry:
  switch i32 %x, label %garde [
    i32 1, label %effet
    i32 2, label %garde
  ]

garde:
  call void @controler()
  br label %effet

effet:
  call void @payer()
  ret i32 0
}
"""


def test_un_switch_sur_plusieurs_lignes_ne_cache_plus_un_contournement(tmp_path, capsys):
    r = R.garantie_gardee(R.lire(SWITCH, "f"), "controler", "payer")
    assert r["conforme"] is False and r["non_gardes"] == ["effet"]
    assert R.garantie_gardee(R.lire(SWITCH.replace("i32 1, label %effet", "i32 1, label %garde"), "f"), "controler", "payer")["conforme"]
    f = tmp_path / "x.ll"
    f.write_text(SWITCH, encoding="utf-8")
    assert F.main(["--base", str(tmp_path), "reunification", "controle", str(f), "--fonction", "f", "--garde", "controler", "--effet", "payer"]) == 2
    assert "PAS toujours" in capsys.readouterr().out


# ── ressources ──
def test_ressources_controles(etat):
    r = etat["RESSOURCES.json"]
    assert r["conforme"] and all(r["controles"].values()) and r["origine"] == K.ORIGINE


def test_le_controleur_independant_voit_chaque_plan_abime():
    org, at, b = C.organisations()["T3"], C.T["T3"], C.BESOINS
    plan, rnd, vus = K.placer(org, b, at)["plan"], random.Random(5), 0
    for d in org["mission_extension"]["dependencies"]:
        faux = copy.deepcopy(plan)
        t, avant = d["from_task_ref"], d["to_task_ref"]
        n = faux[t][1] - faux[t][0]
        faux[t] = [max(0, faux[avant][1] - 1 - rnd.random()), 0]
        faux[t][1] = faux[t][0] + n
        vus += any(x["type"] == "DEPENDANCE_VIOLEE" for x in K.conflits(org, b, {"x": faux}, at))
    assert vus == len(org["mission_extension"]["dependencies"]) > 0


def test_capacite_inconnue_ou_contradictoire_refusee():
    org, at, b = copy.deepcopy(C.organisations()["T3"]), C.T["T3"], C.BESOINS
    o = org["mission_extension"]["resource_observations"]
    o.append({**o[0], "observation_ref": "observation:double"})
    assert any(x.startswith("OBSERVATIONS_CONTRADICTOIRES") for x in K.placer(org, b, at)["refus"])
    o.pop()
    o[0].pop("evidence_refs")
    assert any(x.startswith("CAPACITE_INCONNUE") for x in K.placer(org, b, at)["refus"])


# ── mission conjointe et profondeur ──
def test_la_mission_conjointe_est_enregistree_conforme():
    j = E.lire("MISSION_CONJOINTE.json")
    assert j["conforme"] and j["autorisations"] == 0 == j["organes_simules"] and all(j["mission"]["liaisons"].values()) and all(j["alterations_arretees_au_bon_endroit"].values())
    assert j["dependances_observees"]["GOUVERNER"] == ["Codex 1", "Codex 3"]                         # constaté : Codex 2 n'y intervient pas


def test_profondeur_enregistree_et_rejouee():
    p = E.lire("PROFONDEUR_FONCTIONS.json")
    assert p["influents"] == p["nombre"] == len(D.EPREUVES) and p["autorisations"] == 0
    r = D.eprouver(["offre-prix-invente", "remontee-sans-provenance"], processus=2)
    assert r["influents"] == 2 and r["autorisations"] == 0


def test_la_regle_de_la_matrice_n_a_pas_change(etat):
    m = etat["MATRICE_15_27.json"]
    assert m["defauts"] == [] and m["avant"]["fonctions_15"]["APPROFONDIE"] == 8
    for x in m["fonctions"] + m["capacites"]:
        n, c = len(x["influence"]["contre_epreuves"]), x["execution"]["contextes_sains"]
        attendu = "NON_EXERCEE" if not c else "APPROFONDIE" if n >= 2 and c >= 2 else "EPROUVEE" if n else "EXERCEE"
        assert x["qualification_fonctionnelle"]["niveau"] == attendu, x["id"]
    assert all(all(x["fiche"].values()) and len(x["fiche"]) == 5 for x in m["fonctions"])
    for k, v in M.PREUVES.items():                                                                    # aucune ancienne épreuve retirée
        x = next(y for y in m["fonctions"] + m["capacites"] if y["id"] == k)
        assert x["qualification_fonctionnelle"]["niveau"] == "NON_EXERCEE" or x["garantie"] == v[3]


# ── offre : lacune corrigée ──
def test_un_prix_ecrit_sous_un_autre_nom_est_refuse():
    o = F.offer_template("B2B")
    assert F.verify_offer(o) == []
    assert any(e.startswith("CHAMPS_HORS_SCHEMA") for e in F.verify_offer({**o, "prix_eur": 100}))


# ── dossier final et CLI ──
def test_dossier_final_complet_et_sans_pretention(etat):
    d = etat["DOSSIER_FINAL_REUNIFICATION.json"]
    assert (d["FREEZE"], d["RELEASE"], d["VOIE_B"]) == ("HOLD",) * 3 and d["constitution"]["entrees"] == 105 and not d["constitution"]["ratifiee"]
    assert d["matrice"]["integralement_qualifiees"] == 0 == d["matrice"]["autorisees"] and d["decisions_humaines"] and d["limites"]
    assert {"reunification " + x for x in ("conjointe", "approfondir", "ressources", "candidat", "arbitrages", "dossier")} <= set(d["commandes_cli"])


@pytest.mark.parametrize("args,code,texte", [(("dossier",), 0, "163/172"), (("candidat",), 0, "4/4 intégrés"), (("arbitrages",), 0, "9 ouverts"), (("arbitrages", "--lot", "LOT-inconnu"), 2, "Refus"), (("ressources",), 0, "Aucune ressource"),
                                             (("approfondir", "inconnue"), 2, "Refus")])
def test_cli(tmp_path, capsys, args, code, texte):
    assert F.main(["--base", str(tmp_path), "reunification", *args]) == code
    assert texte in capsys.readouterr().out


def test_cli_ressources_avec_fichier(tmp_path, capsys):
    f = tmp_path / "besoin.json"
    d = {"organisation": C.organisations()["T3"], "besoins": C.BESOINS, "a": C.T["T3"], "allocations": {"actuelle": {}, "poste-en-moins": {"capacites": {"tool:desk": 1}}}}
    f.write_text(json.dumps(d), encoding="utf-8")
    assert F.main(["--base", str(tmp_path), "reunification", "ressources", str(f)]) == 0
    assert "allocation poste-en-moins" in capsys.readouterr().out
    d["besoins"] = {}
    f.write_text(json.dumps(d), encoding="utf-8")
    assert F.main(["--base", str(tmp_path), "reunification", "ressources", str(f)]) == 2
