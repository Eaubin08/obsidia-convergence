"""Source-bound analysis of written lexical units against a pinned corpus."""
import re

from brody.linguistic import lexical_corpus
from brody.linguistic.english_grammar import _DETERMINERS, _SUBJECTS
from brody.linguistic.french_grammar import _ELIDED_LETTERS

_EN_DEMONSTRATIVES = {"this":"sg", "that":"sg", "these":"pl", "those":"pl"}


def _units(text, language):
    for token in re.finditer(r"[^\W\d_]+(?:['’][^\W\d_]+)*", text):
        surface = token[0]
        prefix, mark, rest = surface.replace("’", "'").partition("'")
        if language == "fr" and mark and rest and prefix.lower() in _ELIDED_LETTERS:
            cut = token.start() + len(prefix) + 1
            yield text[token.start():cut], [token.start(), cut]
            yield text[cut:token.end()], [cut, token.end()]
        else:
            yield surface, list(token.span())


def _english_closed_form(word):
    if word in _DETERMINERS:
        number = _EN_DEMONSTRATIVES.get(word, "sg" if word in {"a","an"} else "")
        yield lexical_corpus.LinguisticAnalysis(word, word, "en", "determiner", number=number,
                                               source_id="native_en_closed_class")
        if word in _EN_DEMONSTRATIVES:
            yield lexical_corpus.LinguisticAnalysis(word, word, "en", "pronoun", number=number,
                                                   source_id="native_en_closed_class")
    if word in _SUBJECTS:
        person, number = _SUBJECTS[word]
        yield lexical_corpus.LinguisticAnalysis(word, word, "en", "pronoun", person=person,
                                               number=number or "", source_id="native_en_closed_class")


def analyze_lexical_text(text: str, *, language: str, include_senses: bool) -> list[dict]:
    language = language.lower()
    if language not in {'fr', 'en'}:
        raise ValueError('Expected an explicit FR or EN language')
    if not lexical_corpus.DB_PATH.is_file():
        raise FileNotFoundError(lexical_corpus.DB_PATH)
    units = []
    for surface, span in _units(text, language):
        lookup = surface.replace('’', "'") if language == 'fr' else surface
        analyses = lexical_corpus.lookup_surface_form(lookup, language)
        if not analyses and language == 'en':
            analyses = tuple(_english_closed_form(surface.lower()))
        unit = {'surface': surface, 'span': span, 'analyses': [item.to_dict() for item in analyses]}
        if include_senses:
            lemmas = sorted({item.lemma for item in analyses})
            unit['senses'] = [sense.to_dict() for lemma in lemmas for sense in lexical_corpus.get_senses_and_synonyms(lemma, language)]
        units.append(unit)
    return units
