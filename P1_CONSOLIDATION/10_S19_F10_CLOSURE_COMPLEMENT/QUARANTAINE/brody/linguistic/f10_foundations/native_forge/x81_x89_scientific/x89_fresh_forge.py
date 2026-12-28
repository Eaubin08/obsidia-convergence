import random

FR_DET_SG = ["ce", "cet", "un", "le"]

FR_DET_PL = ["ces", "des", "les"]

FR_NOUN_SG = ["pilote", "scribe", "gardien", "facteur", "juge", "voisin", "chien", "chat"]

FR_NOUN_PL = ["pilotes", "scribes", "gardiens", "facteurs", "juges", "voisins", "chiens", "chats"]

FR_ADJ_SG = ["calme", "brave", "sage", "jeune", "grand", "petit", "bon", "joli"]

FR_ADJ_PL = ["calmes", "braves", "sages", "jeunes", "grands", "petits", "bons", "jolis"]

FR_VERB_SG = ["ouvre", "ferme", "lit", "regarde", "porte", "observe", "garde"]

FR_VERB_PL = ["ouvrent", "ferment", "lisent", "regardent", "portent", "observent", "gardent"]

FR_OBJ_SG = ["la porte", "la lettre", "le livre", "la carte", "le message"]

FR_OBJ_PL = ["les portes", "les lettres", "les livres", "les cartes", "les messages"]

FR_NONCE = ["zibulon", "blorx", "krazak", "mornif", "vraxel", "troluk"]

EN_DET = ["the", "this", "that"]

EN_DET_PL = ["the", "these", "those"]

EN_SUBJ_SG = ["pilot", "guard", "neighbor", "child", "dog", "cat", "sheep"]

EN_SUBJ_PL = ["pilots", "guards", "neighbors", "children", "dogs", "cats", "sheep"]

EN_ADJ = ["calm", "brave", "kind", "young", "tall", "small", "quiet", "old"]

EN_VERB_SG = ["opens", "closes", "reads", "watches", "guards"]

EN_VERB_PL = ["open", "close", "read", "watch", "guard"]

EN_VERB_PAST = ["opened", "closed", "watched", "guarded"]

EN_OBJ = ["the door", "the letter", "the book", "the doors", "the letters", "the books"]

EN_NONCE = ["zibulon", "blorx", "krazak", "mornif", "vraxel", "troluk"]

def _gen_valid(rng, lang, axis, idx):
    if lang == "fr":
        if axis == "Morphology":
            s = f"{rng.choice(FR_DET_PL).capitalize()} {rng.choice(FR_ADJ_PL)} {rng.choice(FR_NOUN_PL)} {rng.choice(FR_VERB_PL)} {rng.choice(FR_OBJ_PL)} ({idx})."
            return s, ["SUBJECT>=1", "DIRECT_OBJECT>=1"], 1, "FR_MORPH_PLURAL_PAREN"
        if axis == "Syntax":
            s = f"Le {rng.choice(FR_ADJ_SG)} {rng.choice(FR_NOUN_SG)} {rng.choice(FR_VERB_SG)} {rng.choice(FR_OBJ_SG)} et {rng.choice(FR_DET_SG)} {rng.choice(FR_ADJ_SG)} {rng.choice(FR_NOUN_SG)} {rng.choice(FR_VERB_SG)} {rng.choice(FR_OBJ_SG)}."
            return s, ["SUBJECT>=2", "DIRECT_OBJECT>=2"], 2, "FR_SYNTAX_COORD_HOMOGRAPH"
        if axis == "Discourse":
            s = f"Le {rng.choice(FR_NOUN_SG)} {rng.choice(FR_VERB_SG)} {rng.choice(FR_OBJ_SG)} puis il {rng.choice(FR_VERB_SG)} {rng.choice(FR_OBJ_SG)} ({idx})."
            return s, ["SUBJECT>=2", "DIRECT_OBJECT>=2"], 2, "FR_DISCOURSE_ANAPHORA"
        if axis == "Degraded":
            s = f"Le  {rng.choice(FR_ADJ_SG)}   {rng.choice(FR_NOUN_SG)}  {rng.choice(FR_VERB_SG)}   {rng.choice(FR_OBJ_SG)}."
            return s, ["SUBJECT>=1", "DIRECT_OBJECT>=1"], 1, "FR_DEGRADED_WHITESPACE"
        depth = rng.choice([6, 8, 10, 12, 14])
        clauses = [f"le {rng.choice(FR_ADJ_SG)} {rng.choice(FR_NOUN_SG)} {rng.choice(FR_VERB_SG)} {rng.choice(FR_OBJ_SG)}" for _ in range(depth)]
        s = " et ".join(clauses).capitalize() + "."
        return s, [f"SUBJECT>={depth}"], depth, "FR_EXTREME_CHAIN"
    else:
        if axis == "Morphology":
            s = f"{rng.choice(EN_DET_PL).capitalize()} {rng.choice(EN_ADJ)} {rng.choice(EN_SUBJ_PL)} {rng.choice(EN_VERB_PL)} {rng.choice(EN_OBJ)} ({idx})."
            return s, ["SUBJECT>=1", "DIRECT_OBJECT>=1"], 1, "EN_MORPH_PLURAL_PAREN"
        if axis == "Syntax":
            s = f"The {rng.choice(EN_ADJ)} {rng.choice(EN_SUBJ_SG)} {rng.choice(EN_VERB_PAST)} {rng.choice(EN_OBJ)} and the {rng.choice(EN_SUBJ_SG)} {rng.choice(EN_VERB_SG)} {rng.choice(EN_OBJ)}."
            return s, ["SUBJECT>=2", "DIRECT_OBJECT>=2"], 2, "EN_SYNTAX_PAST_PRESENT"
        if axis == "Discourse":
            s = f"The {rng.choice(EN_SUBJ_SG)} {rng.choice(EN_VERB_SG)} {rng.choice(EN_OBJ)} and she {rng.choice(EN_VERB_SG)} {rng.choice(EN_OBJ)} ({idx})."
            return s, ["SUBJECT>=2", "DIRECT_OBJECT>=2"], 2, "EN_DISCOURSE_ANAPHORA_PAREN"
        if axis == "Degraded":
            s = f"The  {rng.choice(EN_ADJ)}   {rng.choice(EN_SUBJ_SG)}  {rng.choice(EN_VERB_SG)}   {rng.choice(EN_OBJ)}."
            return s, ["SUBJECT>=1", "DIRECT_OBJECT>=1"], 1, "EN_DEGRADED_WHITESPACE"
        depth = rng.choice([6, 8, 10, 12, 14])
        clauses = [f"the {rng.choice(EN_ADJ)} {rng.choice(EN_SUBJ_SG)} {rng.choice(EN_VERB_SG)} {rng.choice(EN_OBJ)}" for _ in range(depth)]
        s = " and ".join(clauses).capitalize() + "."
        return s, [f"SUBJECT>={depth}"], depth, "EN_EXTREME_CHAIN"

def _gen_ambiguous(rng, lang, axis):
    if lang == "fr":
        s = f"Le {rng.choice(FR_NOUN_SG)} reste {rng.choice(['calme', 'ouvert', 'ferme'])} et il regarde {rng.choice(FR_OBJ_SG)}."
    else:
        s = f"The {rng.choice(['guard', 'neighbor', 'dog'])} saw the {rng.choice(['child', 'cat'])} with the {rng.choice(['book', 'letter'])}."
    return s, ["UNSELECTED_ALTERNATIVE"], 2, f"{lang.upper()}_AMBIG_PP_OR_ATTR"

def _gen_invalid(rng, lang, axis):
    if lang == "fr":
        if axis == "Degraded":
            toks = rng.sample(["rapidement", "parce", "et", "de", "porte", "donc", "mais"], 5)
            return " ".join(toks) + " !!", ["NO_VALID_CLAUSE"], 1, "FR_INVALID_GARBAGE"
        return f"Les {rng.choice(FR_NOUN_PL)} {rng.choice(FR_VERB_SG)} {rng.choice(FR_OBJ_SG)}.", ["SUBJECT_VERB_NUMBER_CONTRADICTION"], 1, "FR_INVALID_SV_NUM"
    else:
        if axis == "Degraded":
            toks = rng.sample(["quickly", "because", "and", "of", "the", "door"], 5)
            return " ".join(toks) + " !!", ["NO_VALID_CLAUSE"], 1, "EN_INVALID_GARBAGE"
        return f"The {rng.choice(['dogs', 'cats', 'guards'])} {rng.choice(EN_VERB_SG)} {rng.choice(EN_OBJ)}.", ["SUBJECT_VERB_NUMBER_CONTRADICTION"], 1, "EN_INVALID_SV_NUM"

def _gen_insufficient(rng, lang, axis):
    if lang == "fr":
        return f"Le {rng.choice(FR_NONCE)} {rng.choice(FR_VERB_SG)} {rng.choice(FR_OBJ_SG)}.", ["UNATTESTED_LEXEME"], 1, "FR_INSUFF_NONCE"
    return f"The {rng.choice(EN_NONCE)} {rng.choice(EN_VERB_SG)} {rng.choice(EN_OBJ)}.", ["UNATTESTED_LEXEME"], 1, "EN_INSUFF_NONCE"
