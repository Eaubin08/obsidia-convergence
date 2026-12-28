from __future__ import annotations
import hashlib
import json
import random

CLASSES = ("VALID", "AMBIGUOUS", "INVALID", "INSUFFICIENT_EVIDENCE")

LANGS = ("fr", "en")

AXES = ("Morphology", "Syntax", "Discourse", "Degraded", "ExtremeComposition")

EN_NOUNS_SG = ["guard", "dog", "cat", "neighbor", "child", "doctor", "sheep"]

EN_NOUNS_PL = ["guards", "dogs", "cats", "neighbors", "children", "doctors", "sheep"]

EN_ADJS = ["small", "young", "old", "tall", "brave", "quiet", "calm", "kind"]

EN_OBJS = ["letter", "door", "book", "letters", "doors", "books"]

EN_VERBS = [("watch", "watches"), ("read", "reads"), ("open", "opens"), ("close", "closes")]

FR_NOUNS_SG = ["chien", "chat", "gardien", "voisin", "facteur", "juge"]

FR_NOUNS_PL = ["chiens", "chats", "gardiens", "voisins", "facteurs", "juges"]

FR_ADJS_M = ["petit", "grand", "jeune", "joli", "brave", "bon", "sage"]

FR_OBJS = ["lettre", "porte", "lettres", "portes"]

FR_VERBS = [("lit", "lisent"), ("regarde", "regardent"), ("ouvre", "ouvrent"), ("ferme", "ferment")]

def _make_case(split: str, cls: str, lang: str, axis: str, idx: int, rng: random.Random, seed: int) -> dict:
    depth = 1
    ast = {"class": cls, "lang": lang, "axis": axis}
    exp_rels = []
    adm_alts = []
    exp_unk = []
    exp_inv = []

    if cls == "VALID":
        if axis == "ExtremeComposition":
            depth = (idx % 12) + 1
            clauses = []
            for k in range(depth):
                if lang == "en":
                    s = f"the {rng.choice(EN_ADJS)} {rng.choice(EN_NOUNS_SG)}"
                    v = rng.choice(EN_VERBS)[1]
                    o = f"the {rng.choice(EN_OBJS)}"
                    clauses.append(f"{s} {v} {o}")
                else:
                    s = f"le {rng.choice(FR_ADJS_M)} {rng.choice(FR_NOUNS_SG)}"
                    v = rng.choice(FR_VERBS)[0]
                    o = f"la {rng.choice(['lettre', 'porte'])}"
                    clauses.append(f"{s} {v} {o}")
            join = " and " if lang == "en" else " et "
            surf = (clauses[0][0].upper() + clauses[0][1:]) + (join + join.join(clauses[1:]) if depth > 1 else "") + "."
            ast["depth"] = depth
            exp_rels = [f"SUBJECT>={depth}"]
        elif axis == "Morphology":
            if lang == "en":
                s = f"These {rng.choice(EN_ADJS)} {rng.choice(['guards', 'children', 'dogs'])}"
                v = rng.choice(["watch", "open", "read"])
                o = f"the {rng.choice(EN_ADJS)} letters"
                surf = f"{s} {v} {o}."
            else:
                s = f"Ces {rng.choice(FR_ADJS_M)}s {rng.choice(['chiens', 'gardiens', 'facteurs'])}"
                v = rng.choice(["lisent", "regardent", "ouvrent"])
                o = f"les {rng.choice(['petites', 'grandes', 'sages'])} lettres"
                surf = f"{s} {v} {o}."
            exp_rels = ["SUBJECT>=1", "DIRECT_OBJECT>=1"]
        elif axis == "Syntax":
            depth = 2
            if lang == "en":
                surf = f"The {rng.choice(EN_OBJS[:3])} was opened by the {rng.choice(EN_ADJS)} {rng.choice(EN_NOUNS_SG)} and the {rng.choice(EN_NOUNS_SG)} sleeps."
            else:
                surf = f"La {rng.choice(['lettre', 'porte'])} est ouverte par le {rng.choice(FR_ADJS_M)} {rng.choice(FR_NOUNS_SG)} et le {rng.choice(FR_NOUNS_SG)} dort."
            exp_rels = ["SUBJECT>=2"]
        elif axis == "Discourse":
            depth = 2
            if lang == "en":
                surf = f"The {rng.choice(EN_NOUNS_SG)} reads the letter and she watches the {rng.choice(EN_OBJS[:3])}."
            else:
                surf = f"Le {rng.choice(FR_NOUNS_SG)} lit la lettre et il regarde la {rng.choice(['lettre', 'porte'])}."
            exp_rels = ["SUBJECT>=2", "DIRECT_OBJECT>=2"]
        else:  # Degraded valid (extra spaces / unicode apostrophe)
            if lang == "en":
                surf = f"The  {rng.choice(EN_ADJS)}   {rng.choice(EN_NOUNS_SG)}   watches  the {rng.choice(EN_OBJS[:3])}."
            else:
                surf = f"L\u2019{rng.choice(['homme', 'enfant'])}  regarde  la  {rng.choice(['lettre', 'porte'])}."
            exp_rels = ["SUBJECT>=1"]

    elif cls == "AMBIGUOUS":
        depth = 2 if axis in {"Syntax", "ExtremeComposition"} else 1
        if lang == "en":
            if axis in {"Syntax", "ExtremeComposition"}:
                surf = f"The {rng.choice(EN_NOUNS_SG)} reads the {rng.choice(EN_OBJS[:3])} when the {rng.choice(EN_NOUNS_SG)} watches the {rng.choice(EN_OBJS[:3])}."
                adm_alts = ["POSTPOSED_SUBORDINATE_ATTACHMENT"]
            elif axis == "Morphology":
                surf = f"The {rng.choice(EN_ADJS)} sheep ran away."
                adm_alts = ["UNFORCED_NOMINAL_NUMBER"]
            else:
                surf = f"The {rng.choice(EN_OBJS[:3])} was opened."
                adm_alts = ["PASSIVE_EVENT_OR_RESULT_STATE"]
        else:
            if axis in {"Syntax", "ExtremeComposition"}:
                surf = f"Le {rng.choice(FR_NOUNS_SG)} regarde la {rng.choice(['lettre', 'porte'])} lorsque le {rng.choice(FR_NOUNS_SG)} dort."
                adm_alts = ["OPEN_TEMPORAL_OR_ATTACHMENT"]
            else:
                surf = f"Le {rng.choice(FR_NOUNS_SG)} la regarde."
                adm_alts = ["OPEN_CANDIDATES"]

    elif cls == "INVALID":
        if axis == "Degraded":
            toks = rng.sample(["the", "of", "quickly", "door", "and", "because"] if lang == "en" else ["le", "de", "rapidement", "porte", "et", "parce"], 5)
            surf = " ".join(toks) + " !!"
            exp_inv = ["NO_VALID_CLAUSE"]
        else:
            if lang == "en":
                surf = f"The {rng.choice(EN_NOUNS_PL[:-1])} {rng.choice(['watches', 'reads', 'opens'])} the {rng.choice(EN_OBJS[:3])}."
            else:
                surf = f"Les {rng.choice(FR_NOUNS_PL[:-1])} {rng.choice(['lit', 'regarde', 'ouvre'])} la {rng.choice(['lettre', 'porte'])}."
            exp_inv = ["SUBJECT_VERB_NUMBER_CONTRADICTION"]

    else:  # INSUFFICIENT_EVIDENCE
        if axis == "Morphology":
            surf = f"The blargle{idx} opens the zorf{idx}." if lang == "en" else f"Le blargle{idx} ouvre le zorf{idx}."
            exp_unk = ["UNATTESTED_LEXEME"]
        elif axis == "Degraded":
            surf = f"Because the {rng.choice(EN_ADJS)} {rng.choice(EN_NOUNS_SG)}" if lang == "en" else f"Parce que le {rng.choice(FR_ADJS_M)} {rng.choice(FR_NOUNS_SG)}"
            exp_unk = ["TRUNCATED_FRAGMENT"]
        else:
            surf = f"Running {rng.choice(['fast', 'quietly'])}." if lang == "en" else f"Courir {rng.choice(['vite', 'loin'])}."
            exp_unk = ["SUBJECT_UNRESOLVED"]

    rec = {
        "case_id": f"HARD-{split[:4]}-{cls[:4]}-{lang}-{axis[:4]}-{idx:04d}",
        "language": lang,
        "class": cls,
        "stress_axis": axis,
        "depth": depth,
        "seed": seed,
        "source_ast": ast,
        "surface": surf,
        "expected_relations": exp_rels,
        "admissible_alternatives": adm_alts,
        "expected_unknowns": exp_unk,
        "expected_invalidity": exp_inv,
        "required_provenance": "HARD_INDEPENDENT_ORACLE",
        "oracle_completeness": "COMPLETE",
        "contract_version": "HARD_V1",
    }
    rec["sha256"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode("utf8")).hexdigest()[:16]
    return rec
