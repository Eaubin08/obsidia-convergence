from functools import lru_cache

def _en_nps_x75(nouns, pl=False):
    dets = ["the", "these"] if pl else ["the", "this"]
    mods = ["", "small ", "old ", "young ", "small old ", "old small ", "young small ", "old young ",
            "small young ", "young old ", "small old young ", "old young small ", "young small old ",
            "old small young ", "young old small ", "small young old "]
    return [f"{d} {m}{n}" for d in dets for m in mods for n in nouns]

def _fr_nps_x75(nouns, fem=False, pl=False):
    if pl:
        dets = ["les", "ces"]
        mods = (["", "petites ", "grandes ", "vieilles ", "petites vieilles ", "grandes petites ",
                 "vieilles grandes ", "petites grandes ", "grandes vieilles ", "vieilles petites ",
                 "petites grandes vieilles ", "grandes vieilles petites ", "vieilles petites grandes "]
                if fem else
                ["", "petits ", "grands ", "vieux ", "petits vieux ", "grands petits ",
                 "vieux grands ", "petits grands ", "grands vieux ", "vieux petits ",
                 "petits grands vieux ", "grands vieux petits ", "vieux petits grands "])
    else:
        dets = ["la", "cette"] if fem else ["le", "ce"]
        mods = (["", "petite ", "grande ", "vieille ", "petite vieille ", "grande petite ",
                 "vieille grande ", "petite grande ", "grande vieille ", "vieille petite ",
                 "petite grande vieille ", "grande vieille petite ", "vieille petite grande "]
                if fem else
                ["", "petit ", "grand ", "vieux ", "petit vieux ", "grand petit ",
                 "vieux grand ", "petit grand ", "grand vieux ", "vieux petit ",
                 "petit grand vieux ", "grand vieux petit ", "vieux petit grand "])
    return [f"{d} {m}{n}" for d in dets for m in mods for n in nouns]

@lru_cache(maxsize=128)
def expanded_en(nouns, pl):
    base=_en_nps_x75(nouns,pl)
    return base+[f"{det} {adj} {noun}" for det in (("the","these") if pl else ("the","this"))
                 for adj in ("tall","young tall","small brave","brave","brave young","tall old","small tall","tall small")
                 for noun in nouns]

@lru_cache(maxsize=128)
def expanded_fr(nouns, fem, pl):
    base=_fr_nps_x75(nouns,fem,pl)
    dets=("les","ces") if pl else ("la","cette") if fem else ("le","ce")
    modifiers=("jeune","jolie","brave","jolie jeune","jeune jolie","brave jeune") if fem else (
        "jeune","joli","brave","joli jeune","jeune joli","brave jeune","jeune petit","joli grand")
    forms=[m+"s" for m in modifiers if " " not in m] if pl else modifiers
    return base+[f"{det} {adj} {noun}" for det in dets for adj in forms for noun in nouns]

def _expanded_en(nouns, pl=False):
    return expanded_en(tuple(nouns),pl)

def _expanded_fr(nouns, fem=False, pl=False):
    return expanded_fr(tuple(nouns),fem,pl)
