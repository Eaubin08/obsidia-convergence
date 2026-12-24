"""Un reçu modifié après coup ne passe plus pour une preuve."""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from p1_governance_console.registry.store import ConsoleRegistry  # noqa: E402


def test_empreinte(tmp_path):
    db = tmp_path / "r.db"
    reg = ConsoleRegistry(db_path=db)
    op = reg.record_operation(kind="GOVERNED_EXECUTION", actor_id="essai", status="HOLD", intent="Essai accentué é", payload={"operation": "X"}, result={"status": "HOLD"})
    op_id = op["op_id"] if isinstance(op, dict) else op
    assert reg.verifier_empreinte(op_id)["valide"] is True
    with sqlite3.connect(db) as c:
        c.execute("DROP TRIGGER IF EXISTS operations_ledger_no_update")
        c.execute("UPDATE operations_ledger SET status='ALLOW' WHERE op_id=?", (op_id,))
    assert reg.verifier_empreinte(op_id)["valide"] is False
    assert reg.verifier_empreinte("OP-INCONNU")["valide"] is False
