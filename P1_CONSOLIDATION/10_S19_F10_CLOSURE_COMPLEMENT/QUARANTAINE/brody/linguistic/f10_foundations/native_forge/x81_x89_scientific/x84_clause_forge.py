from __future__ import annotations
import random

EN_SUBJ_SG = ["guard", "dog", "cat", "neighbor", "child", "doctor", "teacher"]

EN_SUBJ_PL = ["guards", "dogs", "cats", "neighbors", "children", "doctors", "teachers"]

EN_ADJS = ["small", "young", "old", "tall", "brave", "quiet", "calm", "kind"]

EN_OBJS_SG = ["letter", "door", "book"]

EN_OBJS_PL = ["letters", "doors", "books"]

EN_VERBS = [("watch", "watches"), ("read", "reads"), ("open", "opens"), ("close", "closes")]

FR_SUBJ_M_SG = ["chien", "chat", "gardien", "voisin", "facteur"]

FR_SUBJ_M_PL = ["chiens", "chats", "gardiens", "voisins", "facteurs"]

FR_ADJS_M = ["petit", "grand", "jeune", "joli", "brave", "bon", "sage"]

FR_ADJS_F = {"petit": "petite", "grand": "grande", "jeune": "jeune", "joli": "jolie",
             "brave": "brave", "bon": "bonne", "sage": "sage"}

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
        return f"{core} of {pp_det} {pp_noun}", f"NP({det},{n_adj},pp1)"
    return core, f"NP({det},{n_adj},pp0)"

def _fr_np(rng: random.Random, nouns, pl: bool, fem: bool = False, max_adj: int = 3, allow_pp: bool = True) -> tuple[str, str]:
    if fem:
        det = rng.choice(["les", "ces"] if pl else ["la", "cette"])
        base = rng.sample(FR_ADJS_M, rng.randint(0, max_adj))
        adjs = [FR_ADJS_F[a] + ("s" if pl else "") for a in base]
    else:
        det = rng.choice(["les", "ces"] if pl else ["le", "ce"])
        base = rng.sample(FR_ADJS_M, rng.randint(0, max_adj))
        adjs = [a + ("s" if pl else "") for a in base]
    noun = rng.choice(nouns)
    core = " ".join([det] + adjs + [noun])
    if allow_pp and rng.random() < 0.25:
        pp_noun = rng.choice(FR_SUBJ_M_SG)
        return f"{core} du {pp_noun}", f"NP({det},{len(adjs)},pp1)"
    return core, f"NP({det},{len(adjs)},pp0)"

def _en_clause(rng: random.Random, neg: bool = False, passive: bool = False) -> tuple[str, dict]:
    pl = rng.choice([False, True])
    if passive:
        pat, pat_sig = _en_np(rng, EN_OBJS_PL if pl else EN_OBJS_SG, pl=pl, max_adj=2, allow_pp=False)
        ag, ag_sig = _en_np(rng, EN_SUBJ_PL if rng.choice([False, True]) else EN_SUBJ_SG, pl=False, max_adj=2, allow_pp=False)
        aux = "were" if pl else "was"
        v = rng.choice(["opened", "watched", "chased"])
        return f"{pat} {aux} {v} by {ag}", {"k": "PAS", "p": pat_sig, "a": ag_sig}
    subj, subj_sig = _en_np(rng, EN_SUBJ_PL if pl else EN_SUBJ_SG, pl=pl, max_adj=2, allow_pp=True)
    v_pl, v_sg = rng.choice(EN_VERBS)
    obj_pl = rng.choice([False, True])
    obj, obj_sig = _en_np(rng, EN_OBJS_PL if obj_pl else EN_OBJS_SG, pl=obj_pl, max_adj=2, allow_pp=True)
    if neg:
        aux = "do not" if pl else "does not"
        return f"{subj} {aux} {v_pl} {obj}", {"k": "NEG", "s": subj_sig, "o": obj_sig}
    return f"{subj} {v_pl if pl else v_sg} {obj}", {"k": "ACT", "s": subj_sig, "o": obj_sig}

def _fr_clause(rng: random.Random, neg: bool = False, passive: bool = False) -> tuple[str, dict]:
    pl = rng.choice([False, True])
    if passive:
        pat, pat_sig = _fr_np(rng, FR_OBJS_F_PL if pl else FR_OBJS_F_SG, pl=pl, fem=True, max_adj=2, allow_pp=False)
        ag, ag_sig = _fr_np(rng, FR_SUBJ_M_SG, pl=False, fem=False, max_adj=2, allow_pp=False)
        aux = "sont" if pl else "est"
        pp = "ouvertes" if pl else "ouverte"
        return f"{pat} {aux} {pp} par {ag}", {"k": "PAS", "p": pat_sig, "a": ag_sig}
    subj, subj_sig = _fr_np(rng, FR_SUBJ_M_PL if pl else FR_SUBJ_M_SG, pl=pl, fem=False, max_adj=2, allow_pp=True)
    v_sg, v_pl = rng.choice(FR_VERBS)
    obj_pl = rng.choice([False, True])
    obj, obj_sig = _fr_np(rng, FR_OBJS_F_PL if obj_pl else FR_OBJS_F_SG, pl=obj_pl, fem=True, max_adj=2, allow_pp=True)
    verb = v_pl if pl else v_sg
    if neg:
        return f"{subj} ne {verb} pas {obj}", {"k": "NEG", "s": subj_sig, "o": obj_sig}
    return f"{subj} {verb} {obj}", {"k": "ACT", "s": subj_sig, "o": obj_sig}
