"""Compile source-bound expectations before importing the producer."""
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
X36 = ROOT / "x36-isolated"
OBJECT = {"fr": "la porte", "en": "the door"}
COPULA = {"fr": {"est", "sont"}, "en": {"is", "are"}}
ABSENT = {
    "vocabulary": "sense inventory and admissible contextual senses",
    "grammar_correction": "explicit error, repair and acceptable variants",
    "idioms": "idiomatic senses and literal contrast annotations",
    "discourse_context": "preceding discourse and discourse links",
    "native_generation": "realization alternatives and acceptance criteria",
}
INCOMPLETE = {
    "morphology": "complete lexical readings, inflection and provenance",
    "noun_groups": "recursive nominal attachments in all positions",
    "objects_recipients": "recipient and indirect-object constructions",
    "grammatical_ambiguity": "independently enumerated acceptable analyses",
    "pronouns_coreference": "admissible antecedents and discourse identities",
}
STATUS = ("PASS", "PARTIAL", "FAIL", "HOLD")


def read_rows(folder):
    for path in sorted(folder.glob("*.jsonl")):
        with path.open(encoding="utf8") as stream:
            yield from map(json.loads, stream)


def write_csv(name, fields, rows):
    with (HERE / name).open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def compile_case(row):
    family, lang, text = (row[k] for k in ("family", "language", "text"))
    features = row["oracle"].get("features", [])
    gold = set()
    conflicts = []
    for i, feat in enumerate(features):
        if feat["complement"] == "PREDICATIVE" and feat["head_text"].casefold() in COPULA[lang]:
            if feat["aspect"] != "SIMPLE":
                conflicts.append([i, feat["head_span"], feat["aspect"], "SIMPLE"])
    if family == "objects_recipients" and features and all(
        f["voice"] == "ACTIVE" and f["complement"] == "OBJECT" for f in features
    ):
        # This generated construction has a direct object and licenses no recipient.
        # The end of the next subject is never searched for the current object.
        for i, feat in enumerate(features):
            head = tuple(feat["head_span"])
            end = features[i + 1]["subject_span"][0] if i + 1 < len(features) else len(text)
            matches = list(re.finditer(r"\b" + OBJECT[lang] + r"\b", text[head[1]:end], re.I))
            if len(matches) != 1:
                return "HOLD", [], conflicts
            match = matches[0]
            gold.add(("DIRECT_OBJECT", *head, head[1]+match.start(), head[1]+match.end()))
        return "MONOTRANSITIVE_OBJECT_ROLES", sorted(gold), conflicts
    if family in {"noun_groups", "morphology"} and features:
        for feat in features:
            if feat["noun_kind"] != "NP":
                continue
            a, b = feat["subject_span"]
            spans = [(a+m.start(), a+m.end()) for m in re.finditer(r"[^\W\d_]+", text[a:b])]
            if len(spans) < 2:
                continue
            if family == "noun_groups":
                gold.add(("SUBJECT_NP_HEAD", a, b, *spans[-1]))
                gold.add(("DETERMINER", *spans[0], *spans[-1]))
                gold.update(("ADJECTIVE", *s, *spans[-1]) for s in spans[1:-1])
            else:
                gold.add(("NOUN_NUMBER", *spans[-1], feat["number"]))
        if gold:
            return ("FLAT_SUBJECT_NP" if family == "noun_groups" else "NOMINAL_NUMBER_READING"), sorted(gold), conflicts
    return "HOLD", [], conflicts


def compile_ledgers():
    compiled = {}
    consistency = []
    for split, folder in [
        ("X36", X36 / "generated/x36"),
        ("TRAIN", HERE / "generated/train"),
        ("VALIDATION", HERE / "generated/validation"),
        ("FINAL", HERE / "generated/x37"),
    ]:
        for row in read_rows(folder):
            scope, gold, conflicts = compile_case(row)
            compiled[row["id"]] = {"scope": scope, "gold": gold, "conflicts": conflicts}
            for index, (a, b), requested, realized in conflicts:
                consistency.append([split,row["id"],row["family"],row["language"],row["series"],
                                    index,a,b,row["text"][a:b],requested,realized])
    (HERE / "oracle_reference.json").write_text(json.dumps(compiled, ensure_ascii=False, sort_keys=True), encoding="utf8")
    write_csv("generator_consistency_report.csv",
              ["split","id","family","language","series","clause_index","start","stop","finite_form",
               "requested_aspect","realized_aspect"], consistency)


def audit(compiled):
    x36 = {r["id"]: r for r in read_rows(X36 / "generated/x36")}
    audit_rows = []
    held = Counter()
    classification = Counter()
    for result in read_rows(X36 / "x36-combined"):
        if result["final"] != "HOLD":
            continue
        row = x36[result["id"]]
        family, lang, series = (row[k] for k in ("family","language","series"))
        ref = compiled[row["id"]]
        tree = row["tree"]
        cross = family.startswith("cross_depth_")
        cause = "ORACLE_ABSENT" if family in ABSENT else "ORACLE_INCOMPLETE"
        missing = ABSENT.get(family) or INCOMPLETE.get(family) or "complete composition scope and interaction alternatives"
        capabilities = {
            "noun_groups": "source-bound NP projection",
            "morphology": "candidate token readings",
            "objects_recipients": "typed object dependencies",
            "pronouns_coreference": "restricted relative reference probes",
        }
        native = capabilities.get(family, "local crossed roles and clauses" if cross else "not established by this trial")
        depth = tree.get("composition_depth", 1 if tree["type"] == "SIMPLE" else len(tree.get("clauses", ())) or "")
        mechanisms = tree.get("active_mechanisms") or [family,tree["type"],tree.get("voice",""),tree.get("complement","")]
        audit_rows.append([row["id"],family,lang,series,depth,"|".join(mechanisms),
                           missing,ref["scope"],native,cause,
                           "GENERATOR_INCONSISTENT" if ref["conflicts"] else "",
                           "SOURCE_INSUFFICIENT" if family in {"discourse_context","pronouns_coreference"} else "",
                           "alternative set unproven" if family == "grammatical_ambiguity" else ""])
        held[family] += 1
        classification[cause] += 1
    assert len(audit_rows) == 7800 and len({r[0] for r in audit_rows}) == 7800
    write_csv("hold_7800_classification.csv",
              ["id","family","language","series","depth","mechanisms","missing_annotation",
               "proven_contract","native_capability","primary_cause","generator_cause","source_cause","ambiguity_evidence"],
              audit_rows)
    return held,classification


if __name__ == "__main__":
    compile_ledgers()
