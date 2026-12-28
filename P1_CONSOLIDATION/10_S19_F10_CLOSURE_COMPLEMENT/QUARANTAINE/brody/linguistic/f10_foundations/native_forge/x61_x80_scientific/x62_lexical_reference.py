import json

def written_words(text, language):
    start = None
    for i, char in enumerate(text + " "):
        if char.isalpha() or (char in "'’" and start is not None and text[i+1:i+2].isalpha()):
            if start is None:
                start = i
        elif start is not None:
            word=text[start:i]
            prefix, apostrophe, suffix=word.replace("?","'").partition("'")
            if language=="fr" and apostrophe and suffix and prefix.lower() in ("l","j","n","m","t","s","d","c","qu"):
                cut=start+len(prefix)+1
                yield text[start:cut], [start,cut]
                yield text[cut:i], [cut,i]
            else:
                yield word, [start,i]
            start = None

def english_reference(word):
    # Closed written paradigms: number here is agreement, not referent count.
    grammar = {
        "the":[("determiner","","")], "a":[("determiner","","sg")], "an":[("determiner","","sg")],
        "this":[("determiner","","sg"),("pronoun","","sg")],
        "that":[("determiner","","sg"),("pronoun","","sg")],
        "these":[("determiner","","pl"),("pronoun","","pl")],
        "those":[("determiner","","pl"),("pronoun","","pl")],
        "i":[("pronoun","1","sg")], "you":[("pronoun","2","")],
        "he":[("pronoun","3","sg")], "she":[("pronoun","3","sg")], "it":[("pronoun","3","sg")],
        "we":[("pronoun","1","pl")], "they":[("pronoun","3","pl")],
    }
    return [dict(surface_form=word,lemma=word,lang="en",pos=pos,mood="",tense="",person=person,
                 number=number,gender="",morpho_tag="",source_id="native_en_closed_class")
            for pos,person,number in grammar.get(word,())]

def canonical(unit):
    return {key:sorted(json.dumps(row, sort_keys=True, ensure_ascii=False) for row in val)
            if key in {"analyses","senses"} else val for key,val in unit.items()}

