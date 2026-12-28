from __future__ import annotations
import random
from itertools import permutations
from functools import lru_cache

@lru_cache(maxsize=None)
def expanded_en(nouns, pl):
    additions = ("tall", "young", "old", "small", "brave", "kind", "quiet", "calm")
    extended = [" ".join(items) for length in (1, 2, 3) for items in permutations(additions, length)]
    dets = ("the", "these", "those") if pl else ("the", "this", "that")
    return [f"{det} {adj} {noun}" for det in dets for adj in extended for noun in nouns]

def _expanded_en(nouns, pl=False):
    return expanded_en(tuple(nouns), pl)

def gen_grammar_correction_x80(lang: str, series: int, rng: random.Random, seen: set[str]):
    if lang == "fr":
        return compile_x72.gen_grammar_correction(lang, series, rng, seen)
    cases = []
    idx = 0
    en_objs = _expanded_en(["door", "letter", "book"], pl=False) + _expanded_en(["doors", "letters", "books"], pl=True)
    en_pps = [f"near {x}" for x in _expanded_en(["door", "letter", "book"], pl=False)]
    en_adjs = ["ready", "small", "old", "young"]
    # For SUBJECT_AUXILIARY_ERROR under neutral "the", use only number-unambiguous nouns.
    # For "letters" (genuinely N;SG and N;PL in unimorph_eng), require plural demonstrative "these"/"those".
    sg_unambig = [x for x in _expanded_en(["guard", "child", "neighbor", "door", "letter"], pl=False)]
    pl_unambig = [x for x in _expanded_en(["guards", "children", "neighbors", "doors"], pl=True)] + [
        x for x in _expanded_en(["letters"], pl=True) if x.startswith(("these ", "those "))
    ]
    while len(cases) < 100:
        bucket = len(cases) % 4
        if bucket == 0:
            pl = rng.choice([False, True])
            subj = rng.choice(_expanded_en(["guards", "children", "neighbors"], pl=True) if pl else _expanded_en(["guard", "child", "neighbor"], pl=False)).capitalize()
            v = ("open" if pl else "opens") if rng.choice([True, False]) else ("walk" if pl else "walks")
            tail = rng.choice(en_objs) if "open" in v else rng.choice(en_pps)
            text = f"{subj} {v} {tail}."
            oracle = dict(subtype="VALID_PRESERVE", expect_proposal=False)
        elif bucket == 1:
            if rng.choice([True, False]):
                subj = rng.choice(["He", "She"])
                verb, repl = rng.choice([("walk", "walks"), ("wait", "waits"), ("open", "opens"), ("close", "closes")])
            else:
                subj = rng.choice(["They", "We", "You"])
                verb, repl = rng.choice([("walks", "walk"), ("waits", "wait"), ("opens", "open"), ("closes", "close")])
            tail = rng.choice(en_objs) if verb.startswith(("open", "close")) else rng.choice(en_pps)
            text = f"{subj} {verb} {tail}."
            oracle = dict(subtype="SUBJECT_VERB_ERROR", expect_proposal=True, expected_fragment=verb, expected_replacement=repl)
        elif bucket == 2:
            if rng.choice([True, False]):
                subj = rng.choice(sg_unambig).capitalize()
                aux, repl = rng.choice([("are", "is"), ("were", "was")])
            else:
                subj = rng.choice(pl_unambig).capitalize()
                aux, repl = rng.choice([("is", "are"), ("was", "were")])
            adj = rng.choice(en_adjs)
            text = f"{subj} {aux} {adj}."
            oracle = dict(subtype="SUBJECT_AUXILIARY_ERROR", expect_proposal=True, expected_fragment=aux, expected_replacement=repl)
        else:
            subj = rng.choice(_expanded_en(["guard", "child", "neighbor", "dog"], pl=False)).capitalize()
            verb, repl = rng.choice([("walks", "walk"), ("waits", "wait"), ("opens", "open"), ("closes", "close")])
            tail = rng.choice(en_objs) if verb.startswith(("open", "close")) else rng.choice(en_pps)
            text = f"{subj} does {verb} {tail}."
            oracle = dict(subtype="AUX_COMPLEMENT_ERROR", expect_proposal=True, expected_fragment=verb, expected_replacement=repl)
        if text.casefold() in seen:
            continue
        seen.add(text.casefold())
        idx += 1
        cases.append(dict(id=f"X80-{series}-{lang}-grammar_correction-{idx:03d}",
                          family="grammar_correction", language=lang, series=series,
                          text=text, contract72=dict(kind="grammar_correction_extended", **oracle), hold_reasons72=[]))
    return cases
