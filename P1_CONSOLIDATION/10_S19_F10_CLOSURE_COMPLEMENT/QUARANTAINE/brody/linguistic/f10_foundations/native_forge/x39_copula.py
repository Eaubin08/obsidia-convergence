"""Realize the requested tense/aspect of generated attributive BE clauses."""

def copular_clause(tree, clause, rng, base):
    aspect = tree["aspect"]
    seed = dict(tree, aspect="SIMPLE", question=False, polarity="POSITIVE")
    affirmative, feature = base(seed, clause, rng)
    subject = feature["subject_text"]
    attribute = affirmative.rsplit(" ", 1)[-1]
    singular = feature["number"] == "sg"
    negative = tree["polarity"] == "NEGATIVE"
    question = tree["question"]
    lang = tree["lang"]
    forms = {
        "en": {
            "SIMPLE": ("is" if singular else "are", ""),
            "PAST": ("was" if singular else "were", ""),
            "PERFECT": ("has" if singular else "have", "been"),
            "PROGRESSIVE": ("is" if singular else "are", "being"),
        },
        "fr": {
            "SIMPLE": ("est" if singular else "sont", ""),
            "PAST": ("était" if singular else "étaient", ""),
            "PERFECT": ("a" if singular else "ont", "été"),
            "PROGRESSIVE": ("est" if singular else "sont", "en train d'être"),
        },
    }
    finite, tail = forms[lang][aspect]
    if lang == "en" and question:
        prefix = finite.capitalize() + " "
        subject_start = len(prefix)
        text = prefix + subject
        finite_start = 0
    else:
        prefix = "Est-ce que " if question else ""
        subject_start = len(prefix)
        text = prefix + subject + " "
        if lang == "fr" and negative:
            text += "n'" if finite[0] in "aeéêiouy" else "ne "
        finite_start = len(text)
        text += finite
    if negative:
        text += " not" if lang == "en" else " pas"
    head = finite
    start = finite_start
    if tail:
        text += " " + tail
        head = tail.split()[-1].removeprefix("d'")
        start = len(text)-len(head)
    text += " " + attribute
    return text, dict(feature, subject_span=[subject_start, subject_start+len(subject)],
                      head_span=[start,start+len(head)], head_text=text[start:start+len(head)],
                      finite_auxiliary_span=[finite_start,finite_start+len(finite)],
                      finite_auxiliary_text=text[finite_start:finite_start+len(finite)],
                      aspect=aspect, requested_aspect=aspect, realized_aspect=aspect, negated=negative)


def analyze_surface(text, feature, language):
    a,b = feature["finite_auxiliary_span"]
    c,d = feature["head_span"]
    finite, head = text[a:b].casefold(),text[c:d].casefold()
    if head in {"been","été"} and finite in {"has","have","a","ont"}:
        return "PERFECT"
    if head in {"being","être"} and finite in {"is","are","est","sont"}:
        return "PROGRESSIVE"
    if head == finite and finite in {"was","were","était","étaient"}:
        return "PAST"
    if head == finite and finite in {"is","are","est","sont"}:
        return "SIMPLE"
    raise ValueError((text, finite, head, language))
