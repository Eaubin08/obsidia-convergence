"""P1-FUNCTIONAL-02 : classe de besoin WORKFLOW MÉTIER PERSISTANT.

contrat métier (objectif, acteurs, étapes, conditions, approbations, contraintes, exceptions, réussite) → contrôle → workflow canonique du service.
Un workflow VALIDE n'est pas un workflow AUTORISÉ : les droits sont jugés par le service, à chaque étape. Aucune seconde structure : on produit les étapes
que `mission.creer` accepte déjà ; les conditions passent par `si`, les branches par des conditions opposées, l'attente humaine par `approbation`.
"""
from __future__ import annotations

import copy

import obsidia_p1_control_relations_v1 as CR
from obsidia_p1_service_store_v1 import sha

CHAMPS = {"objectif", "acteurs", "etapes", "entrees", "livrables", "contraintes", "reussite", "reprise", "domaines"}
ETAPE = {"id", "role", "action", "entree", "depend_de", "si", "approbation", "ressources", "duree_supposee_h", "exception", "delegation", "operation", "preuves", "constats"}
CONTRAINTES = ("AVANT", "SEPARATION", "APPROBATION_AVANT")


class WorkflowRefuse(ValueError):
    pass


def _refs(v) -> list[dict]:
    from obsidia_p1_client_service_v1 import _renvois
    return _renvois(v)


def _remplir(v, entrees: dict):
    """{"$entree": nom} → la donnée déclarée du contrat."""
    if isinstance(v, dict) and "$entree" in v:
        if v["$entree"] not in entrees:
            raise WorkflowRefuse("ENTREE_NON_DECLAREE:" + str(v["$entree"]))
        return copy.deepcopy(entrees[v["$entree"]])
    if isinstance(v, dict):
        return {k: _remplir(x, entrees) for k, x in v.items()}
    return [_remplir(x, entrees) for x in v] if isinstance(v, list) else v


def graphe(etapes: list[dict]) -> dict:
    ids = [t["id"] for t in etapes]
    return {"entree": "*", "blocs": ["*", *ids], "appels": {}, "complet": True, "successions": [{"de": "*", "vers": t["id"], "preuve": "début"} for t in etapes if not t["depend_de"]] + [{"de": d, "vers": t["id"], "preuve": f"{d}→{t['id']}"} for t in etapes for d in t["depend_de"]]}


def _impossible(par_id: dict, t: dict, exige: dict | None = None) -> str | None:
    """Une étape dont l'amont exige deux valeurs différentes du même champ ne s'exécutera jamais."""
    exige = {} if exige is None else exige
    if t.get("si"):
        k = (t["si"]["de"], t["si"].get("champ", ""))
        if k in exige and exige[k] != t["si"]["egal"]:
            return f"{k[0]}.{k[1]} devrait valoir {exige[k]!r} et {t['si']['egal']!r}"
        exige[k] = t["si"]["egal"]
    lus = {x["$de"] for x in _refs(t["entree"])} | ({t["si"]["de"]} if t.get("si") else set())
    for d in sorted(lus):                                                     # seules les étapes dont on lit un résultat doivent avoir eu lieu
        if x := _impossible(par_id, par_id[d], exige):
            return x
    return None


def _metier(t: dict, packs: dict) -> dict:
    """Étape écrite dans la langue du métier (`operation` : {domaine, nom}) → étape native. Entrées, preuves et dépendances exigées par le domaine sont vérifiées ici, avant toute mission."""
    import obsidia_p1_business_domains_v1 as MD
    if t.get("action"):
        raise WorkflowRefuse(f"ACTION_ET_OPERATION:{t['id']}")
    o = t["operation"]
    if not isinstance(o, dict) or set(o) != {"domaine", "nom"}:
        raise WorkflowRefuse(f"OPERATION_ILLISIBLE:{t['id']}")
    try:
        p, spec = MD.operation(o["domaine"], o["nom"], packs.get(o["domaine"]))
    except MD.MetierRefuse as exc:
        raise WorkflowRefuse(f"{t['id']}:{exc}") from exc
    d = t.get("entree") or {}
    if x := [k for k in spec["entrees"] if d.get(k) in (None, "")]:
        raise WorkflowRefuse(f"ENTREE_METIER_MANQUANTE:{t['id']}:{','.join(x)}")
    if x := [k for k in spec.get("dependances_requises", []) if k not in (t.get("constats") or {})]:
        raise WorkflowRefuse(f"CONSTAT_METIER_MANQUANT:{t['id']}:{','.join(x)}")
    return {**{k: v for k, v in t.items() if k not in ("operation", "preuves", "constats")}, "action": "metier.operer", "depend_de": [*t.get("depend_de", []), *(x for x in (t.get("preuves") or {}).values() if x != MD.MANDAT), *(t.get("constats") or {}).values()],
            "entree": {"domaine": p["domain_id"], "operation": o["nom"], "donnees": d, **{k: t[k] for k in ("preuves", "constats") if t.get(k)}, **({"pack": p} if o["domaine"] in packs else {})}}


def composer(c: dict, *, org: dict | None = None) -> dict:
    """Rend {"workflow", "analyse"} ou refuse en nommant la cause."""
    from obsidia_p1_client_service_v1 import SOUS_ACCORD
    from obsidia_p1_workflow_functions_v1 import FONCTIONS
    from obsidia_product_mission_delegation_review_v1 import _toposort
    if x := sorted(set(c) - CHAMPS):
        raise WorkflowRefuse("CHAMP_INCONNU:" + ",".join(x))
    if x := [k for k in ("objectif", "acteurs", "etapes", "livrables", "reussite") if not c.get(k)]:
        raise WorkflowRefuse("CONTRAT_INCOMPLET:" + ",".join(x))
    ids = [t.get("id") for t in c["etapes"]]
    if len(set(ids)) != len(ids) or not all(isinstance(i, str) and i for i in ids):
        raise WorkflowRefuse("ETAPES_EN_DOUBLE_OU_SANS_NOM")
    entrees, etapes, vus = c.get("entrees") or {}, [], set(ids)
    packs = {p["domain_id"]: p for p in c.get("domaines") or []}
    for t in c["etapes"]:
        if x := sorted(set(t) - ETAPE):
            raise WorkflowRefuse(f"CHAMP_INCONNU:{t['id']}:{','.join(x)}")
        if t.get("operation"):
            t = _metier(t, packs)
        elif t.get("preuves") or t.get("constats"):
            raise WorkflowRefuse(f"PREUVES_SANS_OPERATION:{t['id']}")
        if t.get("role") not in c["acteurs"]:
            raise WorkflowRefuse(f"ROLE_SANS_ACTEUR:{t['id']}:{t.get('role')}")
        if t.get("action") not in FONCTIONS:
            raise WorkflowRefuse(f"ACTION_NON_COUVERTE:{t['id']}:{t.get('action')}")
        e = _remplir(copy.deepcopy(t.get("entree") or {}), entrees)
        dep = sorted({*t.get("depend_de", []), *(x["$de"] for x in _refs(e)), *([t["si"]["de"]] if t.get("si") else [])})      # lire un résultat, c'est en dépendre
        if x := sorted(set(dep) - vus):
            raise WorkflowRefuse(f"DEPENDANCE_INCONNUE:{t['id']}:{','.join(x)}")
        n = {"id": t["id"], "fonction": t["action"], "entree": e, "depend_de": dep, "acteur": c["acteurs"][t["role"]], **{k: t[k] for k in ("si", "ressources", "duree_supposee_h", "delegation") if t.get(k)}}
        if t.get("approbation") or t["action"] in SOUS_ACCORD:
            n["approbation"] = True
        etapes.append(n)
        if t.get("exception"):                                                # branche prise quand l'étape rend `valide = false`
            x = t["exception"]
            if not isinstance(x, dict) or x.get("alors") not in vus:
                raise WorkflowRefuse(f"EXCEPTION_SANS_ETAPE:{t['id']}")
    par_id = {t["id"]: t for t in etapes}
    for t in c["etapes"]:
        if t.get("exception"):
            cible = par_id[t["exception"]["alors"]]
            if cible.get("si") and cible["si"] != {"de": t["id"], "champ": "valide", "egal": False}:
                raise WorkflowRefuse(f"EXCEPTION_CONTRADICTOIRE:{t['id']}")
            cible["si"] = {"de": t["id"], "champ": "valide", "egal": False}
            cible["depend_de"] = sorted({*cible["depend_de"], t["id"]})
    if not _toposort(ids, [(t["id"], d) for t in etapes for d in t["depend_de"]]):
        raise WorkflowRefuse("DEPENDANCES_CIRCULAIRES")
    if x := {t["id"]: m for t in etapes if (m := _impossible(par_id, t))}:
        raise WorkflowRefuse("ETAPE_INACCESSIBLE:" + "; ".join(f"{k} ({v})" for k, v in x.items()))
    g = graphe(etapes)
    for k in c.get("contraintes") or []:
        genre, a, b = k.get("type"), k.get("a"), k.get("b")
        if genre not in CONTRAINTES or not {a, b} - {None} <= vus or a is None:
            raise WorkflowRefuse(f"CONTRAINTE_ILLISIBLE:{k}")
        if genre == "AVANT" and not CR.atteignabilite(g, a, b)["vraie"]:
            raise WorkflowRefuse(f"CONTRAINTE_NON_TENUE:{a} doit précéder {b}")
        if genre == "SEPARATION" and par_id[a]["acteur"] == par_id[b]["acteur"]:
            raise WorkflowRefuse(f"CONTRAINTE_NON_TENUE:{a} et {b} par la même personne")
        if genre == "APPROBATION_AVANT" and not par_id[a].get("approbation") and not any(t.get("approbation") and CR.atteignabilite(g, t["id"], a)["vraie"] for t in etapes):
            raise WorkflowRefuse(f"CONTRAINTE_NON_TENUE:aucune approbation avant {a}")
    if x := sorted({l for l in c["livrables"] if l not in vus} | {r.get("etape") for r in c["reussite"] if r.get("etape") not in vus}):
        raise WorkflowRefuse("LIVRABLE_OU_REUSSITE_SANS_ETAPE:" + ",".join(map(str, x)))
    al = []
    if org:
        actifs = {a["actor_ref"]: a["actor_kind"] for a in org["actor_assignment_extension"]["actors"]}
        al = [f"ACTEUR_INCONNU_DE_L_ORGANISATION:{r}→{a}" for r, a in c["acteurs"].items() if a not in actifs]
        if al:
            raise WorkflowRefuse(";".join(al))
    ops = [t for t in etapes if t["fonction"] == "metier.operer"]
    lus = {d for t in etapes for d in t["depend_de"]}
    return {"workflow": {"etapes": etapes}, "analyse": {"etapes": len(etapes), "paralleles": _largeur(etapes), "conditionnelles": sum(bool(t.get("si")) for t in etapes), "approbations": [t["id"] for t in etapes if t.get("approbation")], "acteurs": sorted({t["acteur"] for t in etapes}),
                                                        "finales_non_livrees": sorted(set(ids) - lus - set(c["livrables"])), "contraintes_verifiees": len(c.get("contraintes") or []), "operations_metier": {t["id"]: f"{t['entree']['domaine']}:{t['entree']['operation']}" for t in ops}, "domaines": sorted({t["entree"]["domaine"] for t in ops}), "contrat_sha256": sha(c), "valide": True, "autorise": False}}


def _largeur(etapes: list[dict]) -> int:
    rang: dict[str, int] = {}
    reste = {t["id"]: t["depend_de"] for t in etapes}
    while reste:
        for i in [i for i, d in reste.items() if all(x in rang for x in d)]:
            rang[i] = max([rang[x] + 1 for x in reste.pop(i)], default=0)
    return max(list(rang.values()).count(r) for r in set(rang.values()))


def bilan(c: dict, resultats: dict) -> dict:
    """La mission a-t-elle réussi AU SENS DU CONTRAT ? Terminée ne suffit pas."""
    out = []
    for r in c["reussite"]:
        x = resultats.get(r["etape"]) or {}
        v = x.get("sortie")
        try:
            for k in filter(None, str(r.get("champ", "")).split(".")):
                v = v[k]
            ok = x.get("etat") == "FAITE" and ("egal" not in r or v == r["egal"])
        except (KeyError, TypeError):
            ok = False
        out.append({**r, "tenue": ok})
    return {"reussite": all(x["tenue"] for x in out), "conditions": out, "livrables": {l: (resultats.get(l) or {}).get("sortie_sha256") for l in c["livrables"]}}


def difference(avant: dict, apres: dict) -> dict:
    """Étapes touchées par un changement de besoin : définition changée, ou appui sur une étape touchée. Le service applique la même règle à la modification."""
    a, b = ({t["id"]: t for t in w["etapes"]} for w in (avant, apres))
    touchees = {i for i in b if i not in a or sha(a[i]) != sha(b[i])}
    while x := {i for i, t in b.items() if i not in touchees and touchees & set(t["depend_de"])}:
        touchees |= x
    return {"conservees": sorted(set(b) - touchees), "a_refaire": sorted(touchees), "retirees": sorted(set(a) - set(b))}


# ───────────── deux besoins métier FICTIFS, exécutés pour de vrai en laboratoire ─────────────
def demande_organisationnelle() -> dict:
    """Répartir une surcharge : deux analyses en parallèle, un plan, un contrôle, un accord, une publication interne ; si le contrôle échoue, un constat part à la place."""
    import obsidia_p1_organization_campaign_v1 as C
    return {"objectif": "proposer une répartition de la charge du service", "acteurs": {"responsable": "actor:ada", "verificateur": "actor:lin"}, "entrees": {"besoins": copy.deepcopy(C.BESOINS)},
            "etapes": [{"id": "examiner", "role": "responsable", "action": "organisation.examiner"}, {"id": "gouverner", "role": "verificateur", "action": "organisation.gouverner"},
                       {"id": "planifier", "role": "responsable", "action": "capacite.planifier", "entree": {"besoins": {"$entree": "besoins"}}, "depend_de": ["examiner", "gouverner"]},
                       {"id": "controler", "role": "verificateur", "action": "metier.controler", "entree": {"valeur": {"$de": "planifier"}, "regles": [{"champ": "duree_totale_h", "regle": "au_plus", "attendu": 40}, {"champ": "refus", "regle": "egal", "attendu": []}]}, "exception": {"alors": "constater"}},
                       {"id": "publier", "role": "responsable", "action": "besoin.traduire", "entree": {"valeur": {"$de": "planifier", "champ": "plan"}}, "si": {"de": "controler", "champ": "valide", "egal": True}, "approbation": True},
                       {"id": "constater", "role": "responsable", "action": "besoin.traduire", "entree": {"valeur": {"$de": "controler", "champ": "ecarts"}}}],
            "livrables": ["publier"], "reussite": [{"etape": "controler", "champ": "valide", "egal": True}, {"etape": "publier"}], "reprise": "NATIVE",
            "contraintes": [{"type": "AVANT", "a": "gouverner", "b": "publier"}, {"type": "SEPARATION", "a": "planifier", "b": "controler"}, {"type": "APPROBATION_AVANT", "a": "publier"}]}


def outil_metier(plafond: int = 1000) -> dict:
    """Construire un outil de reprise de factures, l'essayer sur des lignes réelles du contrat, contrôler le résultat."""
    champs = [{"source": "ref", "cible": "reference", "type": "texte"}, {"source": "montant", "cible": "centimes", "type": "entier", "min": 0, "max": plafond}]
    lignes = [{"ref": "A1", "montant": 10}, {"ref": "A2", "montant": 1200}, {"ref": 7, "montant": 3}]
    return {"objectif": "reprendre des lignes de facture dans un format vérifié", "acteurs": {"demandeur": "actor:ada", "verificateur": "actor:lin"}, "entrees": {"champs": champs},
            "etapes": [{"id": "contrat", "role": "demandeur", "action": "besoin.composer", "entree": {"besoin": {"classe": "ADAPTER_DONNEES", "objectif": "reprendre des factures", "contrat": {"champs": {"$entree": "champs"}, "exemple": {"ref": "A0", "montant": 5}}}}},
                       {"id": "construire", "role": "demandeur", "action": "outil.construire", "entree": {"besoin": {"$de": "contrat", "champ": "besoin"}}},
                       {"id": "executer", "role": "demandeur", "action": "outil.executer", "entree": {"source": {"$de": "construire", "champ": "candidat"}, "appels": [{"nom": "lignes", "expression": f"adapter({lignes!r})"}]}, "approbation": True},
                       {"id": "controler", "role": "verificateur", "action": "metier.controler", "entree": {"valeur": {"$de": "executer", "champ": "valeurs"}, "regles": [{"champ": "lignes.acceptees", "regle": "non_vide"}]}}],
            "livrables": ["construire", "executer"], "reussite": [{"etape": "controler", "champ": "valide", "egal": True}], "contraintes": [{"type": "APPROBATION_AVANT", "a": "executer"}, {"type": "SEPARATION", "a": "construire", "b": "controler"}]}
