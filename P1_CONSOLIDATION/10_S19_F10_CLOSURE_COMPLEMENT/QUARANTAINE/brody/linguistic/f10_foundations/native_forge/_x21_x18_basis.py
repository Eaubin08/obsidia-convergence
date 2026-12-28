"""Isolated X17 AST-first test forge. Gold relations come from the AST."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "evals" / "x18"
FAMILIES = ["vocabulary", "morphology", "conjugation", "agreement", "noun_groups",
            "subject_predicate", "objects_recipients", "prepositions_complements",
            "coordination_subordination", "active_passive", "negation_interrogation",
            "grammatical_ambiguity", "pronouns_coreference", "tense_aspect",
            "grammar_correction", "idioms", "discourse_context", "native_generation"]
HOLD = {"vocabulary", "morphology", "idioms", "discourse_context", "pronouns_coreference",
        "grammatical_ambiguity", "grammar_correction"}
ORACLE_AUDIT = {
    "vocabulary": {"contract": "source-bound lexical analyses for AST-selected content tokens", "status": "HOLD", "reason": "the current X17 scorer evaluates only subject/predicate spans; no lexical-row scorer is frozen yet"},
    "morphology": {"contract": "surface-to-lemma and morphological alternatives from AST slots", "status": "HOLD", "reason": "the X17 case oracle has no independent per-token feature annotations"},
    "conjugation": {"contract": "finite form, person/number, tense and aspect from the realized AST", "status": "DIAGNOSTIC", "reason": "AST features exist; current pass/fail scorer is relation-only"},
    "agreement": {"contract": "AST subject features compared with parser agreement diagnostics", "status": "DIAGNOSTIC", "reason": "agreement outputs exist but are not scored by the relation-only evaluator"},
    "noun_groups": {"contract": "full source-bound NP extent, head and determiner/modifier spans", "status": "DIAGNOSTIC", "reason": "X18 adds explicit structural tests; family-level span scorer remains to be added"},
    "subject_predicate": {"contract": "AST subject span to predicate-head span", "status": "SCORABLE", "reason": "independent spans are produced before parser invocation"},
    "objects_recipients": {"contract": "AST object/recipient role spans", "status": "DIAGNOSTIC", "reason": "case oracles carry only subject/predicate relation currently"},
    "prepositions_complements": {"contract": "source-bound PP span and governor", "status": "DIAGNOSTIC", "reason": "PP oracle fields are not scored in this X18 evaluator"},
    "coordination_subordination": {"contract": "independent clause-local subject/predicate pairs and overt connective", "status": "SCORABLE", "reason": "AST-derived clause relation pairs; semantic connective meaning remains unselected"},
    "active_passive": {"contract": "subject/patient/agent source spans and voice", "status": "SCORABLE_EN_PARTIAL_FR", "reason": "English parser exposes source-bound patient/agent; current French passives do not consistently expose equivalent role links"},
    "negation_interrogation": {"contract": "polarity and surface act from AST", "status": "DIAGNOSTIC", "reason": "features are annotated but not included in relation F1"},
    "grammatical_ambiguity": {"contract": "all admissible analyses preserved without forced selection", "status": "HOLD", "reason": "current generated predicatives do not form a validated ambiguity oracle"},
    "pronouns_coreference": {"contract": "overt pronoun syntax and unresolved reference candidates", "status": "HOLD", "reason": "the current AST creates pronoun subjects, not independently adjudicated antecedent sets"},
    "tense_aspect": {"contract": "AST tense/aspect compared with verbal-chain diagnostics", "status": "DIAGNOSTIC", "reason": "features exist but are not evaluated by relation-only scorer"},
    "grammar_correction": {"contract": "controlled mismatch to source-bound advisory proposal", "status": "HOLD", "reason": "this forge emits grammatical input and has no correction-mutation oracle"},
    "idioms": {"contract": "construction-specific idiomatic interpretation", "status": "HOLD", "reason": "no independently validated idiom inventory/oracle in the X17 source"},
    "discourse_context": {"contract": "cross-utterance context update and unresolved alternatives", "status": "HOLD", "reason": "single-sentence parser inputs do not provide discourse-state evidence"},
    "native_generation": {"contract": "native realization of AST-provided features", "status": "HOLD", "reason": "generation is a separate producer and not invoked by this parse-only forge"},
}

# Lexical choices are intentionally small and transparent. They are not claimed
# as a complete lexical oracle; the scored contract in this exam is source-bound
# clause/subjec/predicate projection only.
NPS = {
    "en": {"sg": [("the guard", "m"), ("the child", "x"), ("the door", "x")],
           "pl": [("the guards", "m"), ("the children", "x"), ("the doors", "x")]},
    "fr": {"sg": [("le chien", "m"), ("la porte", "f"), ("le livre", "m")],
           "pl": [("les chiens", "m"), ("les portes", "f"), ("les livres", "m")]}}
VERBS = {
    "en": {"walk": {"sg": ("walks", "walked", "walking", "walked"), "pl": ("walk", "walked", "walking", "walked")},
           "wait": {"sg": ("waits", "waited", "waiting", "waited"), "pl": ("wait", "waited", "waiting", "waited")},
           "open": {"sg": ("opens", "opened", "opening", "opened"), "pl": ("open", "opened", "opening", "opened")}},
    "fr": {"marcher": {"sg": ("marche", "a marché", "est en train de marcher", "a marché"), "pl": ("marchent", "ont marché", "sont en train de marcher", "ont marché")},
           "attendre": {"sg": ("attend", "a attendu", "est en train d'attendre", "a attendu"), "pl": ("attendent", "ont attendu", "sont en train d'attendre", "ont attendu")},
           "ouvrir": {"sg": ("ouvre", "a ouvert", "est en train d'ouvrir", "a ouvert"), "pl": ("ouvrent", "ont ouvert", "sont en train d'ouvrir", "ont ouvert")}}}
ASPECTS = ("SIMPLE", "PAST", "PROGRESSIVE", "PERFECT")


def clean(text: str) -> str:
    if "\ufffd" in text:
        raise ValueError("U+FFFD found")
    if re.search(r"(?<=\w)\?(?=\w)", text, flags=re.UNICODE):
        raise ValueError("replacement question mark inside a token")
    text = unicodedata.normalize("NFC", text)
    if text.encode("utf-8").decode("utf-8") != text:
        raise ValueError("UTF-8 roundtrip failed")
    return text


def _np(lang: str, num: str, shape: str, rng: random.Random,
        determiner: str = "DEFINITE") -> tuple[str, str, str]:
    if shape == "PRONOUN":
        choices = {"en": {"sg": [("he", "m"), ("she", "f"), ("it", "x")], "pl": [("they", "x")]},
                   "fr": {"sg": [("il", "m"), ("elle", "f")], "pl": [("ils", "m"), ("elles", "f")]}}
        text, gender = rng.choice(choices[lang][num])
    else:
        text, gender = rng.choice(NPS[lang][num])
        if determiner == "DEMONSTRATIVE":
            if lang == "en":
                text = ("these " if num == "pl" else "this ") + text.split(" ", 1)[-1]
            else:
                form = ("ces" if num == "pl" else "cette" if gender == "f" else "ce")
                text = form + " " + text.split(" ", 1)[-1]
    if shape == "MODIFIED":
        if lang == "en":
            det, noun = text.split(" ", 1)
            text = det + " old " + noun
        else:
            det, noun = text.split(" ", 1)
            modifier = "petite" if gender == "f" and num == "sg" else "petit" if num == "sg" else (
                "petites" if gender == "f" else "petits")
            text = det + " " + modifier + " " + noun
    return text, gender, "NP" if shape != "PRONOUN" else "PRONOUN"


def build_tree(family: str, lang: str, rng: random.Random) -> dict:
    """Choose structure first; lexical realization happens later."""
    topology = rng.choice(("SIMPLE", "COORD", "SUBORD"))
    aspect = rng.choice(ASPECTS)
    complement = rng.choice(("NONE", "OBJECT", "PP", "PREDICATIVE"))
    polarity = rng.choice(("POSITIVE", "NEGATIVE"))
    question = rng.choice((False, True))
    voice = "PASSIVE" if family == "active_passive" and rng.randrange(2) else "ACTIVE"
    if family == "coordination_subordination": topology = rng.choice(("COORD", "SUBORD"))
    if family == "objects_recipients": complement = "OBJECT"
    if family == "prepositions_complements": complement = "PP"
    if family == "tense_aspect": aspect = rng.choice(ASPECTS[1:])
    if family == "negation_interrogation": polarity, question = rng.choice((("NEGATIVE", False), ("POSITIVE", True)))
    if family == "grammatical_ambiguity": complement, aspect = "PREDICATIVE", "SIMPLE"
    predicate_form = (rng.choice(("ADJECTIVE", "PARTICIPIAL_AMBIGUOUS"))
                      if family == "grammatical_ambiguity" else "ADJECTIVE")
    # Constrain only combinations whose realization is not covered by this
    # bounded grammar; never silently label those as tested constructions.
    if topology != "SIMPLE": question = False
    if voice == "PASSIVE":
        topology, aspect, complement, polarity, question = "SIMPLE", "PAST", "NONE", "POSITIVE", False
        shapes = ("BARE", "MODIFIED_OLD", "MODIFIED_SMALL", "MODIFIED_YOUNG",
                  "DOUBLE_OLD_SMALL", "DOUBLE_SMALL_OLD") if lang == "en" else (
                  "BARE", "MODIFIED_PETIT", "MODIFIED_GRAND", "MODIFIED_VIEILLE",
                  "DOUBLE_PETIT_GRAND", "DOUBLE_GRAND_PETIT")
        patient_shape = rng.choice(shapes)
        agent_shape = rng.choice(shapes)
        patient_determiner = rng.choice(("DEFINITE", "DEMONSTRATIVE"))
        agent_determiner = rng.choice(("DEFINITE", "DEMONSTRATIVE"))
    else:
        patient_shape = agent_shape = "NOT_APPLICABLE"
        patient_determiner = agent_determiner = "NOT_APPLICABLE"
    if complement == "PREDICATIVE": aspect, voice = "SIMPLE", "ACTIVE"
    if lang == "fr" and question and aspect != "SIMPLE": question = False
    if lang == "fr" and polarity == "NEGATIVE" and aspect in ("PAST", "PERFECT"):
        polarity = "POSITIVE"
    clauses = []
    for index in range(2 if topology != "SIMPLE" else 1):
        number = rng.choice(("sg", "pl"))
        shape = rng.choice(("BARE", "MODIFIED", "PRONOUN"))
        determiner = "NONE" if shape == "PRONOUN" else rng.choice(("DEFINITE", "DEMONSTRATIVE"))
        clauses.append({"type": "CLAUSE", "subject": {"type": "NP", "shape": shape,
            "number": number, "determiner": determiner, "modifier": "PRENOMINAL" if shape == "MODIFIED" else "NONE",
            "slot": "SUBJECT"}, "predicate": {"type": "VP", "aspect": aspect,
            "voice": voice, "complement": complement, "polarity": polarity,
            "question": question, "slot": "PREDICATE"}})
    connector = rng.choice(("AND", "BUT")) if topology == "COORD" else ("WHEN" if topology == "SUBORD" else "NONE")
    return {"type": topology, "focus": family, "lang": lang, "aspect": aspect, "voice": voice,
        "complement": complement, "polarity": polarity, "question": question, "connector": connector,
        "patient_shape": patient_shape, "agent_shape": agent_shape,
        "patient_determiner": patient_determiner, "agent_determiner": agent_determiner,
        "predicate_form": predicate_form,
        "clauses": clauses}


def signature(tree: dict) -> str:
    # All fields here are realized in the text, so uniqueness is structural,
    # rather than an artifact of hidden random metadata.
    return json.dumps({"type": tree["type"], "focus": tree["focus"], "aspect": tree["aspect"],
        "voice": tree["voice"], "complement": tree["complement"], "polarity": tree["polarity"],
        "question": tree["question"], "connector": tree["connector"],
        "patient_shape": tree.get("patient_shape", "NOT_APPLICABLE"),
        "agent_shape": tree.get("agent_shape", "NOT_APPLICABLE"),
        "patient_determiner": tree.get("patient_determiner", "NOT_APPLICABLE"),
        "agent_determiner": tree.get("agent_determiner", "NOT_APPLICABLE"),
        "predicate_form": tree.get("predicate_form", "ADJECTIVE"),
        "subjects": [(c["subject"]["shape"], c["subject"]["number"],
                      c["subject"].get("determiner"), c["subject"].get("modifier"))
                     for c in tree["clauses"]]}, sort_keys=True)


def realize_clause(tree: dict, clause: dict, rng: random.Random) -> tuple[str, dict]:
    lang, num = tree["lang"], clause["subject"]["number"]
    subject, gender, np_kind = _np(lang, num, clause["subject"]["shape"], rng,
                                    clause["subject"].get("determiner", "DEFINITE"))
    aspect, complement, polarity, question = tree["aspect"], tree["complement"], tree["polarity"], tree["question"]
    voice = tree["voice"]
    lemma = "open" if complement == "OBJECT" or voice == "PASSIVE" else ("walk" if complement == "PP" else "wait")
    if lang == "fr": lemma = {"open": "ouvrir", "walk": "marcher", "wait": "attendre"}[lemma]
    if complement == "PREDICATIVE": lemma = "be" if lang == "en" else "etre"
    if voice == "PASSIVE":
        def modifier(shape, language, noun_gender, number):
            if language == "en":
                return {"BARE": "", "MODIFIED_OLD": "old ", "MODIFIED_SMALL": "small ",
                    "MODIFIED_YOUNG": "young ", "DOUBLE_OLD_SMALL": "old small ",
                    "DOUBLE_SMALL_OLD": "small old "}.get(shape, "")
            forms = {
                "MASC": {"MODIFIED_PETIT": "petit", "MODIFIED_GRAND": "grand", "MODIFIED_VIEILLE": "vieux"},
                "FEM": {"MODIFIED_PETIT": "petite", "MODIFIED_GRAND": "grande", "MODIFIED_VIEILLE": "vieille"},
            }
            gender_key = "FEM" if noun_gender == "f" else "MASC"
            table = forms[gender_key]
            one = table.get(shape)
            if one:
                plural = "s" if number == "pl" and not one.endswith("s") else ""
                return one + plural + " "
            if shape == "DOUBLE_PETIT_GRAND":
                first = forms[gender_key]["MODIFIED_PETIT"]
                second = forms[gender_key]["MODIFIED_GRAND"]
                return first + ("s" if number == "pl" else "") + " " + second + ("s" if number == "pl" else "") + " "
            if shape == "DOUBLE_GRAND_PETIT":
                first = forms[gender_key]["MODIFIED_GRAND"]
                second = forms[gender_key]["MODIFIED_PETIT"]
                return first + ("s" if number == "pl" else "") + " " + second + ("s" if number == "pl" else "") + " "
            return ""
        patient_gender = "f" if lang == "fr" else "x"
        patient_modifier = modifier(tree.get("patient_shape"), lang, patient_gender, num)
        agent_modifier = modifier(tree.get("agent_shape"), lang, "m", num)
        if lang == "en":
            patient_det = ("the" if tree.get("patient_determiner") != "DEMONSTRATIVE" else
                           "this" if num == "sg" else "these")
            agent_det = ("the" if tree.get("agent_determiner") != "DEMONSTRATIVE" else
                         "this" if num == "sg" else "these")
            subject = patient_det + " " + patient_modifier + ("letter" if num == "sg" else "letters")
            agent_np = agent_det + " " + agent_modifier + ("guard" if num == "sg" else "guards")
            copula = "was" if num == "sg" else "were"
            vp, head = (f"{copula} opened by {agent_np}", "opened")
        else:
            patient_det = (("la" if num == "sg" else "les") if tree.get("patient_determiner") != "DEMONSTRATIVE" else
                           "cette" if num == "sg" else "ces")
            agent_det = (("le" if num == "sg" else "les") if tree.get("agent_determiner") != "DEMONSTRATIVE" else
                         "ce" if num == "sg" else "ces")
            subject = patient_det + " " + patient_modifier + ("lettre" if num == "sg" else "lettres")
            agent_np = agent_det + " " + agent_modifier + ("chien" if num == "sg" else "chiens")
            vp, head = (("a \u00e9t\u00e9 ouverte par " + agent_np, "ouverte") if num == "sg"
                        else ("ont \u00e9t\u00e9 ouvertes par " + agent_np, "ouvertes"))
    elif complement == "PREDICATIVE":
        if lang == "en":
            copula = "is" if num == "sg" else "are"
            predicative = "closed" if tree.get("predicate_form") == "PARTICIPIAL_AMBIGUOUS" else "ready"
            vp, head = copula + " " + predicative, copula
        else:
            if tree.get("predicate_form") == "PARTICIPIAL_AMBIGUOUS":
                adj = "ferm\u00e9" + ("e" if gender == "f" else "")
            else:
                adj = "pr\u00eat" if gender == "m" else "pr\u00eate"
            if num == "pl": adj += "s"
            copula = "est" if num == "sg" else "sont"
            vp, head = copula + " " + adj, copula
    else:
        forms = VERBS[lang][lemma][num]
        index = {"SIMPLE": 0, "PAST": 1, "PROGRESSIVE": 2, "PERFECT": 3}[aspect]
        full = forms[index]
        if lang == "en":
            if aspect == "PROGRESSIVE": vp = ("is " if num == "sg" else "are ") + full
            elif aspect == "PERFECT": vp = ("has " if num == "sg" else "have ") + full
            else: vp = full
            head = full.split()[-1]
            if complement == "OBJECT": vp += " the door"
            elif complement == "PP": vp += " near the door"
        else:
            vp = full
            head = full.split()[-1]
            if head.startswith(("d'", "d\u2019")):
                head = head[2:]
            if complement == "OBJECT": vp += " la porte"
            elif complement == "PP": vp += " pr\u00e8s de la porte"
    if polarity == "NEGATIVE":
        if lang == "en":
            if complement == "PREDICATIVE":
                copula = "is" if num == "sg" else "are"
                predicative = "closed" if tree.get("predicate_form") == "PARTICIPIAL_AMBIGUOUS" else "ready"
                vp, head = copula + " not " + predicative, copula
            elif aspect == "SIMPLE":
                aux = ("does not " if num == "sg" else "do not ")
                base = {"walk": "walk", "wait": "wait", "open": "open"}[lemma]
                vp = aux + base + (" the door" if complement == "OBJECT" else " near the door" if complement == "PP" else "")
                head = base
            elif aspect == "PAST":
                base = lemma
                vp = "did not " + base + (" the door" if complement == "OBJECT" else " near the door" if complement == "PP" else "")
                head = base
            else:
                first, rest = vp.split(" ", 1); vp = first + " not " + rest
        else:
            if aspect in ("PAST", "PERFECT"):
                raise ValueError("unsupported French negated compound")
            if complement == "PREDICATIVE":
                first, rest = vp.split(" ", 1)
                vp = ("n'est pas " + rest) if first == "est" else ("ne sont pas " + rest)
            else:
                first, rest = (vp.split(" ", 1) + [""])[:2] if " " in vp else (vp, "")
                if aspect == "PROGRESSIVE":
                    vp = ("n'est pas " + rest) if first == "est" else ("ne sont pas " + rest)
                else:
                    vp = (("n'" + first + " pas") if first[:1] in "aeiouy" else ("ne " + first + " pas")) + ((" " + rest) if rest else "")
    if question:
        if lang == "en":
            if complement == "PREDICATIVE":
                copula = "Is" if num == "sg" else "Are"
                subject = copula + " " + subject
                predicative = "closed" if tree.get("predicate_form") == "PARTICIPIAL_AMBIGUOUS" else "ready"
                vp = ("not " + predicative if polarity == "NEGATIVE" else predicative)
                head = copula
            elif aspect in ("SIMPLE", "PAST"):
                aux = "Does" if num == "sg" else "Do"
                if aspect == "PAST": aux = "Did"
                base = lemma
                if complement == "OBJECT": vp = base + " the door"
                elif complement == "PP": vp = base + " near the door"
                else: vp = base
                subject = aux + " " + subject
                head = base
            elif aspect == "PROGRESSIVE":
                first, rest = vp.split(" ", 1); vp = rest; subject = first.capitalize() + " " + subject
            elif aspect == "PERFECT":
                first, rest = vp.split(" ", 1); vp = rest; subject = first.capitalize() + " " + subject
        else:
            subject = "Est-ce que " + subject
    text = clean(subject + " " + vp)
    shown_subject = subject[len("Est-ce que "):] if lang == "fr" and question else subject
    if lang == "en" and question and aspect in ("SIMPLE", "PAST", "PROGRESSIVE", "PERFECT"):
        shown_subject = subject.split(" ", 1)[1]
    s0 = text.find(shown_subject)
    h0 = text.rfind(head)
    result = {"subject_span": [s0, s0 + len(shown_subject)], "head_span": [h0, h0 + len(head)],
                  "subject_text": shown_subject, "head_text": head, "lemma": lemma,
                  "number": num, "voice": voice, "aspect": aspect, "complement": complement,
                  "negated": polarity == "NEGATIVE", "noun_kind": np_kind}
    if voice == "PASSIVE":
        result["patient_span"] = result["subject_span"]
        agent_start = text.rfind(agent_np)
        result["agent_span"] = [agent_start, agent_start + len(agent_np)]
    return text, result


def compose(tree: dict, rng: random.Random) -> tuple[str, dict]:
    clauses = [realize_clause(tree, c, rng) for c in tree["clauses"]]
    lang = tree["lang"]
    if tree["type"] == "COORD":
        joiner = (" and " if tree["connector"] == "AND" else " but ") if lang == "en" else (" et " if tree["connector"] == "AND" else " mais ")
        text = clauses[0][0] + joiner + clauses[1][0] + "."
        offsets = [0, len(clauses[0][0]) + len(joiner)]
    elif tree["type"] == "SUBORD":
        prefix = "When " if lang == "en" else "Quand "
        joiner = ", "
        text = prefix + clauses[0][0] + joiner + clauses[1][0] + "."
        offsets = [len(prefix), len(prefix) + len(clauses[0][0]) + len(joiner)]
    else:
        text = clauses[0][0] + ("?" if tree["question"] else ".")
        offsets = [0]
    spans = []
    for (_, a), off in zip(clauses, offsets):
        spans.append({k: [v[0] + off, v[1] + off] for k, v in a.items() if k.endswith("_span")})
    text = clean(text)
    text = text[0].upper() + text[1:]
    role_rows = []
    for (_, feature), span_row in zip(clauses, spans):
        role_rows.append({"voice": feature["voice"], **{
            key: span_row[key] for key in ("subject_span", "patient_span", "agent_span") if key in span_row}})
    oracle = {"status": "HOLD" if tree["focus"] in HOLD else "SCORABLE",
              "relations": [{"type": "SUBJECT", "subject_span": x["subject_span"], "predicate_head_span": x["head_span"]} for x in spans],
              "grammatical_roles": role_rows,
              "clause_spans": [{"type": "CLAUSE", "subject_span": x["subject_span"], "predicate_head_span": x["head_span"]} for x in spans],
              "features": [c[1] for c in clauses], "focus": tree["focus"],
              "oracle_basis": "source AST + deterministic realization; no Brody parser call"}
    return text, oracle


def validate_record(row: dict) -> None:
    text = clean(row["text"])
    if "?" in text and not text.endswith("?"):
        raise ValueError("question mark not final punctuation")
    for rel in row["oracle"].get("relations", []):
        for key in ("subject_span", "predicate_head_span"):
            a, b = rel[key]
            if not (0 <= a < b <= len(text)):
                raise ValueError(f"span out of range: {row['id']} {key}")
            if not text[a:b].strip():
                raise ValueError(f"empty span: {row['id']} {key}")
    if row["family_status"] == "SCORABLE" and not row["oracle"].get("relations"):
        raise ValueError("empty oracle cannot be scored")
    def check_spans(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key.endswith("_span") and isinstance(item, (list, tuple)) and len(item) == 2:
                    start, end = item
                    if not (0 <= start < end <= len(text)):
                        raise ValueError(f"span out of range: {row['id']} {key}")
                else:
                    check_spans(item)
        elif isinstance(value, list):
            for item in value:
                check_spans(item)
    check_spans(row["oracle"])


def passive_surface_key(row: dict) -> str | None:
    """Return a normalized surface key for realized passive clauses only."""
    if row.get("family") != "active_passive" or row.get("tree", {}).get("voice") != "PASSIVE":
        return None
    return clean(row["text"]).casefold()


def generate(split: str) -> None:
    split = split.lower()
    out = ROOT / "evals" / "x18" / split
    out.mkdir(parents=True, exist_ok=True)
    seeds = {"train": (18101, 18102, 18103),
             "validation": (18201, 18202, 18203),
             "final": (18301, 18302, 18303)}[split]
    reserved = set()
    for other in ("train", "validation", "final"):
        if other == split:
            continue
        for path in (ROOT / "evals" / "x18" / other).glob("series*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                reserved.add((row["family"], row["language"], signature(row["tree"])))
    total = 0
    seen_all = set(reserved)
    for series, seed in enumerate(seeds, 1):
        for lang in ("fr", "en"):
            for family in FAMILIES:
                rng = random.Random(seed + sum(map(ord, family + lang)))
                seen, seen_passive_surfaces, rows, attempts = set(), set(), [], 0
                while len(rows) < 100 and attempts < 100000:
                    attempts += 1
                    tree = build_tree(family, lang, rng)
                    sig = signature(tree)
                    if sig in seen or (family, lang, sig) in seen_all:
                        continue
                    text, oracle = compose(tree, rng)
                    row = {"id": f"X18-{split.upper()}-{series}-{lang}-{family}-{len(rows)+1:03d}",
                           "family": family, "language": lang, "series": series,
                           "seed": seed + sum(map(ord, family + lang)), "tree": tree,
                           "tree_signature_sha256": hashlib.sha256(sig.encode()).hexdigest(),
                           "text": text, "oracle": oracle,
                           "family_status": "HOLD" if family in HOLD else "SCORABLE"}
                    passive_key = passive_surface_key(row)
                    if passive_key is not None and passive_key in seen_passive_surfaces:
                        continue
                    validate_record(row)
                    if passive_key is not None:
                        seen_passive_surfaces.add(passive_key)
                    seen.add(sig); seen_all.add((family, lang, sig)); rows.append(row)
                if len(rows) != 100:
                    raise RuntimeError(f"unique AST pool exhausted {family}/{lang}/S{series}: {len(rows)}")
                target = out / f"series{series}_{lang}_{family}.jsonl"
                target.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8", newline="\n")
                total += len(rows)
    manifest = {"schema": "F10_X18_AST_FIRST_GENERATION_V1", "split": split, "individual_cases": total,
                "families": FAMILIES, "languages": ["fr", "en"], "series_seeds": list(seeds),
                "unique_tree_signatures_per_cell": True, "hold_families": sorted(HOLD),
                "unique_passive_surface_texts_per_cell": True,
                "oracle_audit": ORACLE_AUDIT,
                "structural_uniqueness_across_splits": True,
                "scored_contract": "AST-derived subject/predicate spans plus passive grammatical roles; capability-specific oracle status retained",
                "oracle_source": "AST and deterministic realization before parser invocation",
                "unicode": "NFC; UTF-8 roundtrip; U+FFFD rejected"}
    (out / "GENERATION_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"generated {total} cases")


def generate_cross(split: str) -> None:
    """Separate multi-family composites, generated from fresh AST seeds."""
    split = split.lower()
    out = ROOT / "evals" / "x18" / split
    seeds = {"train": (88101, 88102, 88103),
             "validation": (88201, 88202, 88203),
             "final": (88301, 88302, 88303)}[split]
    reserved = set()
    for other in ("train", "validation", "final"):
        if other == split:
            continue
        for path in (OUT_ROOT / other).glob("cross_series*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                reserved.add((row["language"], signature(row["tree"])))
    for series, seed in enumerate(seeds, 1):
        for lang in ("fr", "en"):
            rng = random.Random(seed + sum(map(ord, lang)))
            seen, rows, attempts = set(), [], 0
            while len(rows) < 100 and attempts < 100000:
                attempts += 1
                tree = build_tree("cross_composition", lang, rng)
                # Each retained AST combines at least two explicitly realized
                # mechanisms in addition to subject/predicate structure.
                features = sum((tree["type"] != "SIMPLE", tree["aspect"] != "SIMPLE",
                    tree["complement"] != "NONE", tree["polarity"] == "NEGATIVE",
                    tree["voice"] == "PASSIVE", tree["question"]))
                if features < 2:
                    continue
                sig = signature(tree)
                if sig in seen or (lang, sig) in reserved:
                    continue
                text, oracle = compose(tree, rng)
                row = {"id": f"X18-{split.upper()}-cross-{series}-{lang}-{len(rows)+1:03d}",
                    "family": "cross_composition", "language": lang, "series": series,
                    "seed": seed + sum(map(ord, lang)), "tree": tree,
                    "tree_signature_sha256": hashlib.sha256(sig.encode()).hexdigest(),
                    "text": text, "oracle": oracle, "family_status": "SCORABLE",
                    "combined_mechanism_count": features}
                validate_record(row); seen.add(sig); reserved.add((lang, sig)); rows.append(row)
            if len(rows) != 100:
                raise RuntimeError(f"cross AST pool exhausted {lang}/S{series}: {len(rows)}")
            target = out / f"cross_series{series}_{lang}.jsonl"
            target.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8", newline="\n")
    manifest_path = out / "GENERATION_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["cross_cases"] = 600
    manifest["cross_series_seeds"] = list(seeds)
    manifest["cross_generation"] = "fresh ASTs; >=2 realized construction mechanisms; separate scores"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("train", "validation", "final"), required=True)
    args = parser.parse_args()
    generate(args.split)
    generate_cross(args.split)

