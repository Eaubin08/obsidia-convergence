"""L'analyseur Python de Codex 2 confond le champ `args` d'une lambda avec la liste `args` de l'appel qui la contient. Reconstruction exacte exigée ; altération toujours refusée."""
import ast

import pytest
from obsidia_codex2 import python_language as PY


def analyser(x):
    return PY.analyze_python_source(x, source_ref="x", include_identifiers=True, include_literals=True)


@pytest.mark.parametrize("source", ["f(lambda d: d)", "f(1, lambda: 0)", "f(g(lambda a, b=1: a), lambda *c: c)", "sorted(x, key=lambda d: d)", "y = lambda d: d", "f(1, g(2), [3, [4]])", "def h(a, *b, c=1):\n    return [a if c else b]"])
def test_reconstruction_exacte(source):
    r = PY.reconstruct_python_from_ast_records(analyser(source))
    assert ast.dump(ast.parse(r["rendered_source"])) == ast.dump(ast.parse(source))


def test_une_arete_alteree_reste_refusee():
    a = analyser("f(1, 2)")
    a["relations"][-1]["field_index"] = 7
    with pytest.raises(PY.PythonAnalysisError):
        PY.reconstruct_python_from_ast_records(a)
