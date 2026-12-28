"""Exposition GObject, lue dans les OCTETS des typelibs (P1-METADATA-05) : aucun espace de noms importé, aucune bibliothèque native chargée.

Format : girepository-gthash/gitypelib-internal.h, en-tête public « GOBJ\\nMETADATA\\r\\n\\x1a », version majeure 4.
Répond à : que contient chaque espace, quelles bibliothèques natives son import chargerait, combien d'autres espaces il entraîne.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess

PAR_DEFAUT = ("GLib", "GModule", "GObject", "Gio")
GENRES = {1: "fonctions", 2: "rappels", 3: "structures", 4: "structures", 5: "énumérations", 6: "énumérations", 7: "objets", 8: "interfaces", 9: "constantes", 11: "structures"}
_LIRE = r'''
import base64, json, os, re
r = {}
for d in ("/usr/lib/girepository-1.0", "/usr/lib/x86_64-linux-gnu/girepository-1.0", "/usr/lib/aarch64-linux-gnu/girepository-1.0", "/usr/local/lib/girepository-1.0"):
    for f in (sorted(os.listdir(d)) if os.path.isdir(d) else []):
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*-[0-9.]+\.typelib", f):
            r[f[:-8]] = base64.b64encode(open(os.path.join(d, f), "rb").read()).decode()
print(json.dumps(r))
'''


def entete(b: bytes) -> dict:
    if b[:16] != b"GOBJ\nMETADATA\r\n\x1a":
        raise ValueError("TYPELIB_ENTETE_INCONNU")
    majeure = b[16]
    if majeure != 4:
        raise ValueError(f"TYPELIB_VERSION_NON_PRISE_EN_CHARGE:{majeure}")
    _, entrees, locales, annuaire, _, _, dependances, _, nom, version, partagees = struct.unpack_from("<HHHIIIIIIII", b, 18)

    def texte(o: int) -> str:
        return b[o:b.index(b"\0", o)].decode("utf-8") if o else ""
    taille = struct.unpack_from("<H", b, 60)[0]                                      # entry_blob_size, juste après c_prefix (56)
    genres: dict[str, int] = {}
    for i in range(locales):
        g = GENRES.get(struct.unpack_from("<H", b, annuaire + i * taille)[0], "autres")
        genres[g] = genres.get(g, 0) + 1
    return {"espace": texte(nom), "version": texte(version), "bibliotheques": [x for x in texte(partagees).split(",") if x], "dependances": [x for x in texte(dependances).split("|") if x], "entrees": locales, "genres": genres}


def relever() -> dict:
    import base64
    p = subprocess.run(["wsl.exe", "-e", "python3", "-c", _LIRE], capture_output=True, env={**os.environ, "WSL_UTF8": "1"})
    if p.returncode:
        return {"statut": "WSL_INDISPONIBLE"}
    t = {k: entete(base64.b64decode(v)) for k, v in json.loads(p.stdout).items()}

    def fermeture(k: str, vus: set) -> set:
        for d in t.get(k, {}).get("dependances", []):
            if d not in vus:
                vus.add(d)
                fermeture(d, vus)
        return vus
    out = []
    for k, x in sorted(t.items()):
        f = fermeture(k, set())
        libs = sorted({b for q in (k, *f) if q in t for b in t[q]["bibliotheques"]})
        out.append({**x, "par_defaut": x["espace"] in PAR_DEFAUT, "espaces_entraines": sorted(f), "bibliotheques_chargees_a_l_import": libs, "dependances_absentes": sorted(d for d in f if d not in t)})
    socle = {b for x in out if x["par_defaut"] for b in x["bibliotheques_chargees_a_l_import"]}
    for x in out:
        x["bibliotheques_de_plus_que_le_socle"] = sorted(set(x["bibliotheques_chargees_a_l_import"]) - socle)
    return {"schema": "P1_METADATA_05_GOBJECT_EXPOSURE_V1", "statut": "ENTETES_LUS", "methode": "octets des typelibs ; aucun import, aucune bibliothèque chargée", "espaces": out, "nombre": len({x["espace"] for x in out}), "versions": len(out),
            "liste_proposee": {"par_defaut": list(PAR_DEFAUT), "declares": [], "regle": "tout ajout est nommé par l'appelant, à chaque appel ; aucun élargissement automatique"}}


if __name__ == "__main__":
    r = relever()
    print(r["statut"], r.get("nombre"), r.get("versions"))
    for x in r.get("espaces", []):
        print(x["espace"], x["version"], x["entrees"], x["genres"], len(x["espaces_entraines"]), "+", len(x["bibliotheques_de_plus_que_le_socle"]), x["dependances_absentes"])
