from __future__ import annotations
import random

SEEDS = {1: 983501, 2: 983502, 3: 983503}

EN_SUBJ_SG = ["guard", "dog", "cat", "neighbor", "child", "doctor"]

EN_SUBJ_PL = ["guards", "dogs", "cats", "neighbors", "children", "doctors"]

EN_ADJS = ["small", "young", "old", "tall", "brave", "quiet", "calm", "kind"]

EN_OBJS_SG = ["letter", "door", "book"]

EN_OBJS_PL = ["letters", "doors", "books"]

EN_VERBS = [("watch", "watches"), ("read", "reads"), ("open", "opens"), ("close", "closes")]

FR_SUBJ_M_SG = ["chien", "chat", "gardien", "voisin", "facteur", "juge"]

FR_SUBJ_M_PL = ["chiens", "chats", "gardiens", "voisins", "facteurs", "juges"]

FR_ADJS_M = ["petit", "grand", "jeune", "joli", "brave", "bon", "sage"]

FR_OBJS_F_SG = ["lettre", "porte"]

FR_OBJS_F_PL = ["lettres", "portes"]

FR_VERBS = [("lit", "lisent"), ("regarde", "regardent"), ("ouvre", "ouvrent"), ("ferme", "ferment")]

def _en_np(rng: random.Random, nouns, pl: bool, max_adj: int = 3, allow_pp: bool = True) -> tuple[str, str]:
    det = rng.choice(["these", "those", "the"] if pl else ["this", "that", "the"])
    n_adj = rng.randint(0, max_adj)
    adjs = rng.sample(EN_ADJS, n_adj)
    noun = rng.choice(nouns)
    core = " ".join([det] + adjs + [noun])
    if allow_pp and rng.random() < 0.25:
        pp_det = rng.choice(["the", "this", "that"])
        pp_noun = rng.choice(EN_SUBJ_SG)
        return f"{core} of {pp_det} {pp_noun}", f"NP(det={det},adj={n_adj},pp=1)"
    return core, f"NP(det={det},adj={n_adj},pp=0)"

def _fr_np(rng: random.Random, nouns, pl: bool, fem: bool = False, max_adj: int = 3, allow_pp: bool = True) -> tuple[str, str]:
    if pl:
        det = rng.choice(["les", "ces"])
        adjs = [a + "s" for a in rng.sample(FR_ADJS_M, rng.randint(0, max_adj))]
    elif fem:
        det = rng.choice(["la", "cette"])
        adjs = [a + ("e" if not a.endswith("e") else "") for a in rng.sample(FR_ADJS_M, rng.randint(0, max_adj))]
    else:
        det = rng.choice(["le", "ce"])
        adjs = rng.sample(FR_ADJS_M, rng.randint(0, max_adj))
    noun = rng.choice(nouns)
    core = " ".join([det] + adjs + [noun])
    if allow_pp and rng.random() < 0.25:
        pp_noun = rng.choice(FR_SUBJ_M_SG)
        return f"{core} du {pp_noun}", f"NP(det={det},adj={len(adjs)},pp=1)"
    return core, f"NP(det={det},adj={len(adjs)},pp=0)"

def _en_clause(rng: random.Random, neg: bool = False, passive: bool = False) -> tuple[str, dict]:
    pl = rng.choice([False, True])
    if passive:
        pat, pat_sig = _en_np(rng, EN_OBJS_PL if pl else EN_OBJS_SG, pl=pl, max_adj=2, allow_pp=False)
        ag, ag_sig = _en_np(rng, EN_SUBJ_PL if rng.choice([False, True]) else EN_SUBJ_SG, pl=False, max_adj=2, allow_pp=False)
        aux = "were" if pl else "was"
        v = rng.choice(["opened", "watched", "chased"])
        return f"{pat} {aux} {v} by {ag}", {"kind": "PASSIVE", "pat": pat_sig, "ag": ag_sig, "neg": False}
    subj, subj_sig = _en_np(rng, EN_SUBJ_PL if pl else EN_SUBJ_SG, pl=pl, max_adj=2, allow_pp=True)
    v_pl, v_sg = rng.choice(EN_VERBS)
    obj_pl = rng.choice([False, True])
    obj, obj_sig = _en_np(rng, EN_OBJS_PL if obj_pl else EN_OBJS_SG, pl=obj_pl, max_adj=2, allow_pp=True)
    if neg:
        aux = "do not" if pl else "does not"
        return f"{subj} {aux} {v_pl} {obj}", {"kind": "ACTIVE", "subj": subj_sig, "obj": obj_sig, "neg": True}
    verb = v_pl if pl else v_sg
    return f"{subj} {verb} {obj}", {"kind": "ACTIVE", "subj": subj_sig, "obj": obj_sig, "neg": False}

def _fr_clause(rng: random.Random, neg: bool = False, passive: bool = False) -> tuple[str, dict]:
    pl = rng.choice([False, True])
    if passive:
        pat, pat_sig = _fr_np(rng, FR_OBJS_F_PL if pl else FR_OBJS_F_SG, pl=pl, fem=True, max_adj=2, allow_pp=False)
        ag, ag_sig = _fr_np(rng, FR_SUBJ_M_SG, pl=False, fem=False, max_adj=2, allow_pp=False)
        aux = "sont" if pl else "est"
        pp = "ouvertes" if pl else "ouverte"
        return f"{pat} {aux} {pp} par {ag}", {"kind": "PASSIVE", "pat": pat_sig, "ag": ag_sig, "neg": False}
    subj, subj_sig = _fr_np(rng, FR_SUBJ_M_PL if pl else FR_SUBJ_M_SG, pl=pl, fem=False, max_adj=2, allow_pp=True)
    v_sg, v_pl = rng.choice(FR_VERBS)
    obj_pl = rng.choice([False, True])
    obj, obj_sig = _fr_np(rng, FR_OBJS_F_PL if obj_pl else FR_OBJS_F_SG, pl=obj_pl, fem=True, max_adj=2, allow_pp=True)
    verb = v_pl if pl else v_sg
    if neg:
        return f"{subj} ne {verb} pas {obj}", {"kind": "ACTIVE", "subj": subj_sig, "obj": obj_sig, "neg": True}
    return f"{subj} {verb} {obj}", {"kind": "ACTIVE", "subj": subj_sig, "obj": obj_sig, "neg": False}
