"""Relais d'observation d'une session Claude Code lancée depuis Obsidia.

Lit l'événement sur l'entrée standard et l'ajoute au journal de la session. N'autorise et ne refuse rien :
aucune sortie, code 0, donc le comportement de Claude Code est inchangé.
"""
import json
import sys
import time

try:
    event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    tool_input = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    keep = {k: event.get(k) for k in ("hook_event_name", "session_id", "tool_name", "tool_use_id", "notification_type",
                                      "message", "agent_id", "agent_type", "source", "reason") if event.get(k)}
    keep["at"] = time.time()
    keep["subject"] = str(tool_input.get("file_path") or tool_input.get("command") or tool_input.get("description") or "")[:300]
    with open(sys.argv[1], "a", encoding="utf-8") as fh:
        fh.write(json.dumps(keep, ensure_ascii=False) + "\n")
except Exception:
    pass
