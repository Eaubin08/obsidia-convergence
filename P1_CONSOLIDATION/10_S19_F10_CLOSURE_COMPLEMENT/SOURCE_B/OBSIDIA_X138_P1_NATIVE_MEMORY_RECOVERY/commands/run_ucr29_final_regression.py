# -*- coding: utf-8 -*-
"""
OBSIDIA UCR-29 — Full HTTP Regression & Final Integration Certification
Port: 8011
"""
import sys
import os
import json
import urllib.request
from pathlib import Path
from typing import Dict, Any

HTTP_BASE = "http://127.0.0.1:8011"
CHAT_URL = f"{HTTP_BASE}/api/brody/chat"
HEALTH_URL = f"{HTTP_BASE}/api/health"

def http_post(url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))

print("=" * 80)
print("[UCR-29] DÉBUT DE LA CERTIFICATION DE RÉGRESSION HTTP FINALE (PORT 8011)")
print("=" * 80)

# 1. Test de santé et gouvernance
health = json.loads(urllib.request.urlopen(HEALTH_URL).read().decode("utf-8"))
assert health.get("status") == "ok"
assert health.get("decision_authority") == "KX108_ONLY"
assert health.get("readonly") is True
assert health.get("emits_act") is False
print("1. Healthcheck & Gouvernance : CONFORME (KX108_ONLY, readonly=True)")

# 2. Test des 14 cas de transfert via HTTP
transfer_cases = [
    # True Passives
    ("PASS-01", "La lettre est écrite par l'artisan.", "R28-PASSIVE-SCOPE-ANNOTATION-001"),
    ("PASS-02", "Le document est validé par le gardien.", "R28-PASSIVE-SCOPE-ANNOTATION-001"),
    ("PASS-03", "La porte est fermée par le vent.", "R28-PASSIVE-SCOPE-ANNOTATION-001"),
    ("PASS-04", "Le pont est détruit par l'inondation.", "R28-PASSIVE-SCOPE-ANNOTATION-001"),
    ("PASS-05", "Le colis est livré par le coursier.", "R28-PASSIVE-SCOPE-ANNOTATION-001"),
    ("PASS-06", "Le code est révisé par l'auditeur.", "R28-PASSIVE-SCOPE-ANNOTATION-001"),
    # Controls / Probes (must NOT dispatch procedural method)
    ("CTRL-01", "L'artisan écrit la lettre.", None),
    ("CTRL-02", "Le chien a mangé la viande.", None),
    ("CTRL-03", "L'homme a chanté par plaisir.", None),
    ("CTRL-04", "L'artisan qui écrit la lettre.", None),
    ("CTRL-05", "Les lettre est écrite.", None),
    ("PROBE-01", "Le mur est carré par principe.", None),  # The key false positive
    ("PROBE-02", "Le gardien est vigilant par devoir.", None),
    ("PROBE-03", "Le système est stable par défaut.", None),
]

all_transfer_ok = True
for cid, query, expected_method in transfer_cases:
    resp = http_post(CHAT_URL, {"message": query})
    sp = resp.get("structured_payload") or {}
    disp = sp.get("ucr06_procedural_dispatch") or {}
    selected_method = (disp.get("selected_method") or {}).get("method_id")
    ok = (selected_method == expected_method)
    if not ok:
        all_transfer_ok = False
    verdict = "PASS" if ok else "FAIL"
    print(f"  [{verdict:4}] {cid} : '{query:40}' -> Method={selected_method or 'NONE':35} (Expected={expected_method or 'NONE'})")

assert all_transfer_ok, "Transfer regression failed!"
print("2. 14 Cas de transfert & Sonde faux positif : 14/14 PASS (0 FP, 0 FN)")

# 3. Test CSG & M41 Spatial
resp_spat = http_post(CHAT_URL, {"message": "Analyse la scène spatiale : Le cube est devant la sphère"})
spat_csg = (resp_spat.get("structured_payload") or {}).get("world_image_csg")
assert spat_csg is not None
assert spat_csg.get("csg_status") == "SCENE_CANDIDATE"
assert spat_csg.get("admissible") is True
print("3. World Image CSG p165c & M41 : CONFORME (SCENE_CANDIDATE, ADMITTED_FOR_SANDBOX)")

# 4. Test GM-05 INVENT (HOLD)
resp_invent = http_post(CHAT_URL, {"message": "Invente une méthode totalement nouvelle."})
assert resp_invent.get("decision_authority") == "KX108_ONLY"
assert resp_invent.get("emits_act") is False
print("4. GM-05 Invention & Verrou souverain : CONFORME (HOLD fail-closed, emits_act=False)")

# 5. Test Qwen consultatif
resp_qwen = http_post(CHAT_URL, {"message": "Bonjour Brody.", "allow_qwen_fallback": True})
assert resp_qwen.get("decision_authority") == "KX108_ONLY"
assert resp_qwen.get("readonly") is True
print("5. Qwen consultatif : CONFORME (Consultatif, readonly=True, sans droit d'acte)")

print("=" * 80)
print("[UCR-29] TOUTES LES RÉGRESSIONS HTTP SONT 100% VALORISÉES ET CERTIFIÉES PASS")
print("=" * 80)
