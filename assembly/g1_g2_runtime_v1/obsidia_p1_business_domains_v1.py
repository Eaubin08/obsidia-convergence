"""P1-RUNTIME-UNIFICATION-01 : les acquis métiers d'EXPLOITATION (UDIP, contraintes, composition) raccordés au service natif.

Ce module ne contient NI missions, NI persistance, NI ordonnanceur, NI registre de mandats : il ne fournit que des fonctions d'étapes, appelées par le service.
Un mandat métier UDIP est tenu quand une AFFECTATION native, active et datée, porte cette référence (`mandate_ref`), ou quand une délégation native la transmet.
Une preuve ou une dépendance n'est jamais déclarée : elle NOMME une étape amont faite, et prend l'empreinte de son résultat réel.
UDIP_SOVEREIGN_AUTHORITY = NONE ; SIGMA = CONSULTATIVE ; KX108 seule autorité.
"""
from __future__ import annotations

import base64
import json
import sqlite3
from contextlib import contextmanager

import obsidia_p1_governance_depth_v1 as D
import obsidia_p1_native_organs_v1 as N
import obsidia_udip_contract_v1 as UDIP
import obsidia_udip_packs_v1 as PACKS

REGLES = {"egal": lambda v, a: v == a, "au_moins": lambda v, a: v >= a, "au_plus": lambda v, a: v <= a, "parmi": lambda v, a: v in a, "non_vide": lambda v, a: bool(v)}
APPUI = {"tables": 20, "lignes": 5000}
FORMATS_TEXTE = ("JSON_TEXT", "XML_TEXT", "HTML_TEXT", "OPENAPI_DOCUMENT", "PYTHON_SOURCE")
FORMATS_OCTETS = ("CSV_BYTES", "DOCX_BYTES", "XLSX_BYTES", "PDF_BYTES")


class MetierRefuse(ValueError):
    pass


def _comp():
    """Algèbre de composition d'EXP-04 ; chargée à l'usage, car elle importe elle-même le service."""
    import obsidia_udip_composition_v1 as C
    return C


def _champs(e, requis, permis=()):
    from obsidia_p1_workflow_functions_v1 import _champs as c
    c(e, requis, permis)


# ───────────── domaines ─────────────
def domaine(ref: str, fourni: dict | None = None) -> dict:
    """Pack du registre, nommé en entier ou par son préfixe (E02) ; ou pack FOURNI par l'organisation, soumis au même contrôle."""
    p = fourni if fourni is not None else next((x for x in PACKS.ALL_SEVEN_PACKS if ref in (x["domain_id"], x["domain_id"].split("_")[0])), None)
    if p is None:
        raise MetierRefuse("DOMAINE_INCONNU:" + str(ref))
    v = UDIP.validate_udip_domain_pack(p)
    if v["status"] != "UDIP_PACK_VALIDATED_CANDIDATE":
        raise MetierRefuse(f"{v['reason']}:{json.dumps(v['details'], ensure_ascii=False)}")
    if fourni is not None and fourni["domain_id"] != ref:
        raise MetierRefuse("DOMAINE_FOURNI_SOUS_UN_AUTRE_NOM:" + str(ref))
    if fourni is not None and any(fourni["domain_id"].split("_")[0] == x["domain_id"].split("_")[0] for x in PACKS.ALL_SEVEN_PACKS):
        raise MetierRefuse("DOMAINE_DU_REGISTRE_NON_REMPLACABLE:" + str(ref))       # sinon une organisation affaiblirait le mandat exigé
    return p


def operation(ref: str, nom: str, fourni: dict | None = None) -> tuple[dict, dict]:
    p = domaine(ref, fourni)
    if nom not in p["operations"]:
        raise MetierRefuse(f"OPERATION_METIER_INCONNUE:{ref}:{nom} (connues : {', '.join(p['operations'])})")
    return p, p["operations"][nom]


def catalogue() -> list[dict]:
    return [{"domaine": p["domain_id"], "nom": p["domain_name"], "version": p["domain_version"], "operations": {n: {"mandat": o["mandat_requis"], "entrees": o["entrees"], "contraintes": o["contraintes"], "dependances": o.get("dependances_requises", []), "preuves": o["preuves_necessaires"], "mode": o["mode_logiciel"], "adaptateur": o["adaptateur"]} for n, o in p["operations"].items()}} for p in PACKS.ALL_SEVEN_PACKS]


# ───────────── mandat métier : registre natif seulement ─────────────
def _affectations(org: dict, at: str) -> list[dict]:
    m = {a["assignment_ref"]: a for a in org["actor_assignment_extension"]["assignments"]}
    return [{**m.get(a["assignment_ref"], {}), **a} for a in D._actives(D._affectations(org, at))]


def mandat(org: dict, at: str, requis: str, acteur: str, delegation: str | None = None) -> dict | None:
    """L'affectation active qui porte ce mandat, chez l'acteur ou, si l'étape cite une délégation native qui le transmet, chez le délégant."""
    aff = _affectations(org, at)
    if a := next((x for x in aff if x["actor_ref"] == acteur and x.get("mandate_ref") == requis), None):
        return {"origine": "AFFECTATION", "porte_par": acteur, "affectation": a["assignment_ref"], "expire": a.get("expires_utc")}
    g = next((x for x in org["mission_extension"]["delegation_candidates"] if x["delegation_ref"] == delegation), None) if delegation else None
    if g and g["delegatee_ref"] == acteur and g.get("parent_mandate_ref") == requis and (a := next((x for x in aff if x["actor_ref"] == g["assignor_ref"] and x.get("mandate_ref") == requis), None)):
        return {"origine": "DELEGATION", "porte_par": g["assignor_ref"], "affectation": a["assignment_ref"], "delegation": delegation, "expire": min(x for x in (a.get("expires_utc"), g["expires_utc"]) if x)}
    return None


def droits(org: dict, at: str, t: dict) -> list[str]:
    """Appelé par le service pour chaque étape, à la création, avant l'exécution et par l'ordonnanceur : une révocation arrête la mission avant l'opération."""
    if t.get("fonction") == "connecteur.appeler":                              # un connecteur se tient, comme une opération métier, d'un mandat natif
        import obsidia_p1_interoperability_v1 as IO
        return IO.droits(org, at, t)
    if t.get("fonction") != "metier.operer":
        return []
    e = t.get("entree") or {}
    try:
        _, o = operation(e.get("domaine"), e.get("operation"), e.get("pack"))
    except (MetierRefuse, TypeError, KeyError, AttributeError) as exc:
        return ["OPERATION_METIER_REFUSEE:" + str(exc)[:200]]
    return [] if mandat(org, at, o["mandat_requis"], t["acteur"], t.get("delegation")) else [f"MANDAT_METIER_ABSENT:{t['acteur']}:{o['mandat_requis']}"]


MANDAT = "$mandat"                                                            # la preuve demandée EST l'affectation native qui porte le mandat


def _sources(liens: dict, amont: dict, genre: str, m: dict | None = None) -> dict[str, str]:
    """{nom: étape} → {nom: empreinte du résultat réel}. Une étape absente, ignorée, ou dont on ne dépend pas n'atteste rien."""
    out = {}
    for n, i in (liens or {}).items():
        if m and i == MANDAT:
            out[n] = N._sha(m)
            continue
        if (amont.get(i) or {}).get("etat") != "FAITE":
            raise MetierRefuse(f"{genre}_SANS_RESULTAT_AMONT:{n}←{i}")
        out[n] = amont[i]["sortie_sha256"]
    return out


# ───────────── fonctions d'étapes ─────────────
def operer(e, ctx):
    """Opération métier → contrat UDIP → demande P1 canonique → IR, avec l'identité, le mandat et les preuves du SERVICE."""
    _champs(e, ("domaine", "operation", "donnees"), ("preuves", "constats", "pack"))
    p, o = operation(e["domaine"], e["operation"], e.get("pack"))
    org, at, acteur = ctx["org"], ctx["at"], ctx.get("acteur")
    oid = org["actor_assignment_extension"]["organization_id"]
    m = mandat(org, at, o["mandat_requis"], acteur, ctx.get("delegation"))
    if m is None:
        return {"conforme": False, "raisons": [f"MANDAT_METIER_ABSENT:{acteur}:{o['mandat_requis']}"], "sortie": None}
    amont = ctx.get("amont") or {}
    pr, co = _sources(e.get("preuves"), amont, "PREUVE", m), _sources(e.get("constats"), amont, "CONSTAT")
    r = UDIP.translate_udip_operation(p, operation_name=e["operation"], actor_ref=acteur, organization_ref=oid, payload={**e["donnees"], "evidence_refs": sorted(pr)}, reference_time_utc=at, dependency_states={k: True for k in co}, resolved_proofs=pr, require_verified_identity=True,
                                      mandate={"mandate_ref": o["mandat_requis"], "status": "VERIFIED_ACTIVE", "holder_ref": acteur, "organization_ref": oid, **({"expires_at": m["expire"]} if m["expire"] else {})},
                                      organization_registry={"organization_id": oid, "actors": sorted({a["actor_ref"] for a in _affectations(org, at)}), "verified_by_native_service": True})
    if r["status"] != "UDIP_TRANSLATED_CANDIDATE":
        return {"conforme": False, "raisons": [r["reason"], json.dumps(r["details"], ensure_ascii=False)[:200]], "sortie": {"statut": r["status"]}}
    return {"conforme": True, "raisons": [], "sortie": {
        "statut": r["status"], "domaine": r["domain_id"], "version": r["domain_version"], "operation": r["qualified_operation"], "demande": r["demande_stable_id"], "donnees": {k: e["donnees"][k] for k in o["entrees"]}, "mode": r["mode_logiciel"], "adaptateur": r["adaptateur"],
        "identite": r["identity_status"], "mandat": m, "contraintes": r["constraint_evaluations"], "ir_sha256": r["ir_sha256"], "ir_noeuds": r["ir_nodes_count"], "demande_sha256": r["canonical_request_sha256"], "observation": (r["os4_observation"] or {}).get("status"),
        "preuves": pr, "constats": co, "preuves_manquantes": sorted(set(o["preuves_necessaires"]) - set(pr)), "pertes": r["information_losses"], "effets_attendus": o["effets_attendus"], "execution_autorisee": False}}


_LECTURES = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION)


@contextmanager
def tables_en_memoire(ts: dict):
    """Tables FOURNIES, montées dans une base jetable. Rend (base, schéma) ; après `lecture_seule`, SQLite refuse tout sauf lire."""
    if not ts or len(ts) > APPUI["tables"] or any(not n.isidentifier() or not ls or len(ls) > APPUI["lignes"] or any(set(x) != set(ls[0]) for x in ls) or not all(k.isidentifier() for k in ls[0]) for n, ls in ts.items()):
        raise MetierRefuse("TABLES_ILLISIBLES")
    typ = lambda v: "INTEGER" if type(v) is int else "REAL" if type(v) is float else "TEXT"  # noqa: E731
    schema = [f"CREATE TABLE {n} ({', '.join(f'{k} {typ(v)}' for k, v in ls[0].items())})" for n, ls in ts.items()]
    b = sqlite3.connect(":memory:")
    try:
        for s, (n, ls) in zip(schema, ts.items()):
            b.execute(s)
            b.executemany(f"INSERT INTO {n} VALUES ({', '.join('?' * len(ls[0]))})", [tuple(x[k] for k in ls[0]) for x in ls])
        yield b, schema
    finally:
        b.close()


def lecture_seule(b, lues: set | None = None) -> None:
    """`lues` reçoit les colonnes réellement lues par chaque requête : on sait ainsi de quelles données dépend un chiffre."""
    def juge(a, x, y, *_):
        if lues is not None and a == sqlite3.SQLITE_READ and y:
            lues.add(f"{x}.{y}")
        return sqlite3.SQLITE_OK if a in _LECTURES else sqlite3.SQLITE_DENY
    b.set_authorizer(juge)


def plan_sql(requete: str, schema: list[str]) -> str:
    """Contrôle de la requête par l'adaptateur natif, qui en rend la structure."""
    import obsidia_product_structural_router_v1 as SR
    r = SR.translate_product_input(source_format="SQL_SELECT", source=requete, source_ref="p1:donnees", translation_context={"schema": schema})
    if r["status"] != "STRUCTURAL_TRANSLATION_CANDIDATE":
        raise MetierRefuse("REQUETE_REFUSEE:" + str(r["reason"])[:160])
    return r["structural_ir"]


def _lire_sql(c: dict, requete: str) -> tuple[list, str]:
    """Le plan vient de l'adaptateur natif ; seules des lectures sont autorisées par SQLite."""
    with tables_en_memoire(c.get("tables") or {}) as (b, schema):
        ir = plan_sql(requete, schema)
        lecture_seule(b)
        try:
            q = b.execute(requete)
            return [dict(zip([d[0] for d in q.description], x)) for x in q.fetchmany(APPUI["lignes"])], ir
        except sqlite3.Error as exc:
            raise MetierRefuse("REQUETE_REFUSEE:" + str(exc)[:160]) from exc


def lire(e, ctx):
    """Lit ce qu'un logiciel existant a exporté, par l'adaptateur structurel natif. Le contenu est une donnée du contrat : rien n'est lu sur le poste."""
    import obsidia_p1_reunification_v1 as U
    import obsidia_product_structural_router_v1 as SR
    _champs(e, ("format", "contenu"), ("requete",))
    f, c = e["format"], e["contenu"]
    if f == "SQL_SELECT":
        v, ir = _lire_sql(c, e["requete"])
    else:
        if f not in FORMATS_TEXTE + FORMATS_OCTETS:
            raise MetierRefuse("FORMAT_NON_LU:" + str(f))
        src = base64.b64decode(c["base64"], validate=True) if isinstance(c, dict) and set(c) == {"base64"} else c.encode() if f in FORMATS_OCTETS else c
        r = SR.translate_product_input(source_format=f, source=src, source_ref="p1:donnees")
        if r["status"] != "STRUCTURAL_TRANSLATION_CANDIDATE" or not r.get("structural_ir_verified"):
            raise MetierRefuse("LECTURE_REFUSEE:" + str(r.get("reason"))[:160])
        ir = r["structural_ir"]
        v = U.decode_ir_to_value(ir)
    return {"conforme": True, "raisons": [], "sortie": {"format": f, "valeur": v, "ir_sha256": N._sha(ir), "source_sha256": N._sha(c), "source_authentifiee": False}}


def _convertir(v, de, vers):
    if de == vers or vers is None:
        return v, True
    c = _comp().convert_unit_if_established(v, de, vers) if isinstance(v, (int, float)) and not isinstance(v, bool) else {"converted": False}
    return (_net(c["value"]) if c["converted"] else None), c["converted"]


def _net(v):
    """1.0 et 1 sont la même quantité ; une conversion ne doit pas créer d'écart au quinzième chiffre."""
    v = round(v, 9)
    return int(v) if v == int(v) else v


def contraindre(e, ctx):
    """Contraintes typées de plusieurs domaines, ÉVALUÉES sur les valeurs reçues puis composées. `satisfaite` se calcule ; une déclaration de satisfaction est refusée."""
    _champs(e, ("contraintes",), ("bloquant",))
    par_dom, bornes, evals = {}, {}, []
    for c in e["contraintes"]:
        if set(c) - {"id", "domaine", "valeur", "regle", "attendu", "unite", "unite_valeur", "portee", "grandeur"} or not c.get("id") or not c.get("domaine") or c.get("regle") not in REGLES:
            raise MetierRefuse(f"CONTRAINTE_ILLISIBLE:{c.get('id')}")
        att, uni = c.get("attendu"), c.get("unite")
        g = bornes.setdefault(c.get("grandeur") or c["id"], {"unite": uni, "min": [], "max": []})
        ref, comparable = _convertir(att, uni, g["unite"]) if uni != g["unite"] else (att, True)       # tout est ramené à l'unité du premier énoncé
        val, connu = _convertir(c.get("valeur"), c.get("unite_valeur", uni), uni)
        try:
            ok = None if c.get("valeur") is None or not connu else bool(REGLES[c["regle"]](val, att))
        except TypeError:
            ok = False
        if comparable and c["regle"] in ("au_moins", "au_plus") and isinstance(ref, (int, float)):
            g["min" if c["regle"] == "au_moins" else "max"].append((ref, c["domaine"], c["id"]))
        x = {"id": c["id"], "value": [c["regle"], _net(ref) if comparable and type(ref) in (int, float) else att], "unit": g["unite"] if comparable else uni, "scope": c.get("portee"), "satisfied": ok}
        par_dom.setdefault(c["domaine"], []).append(x)
        evals.append({"id": c["id"], "domaine": c["domaine"], "satisfaite": ok, "valeur": val if connu else c.get("valeur"), "regle": c["regle"], "attendu": att, "unite": uni})
    r = _comp().compose_constraints(par_dom)
    for n, g in bornes.items():                                               # deux bornes tenues séparément peuvent être intenables ensemble
        if g["min"] and g["max"] and max(g["min"])[0] > min(g["max"])[0]:
            r["contradictoire"].append({"id": n, "reason": "INTERVALLE_VIDE", "domains": sorted({max(g["min"])[1], min(g["max"])[1]}), "values": [max(g["min"])[0], min(g["max"])[0]], "unite": g["unite"]})
    valide = not r["contradictoire"] and not r["insatisfaites"]
    ko = [f"{x['id']}:{x.get('reason', 'CONTRADICTION')}" for x in r["contradictoire"]] + [f"{x['domain']}:{x['id']}:NON_SATISFAITE" for x in r["insatisfaites"]]
    sortie = {"valide": valide, "ecarts": ko, "evaluations": evals, "domaines": sorted(par_dom), **{k: r[k] for k in ("compatible", "redondante", "complementaire", "contradictoire", "insatisfaites", "incomparable", "non_demontree")}, "autorite": False}
    return {"conforme": valide or not e.get("bloquant"), "raisons": ko if e.get("bloquant") else [], "sortie": sortie}


def qualifier(e, ctx):
    """Graphe composé, bâti sur les résultats RÉELS des étapes nommées et sur les dépendances RÉELLES du workflow."""
    _champs(e, ("operations", "contraintes"), ("inconnues",))
    ops, amont, g = e["operations"], ctx.get("amont") or {}, ctx.get("graphe") or {}
    vrais = {i: (amont.get(i) or {}).get("sortie_sha256") for i in ops}
    if ko := [i for i, o in ops.items() if vrais[i] is None or vrais[i] != N._sha(o)]:
        return {"conforme": False, "raisons": ["OPERATION_NON_ISSUE_DE_SON_ETAPE:" + i for i in ko], "sortie": None}

    def avant(i, vus=()):
        return {y for x in g.get(i, []) if x not in vus for y in {x, *avant(x, (*vus, i))}}
    rel = [{"from": a, "to": b} for b in ops for a in sorted(avant(b) & set(ops))]
    c = e["contraintes"]
    inc = [*(e.get("inconnues") or []), *(f"PREUVE_NON_RESOLUE:{i}:{p}" for i, o in ops.items() for p in o["preuves_manquantes"]), *("CONTRAINTE_NON_DEMONTREE:" + x["id"] for x in c["non_demontree"]), *("CONTRAINTE_INCOMPARABLE:" + x["id"] for x in c["incomparable"])]
    r = _comp().build_composed_graph_contract(mission_id=ctx["mission_ref"], organisations=[ctx["org"]["actor_assignment_extension"]["organization_id"]], acteurs=sorted({o["mandat"]["porte_par"] for o in ops.values()}), mandats=sorted({o["mandat"]["affectation"] for o in ops.values()}), domaines_versions={o["domaine"]: o["version"] for o in ops.values()},
                                           operations=[{"step_id": i, "status": o["statut"], "domain": o["domaine"], "sha": vrais[i]} for i, o in ops.items()], relations=rel, contraintes_transversales={"admissible": c["valide"]}, ressources={}, preuves=sorted({v for o in ops.values() for v in o["preuves"].values()}), inconnues=inc,
                                           effets_attendus=sorted({x for o in ops.values() for x in o["effets_attendus"]}), modes_exerces=["AVEC_DEPENDANCES", "RESULTATS_INTERMEDIAIRES"] if rel else ["PARALLELE"])
    palier = r["etat_qualification_graphe"]
    return {"conforme": True, "raisons": [], "sortie": {"palier": palier, "valide": palier in ("GRAPHE_QUALIFIE", "GRAPHE_EXECUTABILE_SOUS_CONDITIONS"), "erreurs": r["validation_errors"], "inconnues": inc, "ecarts": c["ecarts"], "relations": [[x["from"], x["to"]] for x in rel], "domaines": r["domaines_versions"], "operations": vrais, "effets_attendus": r["effets_attendus"], "execution_autorisee": False}}


def aviser(e, ctx):
    """Avis Sigma sur une composition. Il éclaire ; il n'arrête rien et n'autorise rien. Les agents disponibles jugent un état de CONSTRUCTION : leur verdict global reste bas pour tout dossier non construit ; ce que CE dossier ajoute est donc rendu à part."""
    _champs(e, ("composition",), ("manques",))
    c = e["composition"]
    def avis(manques):
        return N.sigma_consultatif(N.etat_sigma(session=ctx["mission_ref"], objectif="composition " + "+".join(sorted(c["domaines"])), manifeste=N._sha(c), perimetre=sorted(c["operations"]), touches=sorted(c["operations"]), tests=c["palier"], portes="HOLD", travail=None, manques=manques))
    manques = [*c["inconnues"], *c["ecarts"], *(e.get("manques") or [])]
    a, fond = avis(manques), avis([])
    return {"conforme": True, "raisons": [], "sortie": {"avis": a["statut"], "signalements": a["signalements"], "propres_au_dossier": sorted(set(a["signalements"]) - set(fond["signalements"])), "votes": a["votes"], "autorite": "CONSULTATIVE"}}


def proposer(e, ctx):
    """Dernière marche : une proposition, avec ce qui la fonde, remise à une personne puis à KX108. Une composition non qualifiée ne devient pas une proposition."""
    _champs(e, ("objet", "composition"), ("avis", "alternatives"))
    c = e["composition"]
    if not c.get("valide"):
        return {"conforme": False, "raisons": ["COMPOSITION_NON_QUALIFIEE:" + str(c.get("palier")), *(c.get("ecarts") or [])], "sortie": None}
    p = ctx["porte"]()
    return {"conforme": True, "raisons": [], "sortie": {"nature": "PROPOSITION", "objet": e["objet"], "fondee_sur": c["operations"], "palier": c["palier"], "reserves": c["inconnues"], "avis": (e.get("avis") or {}).get("avis"), "signalements": (e.get("avis") or {}).get("propres_au_dossier", []), "alternatives": e.get("alternatives") or [], "effets_attendus": c["effets_attendus"], "porte": p.get("status"), "decision_authority": "KX108_ONLY", "applique": False, "execution_autorisee": False}}


# ───────────── capacités existantes d'abord, construction ensuite ─────────────
def rechercher(e, ctx):
    """Cherche ce qui couvre DÉJÀ le besoin, en l'exécutant sur l'exemple : lecteurs natifs, puis outils déjà produits. Une lacune est un essai manqué, pas une supposition."""
    import obsidia_p1_workflow_functions_v1 as WF
    from obsidia_p1_capability_resolver_v1 import resolve_capability
    _champs(e, ("format", "exemple", "attendu"), ("outils", "requete"))
    essais, lu = [], None
    sel = resolve_capability(source_format=e["format"], mandate={**WF._mandat(ctx), "allowed_formats": [e["format"]]})
    if sel["status"] == "CAPABILITY_SELECTION_CANDIDATE":
        try:
            lu = lire({"format": e["format"], "contenu": e["exemple"], **({"requete": e["requete"]} if e.get("requete") else {})}, ctx)["sortie"]["valeur"]
        except (MetierRefuse, ValueError) as exc:
            essais.append({"capacite": "lecteur:" + e["format"], "resultat": "REFUSE", "detail": str(exc)[:160]})
    else:
        essais.append({"capacite": "lecteur:" + e["format"], "resultat": "ABSENT", "detail": str(sel.get("reason"))})
    lignes = lu.get("rows", lu) if isinstance(lu, dict) else lu
    couvre = None
    if lu is not None:
        couvre = "lecteur:" + e["format"] if e["attendu"] in (lu, lignes) else None
        essais.append({"capacite": "lecteur:" + e["format"], "resultat": "COUVRE" if couvre else "COMPATIBLE_INCOMPLET"})
        for o in [] if couvre else e.get("outils") or []:
            r = WF.executer_outil({"source": o["source"], "appels": [{"nom": "exemple", "expression": f"{o['fonction']}({lignes!r})", "attendu": e["attendu"]}]}, ctx)
            essais.append({"capacite": "outil:" + o["nom"], "resultat": "COUVRE" if r["conforme"] else "NE_COUVRE_PAS", "detail": str(r["raisons"])[:160] if not r["conforme"] else None})
            if r["conforme"]:
                couvre = "outil:" + o["nom"]
                break
    return {"conforme": True, "raisons": [], "sortie": {"couvert_par": couvre, "lacune": couvre is None, "reutilisable": "lecteur:" + e["format"] if lu is not None else None, "lignes": lignes, "essais": essais}}


FONCTIONS = {"logiciel.lire": lire, "metier.operer": operer, "metier.contraindre": contraindre, "composition.qualifier": qualifier, "sigma.aviser": aviser, "proposition.presenter": proposer, "capacite.rechercher": rechercher}
