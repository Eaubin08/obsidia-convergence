"""Lexically witnessed adverbial sequences at a post-predicate boundary."""
from functools import lru_cache

from .lexical_corpus import get_senses_and_synonyms, lookup_surface_form

_NOMINAL = {"noun", "nom", "adj", "adjective", "adjectif", "pron", "pronoun"}


@lru_cache(maxsize=8192)
def _adverb_evidence(word, language):
    senses = get_senses_and_synonyms(word, language)
    if not any(sense.pos.lower() == "adv" for sense in senses):
        return False, False
    forms = lookup_surface_form(word, lang=language)
    return True, not any(entry.pos.lower() in _NOMINAL for entry in (*senses, *forms))


def fronted_adverb(words, language):
    """An isolated, lexically non-nominal adverb before the first comma."""
    if len(words) >= 3 and words[1] == "," and _adverb_evidence(words[0], language)[1]:
        return words[0]
    return None


def is_adverbial_run(words, language, fronted=None):
    """Require independent adverb evidence throughout a bounded postverbal run.

    An exclusive adverb can anchor the run in any position. An isolated lead
    adverb from the same sentence can anchor its detached realization.
    Single postverbal words remain open.
    """
    if len(words) < 2:
        return False
    evidence = [_adverb_evidence(word, language) for word in words]
    return (all(adverb for adverb, _ in evidence)
            and (fronted is not None or any(exclusive for _, exclusive in evidence)))
