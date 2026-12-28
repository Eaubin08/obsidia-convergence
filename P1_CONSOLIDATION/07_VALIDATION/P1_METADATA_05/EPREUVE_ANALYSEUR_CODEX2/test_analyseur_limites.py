"""Analyseur Codex 2 : le correctif lambda n'ouvre rien d'autre. Altérations refusées, rien n'est exécuté, code invalide refusé, résultats identiques hors lambda."""
import ast
import copy

import pytest
from obsidia_codex2 import python_language as PY

LAMBDA = "f(1, lambda d, *e, k=2: d + k)"


def analyser(x, **k):
    return PY.analyze_python_source(x, source_ref="x", **{"include_identifiers": True, "include_literals": True, **k})


def test_aucune_arete_de_lambda_alteree_n_est_acceptee():
    """Chaque relation de l'arbre est altérée tour à tour : refus, ou reconstruction identique ; jamais un autre programme."""
    a, attendu = analyser(LAMBDA), ast.dump(ast.parse(LAMBDA))
    acceptees = []
    for i, r in enumerate(a["relations"]):
        for champ, v in (("field_index", 9), ("field_name", "body"), ("field", "body")):
            if champ not in r or r[champ] == v:
                continue
            b = copy.deepcopy(a)
            b["relations"][i][champ] = v
            try:
                x = PY.reconstruct_python_from_ast_records(b)
            except PY.PythonAnalysisError:
                continue
            if ast.dump(ast.parse(x["rendered_source"])) != attendu:
                acceptees.append((i, champ))
    assert a["relations"] and acceptees == []


def test_analyser_n_execute_rien(tmp_path):
    t = tmp_path / "temoin"
    s = f"open({str(t)!r}, 'w').write('x')\nf(lambda: open({str(t)!r}, 'w'))\n"
    PY.reconstruct_python_from_ast_records(analyser(s))
    assert not t.exists()


@pytest.mark.parametrize("faux", ["f(lambda d d: d)", "lambda", "f(lambda: )", "f(1,, 2)", "def f(:\n    pass"])
def test_code_invalide_toujours_refuse(faux):
    with pytest.raises((PY.PythonAnalysisError, SyntaxError)):
        analyser(faux)


def test_sans_les_noms_ni_valeurs_la_reconstruction_reste_refusee():
    with pytest.raises(PY.PythonAnalysisError):
        PY.reconstruct_python_from_ast_records(analyser(LAMBDA, include_identifiers=False, include_literals=False))


@pytest.mark.parametrize("source", ["f(lambda d: (lambda e: e)(d))", "f(*[lambda: 1], **{'k': lambda a, /, b, *, c: a})", "@g(lambda x: x)\ndef h(y=lambda: 0):\n    return y", "class A(B, metaclass=lambda *a: 1):\n    pass", "x = [lambda i=i: i for i in r if (lambda: i)()]"])
def test_formes_imbriquees(source):
    r = PY.reconstruct_python_from_ast_records(analyser(source))
    assert ast.dump(ast.parse(r["rendered_source"])) == ast.dump(ast.parse(source))
