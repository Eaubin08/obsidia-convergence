"""P1-QUALIFICATION-01 : livrables recalculés depuis les preuves (dossier PREUVES) et le registre des garanties. Aucun niveau n'est relevé, aucune indépendance n'est déclarée, aucune décision n'est prise."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import obsidia_p1_qualification01_data_v1 as D

RUNTIME = Path(__file__).resolve().parent
RACINE = RUNTIME.parents[1]
VALIDATION = RACINE / "P1_CONSOLIDATION" / "07_VALIDATION"
DOSSIER = VALIDATION / "P1_QUALIFICATION_01"
PREUVES, OP = DOSSIER / "PREUVES", VALIDATION / "P1_OPERATIONAL_01"
BASE, PUBLIEE = "cd39a1c65321897ee1e2d088fd68a933820b5534", "8215e4d"
NIVEAUX = {"historique": "acquise avant cette campagne, non rejouée ici", "cumulative": "acquise avant et rejouée ici", "differentielle": "éprouvée ici parce que le code a changé", "interne": "menée par l'agent qui a écrit le code",
           "independante": "menée par un tiers", "formelle": "théorème sur un modèle", "autorisation": "décision de KX108 pour une opération réelle"}


def _lire(f: Path):
    return json.loads(f.read_text(encoding="utf-8"))


def _p(n: str):
    return _lire(PREUVES / f"{n}.json")


def _entete(code: str, /, **x) -> dict:
    return {"schema": f"P1_QUALIFICATION_01_{code}_V1", "nature": "qualification INTERNE, menée sur ce poste par l'agent qui a écrit le code ; elle ne vaut pas relecture indépendante", "autorisation": "AUCUNE (KX108 : HOLD)", **x}


def _sha(b: bytes) -> str:
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


def _git(*a) -> str:
    return subprocess.run(["git", "--no-optional-locks", *a], cwd=RACINE, capture_output=True, check=True).stdout.decode("utf-8")


def resultat(essai: str, res: dict) -> dict:
    """Tous les cas d'un essai, paramètres compris. Un essai cité et non rejoué arrête la construction."""
    cas = {k: v for k, v in res.items() if k == essai or k.startswith(essai + "[")}
    if not cas:
        raise ValueError("ESSAI_CITE_MAIS_NON_REJOUE:" + essai)
    return {"essai": essai, "cas": len(cas), "resultat": "REUSSI" if set(cas.values()) == {"REUSSI"} else "NON_REUSSI:" + ",".join(sorted(set(cas.values())))}


def garanties() -> dict:
    res, out = _p("ESSAIS")["resultats"], {}
    for i, x in D.GARANTIES.items():
        ess, contre = [resultat(t, res) for t in x["essais"]], [resultat(t, res) for t in x["contre_epreuves"]]
        types = {"interne": True, "cumulative": bool(x["essais"]) or "P02" in x["preuves"] or i == "G22", "differentielle": bool(x["modification"]) or i in ("G23", "G26") or any(t.startswith(("test_p1_qualification01",)) for t in x["contre_epreuves"]), "formelle": bool(x["formel"]), "independante": False, "autorisation": False}
        ok = all(t["resultat"] == "REUSSI" for t in ess + contre)
        out[i] = {**x, "essais": ess, "contre_epreuves": contre, "preuves": x["preuves"], "resultat": "TENUE_EN_LABORATOIRE" if ok else "NON_TENUE", "qualification": [k for k, v in types.items() if v]}
    return out


def pieces() -> dict:
    return {k: {"chemin": c, "nature": n, "lot": lot, "sha256": _sha((RACINE / c).read_bytes())} for k, (c, n, lot) in D.PIECES.items()}


def matrice(G: dict) -> dict:
    out = {}
    for lot, lignes in D.EXIGENCES.items():
        out[lot] = []
        for ex, gs, ext, dec in lignes:
            v = [G[i] for i in gs]
            mod = [f"{i} : {G[i]['modification']}" for i in gs if G[i]["modification"]]
            out[lot].append({"exigence": ex, "garantie_deja_demontree": [i for i in gs if "cumulative" in G[i]["qualification"]] or "aucune", "preuve_formelle_existante": [f"{i} : {G[i]['formel']}" for i in gs if G[i]["formel"]] or "aucune",
                             "qualification_native": [f"{i} : {len(x['essais']) + len(x['contre_epreuves'])} essais" for i, x in zip(gs, v) if x["essais"] or x["contre_epreuves"]] or "aucune", "qualification_de_laboratoire": sorted({p for x in v for p in x["preuves"]}) or "aucune",
                             "qualification_independante_existante": "aucune", "modification_recente": mod or "aucune", "qualification_differentielle": ("NECESSAIRE, FAITE" if mod else "NON NECESSAIRE") if gs else "SANS OBJET", "intervention_exterieure": ext, "decision_du_fondateur": dec,
                             **({} if gs else {"etat": D.SANS_GARANTIE[(lot, ex)]})})
    return _entete("DIFFERENTIAL_MATRIX", regle="un acquis non touché par une modification n'est pas requalifié", lots=out)


def lot(l: str, G: dict, **plus) -> dict:
    return _entete(l, lot=l, nom=D.LOTS[l], garanties={i: x for i, x in G.items() if x["lot"] == l}, blocage=blocage(l), qualification_independante="NON REALISEE", **plus)


def blocage(l: str) -> dict:
    c, g, acq, act, qui, cr = D.BLOCAGES[l]
    return {"cause_exacte": c, "garanties_concernees": g, "acquisition_existante": acq, "action_necessaire": act, "personne_ou_machine": qui, "critere_de_resolution": cr}


def securite(G: dict) -> dict:
    a = _p("AVANT_CORRECTION")
    return lot("Q01", G, defauts_demontres_puis_corriges=a["defauts"], limites=["analyse de vulnérabilité des dépendances non faite", "aucun essai aléatoire massif", "secrets : contrôle par motifs seulement"], dependances=a["dependances"], secrets=_p("PUBLICATION")["controle"], dossier_reproductible=["13", "15", "17", "25"])


def c26(G: dict) -> dict:
    return lot("Q02", G, etat_c26="NON QUALIFIEE", c26_n_est_pas_c132="C26 porte sur la fraîcheur de l'état de P1 ; C132 sur des mesures attestées par un tiers", aucune_machine_nommee=True,
               deux_processus_ne_sont_pas_deux_machines="tous les essais font tourner P1 et le témoin sur ce poste ; `poste()` lit un nom de machine : WSL sur le même matériel paraîtrait être un autre poste, ce n'est jamais une preuve d'indépendance", protocole="18_PROTOCOLE_MACHINE_EXTERNE.md",
               compteur_materiel="TPM : possibilité rapportée le 12/12/2026 par le Fondateur, jamais employée")


def c132(G: dict) -> dict:
    r = _lire(VALIDATION / "P1_PRODUCT_BUILD11" / "C132_QUALIFICATION_REPORT.json")
    return lot("Q03", G, mecanisme="PRESENT", qualification="LABORATOIRE", conditions_authentiques="ABSENTES", rapport_historique={k: r[k] for k in ("candidate_rules_or_measures", "independent_measures_received", "qualified_proofs", "status", "requirements")}, preconditions_modifiees=False, pre_allow_fabrique=False)


def identite(G: dict) -> dict:
    k = _p("CONSTATS")["k1"]
    return lot("Q04", G, quatre_niveaux={"authentification_cryptographique": "ETABLIE : possession locale d'une clé", "identification_civile": "NON ETABLIE", "reconnaissance_fondatrice": "NON ETABLIE : root_recognized = false", "reconnaissance_constitutionnelle": "NON ETABLIE : Constitution V0.3 candidate"}, k1=k,
               correspondances=[{"objet": "reçu K1", "porte_sur": "un module, une date, un essai", "ne_porte_pas_sur": "une identité civile, une autorité"}, {"objet": "identité inscrite", "porte_sur": "une clé et une organisation", "ne_porte_pas_sur": "la personne civile"},
                                {"objet": "mandat C655", "porte_sur": "un rôle, une portée, une durée", "ne_porte_pas_sur": "l'autorisation d'une opération"}, {"objet": "décision d'une personne", "porte_sur": "une étape de mission précise", "ne_porte_pas_sur": "un effet réel : KX108 seul"}],
               decisions_personnelles="24_DECISIONS_FONDATEUR.md")


def confinement(G: dict) -> dict:
    return lot("Q05", G, avant_apres=_p("BAC_AVANT_APRES"), etat="PARTIEL : aucun candidat inconnu ne doit être exécuté",
               impose_ou_declare={"impose_par_le_systeme": ["montages et racine en lecture seule", "réseau vide", "aucune capacité, aucun nouveau privilège", "temps, processus, mémoire par processus, taille de fichier", "refus d'appels système listés"], "seulement_declare": ["absence d'effet externe des autres adaptateurs : tenue par le programme et ses essais, pas par le système", "consentement et portée des données"]},
               incident={"quand": "29/12/2026, vers 12 h 22", "fait": "WSL n'a plus répondu pendant environ quatre minutes", "cause_probable": "ma sonde du canal interne entre WSL et Windows", "suite": "WSL s'est rétabli seul ; ce canal est maintenant fermé aux candidats et n'est plus sondé sans filtre"}, second_systeme_cree=False)


def continuite(G: dict) -> dict:
    ag = {i: G[i] for i in ("G02", "G08", "G09", "G10")}
    return lot("Q06", G, garanties_d_autres_lots_utilisees={i: x["affirmation"] for i, x in ag.items()}, execution="AU MOINS UNE FOIS ; résultat retenu UNE SEULE FOIS ; exécution unique NON GARANTIE",
               scenarios={"arrêt brutal": "éprouvé (processus tué)", "indisponibilité machine": "simulée par un témoin muet, non éprouvée avec une seconde machine", "perte réseau": "sans objet pour le service local ; le témoin voyage par fichier", "corruption contrôlée": "éprouvée", "restauration ancienne": "éprouvée", "perte du témoin": "éprouvée", "révocation pendant une mission": "éprouvée",
                          "écriture interrompue": "éprouvée (témoin, base)", "concurrence pendant la reprise": "éprouvée", "interruption pendant migration": "éprouvée"}, non_essaye=["coupure de courant", "panne de disque", "longue durée", "seconde machine"])


def formel(G: dict) -> dict:
    fichiers = [f for f in _git("-c", "core.quotepath=off", "ls-files", "*.lean").splitlines()]
    vus, inv = {}, []
    for f in fichiers:
        t = (RACINE / f).read_text(encoding="utf-8")
        h = _sha(t.encode())
        code = re.sub(r"/-.*?-/|--[^\n]*", "", t, flags=re.S)
        ici = f.endswith("TEMOIN_ET_REVOCATION.lean")
        inv.append({"fichier": f, "sha256": h, "theoremes": len(re.findall(r"^\s*(?:private |protected )?(?:theorem|lemma)\s", code, re.M)), "axiomes_declares": len(re.findall(r"^\s*axiom\s", code, re.M)), "sorry_ou_admit": len(re.findall(r"\b(?:sorry|admit)\b", code)), "dernier_commit": _git("log", "-1", "--format=%h %cs", "--", f).strip() or "ce commit",
                    "copie_de": vus.get(h), "recompile_dans_cette_campagne": ici})
        vus.setdefault(h, f)
    ob, inconnus = {}, 0
    for f in _git("ls-files", "*FORMAL_OBLIGATIONS*.json").splitlines():
        c = Counter()
        pile = [json.loads((RACINE / f).read_text(encoding="utf-8-sig"))]
        while pile:
            v = pile.pop()
            if isinstance(v, dict):
                c.update(y for k, y in v.items() if k in ("status", "statut", "proof_status", "state") and isinstance(y, str))
                pile += v.values()
            elif isinstance(v, list):
                pile += v
        ob[f] = {"explicitement_ouvertes": sum(n for s, n in c.items() if re.search(r"\bopen\b|OPEN|NOT_LEAN|BLOCKED|NOT_PROVED", s)), "statuts": dict(c)}
    touches = [f for f in _git("diff", "--name-only", "549f340", "HEAD", "--", "assembly/g1_g2_runtime_v1").splitlines() if f.endswith(".py") and "/tests/" not in f]
    lies = ("obsidia_ir_candidate_grammar_v1.py", "obsidia_p1_structural_obligations_v1.py", "obsidia_translation_composition_v1.py")
    return lot("Q07", G, inventaire={"lean": inv, "distincts": len(vus), "tla": "aucun fichier TLA+ suivi dans ce dépôt"}, obligations=ob, dispositions_constitutionnelles={"total": 105, "prouvees_formellement": 0},
               f06={"modele": "F-06-M : prouvé antérieurement, non recompilé ici", "implementation": "F-06-I : TESTEE_NON_PROUVEE, 22 essais rejoués ici", "obligation_d_origine": "inchangée, ouverte"},
               correspondance_du_nouveau_modele=[{"propriete": p, "modele": m, "implementation": i, "hypotheses": h, "perimetre": "un témoin, un service, un poste", "version": "Lean 4.36.0", "limite": "aucune preuve que le programme suit le modèle"} for p, m, i, h in (
                   ("une seule histoire par numéro", "une_seule_histoire", D.S_TEM + " : recevoir, sous _seul()", "verrou respecté par tous les processus"), ("suite toujours croissante", "toute_suite_croissante", D.S_TEM + " : recevoir", "écriture indivisible"),
                   ("sans verrou, deux histoires", "sans_verrou_deux_histoires", "ancien programme : défaut constaté", "aucune"), ("un défi ne sert qu'une fois", "un_defi_ne_sert_qu_une_fois", D.S_MAG + " : consommer_defi", "transaction SQLite"),
                   ("un défi non émis est refusé", "un_defi_non_emis_est_refuse", D.S_MAG + " : consommer_defi", "tirages sans collision"), ("rien après un retrait constaté", "rien_apres_le_retrait", D.S_SRV + " : mi_avancer", "le droit est relu avant chaque étape"))],
               modifications_depuis_functional_03={"programmes_modifies": touches, "programmes_lies_a_un_modele_touches": [f for f in touches if f.endswith(lies)]}, axiomes_ajoutes=0, kx108_reconstruit=False)


def souveraine(G: dict) -> dict:
    s = _p("ESSAIS_SOUVERAINS")
    return lot("Q08", G, separation={"construction": "agents et personnes, par propositions", "qualification": "essais internes ; tiers à trouver", "reconnaissance": "Fondateur, acte personnel : non fait", "ratification": "Fondateur et conseil : non faite", "activation": "HOLD", "autorisation": "KX108 seul, par opération : HOLD", "application": "aucun effet réel"},
               organes={o: r for o, r in (("P1", "sert et enregistre"), ("Sigma", "avis consultatif"), ("Brody", "revue sémantique, non souveraine"), ("Obsidure", "propose"), ("Resources", "mesure et propose, n'alloue rien"), ("ordonnanceur", "enchaîne sous mandat, n'approuve rien"), ("adaptateurs", "traduisent"), ("CLI", "transmet"), ("API", "transmet"), ("interface", "aucune autorité"), ("agents externes", "proposent"))},
               essais_souverains=s["bilan"], echecs_connus=s["echecs"], ignores=s["ignores"], constitution="NON RATIFIEE", decision_fondatrice_prise=False)


def reception() -> dict:
    return _entete("RECEPTION", **_p("RECEPTION"))


def publication() -> dict:
    return _entete("GIT", **_p("PUBLICATION"))


def non_regression() -> dict:
    e, h = _p("ESSAIS"), _lire(OP / "PREUVES" / "ESSAIS.json")["resultats"]
    r = e["resultats"]
    nature = lambda k: "ENVIRONNEMENT : pièces K1 absentes de ce poste" if "current_pre_status_revalidates" in k else "HISTORIQUE : déjà en échec avant cette campagne" if h.get(k) == "ECHEC" else "A_EXAMINER"  # noqa: E731
    return _entete("REGRESSION", avant=dict(Counter(h.values())), bilan=e["bilan"], nouveaux=dict(Counter(v for k, v in r.items() if k not in h)), resultats_differents={k: [h[k], r.get(k, "NON_REJOUE")] for k in h if r.get(k) != h[k]}, echecs=[{"essai": k, "nature": nature(k)} for k, v in r.items() if v == "ECHEC"], relances=e["relances"],
                   essais_adaptes=[{"essai": "test_p1_functional02_continuity_v1", "changement": "la reconnaissance passe par un défi signé", "garantie": "renforcée : la déclaration nue est désormais refusée"}, {"essai": "test_p1_functional02_end_to_end_v1::test_cli_exploitation", "changement": "la déclaration nue est attendue en refus, puis le défi signé est accepté", "garantie": "renforcée"},
                                  {"essai": "test_p1_reunification_v1", "changement": "format simulé de la réponse du bac", "garantie": "inchangée : le jugement a quitté le bac"}],
                   essais_souverains={k: v for k, v in _p("ESSAIS_SOUVERAINS").items() if k != "resultats"}, constats=_p("CONSTATS")["essais"], perimetre="liste d'OPERATIONAL-01, trois fichiers nouveaux, et vingt-quatre fichiers natifs rejoués à part ; les autres essais historiques n'ont pas été relancés")


def metriques() -> dict:
    m = _p("MEMOIRE")
    return _entete("METRICS", memoire=m, interruption_de_operational_01="quatre suites lancées ensemble, 1,3 Go libres au moment de l'arrêt ; le pic n'avait pas été mesuré", regle_retenue="une suite à la fois", ecritures_disque=_p("CONSTATS")["disque"], lecture="mesures de ce poste sous sa charge du moment", gains_economiques="AUCUN CONSTATÉ")


def matrices() -> dict:
    x = _lire(OP / "20_MATRICE_15_27_105.json")
    ici = {4: ["G05"], 5: ["G01", "G02", "G03"], 6: ["G02", "G03"], 7: ["G07", "G18"], 9: ["G15", "G16", "G17"], 11: ["G24"], 13: ["G18", "G20"], 15: ["G19", "G21"]}
    c27 = {"C05": ["G25"], "C06": ["G25"], "C07": ["G11"], "C08": ["G01", "G14"], "C09": ["G02", "G13"], "C10": ["G13"], "C14": ["G15", "G17"], "C24": ["G22", "G23"], "C26": ["G08", "G09", "G10"], "C27": []}
    return _entete("MATRICES", regle="niveaux repris d'OPERATIONAL-01, ni relevés ni abaissés ; `garanties` dit seulement ce que cette campagne a éprouvé", quinze=[{"id": f["id"], "nom": f["nom"], "niveau": f["niveau"], "garanties": ici.get(f["id"], [])} for f in x["quinze"]],
                   vingt_sept=[{**c, "garanties": c27.get(c["id"], [])} for c in x["vingt_sept"]], cent_cinq={**{k: v for k, v in x["cent_cinq"].items() if k != "modifiees_par_operational_01"}, "modifiees_par_cette_campagne": 0}, integralement_qualifiees=0, qualifiees_par_un_tiers=0, autorisees=0)


def lots(G: dict) -> dict:
    return _entete("LOTS", echelle=NIVEAUX, lots={l: {"nom": n, "garanties_tenues": sum(x["resultat"] == "TENUE_EN_LABORATOIRE" for x in G.values() if x["lot"] == l), "garanties": sum(x["lot"] == l for x in G.values()), "interne": "FAITE", "independante": "NON REALISEE", "autorisation": "AUCUNE", "blocage": blocage(l)} for l, n in D.LOTS.items()})


def dossier_md(G: dict, P: dict) -> str:
    o = ["# Dossier contradictoire", "", "Chaque garantie est écrite pour pouvoir être démentie. Tout a été éprouvé par l'agent qui a écrit le code : **aucune relecture indépendante n'a eu lieu**, et aucune ligne n'autorise une action réelle. KX108 répond HOLD.", "",
         "Pour contester une garantie : rejouer ses contre-épreuves, puis en écrire une nouvelle qui la fait échouer. Les pièces `P01` à `P28` sont décrites, avec leur empreinte, dans `15_REGISTRE_DES_PREUVES.json`.", "", "| Terme | Sens ici |", "|---|---|", *[f"| {k} | {v} |" for k, v in NIVEAUX.items()], ""]
    for l, n in D.LOTS.items():
        o += [f"## {l} — {n}", ""]
        for i, x in ((i, x) for i, x in G.items() if x["lot"] == l):
            es = lambda t: "\n".join(f"  - `{e['essai']}` : {e['resultat']} ({e['cas']} cas)" for e in t) or "  - aucun essai propre ; voir les pièces"  # noqa: E731
            r = D.RISQUES[x["risque"]]
            o += [f"### {i}", "", f"**{x['affirmation']}**", "", f"- Résultat : {x['resultat']} ; qualification : {', '.join(x['qualification'])}", f"- Source et implémentation : {', '.join('`' + s + '`' for s in x['implementation']) or 'livrables'}", "- Essais :", es(x["essais"]), "- Contre-épreuves :", es(x["contre_epreuves"]),
                  f"- Preuve formelle : {x['formel'] or 'aucune'}", f"- Pièces : {', '.join(x['preuves'])}", f"- Hypothèses : {' ; '.join(x['hypotheses']) or 'aucune particulière'}", *([f"- Avant correction : {x['defaut_constate']}"] if x["defaut_constate"] else []), f"- Limite : {x['limite']}", f"- Risque résiduel {x['risque']} ({r[1].lower()}) : {r[0]}", f"- Rejeu : {x['rejeu']}", ""]
        b = blocage(l)
        o += [f"**Ce qui manque.** {b['cause_exacte'].capitalize()}. Action : {b['action_necessaire']}. Qui : {b['personne_ou_machine']}. Résolu quand : {b['critere_de_resolution']}.", ""]
    o += ["## Avis du contradicteur", "", "Vide. Cet avis appartient à une personne extérieure.", ""]
    return "\n".join(o)


MODULES = ("obsidia_p1_qualification01_data_v1.py", "obsidia_p1_qualification01_state_v1.py", D.S_SRV, D.S_MAG, D.S_ORD, D.S_TEM, D.S_REG, D.S_SAU, D.S_BAC, D.S_MNT, D.S_CON, "apps/p1_governance_console/backend/server.py", "scripts/obsidia_p1_exploitation_cli_v1.py", D.S_GOV, *(f"tests/integration/{t}.py" for t in (D.SEC, D.CON, D.BAC, "test_p1_qualification01_state_v1")))
INVARIANTS = {"KX108_ONLY": True, "KX108_AUTHORITY": "UNCHANGED", "CORE_FREEZE": "PRESERVED", "FRONTEND_AUTHORITY": "NONE", "SIGMA_AUTHORITY": "CONSULTATIVE", "RESOURCES_ALLOCATION_AUTHORITY": "NONE", "SCHEDULER_SOVEREIGN_AUTHORITY": "NONE", "OBSIDIA_PILOT_MODE": "READ_AND_PROPOSE", "FREEZE": "HOLD", "RELEASE": "HOLD", "VOIE_B": "HOLD"}


def manifeste() -> dict:
    nous = [f for f in sorted(DOSSIER.rglob("*")) if f.is_file() and not f.name.startswith("25_")]
    noyau = _git("diff", "--name-only", BASE, "--", "assembly/g1_g2_runtime_v1/" + D.S_GOV, "imports", "assembly/g1_g2_runtime_v1/periphery", "assembly/g1_g2_runtime_v1/sigma").splitlines()
    return {"schema": "P1_QUALIFICATION_01_MANIFEST_V1", "empreintes": "SHA-256, fins de ligne normalisées", "base": BASE, "livrables": {f.relative_to(DOSSIER).as_posix(): _sha(f.read_bytes()) for f in nous}, "runtime": {m: _sha((RUNTIME / m).read_bytes()) for m in MODULES}, "sources_du_noyau_modifiees_depuis_la_base": noyau, "repertoire": "assembly/g1_g2_runtime_v1",
            "rejeu": {"nouveaux essais (environ 1 min, WSL)": "python -m pytest -q -p no:cacheprovider tests/integration/test_p1_qualification01_security_v1.py tests/integration/test_p1_qualification01_continuity_v1.py tests/integration/test_p1_qualification01_confinement_v1.py", "livrables contre preuves": "python -m pytest -q -p no:cacheprovider tests/integration/test_p1_qualification01_state_v1.py",
                      "preuve formelle": "lean +leanprover/lean4:v4.36.0 -DwarningAsError=true PREUVES/TEMOIN_ET_REVOCATION.lean", "reconstruire": "python obsidia_p1_qualification01_state_v1.py"}, "variable_d_un_rejeu_a_l_autre": ["durées", "mémoire", "dates"], "invariants": INVARIANTS}


def construire() -> dict:
    G, P = garanties(), pieces()
    manque = [(l, e[0]) for l, v in D.EXIGENCES.items() for e in v if not e[1] and (l, e[0]) not in D.SANS_GARANTIE]
    if manque or any(p not in P for x in G.values() for p in x["preuves"]) or any(x["risque"] not in D.RISQUES for x in G.values()):
        raise ValueError(f"REGISTRE_INCOHERENT:{manque}")
    return {"01_RECEPTION_OPERATIONAL": reception(), "02_ETAT_GIT_ET_PUBLICATION": publication(), "04_MATRICE_DIFFERENTIELLE_QUALIFICATION": matrice(G), "05_Q01_SECURITE": securite(G), "06_Q02_C26": c26(G), "07_Q03_C132": c132(G), "08_Q04_IDENTITE_FONDATRICE": identite(G), "09_Q05_CONFINEMENT": confinement(G),
            "10_Q06_CONTINUITE_RESILIENCE": continuite(G), "11_Q07_QUALIFICATION_FORMELLE": formel(G), "12_Q08_QUALIFICATION_SOUVERAINE": souveraine(G), "14_REGISTRE_DES_GARANTIES": _entete("GUARANTEES", total=len(G), tenues=sum(x["resultat"] == "TENUE_EN_LABORATOIRE" for x in G.values()), garanties=G), "15_REGISTRE_DES_PREUVES": _entete("PROOFS", pieces=P),
            "16_REGISTRE_DES_RISQUES_RESIDUELS": _entete("RISKS", risques={k: {"risque": a, "gravite": b, "ce_qui_le_reduit": c, "critere_de_levee": d, "garanties": [i for i, x in G.items() if x["risque"] == k]} for k, (a, b, c, d) in D.RISQUES.items()}), "19_NON_REGRESSION": non_regression(), "20_METRIQUES_ET_RESSOURCES": metriques(), "21_MATRICE_15_27_105": matrices(), "22_MATRICE_Q01_Q09": lots(G)}


def _ecrire(f: Path, v, indent=1) -> None:
    f.write_text(json.dumps(v, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8", newline="\n")


def ecrire() -> dict:
    r = json.loads(json.dumps(construire(), ensure_ascii=False))
    for n, v in r.items():
        _ecrire(DOSSIER / f"{n}.json", v)
    (DOSSIER / "13_Q09_DOSSIER_CONTRADICTOIRE.md").write_text(dossier_md(garanties(), pieces()), encoding="utf-8", newline="\n")
    _ecrire(DOSSIER / "25_MANIFESTE_ET_REJEU.json", manifeste())
    return r


if __name__ == "__main__":
    print(len(ecrire()), "livrables JSON réécrits, plus 13 et 25")
