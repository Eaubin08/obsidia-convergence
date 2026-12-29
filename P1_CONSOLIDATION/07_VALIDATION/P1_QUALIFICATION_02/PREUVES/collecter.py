"""Rassemble les résultats bruts d'un rejeu (XML de pytest et journaux d'une zone de travail) en preuves sans chemin personnel. Usage : collecter.py ZONE_DE_TRAVAIL."""
import glob, json, re, sys, xml.etree.ElementTree as ET
from pathlib import Path
S, P = Path(sys.argv[1]), Path(__file__).resolve().parent
propre = lambda t: re.sub(r"C:(\\\\|\\|/)+Users(\\\\|\\|/)+[^\\/\"']+", "<poste>", t)
def lire(noms):
    r = {}
    for n in noms:
        for t in ET.parse(S / "nr7" / f"{n}.xml").iter("testcase"):
            k = t.get("classname").replace("tests.integration.", "").replace("apps.p1_governance_console.tests.", "") + "::" + t.get("name")
            r[k] = "ECHEC" if t.find("failure") is not None or t.find("error") is not None else "IGNORE" if t.find("skipped") is not None else "REUSSI"
    return r
def ecrire(n, v):
    (P / n).write_text(propre(json.dumps(v, ensure_ascii=False, indent=1)) + "\n", encoding="utf-8", newline="\n")
principaux = [f"m{i:02}" for i in range(15)]
ecrire("ESSAIS.json", {"schema": "P1_QUALIFICATION_02_TESTS_V1", "principale": lire(principaux), "souverains": lire(["s00"]), "hors_serie": lire(["h00"]),
                       "relances": {"test_p1_functional02_end_to_end_v1::test_recu_de_finalite_perime_des_que_le_module_change": {"passages_de_la_tranche_en_serie": ["REUSSI", "ECHEC", "REUSSI"], "seul_trois_fois": ["REUSSI"] * 3, "cause": "NON IDENTIFIEE"}}})
ecrire("MEMOIRE.json", {"schema": "P1_QUALIFICATION_02_MEMORY_V1", "parts": [json.loads((S / "nr7" / f"{n}.json").read_text()) for n in principaux + ["s00", "h00"]]})
rouge = {}
for n, f in (("Q02.01_02_bac", "q2_rouge_bac.txt"), ("Q02.03_transport", "q2_rouge_transport.txt"), ("Q02.04_restauration", "q2_rouge_restauration.txt")):
    t = (S / f).read_text(encoding="utf-8", errors="replace")
    rouge[n] = {"bilan": [x for x in t.splitlines() if re.search(r"\d+ (passed|failed)", x)][-1:], "en_echec": [x.split("::", 1)[1] for x in t.splitlines() if x.startswith("FAILED")]}
rouge["reserves"] = ["Q02.04 : sur les trois échecs, un venait d'une erreur de l'essai (chemin), pas du programme", "Q02.01 : l'essai du temps processeur passait déjà avant la correction", "Q02.03 : deux des huit essais passaient avant (témoins positifs)"]
ecrire("AVANT_CORRECTION.json", rouge)
f = P / "INSTALLATION.json"
f.write_text(propre(f.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
