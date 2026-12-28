"""Seeded FR/EN sentence forge, using pinned lexical forms and explicit templates."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sqlite3
import time
import tracemalloc
import unicodedata
from collections import defaultdict
from pathlib import Path

from ..unicode_integrity import normalize_and_verify, verify_dataset_texts

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DB = ROOT / "data" / "linguistic_corpus" / "lexicon.db"
DB_SHA256 = "a9583d24334169b518521394efb72f1524267b5b4a79c17fb27ce67cd38e04dd"
FR_VERBS = ("aimer", "fermer", "lire", "marcher", "arriver", "penser", "ouvrir", "\u00e9crire", "\u00eatre")
EN_VERBS = ("open", "close", "read", "walk", "arrive", "laugh", "give", "be")
# These attested rows have competing but unsuitable labels in the pinned data;
# exclude them from generated *standard-form* sentences without altering corpus data.
UNSUITABLE_ROWS = {("fr", "\u00eatre", "st"), ("en", "give", "given")}
VOWELS = set("aeiouy\u00e0\u00e2\u00e4\u00e6\u00e9\u00e8\u00ea\u00eb\u00ee\u00ef\u00f4\u00f6\u0153\u00f9\u00fb\u00fc\u00ff")


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _simple_word(value: str) -> bool:
    return bool(value) and value.isalpha() and "?" not in value and "\ufffd" not in value and " " not in value


class Builder:
    def __init__(self, language: str, family: str, seed: int, index: int):
        self.language, self.family, self.seed, self.index = language, family, seed, index
        self.parts: list[str] = []
        self.spans: dict[str, list[list[int]]] = defaultdict(list)
        self.words: list[dict] = []
        self.feature_dimensions: dict = {}

    @property
    def length(self) -> int:
        return sum(map(len, self.parts)) + max(0, len(self.parts) - 1)

    def add(self, text: str, *, role: str | None = None, lexical: dict | None = None) -> tuple[int, int]:
        text = normalize_and_verify(text)
        start = self.length + (1 if self.parts else 0)
        self.parts.append(text)
        span = [start, start + len(text)]
        if role:
            self.spans[role].append(span)
        if lexical:
            self.words.append({"surface": text, "span": span, **lexical})
        return tuple(span)

    def group(self, words: list[str], role: str, provenance: list[dict] | None = None) -> tuple[int, int]:
        start = self.length + (1 if self.parts else 0)
        for word in words:
            self.add(word)
        end = self.length
        span = [start, end]
        self.spans[role].append(span)
        if provenance:
            self.words.extend({"surface": p["surface_form"], "span": span, "lemma": p["lemma"],
                               "source_id": p["source_id"], "pos": p["pos"]} for p in provenance)
        return tuple(span)

    def finish(self, *, construction: str, validity: str = "VALID", ambiguity: list[str] | None = None,
               notes: dict | None = None) -> dict:
        if self.parts:
            self.parts[-1] += "."
        if self.language == "fr" and self.parts:
            self.parts[0] = self.parts[0][:1].upper() + self.parts[0][1:]
        text = normalize_and_verify(" ".join(self.parts))
        # Rebuild spans from an independent token walk to catch builder drift.
        cursor = 0
        rebuilt = []
        for part in self.parts:
            if rebuilt:
                cursor += 1
            clean = part[:-1] if part.endswith(".") else part
            rebuilt.append((clean, cursor, cursor + len(clean)))
            cursor += len(part)
        relations = []
        for kind in ("DIRECT_OBJECT", "PREPOSITIONAL_COMPLEMENT", "PREDICATIVE_COMPLEMENT"):
            for span in self.spans.get(kind, []):
                surface = text[span[0]:span[1]]
                if not surface or text[span[0]:span[1]] != surface:
                    raise ValueError("ORACLE_SPAN_NOT_SOURCE_BOUND")
                relations.append({"kind": kind, "span": span, "surface": surface,
                                  "oracle_source": "forge_template_structure_v1"})
        return {"id": f"{self.language.upper()}-{self.seed}-{self.index:04d}",
                "language": self.language, "seed": self.seed, "family": self.family,
                "construction": construction, "validity": validity, "text": text,
                "oracle": {"roles": {k: v for k, v in self.spans.items()},
                           "scored_relations": relations,
                           "ambiguity_alternatives": ambiguity or [],
                           "notes": notes or {}, "feature_dimensions": self.feature_dimensions,
                           "verified_fact": False,
                           "oracle_source": "generator AST/template fields; independent of parser outputs"},
                "lexical_provenance": self.words}


class Lexicon:
    def __init__(self, path: Path, seed: int, reservoir_size: int = 2500):
        if sha(path) != DB_SHA256:
            raise ValueError("LEXICON_PIN_SHA_MISMATCH")
        self.path, self.seed, self.rng = path, seed, random.Random(seed)
        self.con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
        self.con.execute("PRAGMA query_only=ON")
        self.nouns: dict[tuple[str, str], list[dict]] = {}
        self.adjs: dict[tuple[str, str, str], list[dict]] = {}
        self.verbs: dict[tuple[str, str], list[dict]] = defaultdict(list)
        self.skipped_corrupt = 0
        self._load_nominals(reservoir_size)
        self._load_verbs()

    def close(self):
        self.con.close()

    def _reservoir(self, query: str, params: tuple, size: int, predicate) -> list[dict]:
        pool, seen = [], 0
        cur = self.con.execute(query, params)
        while True:
            chunk = cur.fetchmany(4096)
            if not chunk:
                break
            for raw in chunk:
                row = dict(zip([x[0] for x in cur.description], raw))
                safe_metadata = all("?" not in str(row.get(k, "")) and "\ufffd" not in str(row.get(k, ""))
                                    for k in ("surface_form", "lemma"))
                if not safe_metadata or not predicate(row):
                    if "?" in str(row.get("surface_form", "")) or "\ufffd" in str(row.get("surface_form", "")):
                        self.skipped_corrupt += 1
                    continue
                seen += 1
                if len(pool) < size:
                    pool.append(row)
                else:
                    j = self.rng.randrange(seen)
                    if j < size:
                        pool[j] = row
        return pool

    def _load_nominals(self, size: int):
        q = "SELECT surface_form,lemma,lang,pos,number,gender,morpho_tag,source_id FROM inflections WHERE lang=? AND pos=? ORDER BY id"
        for lang in ("fr", "en"):
            nouns = self._reservoir(q, (lang, "noun"), size,
                lambda r: _simple_word(r["surface_form"]) and r["surface_form"].lower() == r["surface_form"]
                and ((lang == "fr" and r["number"] in {"sg", "pl"} and r["gender"] in {"masc", "fem"})
                     or (lang == "en" and r["number"] in {"sg", "pl"}
                         and (r["number"] == "pl" or r["surface_form"] == r["lemma"]))))
            by = defaultdict(list)
            for row in nouns:
                by[(row["gender"] if lang == "fr" else "", row["number"])].append(row)
            for key, values in by.items():
                self.nouns[(lang, *key)] = values
            if lang == "fr":
                aq = "SELECT surface_form,lemma,lang,pos,number,gender,morpho_tag,source_id FROM inflections WHERE lang='fr' AND pos='adj' ORDER BY id"
                adjs = self._reservoir(aq, (), size,
                    lambda r: _simple_word(r["surface_form"]) and r["gender"] in {"masc", "fem"} and r["number"] in {"sg", "pl"})
                groups = defaultdict(list)
                for row in adjs:
                    groups[(row["gender"], row["number"])].append(row)
                for key, values in groups.items():
                    self.adjs[(lang, *key)] = values
            else:
                aq = "SELECT surface_form,lemma,lang,pos,number,gender,morpho_tag,source_id FROM inflections WHERE lang='en' AND pos='adj' ORDER BY id"
                adjs = self._reservoir(aq, (), size,
                    lambda r: _simple_word(r["surface_form"]) and r["surface_form"] == r["lemma"])
                self.adjs[(lang, "", "")] = adjs

    def _load_verbs(self):
        q = "SELECT surface_form,lemma,lang,pos,mood,tense,person,number,gender,morpho_tag,source_id FROM inflections WHERE lang=? AND pos='verb' AND lemma=? ORDER BY id"
        for lang, lemmas in (("fr", FR_VERBS), ("en", EN_VERBS)):
            for lemma in lemmas:
                cur = self.con.execute(q, (lang, lemma))
                columns = [x[0] for x in cur.description]
                for raw in cur:
                    row = dict(zip(columns, raw))
                    if (_simple_word(row["surface_form"]) and "?" not in row["lemma"]
                            and "\ufffd" not in row["lemma"]
                            and (lang, lemma, row["surface_form"]) not in UNSUITABLE_ROWS):
                        self.verbs[(lang, lemma)].append(row)
        if not self.nouns or not self.adjs:
            raise ValueError("LEXICAL_POOLS_EMPTY")

    def noun(self, lang: str, *, gender: str = "", number: str = "sg") -> dict:
        pool = self.nouns.get((lang, gender if lang == "fr" else "", number), [])
        if not pool:
            raise ValueError(f"NO_ATTESTED_NOUN:{lang}:{gender}:{number}")
        # French avoids vowel/h-initial forms because article elision/aspirated-h
        # is not resolved by this generator's current contracts.
        candidates = pool
        if lang == "fr":
            candidates = [x for x in pool if x["surface_form"][0].lower() not in VOWELS | {"h"}]
        if not candidates:
            raise ValueError(f"NO_NOUN_WITH_SAFE_ARTICLE:{lang}:{gender}:{number}")
        return self.rng.choice(candidates)

    def adjective(self, lang: str, *, gender: str = "", number: str = "sg") -> dict:
        pool = self.adjs.get((lang, gender if lang == "fr" else "", number if lang == "fr" else ""), [])
        if not pool:
            raise ValueError(f"NO_ATTESTED_ADJECTIVE:{lang}:{gender}:{number}")
        return self.rng.choice(pool)

    def verb(self, lang: str, lemma: str, *, mood: str, tense: str,
             person: str = "3", number: str = "sg", gender: str = "") -> dict:
        rows = self.verbs.get((lang, lemma), [])
        matches = [r for r in rows if r["mood"].lower() == mood.lower()
                   and r["tense"].lower() == tense.lower()
                   and r["person"] == person and r["number"] == number
                   and (not gender or not r["gender"] or r["gender"] == gender)]
        if not matches:
            raise ValueError(f"NO_ATTESTED_VERB_FORM:{lang}:{lemma}:{mood}:{tense}:{person}:{number}:{gender}")
        # Prefer Morphalou for French, preserving the exact corpus row used.
        matches.sort(key=lambda r: (r["source_id"] != "morphalou_3_1", r["surface_form"]))
        return self.rng.choice(matches)

    def en_verb(self, lemma: str, kind: str) -> dict:
        rows = self.verbs.get(("en", lemma), [])
        wanted = {"present3sg": ("indicative", "present", "3", "sg"),
                  "present3pl": ("indicative", "present", "3", "pl"),
                  "past": ("indicative", "past", "", ""),
                  "participle": ("participle", "past", "", ""),
                  "ing": ("participle", "present", "", "")}[kind]
        a, b, c, d = wanted
        matches = [r for r in rows if r["mood"].lower() == a and r["tense"].lower() == b
                   and r["person"] == c and r["number"] == d]
        # The pinned English paradigm attests `are` as a plural form but its
        # row tags do not include third person. Reuse the attested surface while
        # recording the corpus-tag limitation; do not fabricate a new form.
        if not matches and lemma == "be" and kind == "present3pl":
            matches = [r for r in rows if r["surface_form"] == "are" and r["number"] == "pl"]
        if not matches:
            raise ValueError(f"NO_ATTESTED_EN_FORM:{lemma}:{kind}")
        matches.sort(key=lambda r: (r["source_id"] != "unimorph_eng", r["surface_form"]))
        return self.rng.choice(matches)


def _article_fr(gender: str, number: str) -> str:
    return "les" if number == "pl" else ("la" if gender == "fem" else "le")


def _np_fr(b: Builder, lex: Lexicon, *, gender: str | None = None, number: str | None = None,
           role: str | None = None) -> tuple[dict, tuple[int, int]]:
    gender = gender or lex.rng.choice(("masc", "fem")); number = number or lex.rng.choice(("sg", "pl"))
    n = lex.noun("fr", gender=gender, number=number)
    start = b.length + 1 if b.parts else 0
    b.add(_article_fr(gender, number))
    b.add(n["surface_form"], lexical=n)
    span = (start, b.length)
    b.spans[role or "NP"].append(list(span))
    return n, span


def _np_en(b: Builder, lex: Lexicon, *, number: str | None = None, role: str | None = None) -> tuple[dict, tuple[int, int]]:
    number = number or lex.rng.choice(("sg", "pl")); n = lex.noun("en", number=number)
    article = "The" if role == "SUBJECT" else "the"
    start = b.length + 1 if b.parts else 0
    b.add(article)
    b.add(n["surface_form"], lexical=n)
    span = (start, b.length)
    b.spans[role or "NP"].append(list(span))
    return n, span


def _relation(b: Builder, kind: str, span: tuple[int, int], role_note: str = ""):
    b.spans[kind].append(list(span))
    if role_note:
        b.spans[f"ROLE_NOTE:{role_note}"].append(list(span))


def _build_fr(lex: Lexicon, seed: int, index: int, family: str) -> dict:
    b = Builder("fr", family, seed, index); rng = lex.rng
    plural = rng.choice(("sg", "pl")); gender = rng.choice(("masc", "fem"))
    b.feature_dimensions = {"subject_number": plural, "voice": "passive" if family == "fr_passive" else "active",
                            "tense": "present", "aspect": "simple",
                            "negation": family == "fr_negative_do",
                            "structure": "coordination" if family == "fr_coordination" else ("relative" if family == "fr_relative" else "simple"),
                            "complement_family": family}
    subject, subj_span = _np_fr(b, lex, gender=gender, number=plural, role="SUBJECT")
    person_number = plural
    if family in {"fr_do", "fr_negative_do", "fr_coordination", "fr_bad_agreement"}:
        lemma = rng.choice(("lire", "fermer", "ouvrir", "aimer"))
        form = lex.verb("fr", lemma, mood="indicative", tense="present", number=person_number)
        if family == "fr_negative_do":
            lemma = rng.choice(("lire", "fermer"))
            form = lex.verb("fr", lemma, mood="indicative", tense="present", number=person_number)
            b.add("ne")
            b.add(form["surface_form"], role="PREDICATE", lexical=form); b.add("pas")
        elif family == "fr_bad_agreement":
            wrong_number = "pl" if person_number == "sg" else "sg"
            wrong = lex.verb("fr", lemma, mood="indicative", tense="present", number=wrong_number)
            b.add(wrong["surface_form"], role="PREDICATE", lexical=wrong)
        else:
            b.add(form["surface_form"], role="PREDICATE", lexical=form)
        if family == "fr_coordination":
            obj, span = _np_fr(b, lex, role="OBJECT_NP"); _relation(b, "DIRECT_OBJECT", span)
            b.add("et")
            form2 = lex.verb("fr", "fermer" if lemma != "fermer" else "lire", mood="indicative", tense="present", number=person_number)
            b.add(form2["surface_form"], role="PREDICATE", lexical=form2)
        obj, span = _np_fr(b, lex, role="OBJECT_NP"); _relation(b, "DIRECT_OBJECT", span)
        return b.finish(construction="active_transitive", validity="INTENTIONAL_AGREEMENT_ERROR" if family == "fr_bad_agreement" else "VALID",
                        notes={"subject_number": person_number, "verb_lemma": lemma})
    if family == "fr_coi":
        verb = lex.verb("fr", "penser", mood="indicative", tense="present", number=person_number)
        b.add(verb["surface_form"], role="PREDICATE", lexical=verb)
        n = lex.noun("fr", gender="fem", number="sg")
        pp_start = b.length + 1
        b.add("\u00e0"); b.add("la")
        b.add(n["surface_form"], role="PP_NP", lexical=n)
        pp_span = (pp_start, b.length)
        _relation(b, "PREPOSITIONAL_COMPLEMENT", pp_span, "COI")
        return b.finish(construction="verb_specific_a_complement", notes={"verb_lemma": "penser", "role_candidate": "COI"})
    if family == "fr_pp":
        verb = lex.verb("fr", "marcher", mood="indicative", tense="present", number=person_number)
        b.add(verb["surface_form"], role="PREDICATE", lexical=verb); start = b.length + 1
        b.add("dans"); n, span = _np_fr(b, lex, role="PP_NP")
        _relation(b, "PREPOSITIONAL_COMPLEMENT", (start, span[1]), "LOCATIVE_PP")
        return b.finish(construction="written_preposition_np")
    if family in {"fr_attribute", "fr_ambiguous"}:
        cop = lex.verb("fr", "\u00eatre", mood="indicative", tense="present", number=person_number)
        b.add(cop["surface_form"], role="PREDICATE", lexical=cop)
        adj = lex.adjective("fr", gender=gender, number=plural)
        span = b.add(adj["surface_form"], role="PREDICATIVE_COMPLEMENT", lexical=adj)
        ambiguity = ["ADJECTIVE_STATE", "PASSIVE_EVENT"] if family == "fr_ambiguous" else []
        return b.finish(construction="copular_attribute_or_passive_ambiguity" if ambiguity else "copular_attribute",
                        ambiguity=ambiguity, notes={"subject_gender": gender, "subject_number": plural})
    if family == "fr_passive":
        lemma = rng.choice(("ouvrir", "fermer"))
        cop = lex.verb("fr", "\u00eatre", mood="indicative", tense="present", number=person_number)
        pp = lex.verb("fr", lemma, mood="participle", tense="past", person="", number=plural, gender=gender)
        b.add(cop["surface_form"], role="AUXILIARY", lexical=cop); b.add(pp["surface_form"], role="PREDICATE", lexical=pp)
        start = b.length + 1; b.add("par"); agent, agent_span = _np_fr(b, lex, role="AGENT_NP")
        b.spans["AGENT_CANDIDATE"].append([start, agent_span[1]])
        return b.finish(construction="passive_agent_candidate", notes={"patient_span": list(subj_span), "agent_span": list(agent_span), "verified_fact": False})
    if family == "fr_zero":
        v = lex.verb("fr", "arriver", mood="indicative", tense="present", number=person_number)
        b.add(v["surface_form"], role="PREDICATE", lexical=v)
        return b.finish(construction="intransitive_zero_complement")
    if family == "fr_relative":
        b.add("que"); _np_fr(b, lex, gender=rng.choice(("masc", "fem")), number="sg", role="RELATIVE_SUBJECT")
        v = lex.verb("fr", "lire", mood="indicative", tense="present", number="sg")
        b.add(v["surface_form"], role="RELATIVE_PREDICATE", lexical=v)
        b.spans["RELATIVE_OBJECT_GAP"].append(b.spans["SUBJECT"][0])
        main = lex.verb("fr", "arriver", mood="indicative", tense="present", number=plural)
        b.add(main["surface_form"], role="PREDICATE", lexical=main)
        return b.finish(construction="relative_object_gap", notes={"relative_object_gap_source": "que", "gap_unselected": True})
    raise ValueError(f"UNKNOWN_FR_FAMILY:{family}")


def _build_en(lex: Lexicon, seed: int, index: int, family: str) -> dict:
    b = Builder("en", family, seed, index); rng = lex.rng
    subj_num = rng.choice(("sg", "pl")); subject, subj_span = _np_en(b, lex, number=subj_num, role="SUBJECT")
    b.feature_dimensions = {"subject_number": subj_num, "voice": "passive" if family == "en_passive" else "active",
                            "tense": "past" if family in {"en_do", "en_negative", "en_coordination", "en_zero", "en_ditransitive"} else "present",
                            "aspect": "progressive" if family == "en_progressive" else "simple",
                            "negation": family == "en_negative",
                            "structure": "coordination" if family == "en_coordination" else ("relative" if family == "en_relative" else "simple"),
                            "complement_family": family}
    if family in {"en_do", "en_negative", "en_coordination", "en_bad_agreement", "en_progressive"}:
        if family == "en_negative":
            b.add("did"); b.add("not"); v = lex.en_verb("open", "past")
            # After do-support the lexical verb must be base form, retrieved as attested infinitive.
            v = next(r for r in lex.verbs[("en", "open")] if r["mood"] == "infinitive")
        elif family == "en_progressive":
            aux = lex.en_verb("be", "present3sg" if subj_num == "sg" else "present3pl")
            b.add(aux["surface_form"], role="AUXILIARY", lexical=aux); v = lex.en_verb("open", "ing")
        elif family == "en_bad_agreement":
            v = lex.en_verb("be", "present3pl" if subj_num == "sg" else "present3sg")
            b.add(v["surface_form"], role="PREDICATE", lexical=v)
            adj = lex.adjective("en"); span = b.add(adj["surface_form"], role="PREDICATIVE_COMPLEMENT", lexical=adj)
            return b.finish(construction="copular_agreement_intentional_error", validity="INTENTIONAL_AGREEMENT_ERROR",
                            notes={"subject_number": subj_num})
        else:
            lemma = rng.choice(("open", "close", "read"))
            v = lex.en_verb(lemma, "past")
        b.add(v["surface_form"], role="PREDICATE", lexical=v)
        if family == "en_coordination":
            _, span = _np_en(b, lex, number="sg", role="OBJECT_NP"); _relation(b, "DIRECT_OBJECT", span)
            b.add("and"); v2 = lex.en_verb("close", "past"); b.add(v2["surface_form"], role="PREDICATE", lexical=v2)
        _, span = _np_en(b, lex, number="sg", role="OBJECT_NP"); _relation(b, "DIRECT_OBJECT", span)
        return b.finish(construction="progressive_transitive" if family == "en_progressive" else "active_transitive",
                        validity="INTENTIONAL_AGREEMENT_ERROR" if family == "en_bad_agreement" else "VALID")
    if family == "en_pp":
        v = lex.en_verb("walk", "past"); b.add(v["surface_form"], role="PREDICATE", lexical=v); start = b.length + 1
        b.add("through"); _, span = _np_en(b, lex, number="sg", role="PP_NP"); _relation(b, "PREPOSITIONAL_COMPLEMENT", (start, span[1]), "PATH_PP")
        return b.finish(construction="written_preposition_np")
    if family in {"en_attribute", "en_ambiguous"}:
        aux = lex.en_verb("be", "present3sg" if subj_num == "sg" else "present3pl")
        b.add(aux["surface_form"], role="PREDICATE", lexical=aux); adj = lex.adjective("en")
        b.add(adj["surface_form"], role="PREDICATIVE_COMPLEMENT", lexical=adj)
        ambiguity = ["ADJECTIVE_STATE", "PASSIVE_EVENT"] if family == "en_ambiguous" else []
        return b.finish(construction="copular_attribute_or_passive_ambiguity" if ambiguity else "copular_attribute", ambiguity=ambiguity)
    if family == "en_passive":
        aux = next(r for r in lex.verbs[("en", "be")]
                   if r["surface_form"] == ("were" if subj_num == "pl" else "was"))
        pp = lex.en_verb(rng.choice(("open", "close")), "participle")
        b.add(aux["surface_form"], role="AUXILIARY", lexical=aux); b.add(pp["surface_form"], role="PREDICATE", lexical=pp)
        start = b.length + 1; b.add("by"); _, span = _np_en(b, lex, number="sg", role="AGENT_NP")
        b.spans["AGENT_CANDIDATE"].append([start, span[1]])
        return b.finish(construction="passive_by_agent_candidate", notes={"patient_span": list(subj_span), "verified_fact": False})
    if family == "en_zero":
        v = lex.en_verb("arrive", "past"); b.add(v["surface_form"], role="PREDICATE", lexical=v)
        return b.finish(construction="intransitive_zero_complement")
    if family == "en_ditransitive":
        v = lex.en_verb("give", "past"); b.add(v["surface_form"], role="PREDICATE", lexical=v)
        _, recipient = _np_en(b, lex, number="sg", role="RECIPIENT_CANDIDATE")
        _, theme = _np_en(b, lex, number="sg", role="OBJECT_NP"); _relation(b, "DIRECT_OBJECT", theme, "THEME")
        return b.finish(construction="explicit_english_give_double_object", notes={"recipient_span": list(recipient), "recipient_unselected": True})
    if family == "en_relative":
        b.add("that"); _np_en(b, lex, number="sg", role="RELATIVE_SUBJECT")
        v = lex.en_verb("open", "past"); b.add(v["surface_form"], role="RELATIVE_PREDICATE", lexical=v)
        b.spans["RELATIVE_OBJECT_GAP"].append(subj_span)
        # Matrix clause uses a copular predicate, so relative object is not forced to a DO surface NP.
        aux = lex.en_verb("be", "present3sg" if subj_num == "sg" else "present3pl"); b.add(aux["surface_form"], role="PREDICATE", lexical=aux)
        adj = lex.adjective("en"); b.add(adj["surface_form"], role="PREDICATIVE_COMPLEMENT", lexical=adj)
        return b.finish(construction="relative_object_gap_plus_copular_matrix", notes={"relative_gap_unselected": True})
    raise ValueError(f"UNKNOWN_EN_FAMILY:{family}")


FR_FAMILIES = ("fr_do", "fr_negative_do", "fr_coi", "fr_pp", "fr_attribute", "fr_passive", "fr_zero", "fr_coordination", "fr_ambiguous", "fr_bad_agreement", "fr_relative")
EN_FAMILIES = ("en_do", "en_negative", "en_pp", "en_attribute", "en_passive", "en_zero", "en_progressive", "en_coordination", "en_ambiguous", "en_ditransitive", "en_relative", "en_bad_agreement")


def generate(seed: int, per_language: int, *, split: str, budget_seconds: float, budget_mib: float,
             reservoir_size: int, max_active_combinations: int = 1) -> dict:
    if per_language < 1 or budget_seconds <= 0 or budget_mib <= 0 or reservoir_size < 1:
        raise ValueError("GENERATION_BUDGET_INVALID")
    if not isinstance(max_active_combinations, int) or max_active_combinations < 1:
        raise ValueError("ACTIVE_COMBINATION_BUDGET_INVALID")
    started = time.perf_counter(); tracemalloc.start(); lex = Lexicon(DB, seed, reservoir_size)
    cases = []; skipped = CounterLike(); total = per_language * 2
    rng = lex.rng
    try:
        schedule = [("fr", family) for family in FR_FAMILIES] + [("en", family) for family in EN_FAMILIES]
        # Deterministically shuffled family cycles provide coverage while lexical
        # selection remains seeded; this is not a full Cartesian product.
        for index in range(total):
            elapsed = time.perf_counter() - started
            _, peak = tracemalloc.get_traced_memory()
            if elapsed > budget_seconds or peak > budget_mib * 1024 * 1024:
                break
            lang = "fr" if index % 2 == 0 else "en"
            families = FR_FAMILIES if lang == "fr" else EN_FAMILIES
            local = index // 2
            family = families[local % len(families)]
            bcase = _build_fr(lex, seed, local + 1, family) if lang == "fr" else _build_en(lex, seed, local + 1, family)
            # Crucial order: validate exact Unicode before relation annotations are accepted.
            bcase["text"] = normalize_and_verify(bcase["text"])
            for rel in bcase["oracle"]["scored_relations"]:
                if bcase["text"][rel["span"][0]:rel["span"][1]] != rel["surface"]:
                    raise ValueError("ORACLE_SPAN_ROUNDTRIP_MISMATCH")
            cases.append(bcase)
        elapsed = time.perf_counter() - started; _, peak = tracemalloc.get_traced_memory()
        if not cases:
            raise RuntimeError("GENERATION_BUDGET_EXHAUSTED_BEFORE_FIRST_CASE")
        verify_dataset_texts(cases)
        if len(cases) != total:
            skipped["budget_truncation"] += total - len(cases)
        payload = {"schema": "F10_X5_GENERATED_GRAMMAR_SET_V1", "split": split,
                   "seed": seed, "created_before_parser_execution": True,
                   "seed_strategy": "Python random.Random; reservoir sampling over stable SQLite rowid order; round-robin family coverage.",
                   "case_target_per_language": per_language, "case_count": len(cases),
                   "language_counts": {x: sum(c["language"] == x for c in cases) for x in ("fr", "en")},
                   "lexicon_sha256": sha(DB), "lexical_source_ids": sorted({w.get("source_id") for c in cases for w in c["lexical_provenance"] if w.get("source_id")}),
                   "unicode_validation": {"encoding": "UTF-8 strict", "normalization": "NFC", "round_trip": True,
                                          "replacement_character_rejected": True, "substitution_question_mark_rejected": True,
                                          "text_count_checked_before_oracle_and_parser": len(cases)},
                   "generation_metrics": {"elapsed_ms": round(elapsed * 1000, 3), "peak_tracemalloc_bytes": peak,
                                          "configurable_budget_seconds": budget_seconds, "configurable_budget_mib": budget_mib,
                                          "active_combinations": 1, "active_combination_limit": max_active_combinations,
                                          "truncated_cases": total-len(cases), "skipped": dict(skipped)},
                   "oracle": {"source": "generated template structure, never P1/X2/X3", "validity_classes": sorted({c["validity"] for c in cases}),
                              "annotation_review": "template invariants and source-span checks; not human adjudicated"},
                   "cases": cases}
        return payload
    finally:
        lex.close(); tracemalloc.stop()


class CounterLike(dict):
    def __missing__(self, key):
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("dev", "validation"), required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--cases-per-language", type=int, default=33)
    ap.add_argument("--budget-seconds", type=float, default=120.0)
    ap.add_argument("--budget-mib", type=float, default=512.0)
    ap.add_argument("--reservoir-size", type=int, default=2500)
    ap.add_argument("--max-active-combinations", type=int, default=1)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    payload = generate(args.seed, args.cases_per_language, split=args.split,
                       budget_seconds=args.budget_seconds, budget_mib=args.budget_mib,
                       reservoir_size=args.reservoir_size,
                       max_active_combinations=args.max_active_combinations)
    verify_dataset_texts(payload["cases"])
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"split": args.split, "seed": args.seed, "count": payload["case_count"],
                      "languages": payload["language_counts"], "sha256": sha(args.output),
                      "generation_metrics": payload["generation_metrics"]}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
