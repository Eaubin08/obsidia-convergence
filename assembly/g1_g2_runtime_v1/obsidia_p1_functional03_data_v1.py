"""P1-FUNCTIONAL-03 : données FICTIVES de laboratoire — quatorze contrats d'optimisation et onze familles d'outils. Ce module ne contient aucun moteur.

Dans chaque contrat, `hypotheses` nomme les colonnes supposées (élasticité, facteur d'émission, rendement attendu…) : tout chiffre qui les lit est ESTIME, jamais démontré.
"""
from __future__ import annotations

DEUX = {"pilote": "actor:ada", "verificateur": "actor:lin"}


def T(noms: str, *lignes) -> list[dict]:
    return [dict(zip(noms.split(), l)) for l in lignes]


def L(table: str, colonne: str, cle: str, ids, valeurs) -> list[dict]:
    return [{"id": f"{colonne}-{i}".lower(), "table": table, "ou": {cle: i}, "colonne": colonne, "valeurs": list(valeurs)} for i in ids]


def I(requete: str, sens: str, unite: str) -> dict:
    return {"requete": requete, "sens": sens, "unite": unite}


def K(i: str, indicateur: str, regle: str, attendu) -> dict:
    return {"id": i, "indicateur": indicateur, "regle": regle, "attendu": attendu}


def _charge(t, col, valeur, grp, cap) -> str:
    """Charge par groupe, groupes vides compris."""
    return f"SELECT g.{cap[0]} AS g, COALESCE(SUM(x.{valeur}), 0) AS h FROM {grp} g LEFT JOIN {t} x ON x.{col} = g.{cap[0]} GROUP BY g.{cap[0]}"


_ORG = _charge("missions", "unite", "charge_h", "unites", ("unite",))
_OPE = _charge("taches", "poste", "duree_min", "postes", ("poste",))
_LOG = _charge("livraisons", "depot", "colis", "depots", ("depot",))
_ENE = "SELECT plage, SUM(kwh) AS k FROM cycles GROUP BY plage"
CONTRATS = {
    "organisationnel": {
        "objectif": "équilibrer la charge des unités en déplaçant peu de missions",
        "tables": {"missions": T("mission unite origine charge_h", ("audit", "nord", "nord", 40), ("accueil", "nord", "nord", 35), ("achats", "nord", "nord", 30), ("courrier", "sud", "sud", 10), ("archives", "est", "est", 15)), "unites": T("unite capacite_h", ("nord", 70), ("sud", 70), ("est", 40))},
        "indicateurs": {"ecart_de_charge": I(f"SELECT MAX(h) - MIN(h) FROM ({_ORG})", "min", "h"), "missions_deplacees": I("SELECT SUM(unite <> origine) FROM missions", "min", "missions"), "unites_en_depassement": I(f"SELECT COUNT(*) FROM ({_ORG}) c JOIN unites u ON u.unite = c.g WHERE c.h > u.capacite_h", "min", "unités")},
        "contraintes": [K("aucun-depassement", "unites_en_depassement", "au_plus", 0)], "proteges": ["missions.charge_h", "missions.origine"], "leviers": L("missions", "unite", "mission", ("audit", "accueil", "achats"), ("nord", "sud", "est")), "observees": ["missions"],
        "controle": {"missions": T("mission unite origine charge_h", ("audit", "nord", "nord", 44), ("accueil", "nord", "nord", 31), ("achats", "nord", "nord", 33), ("courrier", "sud", "sud", 12), ("archives", "est", "est", 9)), "unites": T("unite capacite_h", ("nord", 70), ("sud", 70), ("est", 40))}},
    "operationnel": {
        "objectif": "finir plus tôt la journée d'atelier sans ouvrir trop de postes",
        "tables": {"taches": T("tache poste duree_min", ("percage", "p1", 90), ("ponçage", "p1", 60), ("montage", "p1", 120), ("controle", "p2", 45)), "postes": T("poste mise_en_route_min", ("p1", 20), ("p2", 20), ("p3", 50))},
        "indicateurs": {"fin_de_journee": I(f"SELECT MAX(c.h + p.mise_en_route_min) FROM ({_OPE}) c JOIN postes p ON p.poste = c.g WHERE c.h > 0", "min", "min"), "mises_en_route": I(f"SELECT SUM(p.mise_en_route_min) FROM ({_OPE}) c JOIN postes p ON p.poste = c.g WHERE c.h > 0", "min", "min")},
        "contraintes": [K("journee-tenue", "fin_de_journee", "au_plus", 260)], "proteges": ["taches.duree_min"], "leviers": L("taches", "poste", "tache", ("percage", "ponçage", "montage"), ("p1", "p2", "p3")), "observees": ["taches"],
        "controle": {"taches": T("tache poste duree_min", ("percage", "p1", 80), ("ponçage", "p1", 70), ("montage", "p1", 110), ("controle", "p2", 50)), "postes": T("poste mise_en_route_min", ("p1", 20), ("p2", 25), ("p3", 50))}},
    "commercial": {
        "objectif": "vendre plus sans perdre la marge",
        "tables": {"offres": T("offre prix cout volume remise elasticite", ("base", 100, 60, 200, 0, 1.5), ("pro", 180, 90, 80, 10, 2.5), ("premium", 400, 180, 20, 0, 0.5))},
        "indicateurs": {"marge": I("SELECT SUM((prix * (100 - remise) / 100.0 - cout) * volume * (1 + elasticite * remise / 100.0)) FROM offres", "max", "€"), "unites_vendues": I("SELECT SUM(volume * (1 + elasticite * remise / 100.0)) FROM offres", "max", "unités")},
        "contraintes": [K("marge-plancher", "marge", "au_moins", 16500)], "proteges": ["offres.prix", "offres.cout"], "hypotheses": ["offres.elasticite"], "leviers": L("offres", "remise", "offre", ("base", "pro", "premium"), (0, 5, 10, 15)), "observees": ["offres"]},
    "marketing": {
        "objectif": "toucher plus de prospects qualifiés à budget tenu",
        "tables": {"canaux": T("canal budget contacts_par_euro qualification", ("salon", 4000, 0.02, 0.5), ("courriel", 1000, 0.3, 0.05), ("partenaires", 1000, 0.05, 0.3))},
        "indicateurs": {"budget": I("SELECT SUM(budget) FROM canaux", "min", "€"), "prospects_qualifies": I("SELECT SUM(budget * contacts_par_euro * qualification) FROM canaux", "max", "prospects")},
        "contraintes": [K("budget-tenu", "budget", "au_plus", 6000), K("prospects-conserves", "prospects_qualifies", "au_moins", 70)], "hypotheses": ["canaux.qualification"], "leviers": L("canaux", "budget", "canal", ("salon", "courriel", "partenaires"), (0, 1000, 2000, 3000, 4000)), "observees": ["canaux"]},
    "financier": {
        "objectif": "payer sans pénalité en gardant la trésorerie",
        "tables": {"factures": T("facture montant paiement_j echeance_j penalite_jour", ("loyer", 3000, 5, 5, 30), ("matieres", 5000, 5, 30, 25), ("energie", 1200, 20, 15, 10), ("conseil", 2500, 5, 45, 5))},
        "indicateurs": {"penalites": I("SELECT SUM(CASE WHEN paiement_j > echeance_j THEN (paiement_j - echeance_j) * penalite_jour ELSE 0 END) FROM factures", "min", "€"), "sorties_avant_j15": I("SELECT SUM(CASE WHEN paiement_j <= 15 THEN montant ELSE 0 END) FROM factures", "min", "€")},
        "contraintes": [K("aucune-penalite", "penalites", "au_plus", 0)], "proteges": ["factures.montant", "factures.echeance_j"], "leviers": L("factures", "paiement_j", "facture", ("loyer", "matieres", "energie", "conseil"), (5, 15, 30, 45)), "observees": ["factures"],
        "controle": {"factures": T("facture montant paiement_j echeance_j penalite_jour", ("loyer", 3000, 5, 5, 30), ("matieres", 6200, 5, 30, 25), ("energie", 1500, 20, 15, 12), ("conseil", 1800, 5, 45, 5))}},
    "humain": {
        "objectif": "répartir les gardes équitablement, repos et souhaits respectés",
        "tables": {"gardes": T("garde personne heures nuit", ("lundi", "ada", 12, 1), ("mardi", "ada", 12, 1), ("jeudi", "lin", 12, 0), ("samedi", "ada", 12, 1)), "personnes": T("personne souhaite_nuit heures_max", ("ada", 0, 35), ("lin", 1, 35), ("noe", 0, 24))},
        "indicateurs": {"ecart_d_heures": I(f"SELECT MAX(h) - MIN(h) FROM ({_charge('gardes', 'personne', 'heures', 'personnes', ('personne',))})", "min", "h"), "nuits_non_souhaitees": I("SELECT COUNT(*) FROM gardes g JOIN personnes p ON p.personne = g.personne WHERE g.nuit = 1 AND p.souhaite_nuit = 0", "min", "nuits"),
                        "depassements_legaux": I(f"SELECT COUNT(*) FROM ({_charge('gardes', 'personne', 'heures', 'personnes', ('personne',))}) c JOIN personnes p ON p.personne = c.g WHERE c.h > p.heures_max", "min", "personnes")},
        "contraintes": [K("temps-legal", "depassements_legaux", "au_plus", 0)], "proteges": ["personnes.heures_max", "gardes.heures"], "leviers": L("gardes", "personne", "garde", ("lundi", "mardi", "jeudi", "samedi"), ("ada", "lin", "noe")), "observees": ["gardes", "personnes"]},
    "logistique": {
        "objectif": "raccourcir les tournées sans saturer un dépôt",
        "tables": {"livraisons": T("livraison depot colis", ("l1", "ouest", 30), ("l2", "ouest", 45), ("l3", "ouest", 20), ("l4", "est", 25)), "distances": T("livraison depot km", ("l1", "ouest", 40), ("l1", "est", 15), ("l2", "ouest", 25), ("l2", "est", 22), ("l3", "ouest", 12), ("l3", "est", 60), ("l4", "ouest", 55), ("l4", "est", 18)), "depots": T("depot capacite", ("ouest", 100), ("est", 60))},
        "indicateurs": {"kilometres": I("SELECT SUM(d.km) FROM livraisons l JOIN distances d ON d.livraison = l.livraison AND d.depot = l.depot", "min", "km"), "depots_satures": I(f"SELECT COUNT(*) FROM ({_LOG}) c JOIN depots d ON d.depot = c.g WHERE c.h > d.capacite", "min", "dépôts"), "ecart_entre_depots": I(f"SELECT MAX(h) - MIN(h) FROM ({_LOG})", "min", "colis")},
        "contraintes": [K("aucun-depot-sature", "depots_satures", "au_plus", 0)], "proteges": ["livraisons.colis", "distances.km"], "leviers": L("livraisons", "depot", "livraison", ("l1", "l2", "l3", "l4"), ("ouest", "est")), "observees": ["livraisons", "distances"],
        "controle": {"livraisons": T("livraison depot colis", ("l1", "ouest", 26), ("l2", "ouest", 50), ("l3", "ouest", 18), ("l4", "est", 22)), "distances": T("livraison depot km", ("l1", "ouest", 40), ("l1", "est", 15), ("l2", "ouest", 25), ("l2", "est", 22), ("l3", "ouest", 12), ("l3", "est", 60), ("l4", "ouest", 55), ("l4", "est", 18)), "depots": T("depot capacite", ("ouest", 100), ("est", 60))}},
    "informatique": {
        "objectif": "regrouper les services sans dépasser la mémoire",
        "tables": {"services": T("service machine memoire_go", ("web", "m1", 4), ("base", "m2", 12), ("file", "m3", 2), ("rapports", "m3", 6)), "machines": T("machine memoire_go", ("m1", 16), ("m2", 16), ("m3", 8))},
        "indicateurs": {"machines_allumees": I("SELECT COUNT(DISTINCT machine) FROM services", "min", "machines"), "marge_memoire_min": I("SELECT MIN(m.memoire_go - s.g) FROM (SELECT machine, SUM(memoire_go) AS g FROM services GROUP BY machine) s JOIN machines m ON m.machine = s.machine", "max", "Go")},
        "contraintes": [K("memoire-suffisante", "marge_memoire_min", "au_moins", 0)], "proteges": ["services.memoire_go", "machines.memoire_go"], "leviers": L("services", "machine", "service", ("web", "base", "file", "rapports"), ("m1", "m2", "m3")), "observees": ["services", "machines"]},
    "cognitif": {
        "objectif": "réserver l'attention humaine aux demandes qui en ont besoin",
        "tables": {"demandes": T("famille mode nombre", ("routine", "expert", 200), ("reclamation", "expert", 40), ("litige", "expert", 8)), "modes": T("famille mode minutes erreurs_pour_mille", ("routine", "auto", 0.2, 8), ("routine", "assiste", 2, 4), ("routine", "expert", 6, 3), ("reclamation", "auto", 0.5, 90), ("reclamation", "assiste", 6, 20), ("reclamation", "expert", 15, 12), ("litige", "auto", 1, 400), ("litige", "assiste", 20, 150), ("litige", "expert", 60, 40))},
        "indicateurs": {"minutes_humaines": I("SELECT SUM(d.nombre * m.minutes) FROM demandes d JOIN modes m ON m.famille = d.famille AND m.mode = d.mode", "min", "min"), "erreurs_attendues": I("SELECT SUM(d.nombre * m.erreurs_pour_mille) / 1000.0 FROM demandes d JOIN modes m ON m.famille = d.famille AND m.mode = d.mode", "min", "erreurs")},
        "contraintes": [K("erreurs-tolerees", "erreurs_attendues", "au_plus", 2.5)], "hypotheses": ["modes.erreurs_pour_mille"], "leviers": L("demandes", "mode", "famille", ("routine", "reclamation", "litige"), ("auto", "assiste", "expert")), "observees": ["demandes", "modes"]},
    "algorithmique": {                                                         # `mesures` est remplacée, dans la mission, par ce que le bac à sable a réellement mesuré
        "objectif": "choisir la version d'un calcul, rapidité et mémoire mesurées",
        "tables": {"usages": T("usage version", ("detection", "origine")), "mesures": T("version duree_ns memoire_o", ("origine", 9000, 2000), ("ensemble", 3000, 9000), ("compteur", 5000, 5000))},
        "indicateurs": {"duree": I("SELECT m.duree_ns FROM usages u JOIN mesures m ON m.version = u.version", "min", "ns"), "memoire": I("SELECT m.memoire_o FROM usages u JOIN mesures m ON m.version = u.version", "min", "o")},
        "proteges": ["mesures.duree_ns", "mesures.memoire_o"], "leviers": L("usages", "version", "usage", ("detection",), ("origine", "ensemble", "compteur")), "observees": ["mesures"]},
    "energetique": {
        "objectif": "déplacer les cycles vers les heures creuses sous la puissance souscrite",
        "tables": {"cycles": T("cycle plage kwh", ("four", "jour", 80), ("compresseur", "jour", 40), ("lavage", "jour", 30), ("charge", "soir", 25)), "plages": T("plage tarif puissance_max", ("jour", 0.21, 160), ("soir", 0.18, 90), ("nuit", 0.12, 90))},
        "indicateurs": {"cout": I("SELECT SUM(c.kwh * p.tarif) FROM cycles c JOIN plages p ON p.plage = c.plage", "min", "€"), "pointe": I(f"SELECT MAX(k) FROM ({_ENE})", "min", "kWh"), "plages_saturees": I(f"SELECT COUNT(*) FROM ({_ENE}) e JOIN plages p ON p.plage = e.plage WHERE e.k > p.puissance_max", "min", "plages")},
        "contraintes": [K("puissance-souscrite", "plages_saturees", "au_plus", 0)], "proteges": ["cycles.kwh"], "hypotheses": ["plages.tarif"], "leviers": L("cycles", "plage", "cycle", ("four", "compresseur", "lavage", "charge"), ("jour", "soir", "nuit")), "observees": ["cycles"],
        "controle": {"cycles": T("cycle plage kwh", ("four", "jour", 74), ("compresseur", "jour", 46), ("lavage", "jour", 28), ("charge", "soir", 30)), "plages": T("plage tarif puissance_max", ("jour", 0.21, 160), ("soir", 0.18, 90), ("nuit", 0.12, 90))}},
    "environnemental": {
        "objectif": "réduire les émissions du transport en tenant les délais",
        "tables": {"trajets": T("trajet mode tonne_km delai_max_j", ("lyon", "camion", 900, 2), ("anvers", "camion", 1500, 5), ("milan", "camion", 1200, 3)), "modes": T("mode kgco2_tkm jours", ("camion", 0.1, 1), ("train", 0.02, 3), ("barge", 0.03, 5))},
        "indicateurs": {"emissions": I("SELECT SUM(t.tonne_km * m.kgco2_tkm) FROM trajets t JOIN modes m ON m.mode = t.mode", "min", "kgCO2e"), "jours_de_transport": I("SELECT SUM(m.jours) FROM trajets t JOIN modes m ON m.mode = t.mode", "min", "j"), "delais_manques": I("SELECT COUNT(*) FROM trajets t JOIN modes m ON m.mode = t.mode WHERE m.jours > t.delai_max_j", "min", "trajets")},
        "contraintes": [K("delais-tenus", "delais_manques", "au_plus", 0)], "proteges": ["trajets.tonne_km", "trajets.delai_max_j"], "hypotheses": ["modes.kgco2_tkm"], "leviers": L("trajets", "mode", "trajet", ("lyon", "anvers", "milan"), ("camion", "train", "barge")), "observees": ["trajets"]},
    "strategique": {
        "objectif": "choisir les projets de l'année sous budget, obligations comprises",
        "tables": {"projets": T("projet retenu cout valeur risque obligatoire", ("conformite", 1, 40, 10, 1, 1), ("export", 1, 70, 120, 5, 0), ("refonte", 1, 50, 60, 3, 0), ("formation", 0, 20, 30, 1, 0), ("recherche", 0, 45, 90, 6, 0))},
        "indicateurs": {"budget": I("SELECT SUM(cout * retenu) FROM projets", "min", "k€"), "valeur_attendue": I("SELECT SUM(valeur * retenu) FROM projets", "max", "k€"), "risque": I("SELECT SUM(risque * retenu) FROM projets", "min", "points"), "obligations_abandonnees": I("SELECT SUM(obligatoire * (1 - retenu)) FROM projets", "min", "projets")},
        "contraintes": [K("budget-annuel", "budget", "au_plus", 150), K("obligations-tenues", "obligations_abandonnees", "au_plus", 0)], "proteges": ["projets.obligatoire", "projets.cout"], "hypotheses": ["projets.valeur", "projets.risque"], "leviers": L("projets", "retenu", "projet", ("conformite", "export", "refonte", "formation", "recherche"), (0, 1)), "observees": ["projets"]},
    "qualite": {
        "objectif": "laisser passer moins de défauts sans tout contrôler",
        "tables": {"controles": T("etape taux pieces defauts_pour_mille minutes", ("reception", 10, 1000, 12, 0.5), ("assemblage", 10, 1000, 20, 1.0), ("expedition", 100, 1000, 4, 2.0))},
        "indicateurs": {"defauts_livres": I("SELECT SUM(pieces * defauts_pour_mille / 1000.0 * (100 - taux) / 100.0) FROM controles", "min", "défauts"), "minutes_de_controle": I("SELECT SUM(pieces * taux / 100.0 * minutes) FROM controles", "min", "min")},
        "contraintes": [K("defauts-toleres", "defauts_livres", "au_plus", 12)], "proteges": ["controles.pieces"], "leviers": L("controles", "taux", "etape", ("reception", "assemblage", "expedition"), (10, 50, 100)), "observees": ["controles"],
        "controle": {"controles": T("etape taux pieces defauts_pour_mille minutes", ("reception", 10, 1100, 10, 0.5), ("assemblage", 10, 1100, 24, 1.0), ("expedition", 100, 1100, 5, 2.0))}}}


def contrat(domaine: str, **x) -> dict:
    return {"domaine": domaine, **CONTRATS[domaine], **x}


# ───────────── modèles d'outils ─────────────
t, n, e = {"type": "texte"}, {"type": "nombre", "min": 0}, {"type": "entier", "min": 0}


def E(cle: str, champs: dict, etats=None, passages=()) -> dict:
    return {"cle": cle, "champs": {cle: dict(t), **champs}, **({"etats": etats, "passages": [{"de": a, "vers": b, **({"effets": f} if f else {})} for a, b, f in passages]} if etats else {})}


def P(par, champ, valeur, signe) -> list[dict]:
    return [{"par": par, "champ": champ, "valeur": valeur, "signe": signe}]


CRM = {"entites": {"client": E("id", {"nom": t, "segment": {"type": "texte", "valeurs": ["particulier", "professionnel"]}}), "opportunite": E("ref", {"client": {**t, "vers": "client"}, "montant": n, "relances": {"type": "entier", "min": 0, "max": 10, "requis": False}}, ["ouverte", "proposee", "gagnee", "perdue"], [("ouverte", "proposee", None), ("proposee", "gagnee", None), ("proposee", "perdue", None), ("ouverte", "perdue", None)])},
       "indicateurs": {"gagne": {"entite": "opportunite", "mesure": "somme", "champ": "montant", "si": {"etat": "gagnee"}}, "en_cours_par_client": {"entite": "opportunite", "mesure": "somme", "champ": "montant", "par": "client", "si": {"etat": "proposee"}}, "clients": {"entite": "client", "mesure": "nombre", "par": "segment"}},
       "exemples": {"client": {"id": "C1", "nom": "Alba", "segment": "professionnel"}, "opportunite": {"ref": "O1", "client": "C1", "montant": 420, "relances": 1}}}
STOCK = {"entites": {"article": E("sku", {"libelle": t, "quantite": e, "prix": n}), "sortie": E("ref", {"article": {**t, "vers": "article"}, "quantite": {"type": "entier", "min": 1}}, ["demandee", "servie", "annulee"], [("demandee", "servie", P("article", "quantite", "quantite", -1)), ("demandee", "annulee", None)])},
         "indicateurs": {"unites_en_stock": {"entite": "article", "mesure": "somme", "champ": "quantite"}, "sorties_servies": {"entite": "sortie", "mesure": "nombre", "si": {"etat": "servie"}}}, "exemples": {"article": {"sku": "S1", "libelle": "vis", "quantite": 12, "prix": 0.2}, "sortie": {"ref": "B1", "article": "S1", "quantite": 5}}}
ERP = {"entites": {**CRM["entites"], **STOCK["entites"]}, "indicateurs": {"gagne": CRM["indicateurs"]["gagne"], "unites_en_stock": STOCK["indicateurs"]["unites_en_stock"]}, "exemples": {**CRM["exemples"], **STOCK["exemples"]}}
PROJET = {"entites": {"projet": E("code", {"titre": t, "budget_h": n, "consomme_h": n}), "tache": E("ref", {"projet": {**t, "vers": "projet"}, "responsable": t, "heures": n}, ["a-faire", "en-cours", "faite"], [("a-faire", "en-cours", None), ("en-cours", "faite", P("projet", "consomme_h", "heures", 1)), ("en-cours", "a-faire", None)])},
          "indicateurs": {"heures_faites": {"entite": "tache", "mesure": "somme", "champ": "heures", "si": {"etat": "faite"}}, "taches_par_personne": {"entite": "tache", "mesure": "nombre", "par": "responsable"}}, "exemples": {"projet": {"code": "P1", "titre": "déménagement", "budget_h": 100, "consomme_h": 0}, "tache": {"ref": "T1", "projet": "P1", "responsable": "lin", "heures": 8}}}
BOUTIQUE = {"entites": {"produit": E("sku", {"nom": t, "stock": e}), "panier": E("ref", {"produit": {**t, "vers": "produit"}, "unites": {"type": "entier", "min": 1, "max": 99}, "total": n}, ["ouvert", "confirme", "expedie", "rendu"], [("ouvert", "confirme", P("produit", "stock", "unites", -1)), ("confirme", "expedie", None), ("expedie", "rendu", P("produit", "stock", "unites", 1))])},
            "indicateurs": {"ventes": {"entite": "panier", "mesure": "somme", "champ": "total", "si": {"etat": "expedie"}}, "panier_moyen": {"entite": "panier", "mesure": "moyenne", "champ": "total"}}, "exemples": {"produit": {"sku": "TASSE", "nom": "tasse", "stock": 20}, "panier": {"ref": "K1", "produit": "TASSE", "unites": 3, "total": 27.0}}}
FINANCE = {"entites": {"budget": E("poste", {"disponible": n}), "depense": E("ref", {"budget": {**t, "vers": "budget"}, "montant": {"type": "nombre", "min": 0.01}, "motif": t}, ["demandee", "engagee", "refusee"], [("demandee", "engagee", P("budget", "disponible", "montant", -1)), ("demandee", "refusee", None)])},
           "indicateurs": {"engage_par_poste": {"entite": "depense", "mesure": "somme", "champ": "montant", "par": "budget", "si": {"etat": "engagee"}}, "reste": {"entite": "budget", "mesure": "somme", "champ": "disponible"}, "plus_grosse_demande": {"entite": "depense", "mesure": "max", "champ": "montant"}}, "exemples": {"budget": {"poste": "voyages", "disponible": 900.0}, "depense": {"ref": "D1", "budget": "voyages", "montant": 250.0, "motif": "salon"}}}
RH = {"entites": {"personne": E("matricule", {"nom": t, "solde_j": {"type": "nombre", "min": 0, "max": 60}}), "absence": E("ref", {"personne": {**t, "vers": "personne"}, "jours": {"type": "nombre", "min": 0.5, "max": 30}, "nature": {"type": "texte", "valeurs": ["conge", "formation"]}}, ["demandee", "accordee", "refusee"], [("demandee", "accordee", P("personne", "solde_j", "jours", -1)), ("demandee", "refusee", None)])},
      "indicateurs": {"jours_accordes": {"entite": "absence", "mesure": "somme", "champ": "jours", "par": "nature", "si": {"etat": "accordee"}}, "solde_minimal": {"entite": "personne", "mesure": "min", "champ": "solde_j"}}, "exemples": {"personne": {"matricule": "M1", "nom": "Lin", "solde_j": 12.0}, "absence": {"ref": "A1", "personne": "M1", "jours": 3.0, "nature": "conge"}}}
ENTREPOT = {"entites": {"emplacement": E("code", {"designation": t, "unites": e, "valeur": n}), "prelevement": E("ref", {"emplacement": {**t, "vers": "emplacement"}, "unites": {"type": "entier", "min": 1}}, ["demandee", "servie", "annulee"], [("demandee", "servie", P("emplacement", "unites", "unites", -1)), ("demandee", "annulee", None)])},
            "indicateurs": {"unites_en_stock": {"entite": "emplacement", "mesure": "somme", "champ": "unites"}, "sorties_servies": {"entite": "prelevement", "mesure": "nombre", "si": {"etat": "servie"}}}, "exemples": {"emplacement": {"code": "R12", "designation": "palette", "unites": 40, "valeur": 9.5}, "prelevement": {"ref": "L1", "emplacement": "R12", "unites": 6}}}
VERS_ENTREPOT = {"article": {"nom": "emplacement", "champs": {"sku": "code", "libelle": "designation", "quantite": "unites", "prix": "valeur"}}, "sortie": {"nom": "prelevement", "champs": {"article": "emplacement", "quantite": "unites"}}}
MESSAGES = {"entites": {"contact": E("id", {"nom": t, "accepte": {"type": "texte", "valeurs": ["oui", "non"]}}), "message": E("ref", {"contact": {**t, "vers": "contact"}, "objet": t, "corps": t}, ["brouillon", "relu", "approuve", "abandonne"], [("brouillon", "relu", None), ("relu", "approuve", None), ("relu", "brouillon", None), ("brouillon", "abandonne", None)])},
            "indicateurs": {"prets": {"entite": "message", "mesure": "nombre", "si": {"etat": "approuve"}}, "par_accord": {"entite": "contact", "mesure": "nombre", "par": "accepte"}}, "exemples": {"contact": {"id": "K1", "nom": "Brio", "accepte": "oui"}, "message": {"ref": "M1", "contact": "K1", "objet": "rappel", "corps": "Votre rendez-vous approche."}}}
AGENTS = {"entites": {"competence": E("nom", {"version": t, "essais_reussis": {"type": "entier", "min": 1}}), "agent": E("ref", {"competence": {**t, "vers": "competence"}, "autonomie": {"type": "texte", "valeurs": ["lecture", "proposition"]}, "budget_appels": {"type": "entier", "min": 0, "max": 1000}}, ["declare", "eprouve", "suspendu"], [("declare", "eprouve", None), ("eprouve", "suspendu", None), ("suspendu", "eprouve", None)])},
          "indicateurs": {"eprouves": {"entite": "agent", "mesure": "nombre", "si": {"etat": "eprouve"}}, "par_autonomie": {"entite": "agent", "mesure": "nombre", "par": "autonomie"}, "appels_prevus": {"entite": "agent", "mesure": "somme", "champ": "budget_appels"}}, "exemples": {"competence": {"nom": "lire-csv", "version": "1.0", "essais_reussis": 4}, "agent": {"ref": "AG1", "competence": "lire-csv", "autonomie": "lecture", "budget_appels": 50}}}
MAINT_1 = {"entites": {"equipement": E("ref", {"nom": t, "heures": n}), "intervention": E("ref", {"equipement": {**t, "vers": "equipement"}, "duree_h": {"type": "nombre", "min": 0.1}}, ["prevue", "faite"], [("prevue", "faite", None)])},
           "indicateurs": {"heures_d_intervention": {"entite": "intervention", "mesure": "somme", "champ": "duree_h", "si": {"etat": "faite"}}}, "exemples": {"equipement": {"ref": "PRESSE-03", "nom": "presse", "heures": 1200.0}, "intervention": {"ref": "I1", "equipement": "PRESSE-03", "duree_h": 2.0}}}
MAINT_2 = {"entites": {"equipement": E("ref", {"nom": t, "heures": n, "criticite": {"type": "texte", "valeurs": ["haute", "normale"], "defaut": "normale"}}), "intervention": E("ref", {"equipement": {**t, "vers": "equipement"}, "duree_h": {"type": "nombre", "min": 0.1}, "piece": {"type": "texte", "requis": False}}, ["prevue", "faite", "reportee"], [("prevue", "faite", None), ("prevue", "reportee", None), ("reportee", "faite", None)])},
           "indicateurs": {**MAINT_1["indicateurs"], "par_criticite": {"entite": "equipement", "mesure": "nombre", "par": "criticite"}}, "exemples": {"equipement": {"ref": "PRESSE-03", "nom": "presse", "heures": 1200.0, "criticite": "haute"}, "intervention": {"ref": "I1", "equipement": "PRESSE-03", "duree_h": 2.0}}}


def usage(m: dict, commandes: list[dict], refus: list, indicateurs: dict) -> list[dict]:
    """Essai d'usage écrit à la main, indépendant des cas tirés du modèle."""
    base = [{"op": "creer", "entite": k, "donnees": v} for k, v in m["exemples"].items()] + commandes
    return [{"nom": "usage-refus", "expression": f"appliquer(initial(), {base!r})['refus']", "attendu": refus}, {"nom": "usage-indicateurs", "expression": f"(lambda i: {{k: i[k] for k in {sorted(indicateurs)!r}}})(indicateurs(appliquer(initial(), {base!r})['etat']))", "attendu": indicateurs}]


def passer(entite, cle, vers) -> dict:
    return {"op": "passer", "entite": entite, "cle": cle, "vers": vers}


REPARATION = {"source": "def reste_a_payer(total, acompte):\n    if acompte >= total:\n        return 0\n    return total + acompte\n", "fonction": "reste_a_payer",
              "cas": [{"nom": "partiel", "expression": "reste_a_payer(100, 30)", "attendu": 70}, {"nom": "solde", "expression": "reste_a_payer(100, 100)", "attendu": 0}, {"nom": "rien-verse", "expression": "reste_a_payer(80, 0)", "attendu": 80}]}
FOURNIE = {"source": "def moyenne(valeurs):\n    return sum(valeurs) / len(valeurs)\n", "fonction": "moyenne", "cas": [{"nom": "trois", "expression": "moyenne([1, 2, 6])", "attendu": 3.0}, {"nom": "vide", "expression": "moyenne([])", "attendu": None}, {"nom": "une", "expression": "moyenne([4])", "attendu": 4.0}],
           "proposition": "def moyenne(valeurs):\n    if not valeurs:\n        return None\n    return sum(valeurs) / len(valeurs)\n"}
# famille → [(outil, voie attendue, modèle, disponibles, essais d'usage)]. Une voie attendue est une prévision à vérifier, jamais une consigne donnée à P1.
FAMILLES = {
    "gestion": [("crm", "CONSTRUIRE", CRM, [], usage(CRM, [passer("opportunite", "O1", "proposee"), passer("opportunite", "O1", "gagnee"), passer("opportunite", "O1", "ouverte")], [[4, "PASSAGE_INTERDIT:gagnee->ouverte"]], {"gagne": 420, "clients": {"professionnel": 1}})),
                ("projet", "CONSTRUIRE", PROJET, ["crm"], usage(PROJET, [passer("tache", "T1", "en-cours"), passer("tache", "T1", "faite")], [], {"heures_faites": 8, "taches_par_personne": {"lin": 1}})), ("erp", "COMPOSER", ERP, ["crm", "stock"], usage(ERP, [passer("sortie", "B1", "servie")], [], {"unites_en_stock": 7, "gagne": 0}))],
    "commerce": [("boutique", "CONSTRUIRE", BOUTIQUE, ["crm"], usage(BOUTIQUE, [{"op": "creer", "entite": "panier", "donnees": {"ref": "K2", "produit": "TASSE", "unites": 18, "total": 160.0}}, passer("panier", "K1", "confirme"), passer("panier", "K2", "confirme"), passer("panier", "K1", "expedie")], [[4, "EFFET_REFUSE:produit.stock:BORNES"]], {"ventes": 27.0, "panier_moyen": 93.5}))],
    "finance": [("budget", "CONSTRUIRE", FINANCE, [], usage(FINANCE, [passer("depense", "D1", "engagee")], [], {"reste": 650.0, "engage_par_poste": {"voyages": 250.0}}))],
    "rh": [("absences", "CONSTRUIRE", RH, [], usage(RH, [{"op": "creer", "entite": "absence", "donnees": {"ref": "A2", "personne": "M1", "jours": 11.0, "nature": "formation"}}, passer("absence", "A1", "accordee"), passer("absence", "A2", "accordee")], [[4, "EFFET_REFUSE:personne.solde_j:BORNES"]], {"jours_accordes": {"conge": 3.0}, "solde_minimal": 9.0}))],
    "logistique": [("stock", "CONSTRUIRE", STOCK, [], usage(STOCK, [passer("sortie", "B1", "servie")], [], {"unites_en_stock": 7, "sorties_servies": 1})), ("entrepot", "ADAPTER", ENTREPOT, ["stock"], usage(ENTREPOT, [passer("prelevement", "L1", "servie")], [], {"unites_en_stock": 34, "sorties_servies": 1}))],
    "communication": [("messages", "CONSTRUIRE", MESSAGES, [], usage(MESSAGES, [passer("message", "M1", "approuve"), passer("message", "M1", "relu"), passer("message", "M1", "approuve")], [[2, "PASSAGE_INTERDIT:brouillon->approuve"]], {"prets": 1})), ("envoi", "IMPOSSIBLE", {**MESSAGES, "effets_reels": ["envoyer un message"]}, [], [])],
    "ia": [("agents", "CONSTRUIRE", AGENTS, [], usage(AGENTS, [passer("agent", "AG1", "eprouve"), {"op": "modifier", "entite": "agent", "cle": "AG1", "donnees": {"autonomie": "decision"}}], [[3, "autonomie:VALEUR"]], {"eprouves": 1, "appels_prevus": 50}))],
    "maintenance": [("maintenance-1", "CONSTRUIRE", MAINT_1, [], usage(MAINT_1, [passer("intervention", "I1", "faite")], [], {"heures_d_intervention": 2.0})), ("maintenance-2", "EVOLUER", MAINT_2, ["maintenance-1"], usage(MAINT_2, [passer("intervention", "I1", "reportee"), passer("intervention", "I1", "faite")], [], {"heures_d_intervention": 2.0, "par_criticite": {"haute": 1}})),
                    ("maintenance-bis", "REUTILISER", MAINT_1, ["maintenance-1"], usage(MAINT_1, [passer("intervention", "I1", "faite")], [], {"heures_d_intervention": 2.0}))]}
# familles servies par d'autres classes de besoins, déjà acquises
AUTRES = {"developpement": ["REPARER découverte", "REPARER fournie"], "analyse": ["ADAPTER_DONNEES"], "automatisation": ["PLANIFIER", "WORKFLOW"]}
