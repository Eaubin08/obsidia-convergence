"""P1-QUALIFICATION-02, lot 5 : le programme reproduit, sur un domaine FINI, les tables calculées par Lean. Ce n'est pas un raffinement démontré."""
import ast
import re
from pathlib import Path

from obsidia_p1_service_store_v1 import Espace, Magasin, Refus, canon, sha

SORTIE = Path(__file__).resolve().parents[4] / "P1_CONSOLIDATION/07_VALIDATION/P1_QUALIFICATION_02/PREUVES/LEAN_SORTIE_Q02.txt"


def _tables():
    t = SORTIE.read_text(encoding="utf-8")
    t = t[t.index("[(["):]
    i = t.index("[(0,")
    return ast.literal_eval(t[:i].strip()), ast.literal_eval(t[i:].strip())


def test_les_places_de_session_suivent_le_modele(tmp_path):
    m = Magasin(tmp_path / "s.db")
    sessions, _ = _tables()
    assert len(sessions) == 243
    for k, (durees, attendu) in enumerate(sessions):
        e, obtenu = Espace(m, f"org{k}", "essai", None), []
        for i, d in enumerate(durees):
            try:
                e.occuper_session(f"s{i}", i + d, i, 2)
                obtenu.append(1)
            except Refus:
                obtenu.append(0)
        assert obtenu == attendu, durees


def test_la_marque_suit_le_modele(tmp_path):
    from datetime import datetime, timezone
    _, cas = _tables()
    assert len(cas) == 64
    for k, (longueur, n, h, attendu) in enumerate(cas):
        chemin = tmp_path / f"m{k}" / "s.db"
        m = Magasin(chemin)
        e = Espace(m, "org", "essai", lambda: datetime(2026, 12, 29, tzinfo=timezone.utc))
        hs = [e.journaliser({"action": str(i)}) for i in range(longueur)]
        # empreintes réelles à la place des nombres du modèle : 10, 11, 12 = les trois positions ; 13 = une empreinte étrangère
        plein = Espace(Magasin(tmp_path / f"p{k}" / "s.db"), "org", "essai", e._h)
        ref = [plein.journaliser({"action": str(i)}) for i in range(3)]
        assert hs == ref[:longueur]
        m.marquer()
        m._marque().write_text(canon({"emplacement": sha(str(chemin.resolve())), "reperes": {"org": [n + 1, ref[h - 10] if h < 13 else "0" * 64]}}), encoding="utf-8")
        assert int(Magasin(chemin).meta("restauration") is not None) == attendu, (longueur, n, h)
