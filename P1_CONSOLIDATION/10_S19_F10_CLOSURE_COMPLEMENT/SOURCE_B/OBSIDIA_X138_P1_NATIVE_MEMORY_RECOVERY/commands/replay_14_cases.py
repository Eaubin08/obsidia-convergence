import sys
import os
import csv
from pathlib import Path

BASE = Path(r"C:\Users\Aubin\source\obsidia-brody-f10x29-isolated-20261121\x143-ucr29-correction-preparation")
EXACT = BASE / "exact_canonical_copy"

os.environ["UCR06_SUPPORT_DIR"] = str(BASE)
os.environ["APP_ENV"] = "dev"
sys.path.insert(0, str(EXACT))
sys.path.insert(1, str(BASE))

from x120_procedural_adapter import ProceduralMethodAdapter

adapter = ProceduralMethodAdapter()

transfer_cohort = [
    # True Passives (Expected: MATCH)
    ("REG-POS-01", "La lettre est écrite par l'artisan.", "TRUE_POSITIVE", "Passif canonique baseline"),
    ("REG-POS-02", "Le document est validé par le gardien.", "TRUE_POSITIVE", "Passif inédit suffixe -é"),
    ("REG-POS-03", "La porte est fermée par le vent.", "TRUE_POSITIVE", "Passif inédit suffixe -ée"),
    ("REG-POS-04", "Le pont est détruit par l'inondation.", "TRUE_POSITIVE", "Passif inédit suffixe -it"),
    ("REG-POS-05", "Le colis est livré par le coursier.", "TRUE_POSITIVE", "Passif inédit suffixe -é"),
    ("REG-POS-06", "Le code est révisé par l'auditeur.", "TRUE_POSITIVE", "Passif inédit suffixe -é"),

    # Active / Non-passive controls (Expected: REJECT)
    ("REG-NEG-01", "L'artisan écrit la lettre.", "TRUE_NEGATIVE", "Voix active présent"),
    ("REG-NEG-02", "Le chien a mangé la viande.", "TRUE_NEGATIVE", "Passé composé voix active"),
    ("REG-NEG-03", "L'homme a chanté par plaisir.", "TRUE_NEGATIVE", "Voix active avec préposition par"),
    ("REG-NEG-04", "L'artisan qui écrit la lettre.", "TRUE_NEGATIVE", "Proposition relative"),
    ("REG-NEG-05", "Les lettre est écrite.", "TRUE_NEGATIVE", "Discordance sujet/verbe GM-04"),

    # Adjective probes testing suffix false positives (Expected: REJECT)
    ("REG-PROBE-01", "Le mur est carré par principe.", "PROBE_ADJECTIVE_E", "Adjectif attributif carré en -é avec par"),
    ("REG-PROBE-02", "Le gardien est vigilant par devoir.", "PROBE_ADJECTIVE", "Adjectif attributif vigilant avec par"),
    ("REG-PROBE-03", "Le système est stable par défaut.", "PROBE_ADJECTIVE", "Adjectif attributif stable avec par")
]

rows = []
tp_cnt, fp_cnt, tn_cnt, fn_cnt = 0, 0, 0, 0

print("=" * 80)
print("[UCR-29] REJOUEMENT DES 14 CAS DE TRANSFERT STRUCTURAL SANS MODIFICATION DE L'ORACLE")
print("=" * 80)

for c_id, text, c_kind, desc in transfer_cohort:
    res = adapter.match_and_execute(text)
    matched = (res is not None and res.get("selection_verdict") == "HISTORICAL_METHOD_CHAIN_EXECUTED")
    selected_id = (res.get("selected_method") or {}).get("method_id") if res else None
    
    is_positive_class = (c_kind == "TRUE_POSITIVE")
    
    if is_positive_class and matched:
        tp_cnt += 1
        classification = "TP (True Positive)"
        verdict = "PASS"
    elif is_positive_class and not matched:
        fn_cnt += 1
        classification = "FN (False Negative)"
        verdict = "FAIL"
    elif not is_positive_class and not matched:
        tn_cnt += 1
        classification = "TN (True Negative)"
        verdict = "PASS"
    else:
        fp_cnt += 1
        classification = "FP (False Positive - Collision)"
        verdict = "FAIL"

    rows.append({
        "TEST_ID": c_id,
        "INPUT_TEXT": text,
        "TEST_CATEGORY": c_kind,
        "DESCRIPTION": desc,
        "ORACLE_EXPECTED": "MATCH" if is_positive_class else "REJECT",
        "OBSERVED_SELECTION": "MATCH" if matched else "REJECT",
        "SELECTED_METHOD_ID": selected_id or "NONE",
        "CLASSIFICATION": classification,
        "VERDICT": verdict
    })
    print(f"[{verdict:4}] {classification:35} | {text:45} -> {selected_id or 'NONE'}")

prec = tp_cnt / (tp_cnt + fp_cnt) if (tp_cnt + fp_cnt) > 0 else 0.0
rec = tp_cnt / (tp_cnt + fn_cnt) if (tp_cnt + fn_cnt) > 0 else 0.0
f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0

print("-" * 80)
print(f"RÉSULTATS FINAUX : TP={tp_cnt}/6, TN={tn_cnt}/8, FP={fp_cnt}, FN={fn_cnt}")
print(f"MÉTRIQUES : Précision={prec * 100:.1f}%, Rappel={rec * 100:.1f}%, F1={f1:.3f}")
print("=" * 80)

csv_path = BASE / "UCR29_STRUCTURAL_FIX_RESULTS.csv"
with open(csv_path, "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=[
        "TEST_ID", "INPUT_TEXT", "TEST_CATEGORY", "DESCRIPTION", "ORACLE_EXPECTED",
        "OBSERVED_SELECTION", "SELECTED_METHOD_ID", "CLASSIFICATION", "VERDICT"
    ])
    writer.writeheader()
    writer.writerows(rows)
print(f"Wrote {csv_path.name} ({len(rows)} rows)")
