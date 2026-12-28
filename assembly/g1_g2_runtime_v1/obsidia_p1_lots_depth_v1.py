"""Comparaison profonde d'une ancienne version conservée avec son successeur P1 : signatures, corps, contrats, dépendances, tests.

Un nom identique ne prouve pas l'équivalence : le verdict se lit ici fonction par fonction, puis au niveau du module.
"""
from __future__ import annotations

import ast
import hashlib
import re

GENRES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
CODE = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+(?::.*)?$")


def _sans_doc(n: ast.AST) -> ast.AST:
    for x in ast.walk(n):
        if isinstance(x, (*GENRES, ast.Module)) and x.body and isinstance(x.body[0], ast.Expr) and isinstance(x.body[0].value, ast.Constant) and isinstance(x.body[0].value.value, str):
            x.body = x.body[1:] or [ast.Pass()]
    return n


def _signature(f) -> dict:
    a = f.args
    rangs = [x.arg for x in a.posonlyargs + a.args]
    return {"positionnels": rangs, "obligatoires": rangs[:len(rangs) - len(a.defaults)], "nommes": [x.arg for x in a.kwonlyargs],
            "nommes_obligatoires": [x.arg for x, d in zip(a.kwonlyargs, a.kw_defaults) if d is None], "libre": bool(a.vararg or a.kwarg)}


def _compatible(a: dict, b: dict) -> bool:
    """Tout appel valide sur l'ancienne signature reste valide sur la nouvelle."""
    return (b["positionnels"][:len(a["positionnels"])] == a["positionnels"] and set(b["obligatoires"]) <= set(a["obligatoires"])
            and set(a["nommes"]) <= set(b["nommes"]) | set(b["positionnels"]) and set(b["nommes_obligatoires"]) <= set(a["nommes_obligatoires"]))


def lire(source: bytes) -> dict:
    t = _sans_doc(ast.parse(source.decode("utf-8-sig")))
    unites = {}
    for n in t.body:
        if isinstance(n, GENRES):
            unites[n.name] = n
            if isinstance(n, ast.ClassDef):
                unites.update({f"{n.name}.{x.name}": x for x in n.body if isinstance(x, GENRES)})
    fonctions = {k: {"corps": hashlib.sha256(ast.dump(n).encode()).hexdigest(), "signature": _signature(n) if not isinstance(n, ast.ClassDef) else None,
                     "assertions": [ast.dump(x.test) for x in ast.walk(n) if isinstance(x, ast.Assert)]} for k, n in unites.items()}
    tous = list(ast.walk(t))
    return {"ast": hashlib.sha256(ast.dump(t).encode()).hexdigest(), "fonctions": fonctions,
            "imports": sorted({x.name for n in tous if isinstance(n, ast.Import) for x in n.names} | {n.module for n in tous if isinstance(n, ast.ImportFrom) and n.module}),
            "codes": sorted({n.value for n in tous if isinstance(n, ast.Constant) and isinstance(n.value, str) and CODE.match(n.value)}),
            "constantes": {c.id: ast.dump(n.value) for n in t.body if isinstance(n, ast.Assign) for c in n.targets if isinstance(c, ast.Name)}}


def comparer(ancien: bytes, nouveau: bytes) -> dict:
    a, b = lire(ancien), lire(nouveau)
    if a["ast"] == b["ast"]:
        return {"verdict": "EQUIVALENT_SYNTAXIQUE", "identiques": len(a["fonctions"]), "corps_modifies": [], "signatures_incompatibles": [], "absentes": [], "codes_retires": [], "imports_retires": [], "constantes_modifiees": [], "assertions_retirees": {}}
    fa, fb = a["fonctions"], b["fonctions"]
    communs = [k for k in fa if k in fb]
    modifies = [k for k in communs if fa[k]["corps"] != fb[k]["corps"]]
    r = {"identiques": len(communs) - len(modifies), "corps_modifies": modifies, "absentes": sorted(set(fa) - set(fb)), "ajoutees": sorted(set(fb) - set(fa)),
         "signatures_incompatibles": [k for k in communs if fa[k]["signature"] and fb[k]["signature"] and not _compatible(fa[k]["signature"], fb[k]["signature"])],
         "codes_retires": sorted(set(a["codes"]) - set(b["codes"])), "imports_retires": sorted(set(a["imports"]) - set(b["imports"])),
         "constantes_modifiees": sorted(k for k, v in a["constantes"].items() if b["constantes"].get(k) != v),
         "assertions_retirees": {k: n for k in modifies if (n := len([x for x in fa[k]["assertions"] if x not in fb[k]["assertions"]]))}}
    inchange = not (modifies or r["absentes"] or r["constantes_modifiees"] or r["imports_retires"])
    ecart = r["absentes"] or r["signatures_incompatibles"] or r["codes_retires"] or r["constantes_modifiees"] or r["assertions_retirees"]
    r["verdict"] = "INCLUS_A_L_IDENTIQUE" if inchange else "DIVERGENCE_A_QUALIFIER" if ecart else "CORPS_MODIFIES_CONTRAT_CONSERVE"
    return r
