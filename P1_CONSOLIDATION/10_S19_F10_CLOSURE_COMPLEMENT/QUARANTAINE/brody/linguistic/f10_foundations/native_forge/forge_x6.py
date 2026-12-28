"""Constrained pairwise FR/EN grammar forge layered on the immutable X5 AST oracle."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import sys
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
X5 = HERE.parent / "f10x5"
ROOT = HERE.parents[3]
# Package-relative imports replace historical path injection.
# Native package imports do not modify sys.path.

from . import grammar_forge_v1 as x5
from ..unicode_integrity import normalize_and_verify, verify_dataset_texts

PROFILE_SPECS = {
    "fr_argumental": {"lang":"fr","verb":"fermer","voice":["active","passive"],"complement":["direct","none","agent"],"tense":["present","imperfect","future","compound"],"aspect":["simple","compound"],"clause":["simple","coordination","relative"]},
    "fr_pp": {"lang":"fr","verb":"marcher","voice":["active"],"complement":["pp"],"tense":["present","imperfect","future"],"aspect":["simple"],"clause":["simple"]},
    "fr_coi": {"lang":"fr","verb":"penser","voice":["active"],"complement":["coi"],"tense":["present","imperfect"],"aspect":["simple"],"clause":["simple"]},
    "fr_copular": {"lang":"fr","verb":"etre","voice":["active"],"complement":["attribute"],"tense":["present","imperfect","future"],"aspect":["simple"],"clause":["simple"]},
    "fr_intransitive": {"lang":"fr","verb":"arriver","voice":["active"],"complement":["none"],"tense":["present","imperfect","future"],"aspect":["simple"],"clause":["simple"]},
    "en_argumental": {"lang":"en","verb":"close","voice":["active","passive"],"complement":["direct","none","agent"],"tense":["present","past","future"],"aspect":["simple","progressive","perfect"],"clause":["simple","coordination","relative"]},
    "en_pp": {"lang":"en","verb":"walk","voice":["active"],"complement":["pp"],"tense":["present","past","future"],"aspect":["simple","progressive"],"clause":["simple"]},
    "en_copular": {"lang":"en","verb":"be","voice":["active"],"complement":["attribute"],"tense":["present","past"],"aspect":["simple"],"clause":["simple"]},
    "en_ditransitive": {"lang":"en","verb":"give","voice":["active"],"complement":["recipient_theme"],"tense":["present","past"],"aspect":["simple"],"clause":["simple"]},
    "en_intransitive": {"lang":"en","verb":"arrive","voice":["active"],"complement":["none"],"tense":["present","past","future"],"aspect":["simple"],"clause":["simple"]},
    "en_read_ambiguous": {"lang":"en","verb":"read","voice":["active"],"complement":["direct"],"tense":["present","past"],"aspect":["simple"],"clause":["simple"]},
}

PERSON_NUMBERS = {
    "fr": [("1","pl"),("2","sg"),("2","pl"),("3","sg"),("3","pl")],
    "en": [("1","sg"),("1","pl"),("3","sg"),("3","pl")],
}


def sha(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_x5_inputs() -> dict:
    manifest_path=HERE/"x5_reference_manifest.json"
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    source=Path(manifest["source"])
    if source.resolve()!=(HERE.parent/"f10x5").resolve():raise ValueError("X5_REFERENCE_ROOT_MISMATCH")
    if manifest.get("file_count")!=len(manifest.get("files",{})):raise ValueError("X5_REFERENCE_MANIFEST_COUNT_INVALID")
    for name,expected in manifest["files"].items():
        actual=sha(source/name)
        if actual!=expected:raise ValueError(f"X5_REFERENCE_SHA_MISMATCH:{name}")
    corpus=ROOT/"data"/"linguistic_corpus"/"lexicon.db"
    if sha(corpus)!=x5.DB_SHA256:raise ValueError("X5_CORPUS_SHA_MISMATCH")
    return {"manifest_sha256":sha(manifest_path),"manifest_file_count":manifest["file_count"],
            "corpus_sha256":x5.DB_SHA256,"corpus_size_bytes":corpus.stat().st_size}


def _allowed(config: dict) -> bool:
    spec=PROFILE_SPECS[config["profile"]]; lang=spec["lang"]
    if (config["person"],config["number"]) not in PERSON_NUMBERS[lang]: return False
    if config["subject_kind"]=="np" and config["person"]!="3": return False
    argumental=config["profile"] in {"fr_argumental","en_argumental"}
    if config["profile"]=="en_read_ambiguous" and config["number"]!="pl": return False
    if config["voice"]=="passive":
        if not argumental or config["complement"] not in {"agent","none"} or config["clause"]!="simple": return False
        if config["subject_kind"]!="np" or config["person"]!="3": return False
        if config["number"]!=config["object_number"]: return False
        if lang=="fr" and config["gender"]!=config["object_gender"]: return False
    elif config["complement"]=="agent": return False
    if config["complement"]=="direct" and (config["profile"] not in {"fr_argumental","en_argumental","en_read_ambiguous"} or config["voice"]!="active"): return False
    if config["clause"] in {"coordination","relative"}:
        if not argumental or config["voice"]!="active" or config["complement"]!="direct": return False
        if config["aspect"]!="simple" or config["tense"] not in {"present","past"}: return False
    if config["profile"]=="fr_argumental":
        if (config["tense"]=="compound") != (config["aspect"]=="compound"): return False
    elif config["aspect"]=="compound": return False
    if lang=="en":
        if config["tense"]=="future" and config["aspect"] not in {"simple","progressive"}: return False
        if config["voice"]=="passive" and config["aspect"]=="perfect": return False
        if config["voice"]=="passive" and config["tense"]=="future" and config["aspect"]!="simple": return False
    if not argumental:
        if config["voice"]!="active" or config["complement"]!=spec["complement"][0] or config["clause"]!="simple": return False
    return True


def _config_iter(profile: str):
    spec=PROFILE_SPECS[profile]; lang=spec["lang"]
    domains={"subject_kind":["np","pronoun"],"person":[p for p,_ in PERSON_NUMBERS[lang]],
      "number":["sg","pl"],"gender":["masc","fem"] if lang=="fr" else ["na"],
      "object_number":["sg","pl"],"object_gender":["masc","fem"] if lang=="fr" else ["na"],
      "tense":spec["tense"],"aspect":spec["aspect"],"voice":spec["voice"],
      "complement":spec["complement"],"clause":spec["clause"],"negation":[False,True],
      "interrogative":[False,True]}
    keys=tuple(domains)
    for values in itertools.product(*(domains[k] for k in keys)):
        config={"profile":profile,**dict(zip(keys,values)),"language":lang,"verb_lemma":spec["verb"]}
        if _allowed(config):
            passive_state_ambiguous=(config["voice"]=="passive" and config["complement"]=="none"
                                     and config["aspect"]=="simple")
            config["validity"]=("AMBIGUOUS" if profile=="en_read_ambiguous" or passive_state_ambiguous else "VALID")
            if profile=="en_read_ambiguous":
                config["ambiguity_alternatives"]=["READ_PRESENT_SIMPLE","READ_PAST_SIMPLE"]
            elif passive_state_ambiguous:
                config["ambiguity_alternatives"]=["PASSIVE_EVENT","RESULT_STATE"]
            yield config


def _pair_universe(configs: list[dict], dimensions: tuple[str,...]) -> set[tuple]:
    universe=set()
    for c in configs:
        for a,b in itertools.combinations(dimensions,2):
            universe.add((a,c[a],b,c[b]))
    return universe


def pairwise_configs(seed: int, *, budget_seconds: float=120.0, budget_mib: float=512.0) -> dict:
    started=time.perf_counter(); owns_trace=not tracemalloc.is_tracing()
    if owns_trace:tracemalloc.start()
    rng=random.Random(seed)
    selected=[]; coverage={}; profile_counts={}
    dims=("subject_kind","person","number","gender","object_number","object_gender","tense","aspect","voice","complement","clause","negation","interrogative")
    for profile in PROFILE_SPECS:
        candidates=list(_config_iter(profile))
        if not candidates: raise ValueError(f"NO_COMPATIBLE_CONFIGS:{profile}")
        rng.shuffle(candidates)
        target=_pair_universe(candidates,dims)
        uncovered=set(target); chosen=[]; signatures=[]; inverted=defaultdict(list)
        for i,c in enumerate(candidates):
            pairs=frozenset((a,c[a],b,c[b]) for a,b in itertools.combinations(dims,2))
            signatures.append(pairs)
            for pair in pairs: inverted[pair].append(i)
        while uncovered:
            elapsed=time.perf_counter()-started; _,peak=tracemalloc.get_traced_memory()
            if elapsed>budget_seconds or peak>budget_mib*1024*1024:
                break
            rare=min(uncovered,key=lambda pair:(len(inverted[pair]),repr(pair)))
            possible=inverted[rare]
            best=max(possible,key=lambda i:(len(signatures[i]&uncovered),json.dumps(candidates[i],sort_keys=True,ensure_ascii=True)))
            gain=signatures[best]&uncovered
            if not gain: raise RuntimeError(f"PAIRWISE_CANDIDATE_INDEX_INCONSISTENT:{profile}")
            chosen.append(candidates[best]); uncovered.difference_update(gain)
        covered=len(target)-len(uncovered)
        coverage[profile]={"compatible_configurations":len(candidates),
                           "feasible_pairwise_tuples":len(target),"covered_pairwise_tuples":covered,
                           "coverage_ratio":covered/len(target) if target else 1.0,
                           "uncovered_pairwise_tuples":len(uncovered)}
        profile_counts[profile]=len(chosen); selected.extend(chosen)
        if uncovered: break
    _,peak=tracemalloc.get_traced_memory()
    if owns_trace:tracemalloc.stop()
    return {"configs":selected,"coverage":coverage,"profile_counts":profile_counts,
            "generation":{"seed":seed,"elapsed_ms":round((time.perf_counter()-started)*1000,3),
             "peak_tracemalloc_bytes":peak,"configurable_budget_seconds":budget_seconds,
             "configurable_budget_mib":budget_mib,"active_combinations":1}}


def _np(b, lex, lang, *, gender, number, role, article_case=False):
    start=b.length+(1 if b.parts else 0)
    if lang=="fr":
        article=x5._article_fr(gender,number)
        b.add(article)
        noun=lex.noun("fr",gender=gender,number=number)
    else:
        b.add("The" if role=="SUBJECT" and not b.parts else "the")
        noun=lex.noun("en",number=number)
    b.add(noun["surface_form"],lexical=noun)
    span=(start,b.length); b.spans[role].append(list(span))
    return noun,span


def _pronoun(lang,person,number,gender):
    if lang=="fr":
        table={("1","pl"):"nous",("2","sg"):"tu",("2","pl"):"vous",
               ("3","sg"):"elle" if gender=="fem" else "il",
               ("3","pl"):"elles" if gender=="fem" else "ils"}
    else:
        table={("1","sg"):"I",("1","pl"):"we",("3","sg"):"she" if gender=="fem" else "he",
               ("3","pl"):"they"}
    try:return table[(person,number)]
    except KeyError as exc:raise ValueError("PRONOUN_CELL_NOT_SUPPORTED") from exc


def _subject(b,lex,c):
    start=b.length+(1 if b.parts else 0)
    if c["subject_kind"]=="np":
        row,span=_np(b,lex,c["language"],gender=c["gender"],number=c["number"],role="SUBJECT")
        return row,span
    surface=_pronoun(c["language"],c["person"],c["number"],c["gender"])
    if c["language"]=="en" and not b.parts:surface=surface[:1].upper()+surface[1:]
    span=b.add(surface,role="SUBJECT_PRONOUN")
    b.spans["SUBJECT"].append(list(span))
    return {"lemma":surface.lower(),"surface_form":surface,"gender":c["gender"],"number":c["number"],"person":c["person"],"source_id":"closed_subject_pronoun"},span


def _fr_form(lex,lemma,c,*,gender="",mood="indicative",tense=None,person=None,number=None):
    tense=tense or {"present":"present","imperfect":"imperfect","future":"future"}.get(c["tense"],"present")
    return lex.verb("fr",lemma,mood=mood,tense=tense,person=person or c["person"],
                    number=number or c["number"],gender=gender)


def _en_row(lex,lemma,kind,person,number):
    if kind in {"present3sg","present3pl","past","participle","ing"}:
        return lex.en_verb(lemma,kind)
    rows=lex.verbs.get(("en",lemma),[])
    if kind=="base":
        found=[r for r in rows if r["mood"]=="infinitive"]
    elif kind=="present" and lemma=="be":
        surface = "am" if person=="1" and number=="sg" else ("is" if person=="3" and number=="sg" else "are")
        found=[r for r in rows if r["surface_form"]==surface]
    elif kind=="present":
        found=[r for r in rows if r["mood"]=="indicative" and r["tense"]=="present"
               and r["number"]==number and (r["person"]==person or r["surface_form"]=="are")]
        if not found and person!="3": found=[r for r in rows if r["mood"]=="infinitive"]
    elif kind=="past_be":
        wanted="was" if number=="sg" else "were"
        found=[r for r in rows if r["surface_form"]==wanted and r["tense"]=="past"]
    else: found=[]
    if not found: raise ValueError(f"NO_ATTESTED_OR_CLOSED_EN_FORM:{lemma}:{kind}:{person}:{number}")
    return sorted(found,key=lambda r:(r["source_id"]!="unimorph_eng",r["surface_form"]))[0]


def _add_relation(b,kind,span,note=""):
    value=list(span)
    if value not in b.spans[kind]:b.spans[kind].append(value)
    if note:b.spans[f"ROLE_NOTE:{note}"].append(list(span))


def _add_fr_predicate(b,lex,c,lemma,*,passive=False):
    tense=c["tense"]; person=c["person"]; number=c["number"]
    if passive:
        aux_lemma="\u00eatre"
        if tense=="compound":
            finite=lex.verb("fr","avoir",mood="indicative",tense="present",person=person,number=number)
            bepp=lex.verb("fr",aux_lemma,mood="participle",tense="past",person="",number="")
            b.add(finite["surface_form"],role="AUXILIARY",lexical=finite); b.add(bepp["surface_form"],role="AUXILIARY",lexical=bepp)
        else:
            finite=lex.verb("fr",aux_lemma,mood="indicative",tense=tense,person=person,number=number)
            b.add(finite["surface_form"],role="AUXILIARY",lexical=finite)
        pp=lex.verb("fr",lemma,mood="participle",tense="past",person="",number=number,gender=c["gender"])
        b.add(pp["surface_form"],role="PREDICATE",lexical=pp)
        return
    if tense=="compound":
        aux=lex.verb("fr","avoir",mood="indicative",tense="present",person=person,number=number)
        pp=lex.verb("fr",lemma,mood="participle",tense="past",person="",number="")
        if c["negation"]:
            b.add("ne",role="NEGATOR")
        b.add(aux["surface_form"],role="AUXILIARY",lexical=aux)
        if c["negation"]:b.add("pas",role="NEGATOR")
        b.add(pp["surface_form"],role="PREDICATE",lexical=pp)
        return
    form=_fr_form(lex,lemma,c)
    if c["negation"]:b.add("ne",role="NEGATOR")
    b.add(form["surface_form"],role="PREDICATE",lexical=form)
    if c["negation"]:b.add("pas",role="NEGATOR")


def _add_en_predicate(b,lex,c,lemma,*,passive=False):
    tense,aspect=c["tense"],c["aspect"]; person,number=c["person"],c["number"]
    if tense=="future":
        b.add("will",role="AUXILIARY")
        if c["negation"]:b.add("not",role="NEGATOR")
        if passive:
            b.add("be",role="AUXILIARY")
            row=_en_row(lex,lemma,"participle",person,number); b.add(row["surface_form"],role="PREDICATE",lexical=row)
        elif aspect=="simple":
            row=_en_row(lex,lemma,"base",person,number); b.add(row["surface_form"],role="PREDICATE",lexical=row)
        elif aspect=="progressive":
            b.add("be",role="AUXILIARY"); row=_en_row(lex,lemma,"ing",person,number); b.add(row["surface_form"],role="PREDICATE",lexical=row)
        return
    if passive:
        if aspect=="progressive":
            aux=_en_row(lex,"be","past" if tense=="past" else ("past_be" if tense=="past" else "present"),person,number)
            if tense=="past":aux=_en_row(lex,"be","past_be",person,number)
            b.add(aux["surface_form"],role="AUXILIARY",lexical=aux)
            if c["negation"]:b.add("not",role="NEGATOR")
            being=_en_row(lex,"be","ing",person,number); b.add(being["surface_form"],role="AUXILIARY",lexical=being)
        else:
            aux=_en_row(lex,"be","present" if tense=="present" else "past_be",person,number)
            b.add(aux["surface_form"],role="AUXILIARY",lexical=aux)
            if c["negation"]:b.add("not",role="NEGATOR")
        pp=_en_row(lex,lemma,"participle",person,number); b.add(pp["surface_form"],role="PREDICATE",lexical=pp)
        return
    if aspect=="progressive":
        aux=_en_row(lex,"be","present" if tense=="present" else "past_be",person,number)
        b.add(aux["surface_form"],role="AUXILIARY",lexical=aux)
        if c["negation"]:b.add("not",role="NEGATOR")
        ing=_en_row(lex,lemma,"ing",person,number); b.add(ing["surface_form"],role="PREDICATE",lexical=ing)
    elif aspect=="perfect":
        if tense=="present":
            have=_en_row(lex,"have","present3sg" if person=="3" and number=="sg" else "present",person,number)
        else:have=_en_row(lex,"have","past",person,number)
        b.add(have["surface_form"],role="AUXILIARY",lexical=have)
        if c["negation"]:b.add("not",role="NEGATOR")
        pp=_en_row(lex,lemma,"participle",person,number); b.add(pp["surface_form"],role="PREDICATE",lexical=pp)
    else:
        if c["negation"]:
            do_lemma="do"
            if tense=="past":do=_en_row(lex,"do","past",person,number)
            elif person=="3" and number=="sg":do=_en_row(lex,"do","present3sg",person,number)
            else:do=_en_row(lex,"do","base",person,number)
            b.add(do["surface_form"],role="AUXILIARY",lexical=do); b.add("not",role="NEGATOR")
            row=_en_row(lex,lemma,"base",person,number)
        else:
            row=_en_row(lex,lemma,"past" if tense=="past" else ("present3sg" if person=="3" and number=="sg" else "base"),person,number)
        b.add(row["surface_form"],role="PREDICATE",lexical=row)


def _append_relative(b,lex,c,lang):
    b.add("que" if lang=="fr" else "that")
    relperson, relnum="3","sg"
    rel,relspan=_np(b,lex,lang,gender="fem" if lang=="fr" else "na",number="sg",role="RELATIVE_SUBJECT")
    if lang=="fr":
        relv=lex.verb("fr","lire",mood="indicative",tense="present",person=relperson,number=relnum)
    else: relv=_en_row(lex,"read","past",relperson,relnum)
    b.add(relv["surface_form"],role="RELATIVE_PREDICATE",lexical=relv)
    return relspan


def _format_case(b,config,*,case_id,seed,parent=None,mutation=None,metamorphic=None):
    case=b.finish(construction=config["profile"],validity=config.get("validity","VALID"),
                  ambiguity=config.get("ambiguity_alternatives",[]),
                  notes={"verified_fact":False,"decision_authority":"KX108_ONLY","configuration":config.copy(),
                         "parent_case":parent,"mutation":mutation})
    if config["interrogative"]:
        if case["text"].endswith("."):case["text"]=case["text"][:-1]+"?"
    # Orthographic elision contracts only the written French negator; all source spans are remapped.
    if config["language"]=="fr" and config["negation"]:
        for neg_span in case["oracle"]["roles"].get("NEGATOR",[]):
            a,z=neg_span
            if case["text"][a:z]=="ne":
                after=case["text"][z+1:z+2]
                if after.lower() in "aeiouy\u00e0\u00e2\u00e4\u00e9\u00e8\u00ea\u00eb\u00ee\u00ef\u00f4\u00f6\u00f9\u00fb\u00fc":
                    end=z+1
                    while end<len(case["text"]) and case["text"][end].isalpha():end+=1
                    replacement="n'"+case["text"][z+1:end]
                    case["text"]=case["text"][:a]+replacement+case["text"][end:]
                    def remap(p):
                        if p<=a+2:return p
                        if p<end:return p-1
                        return p-1
                    for spans in case["oracle"]["roles"].values():
                        for span in spans:span[0],span[1]=remap(span[0]),remap(span[1])
                    for item in case["lexical_provenance"]:item["span"][0],item["span"][1]=remap(item["span"][0]),remap(item["span"][1])
                    break
    case["text"]=normalize_and_verify(case["text"])
    # Recompute scored labels from the source structure after each mutation/formatting transform.
    rels=[]
    for kind in ("DIRECT_OBJECT","PREPOSITIONAL_COMPLEMENT","PREDICATIVE_COMPLEMENT"):
        for ordinal,span in enumerate(case["oracle"]["roles"].get(kind,[]),1):
            surface=case["text"][span[0]:span[1]]
            if not surface:raise ValueError("EMPTY_ORACLE_RELATION")
            rels.append({"kind":kind,"span":span.copy(),"surface":surface,"relation_id":f"{kind}:{ordinal}","oracle_source":"X6 source structure"})
    case["oracle"]["scored_relations"]=rels
    case["oracle"]["oracle_source"]="X6 generator structure/templates; independent of P1/X2/X3"
    case["oracle"]["verified_fact"]=False
    if config.get("interrogative"):
        case["oracle"]["notes"]["question_formation"]="intonation_question"
    case["id"]=case_id; case["seed"]=seed; case["language"]=config["language"]
    case["family"]=config["profile"]; case["config"]=config.copy()
    case["derivation"]={"kind":"base" if parent is None else "mutation","parent_case":parent,
                        "operation":mutation,"metamorphic_expectation":metamorphic}
    return case


def realize(config,lex,*,case_id,seed,parent=None,mutation=None,metamorphic=None):
    if config["voice"]=="passive":
        return realize_passive(config,lex,case_id=case_id,seed=seed,parent=parent,mutation=mutation,metamorphic=metamorphic)
    lang=config["language"]; gender=config["gender"] if lang=="fr" else "na"
    b=x5.Builder(lang,config["profile"],seed,int(case_id.rsplit("-",1)[-1]))
    b.feature_dimensions=config.copy(); b.spans["SUBJECT_NUMBER"].append([0,0])
    subject,subspan=_subject(b,lex,config)
    b.spans["SUBJECT_NUMBER"].pop()
    voice=config["voice"]; profile=config["profile"]
    passive=voice=="passive"
    if passive:
        patient,patient_span=_np(b,lex,lang,gender=config["object_gender"] if lang=="fr" else "na",
                                 number=config["object_number"],role="PATIENT_CANDIDATE")
        # In a passive, the grammatical subject is the patient; the generated active source subject becomes agent.
        b.spans["SUBJECT"]=b.spans.pop("SUBJECT") if "SUBJECT" in b.spans else []
        b.spans["PATIENT_CANDIDATE"].append(list(patient_span))
        b.spans["AGENT_SOURCE_ROLE"].append(list(subspan))
    if lang=="fr":
        if profile=="fr_copular":
            aux=lex.verb("fr","\u00eatre",mood="indicative",tense=config["tense"],person=config["person"],number=config["number"])
            if config["negation"]:b.add("ne",role="NEGATOR")
            b.add(aux["surface_form"],role="PREDICATE",lexical=aux)
            if config["negation"]:b.add("pas",role="NEGATOR")
            adj=lex.adjective("fr",gender=gender,number=config["number"])
            span=b.add(adj["surface_form"],role="PREDICATIVE_COMPLEMENT",lexical=adj);_add_relation(b,"PREDICATIVE_COMPLEMENT",span)
        elif profile=="fr_intransitive":
            v=lex.verb("fr","arriver",mood="indicative",tense=config["tense"],person=config["person"],number=config["number"])
            if config["negation"]:b.add("ne",role="NEGATOR")
            b.add(v["surface_form"],role="PREDICATE",lexical=v)
            if config["negation"]:b.add("pas",role="NEGATOR")
        elif profile in {"fr_pp","fr_coi"}:
            v=lex.verb("fr",config["verb_lemma"],mood="indicative",tense=config["tense"],person=config["person"],number=config["number"])
            if config["negation"]:b.add("ne",role="NEGATOR")
            b.add(v["surface_form"],role="PREDICATE",lexical=v)
            if config["negation"]:b.add("pas",role="NEGATOR")
            start=b.length+1
            if profile=="fr_pp": b.add("dans")
            else:b.add("\u00e0");b.add("la")
            _,span=_np(b,lex,lang,gender="fem",number="sg",role="PP_NP")
            pp=(start,span[1]);_add_relation(b,"PREPOSITIONAL_COMPLEMENT",pp,"LOCATIVE_PP" if profile=="fr_pp" else "COI")
        else:
            if passive:
                b.spans["PATIENT_SOURCE_ROLE"].append(list(patient_span))
                # replace the initially emitted active-source subject with patient surface as the passive subject
                # rebuilding the case is handled below in the passive-specific realization path.
                raise NotImplementedError("FR_PASSIVE_PATH")
            lemma=config["verb_lemma"]
            _add_fr_predicate(b,lex,config,lemma)
            if config["complement"]=="direct":
                _,span=_np(b,lex,lang,gender=config["object_gender"],number=config["object_number"],role="OBJECT_NP");_add_relation(b,"DIRECT_OBJECT",span)
                if config["clause"]=="relative":
                    span_start=span[0];_append_relative(b,lex,config,lang)
                    b.spans["OBJECT_NP"][-1][1]=b.length
                    b.spans["DIRECT_OBJECT"][-1][1]=b.length
                elif config["clause"]=="coordination":
                    b.add("et");v2=lex.verb("fr","lire" if lemma!="lire" else "fermer",mood="indicative",tense=config["tense"],person=config["person"],number=config["number"])
                    b.add(v2["surface_form"],role="PREDICATE",lexical=v2)
                    _,span2=_np(b,lex,lang,gender=config["object_gender"],number=config["object_number"],role="OBJECT_NP");_add_relation(b,"DIRECT_OBJECT",span2)
            elif config["complement"]=="agent":
                raise ValueError("ACTIVE_AGENT_COMPLEMENT_INVALID")
    else:
        if profile=="en_copular":
            if config["tense"]=="past":aux=_en_row(lex,"be","past_be",config["person"],config["number"])
            else:aux=_en_row(lex,"be","present",config["person"],config["number"])
            b.add(aux["surface_form"],role="PREDICATE",lexical=aux)
            if config["negation"]:b.add("not",role="NEGATOR")
            adj=lex.adjective("en");span=b.add(adj["surface_form"],role="PREDICATIVE_COMPLEMENT",lexical=adj);_add_relation(b,"PREDICATIVE_COMPLEMENT",span)
        elif profile=="en_intransitive":
            if config["tense"]=="future":b.add("will",role="AUXILIARY");row=_en_row(lex,"arrive","base",config["person"],config["number"])
            else:row=_en_row(lex,"arrive","past" if config["tense"]=="past" else ("present3sg" if config["person"]=="3" and config["number"]=="sg" else "base"),config["person"],config["number"])
            if config["negation"]:b.add("not",role="NEGATOR")
            b.add(row["surface_form"],role="PREDICATE",lexical=row)
        elif profile=="en_pp":
            _add_en_predicate(b,lex,config,"walk")
            start=b.length+1;b.add("through");_,span=_np(b,lex,"en",gender="na",number="sg",role="PP_NP");_add_relation(b,"PREPOSITIONAL_COMPLEMENT",(start,span[1]),"PATH_PP")
        elif profile=="en_ditransitive":
            _add_en_predicate(b,lex,config,"give")
            _,recipient=_np(b,lex,"en",gender="na",number="sg",role="RECIPIENT_CANDIDATE")
            _,theme=_np(b,lex,"en",gender="na",number=config["object_number"],role="OBJECT_NP");_add_relation(b,"DIRECT_OBJECT",theme,"THEME")
        elif profile=="en_read_ambiguous":
            row=_en_row(lex,"read","past" if config["tense"]=="past" else "base",config["person"],config["number"])
            b.add(row["surface_form"],role="PREDICATE",lexical=row)
            _,span=_np(b,lex,"en",gender="na",number=config["object_number"],role="OBJECT_NP");_add_relation(b,"DIRECT_OBJECT",span)
            b.spans["AMBIGUITY:READ_TENSE"].append([0,b.length])
        elif passive:
            b.spans["PATIENT_SOURCE_ROLE"].append(list(patient_span))
            _add_en_predicate(b,lex,config,"close",passive=True)
            if config["complement"]=="agent":
                start=b.length+1;b.add("by");_,ag=_np(b,lex,"en",gender="na",number="sg",role="AGENT_NP")
                b.spans["AGENT_CANDIDATE"].append([start,ag[1]])
        else:
            _add_en_predicate(b,lex,config,config["verb_lemma"])
            if config["complement"]=="direct":
                _,span=_np(b,lex,"en",gender="na",number=config["object_number"],role="OBJECT_NP");_add_relation(b,"DIRECT_OBJECT",span)
                if config["clause"]=="relative":
                    _append_relative(b,lex,config,lang)
                    b.spans["OBJECT_NP"][-1][1]=b.length;b.spans["DIRECT_OBJECT"][-1][1]=b.length
                elif config["clause"]=="coordination":
                    b.add("and");v2=_en_row(lex,"read" if config["verb_lemma"]!="read" else "close","past" if config["tense"]=="past" else "present3sg",config["person"],config["number"])
                    b.add(v2["surface_form"],role="PREDICATE",lexical=v2)
                    _,span2=_np(b,lex,"en",gender="na",number=config["object_number"],role="OBJECT_NP");_add_relation(b,"DIRECT_OBJECT",span2)
    if passive:
        # The passive grammatical subject is realized from the patient NP, with source roles retained.
        pass
    return _format_case(b,config,case_id=case_id,seed=seed,parent=parent,mutation=mutation,metamorphic=metamorphic)


def realize_passive(config,lex,*,case_id,seed,parent=None,mutation=None,metamorphic=None):
    """Passive realization is built separately so the patient NP is actually clause-initial."""
    lang=config["language"]
    if config["voice"]!="passive":return realize(config,lex,case_id=case_id,seed=seed,parent=parent,mutation=mutation,metamorphic=metamorphic)
    b=x5.Builder(lang,config["profile"],seed,int(case_id.rsplit("-",1)[-1]));b.feature_dimensions=config.copy()
    patient,patient_span=_np(b,lex,lang,gender=config["object_gender"] if lang=="fr" else "na",number=config["object_number"],role="SUBJECT")
    b.spans["PATIENT_CANDIDATE"].append(list(patient_span));b.spans["PATIENT_SOURCE_ROLE"].append(list(patient_span))
    if lang=="fr":
        if config["tense"]=="compound":
            have=lex.verb("fr","avoir",mood="indicative",tense="present",person="3",number=config["object_number"])
            ete=lex.verb("fr","\u00eatre",mood="participle",tense="past",person="",number="")
            if config["negation"]:b.add("ne",role="NEGATOR")
            b.add(have["surface_form"],role="AUXILIARY",lexical=have)
            if config["negation"]:b.add("pas",role="NEGATOR")
            b.add(ete["surface_form"],role="AUXILIARY",lexical=ete)
        else:
            be=lex.verb("fr","\u00eatre",mood="indicative",tense=config["tense"],person="3",number=config["object_number"])
            if config["negation"]:b.add("ne",role="NEGATOR")
            b.add(be["surface_form"],role="AUXILIARY",lexical=be)
            if config["negation"]:b.add("pas",role="NEGATOR")
        pp=lex.verb("fr","fermer",mood="participle",tense="past",person="",number=config["object_number"],gender=config["object_gender"])
        b.add(pp["surface_form"],role="PREDICATE",lexical=pp)
        if config["complement"]=="agent":
            start=b.length+1;b.add("par");_,ag=_np(b,lex,"fr",gender="fem",number="sg",role="AGENT_NP");b.spans["AGENT_CANDIDATE"].append([start,ag[1]])
    else:
        _add_en_predicate(b,lex,config,"close",passive=True)
        if config["complement"]=="agent":
            start=b.length+1;b.add("by");_,ag=_np(b,lex,"en",gender="na",number="sg",role="AGENT_NP");b.spans["AGENT_CANDIDATE"].append([start,ag[1]])
    b.spans["AGENT_SOURCE_ROLE"].append([0,0])
    case=_format_case(b,config,case_id=case_id,seed=seed,parent=parent,mutation=mutation,metamorphic=metamorphic)
    case["oracle"]["notes"]["passive_roles_unselected"]=True
    return case


def _case_configs(split,seed,*,budget_seconds,budget_mib,dev_dataset=None):
    pairwise=pairwise_configs(seed,budget_seconds=budget_seconds,budget_mib=budget_mib)
    if split=="dev":return pairwise["configs"],pairwise
    if not isinstance(dev_dataset,dict) or dev_dataset.get("split")!="dev":
        raise ValueError("VALIDATION_REQUIRES_FROZEN_DEV_DATASET")
    # Hold out higher-order combinations: require a 3-way signature absent from pairwise development.
    varying={p:{k for k,v in PROFILE_SPECS[p].items() if isinstance(v,list) and len(v)>1}
             | {"subject_kind","person","number","gender","object_number","object_gender","negation","interrogative"}
             for p in PROFILE_SPECS}
    triple_keys=("tense","aspect","voice","complement","clause","negation","interrogative")
    dev_triples=set()
    dev_configs=[case.get("config",{}) for case in dev_dataset.get("cases",[])
                 if case.get("derivation",{}).get("kind")=="base"]
    for c in dev_configs:
        active=[k for k in triple_keys if k in varying[c["profile"]]]
        dev_triples.update((c["profile"],tuple((k,str(c[k])) for k in combo))
                           for combo in itertools.combinations(active,3))
    # Round-robin profile selection prevents the first language from consuming
    # the complete holdout quota. This is a sampling safeguard, not parser feedback.
    held=[];seen=set();held_triples=set();profile_candidates={};profile_offsets={p:0 for p in PROFILE_SPECS}
    for profile in PROFILE_SPECS:
        candidates=list(_config_iter(profile));random.Random(seed+len(profile)).shuffle(candidates)
        profile_candidates[profile]=candidates
    while len(held)<40:
        progress=False
        for profile in PROFILE_SPECS:
            candidates=profile_candidates[profile];active=[k for k in triple_keys if k in varying[profile]]
            while profile_offsets[profile]<len(candidates):
                c=candidates[profile_offsets[profile]];profile_offsets[profile]+=1
                sig=tuple(sorted((k,str(v)) for k,v in c.items() if k not in {"validity","verb_lemma"}))
                if sig in seen:continue
                novel=next((combo for combo in itertools.combinations(active,3)
                            if (profile,tuple((k,str(c[k])) for k in combo)) not in dev_triples
                            and (profile,tuple((k,str(c[k])) for k in combo)) not in held_triples),None)
                if novel is None:continue
                held.append(c);seen.add(sig)
                c["validation_novel_triple"]={k:c[k] for k in novel}
                held_triples.add((profile,tuple((k,str(c[k])) for k in novel)))
                progress=True
                break
            if len(held)>=40:break
        if not progress:break
    if not held:raise ValueError("NO_NOVEL_HIGHER_ORDER_VALIDATION_CONFIGS")
    pairwise["heldout_exact_signatures"]=[tuple(sorted((k,str(v)) for k,v in c.items() if k not in {"validity","verb_lemma"})) for c in held]
    return held,pairwise


def _mutations(config):
    options=[]
    def add(op,changes,expect):
        c=config.copy();c.update(changes)
        if _allowed(c) and c!=config: options.append((op,c,expect))
    add("toggle_negation",{"negation":not config["negation"]},"SCORED_RELATIONS_INVARIANT")
    add("toggle_question",{"interrogative":not config["interrogative"]},"SCORED_RELATIONS_INVARIANT")
    for tense in PROFILE_SPECS[config["profile"]]["tense"]:
        if tense!=config["tense"]:add("change_tense",{"tense":tense,"aspect":"compound" if tense=="compound" else ("progressive" if config["language"]=="en" and config["aspect"]=="progressive" else "simple")},"SCORED_RELATIONS_INVARIANT")
    add("toggle_number",{"number":"pl" if config["number"]=="sg" else "sg","person":"3" if config["subject_kind"]=="np" else config["person"]},"SCORED_RELATIONS_INVARIANT")
    if config["profile"] in {"fr_argumental","en_argumental"} and config["clause"]=="simple" and config["complement"]=="direct" and config["voice"]=="active":
        add("add_coordination",{"clause":"coordination"},"BASE_RELATIONS_SUBSET")
        add("add_relative",{"clause":"relative"},"BASE_RELATIONS_PRESERVED")
    if config["profile"] in {"fr_argumental","en_argumental"} and config["voice"]=="active" and config["complement"]=="direct" and config["clause"]=="simple":
        add("drop_optional_object",{"complement":"none"},"OTHER_RELATIONS_INVARIANT")
        add("active_to_passive",{"voice":"passive","complement":"agent","subject_kind":"np","person":"3",
            "number":config["object_number"],"gender":config["object_gender"],
            "aspect":"compound" if config["language"]=="fr" and config["tense"]=="compound" else "simple"},
            "STRUCTURE_RECALCULATED_ACTIVE_TO_PASSIVE")
    if config["profile"] in {"fr_argumental","en_argumental"} and config["complement"]=="none" and config["voice"]=="active":
        add("add_direct_object",{"complement":"direct"},"NEW_DIRECT_OBJECT_FROM_SOURCE_STRUCTURE")
    if config["profile"]=="en_pp" and config["clause"]=="simple":
        options.append(("prepose_pp",config.copy(),"PREPOSITIONAL_COMPLEMENT_INVARIANT"))
    return options


def _complete_mutation_seed_configs(configs:list[dict])->tuple[list[dict],int]:
    """Add compatible source configurations needed to exercise clause mutations."""
    result=list(configs);present={tuple(sorted((k,str(v)) for k,v in c.items() if k!="ambiguity_alternatives")) for c in result}
    added=0
    for profile in ("fr_argumental","en_argumental"):
        has_clause_seed=any(c["profile"]==profile and c["voice"]=="active" and c["complement"]=="direct"
                            and c["aspect"]=="simple" and c["clause"]=="simple"
                            and c["tense"] in {"present","past"} for c in result)
        if has_clause_seed:continue
        seed=next((c for c in _config_iter(profile) if c["voice"]=="active" and c["complement"]=="direct"
                   and c["aspect"]=="simple" and c["clause"]=="simple" and c["tense"]=="present"),None)
        if seed is not None:
            signature=tuple(sorted((k,str(v)) for k,v in seed.items() if k!="ambiguity_alternatives"))
            if signature not in present:result.append(seed);present.add(signature);added+=1
    return result,added


def front_pp_case(case:dict,*,case_id:str,seed:int,parent:str)->dict:
    """Topicalize the generated English path PP and remap every source span."""
    child=json.loads(json.dumps(case,ensure_ascii=False))
    spans=child["oracle"]["roles"].get("PREPOSITIONAL_COMPLEMENT",[])
    if len(spans)!=1:raise ValueError("FRONT_PP_REQUIRES_SINGLE_SOURCE_PP")
    a,z=spans[0];text=child["text"];pp=text[a:z];terminal=text[-1]
    prefix=text[:a].rstrip()
    if not prefix or terminal not in ".?!":raise ValueError("FRONT_PP_SOURCE_SHAPE_INVALID")
    prefix=prefix[:1].lower()+prefix[1:]
    new_pp=pp[:1].upper()+pp[1:]
    moved_prefix=f"{new_pp}, {prefix}"
    if terminal in "?!":moved_prefix+=terminal
    else:moved_prefix+=terminal
    delta=len(new_pp)+2
    for role,role_spans in child["oracle"]["roles"].items():
        for span in role_spans:
            old_a,old_z=span
            if old_a>=a and old_z<=z:span[0],span[1]=old_a-a,old_z-a
            elif old_a>=z:span[0],span[1]=old_a+delta-(z-a),old_z+delta-(z-a)
            else:span[0],span[1]=old_a+delta,old_z+delta
    for item in child["lexical_provenance"]:
        old_a,old_z=item["span"]
        if old_a>=a and old_z<=z:item["span"]=[old_a-a,old_z-a]
        elif old_a>=z:item["span"]=[old_a+delta-(z-a),old_z+delta-(z-a)]
        else:item["span"]=[old_a+delta,old_z+delta]
    child["text"]=normalize_and_verify(moved_prefix)
    child["id"]=case_id;child["seed"]=seed
    child["config"]["syntactic_displacement"]="fronted_path_pp"
    child["oracle"]["feature_dimensions"]["syntactic_displacement"]="fronted_path_pp"
    child["construction"]="fronted_path_prepositional_complement"
    child["derivation"]={"kind":"mutation","parent_case":parent,"operation":"prepose_pp",
                         "metamorphic_expectation":"PREPOSITIONAL_COMPLEMENT_INVARIANT"}
    relations=[]
    for kind in ("DIRECT_OBJECT","PREPOSITIONAL_COMPLEMENT","PREDICATIVE_COMPLEMENT"):
        for ordinal,span in enumerate(child["oracle"]["roles"].get(kind,[]),1):
            surface=child["text"][span[0]:span[1]]
            relations.append({"kind":kind,"span":span.copy(),"surface":surface,"relation_id":f"{kind}:{ordinal}",
                              "oracle_source":"X6 transformed source structure"})
    child["oracle"]["scored_relations"]=relations
    child["oracle"]["oracle_source"]="X6 deterministic PP-fronting transform and remapped X5 source spans; never P1/X2/X3"
    child["validity"]="VALID"
    child["oracle"]["verified_fact"]=False
    return child


def metamorphic_audit(dataset: dict, comparison: dict) -> dict:
    """Compare P1/X2/X3 relation-kind invariants for parent/child cases."""
    rows={row["id"]:row for row in comparison.get("cases",[])}
    case_by_id={case["id"]:case for case in dataset.get("cases",[])}
    checks=[]
    for child in dataset.get("cases",[]):
        derivation=child.get("derivation",{})
        parent_id=derivation.get("parent_case"); expectation=derivation.get("metamorphic_expectation")
        if not parent_id or not expectation: continue
        parent_row,child_row=rows.get(parent_id),rows.get(child["id"])
        if not parent_row or not child_row: continue
        result={"parent":parent_id,"child":child["id"],"operation":derivation.get("operation"),"expectation":expectation,"methods":{}}
        for method in ("p1","x2","x3"):
            parent_kinds=[r["kind"] for r in parent_row.get(method,[])]
            child_kinds=[r["kind"] for r in child_row.get(method,[])]
            if expectation=="SCORED_RELATIONS_INVARIANT": passed=sorted(parent_kinds)==sorted(child_kinds)
            elif expectation in {"BASE_RELATIONS_SUBSET","BASE_RELATIONS_PRESERVED"}: passed=all(k in child_kinds for k in parent_kinds)
            elif expectation=="OTHER_RELATIONS_INVARIANT":
                passed=sorted(k for k in parent_kinds if k!="DIRECT_OBJECT")==sorted(k for k in child_kinds if k!="DIRECT_OBJECT")
            elif expectation=="PREPOSITIONAL_COMPLEMENT_INVARIANT":
                passed=parent_kinds.count("PREPOSITIONAL_COMPLEMENT")==child_kinds.count("PREPOSITIONAL_COMPLEMENT")
            elif expectation=="NEW_DIRECT_OBJECT_FROM_SOURCE_STRUCTURE":
                passed=child_kinds.count("DIRECT_OBJECT")>parent_kinds.count("DIRECT_OBJECT")
            elif expectation=="STRUCTURE_RECALCULATED_ACTIVE_TO_PASSIVE":
                source=case_by_id[child["id"]]
                passed=bool(source["oracle"]["roles"].get("PATIENT_CANDIDATE")) and not source["oracle"]["scored_relations"]
            else: passed=False
            result["methods"][method]=passed
        checks.append(result)
    return {"check_count":len(checks),
            "pass_by_method":{m:sum(bool(c["methods"].get(m)) for c in checks) for m in ("p1","x2","x3")},
            "fail_by_method":{m:sum(not bool(c["methods"].get(m)) for c in checks) for m in ("p1","x2","x3")},
            "checks":checks}


def minimize_failure_text(text: str, evaluate_signature, target_signature, *, max_calls: int=80,
                          budget_seconds: float=3.0) -> dict:
    """Greedy token deletion; accepts a reduction only if the exact failure signature remains."""
    started=time.perf_counter(); calls=0; current=normalize_and_verify(text); terminal="?" if current.endswith("?") else "."
    tokens=current[:-1].split(); changed=True
    while changed and calls<max_calls and time.perf_counter()-started<budget_seconds and len(tokens)>2:
        changed=False
        for i in range(1,len(tokens)):
            if calls>=max_calls or time.perf_counter()-started>=budget_seconds: break
            candidate_tokens=tokens[:i]+tokens[i+1:]
            candidate=normalize_and_verify(" ".join(candidate_tokens)+terminal)
            calls+=1
            if evaluate_signature(candidate)==target_signature:
                tokens=candidate_tokens;changed=True;break
    reduced=normalize_and_verify(" ".join(tokens)+terminal)
    return {"original":text,"reduced":reduced,"changed":reduced!=text,"parser_oracle_calls":calls,
            "elapsed_ms":round((time.perf_counter()-started)*1000,3),"budget_calls":max_calls,
            "budget_seconds":budget_seconds,"budget_exhausted":calls>=max_calls or time.perf_counter()-started>=budget_seconds}


def generate(seed:int,*,split:str,budget_seconds:float=180.0,budget_mib:float=512.0,mutation_budget:int=8,dev_dataset=None):
    x5_integrity=verify_x5_inputs()
    started=time.perf_counter();tracemalloc.start();base_attempts=0
    configs,coverage=_case_configs(split,seed,budget_seconds=budget_seconds,budget_mib=budget_mib,dev_dataset=dev_dataset)
    supplemental_mutation_seeds=0
    if split=="dev":configs,supplemental_mutation_seeds=_complete_mutation_seed_configs(configs)
    lex=x5.Lexicon(x5.DB,seed,reservoir_size=2500);cases=[];failures=[];index=0;seen_text=set()
    try:
        # Process each base config once; mutation variants are controlled and source-derived.
        for cfg in configs:
            if time.perf_counter()-started>budget_seconds:break
            base_attempts+=1
            index+=1;case_seed=seed*100000+index;lex.rng=random.Random(case_seed)
            case_id=f"X6-{cfg['language'].upper()}-{seed}-{index:05d}"
            try:
                if cfg["voice"]=="passive":case=realize_passive(cfg,lex,case_id=case_id,seed=case_seed)
                else:case=realize(cfg,lex,case_id=case_id,seed=case_seed)
            except (ValueError,StopIteration,NotImplementedError) as exc:
                failures.append({"config":cfg,"cause":f"REALIZATION_UNAVAILABLE:{type(exc).__name__}:{exc}"});continue
            if case["text"] in seen_text:
                failures.append({"config":cfg,"cause":"DUPLICATE_SURFACE_REALIZATION_NOT_COUNTED","text":case["text"]});continue
            seen_text.add(case["text"]);cases.append(case)
            mutations=_mutations(cfg)
            random.Random(case_seed ^ 0xF10).shuffle(mutations)
            mutations=mutations[:mutation_budget]
            for op,mut,expect in mutations:
                if time.perf_counter()-started>budget_seconds:break
                index+=1;mut_seed=seed*100000+index;lex.rng=random.Random(case_seed)
                mut_id=f"X6-{mut['language'].upper()}-{seed}-{index:05d}"
                try:
                    if op=="prepose_pp":child=front_pp_case(case,case_id=mut_id,seed=mut_seed,parent=case_id)
                    elif mut["voice"]=="passive":child=realize_passive(mut,lex,case_id=mut_id,seed=mut_seed,parent=case_id,mutation=op,metamorphic=expect)
                    else:child=realize(mut,lex,case_id=mut_id,seed=mut_seed,parent=case_id,mutation=op,metamorphic=expect)
                    child["derivation"]["parent_oracle_relations"]=[{"kind":r["kind"],"surface":r["surface"]} for r in case["oracle"]["scored_relations"]]
                    if child["text"] in seen_text:
                        failures.append({"parent":case_id,"operation":op,"cause":"DUPLICATE_SURFACE_MUTATION_NOT_COUNTED","text":child["text"]});continue
                    seen_text.add(child["text"]);cases.append(child)
                except (ValueError,StopIteration,NotImplementedError) as exc:
                    failures.append({"parent":case_id,"operation":op,"cause":f"MUTATION_UNAVAILABLE:{exc}"})
        # Derive intentional EN agreement errors from an attested competing form, keeping spans source-bound.
        invalid=[]
        for c in cases:
            cfg=c["config"]
            if (cfg["language"]=="en" and cfg["profile"]=="en_argumental" and cfg["voice"]=="active"
                and cfg["aspect"]=="simple" and not cfg["negation"] and cfg["tense"]=="present"
                and cfg["subject_kind"]=="np" and cfg["number"]=="pl"):
                pred=c["oracle"]["roles"].get("PREDICATE",[])
                if not pred:continue
                a,z=pred[0]; lemma=cfg["verb_lemma"]
                try:wrong=_en_row(lex,lemma,"present3sg","3","sg")["surface_form"]
                except ValueError:continue
                surface=c["text"][a:z]
                if wrong==surface:continue
                bad=json.loads(json.dumps(c,ensure_ascii=False)); delta=len(wrong)-len(surface)
                bad["text"]=normalize_and_verify(c["text"][:a]+wrong+c["text"][z:])
                bad["validity"]="INTENTIONAL_AGREEMENT_ERROR"
                bad["oracle"]["notes"]["intentional_error"]="subject_verb_agreement"
                bad["config"]["validity"]="INTENTIONAL_AGREEMENT_ERROR"
                bad["config"]["agreement_error"]="subject_verb_agreement"
                bad["id"]+= "-invalid"
                bad["derivation"]={"kind":"intentional_invalid_mutation","parent_case":c["id"],"operation":"break_subject_verb_agreement"}
                if bad["text"] in seen_text:continue
                seen_text.add(bad["text"])
                for role,spans in bad["oracle"]["roles"].items():
                    for span in spans:
                        if span[0]>=z:span[0]+=delta;span[1]+=delta
                        elif span[1]>a:span[1]+=delta
                for rel in bad["oracle"]["scored_relations"]:
                    span=rel["span"]
                    if span[0]>=z:span[0]+=delta;span[1]+=delta
                    elif span[1]>a:span[1]+=delta
                    rel["surface"]=bad["text"][span[0]:span[1]]
                for item in bad["lexical_provenance"]:
                    if item["span"][0]==a and item["span"][1]==z:
                        item["span"][1]=z+delta;item["surface"]=wrong;item["lemma_form_mismatch_expected"]=True
                    elif item["span"][0]>=z:
                        item["span"][0]+=delta;item["span"][1]+=delta
                invalid.append(bad)
                if len(invalid)>=2:break
        cases.extend(invalid)
        dataset={"schema":"F10_X6_GENERATED_COMBINATORIAL_SET_V1","split":split,"seed":seed,
          "generator_sha256":sha(HERE/"forge_x6.py"),"test_sha256":sha(HERE/"test_forge_x6.py"),
          "created_before_parser_execution":True,"corpus_sha256":x5.DB_SHA256,"x5_reference_manifest_sha256":x5_integrity["manifest_sha256"],
          "x5_integrity_preflight":x5_integrity,
          "case_count":len(cases),"language_counts":{l:sum(c["language"]==l for c in cases) for l in ("fr","en")},
          "validity_counts":{v:sum(c.get("validity")==v for c in cases) for v in ("VALID","AMBIGUOUS","INTENTIONAL_AGREEMENT_ERROR")},
          "mutation_counts":{op:sum(c.get("derivation",{}).get("operation")==op for c in cases) for op in sorted({c.get("derivation",{}).get("operation") for c in cases if c.get("derivation",{}).get("operation")})},
          "pairwise_coverage":coverage["coverage"],"profile_case_counts":coverage["profile_counts"],
          "coverage_generation":coverage["generation"],"realization_failures":failures,
          "supplemental_mutation_seed_configurations":supplemental_mutation_seeds,
          "lexical_source_ids":sorted({w.get("source_id") for c in cases for w in c["lexical_provenance"] if w.get("source_id")}),
          "unicode":{"encoding":"UTF-8 strict","normalization":"NFC","round_trip":True,"checked_before_oracle_and_parser":True},
          "oracle":{"source":"X6 structure/config and X5 Builder spans; never P1/X2/X3","verified_fact":False,
                    "human_adjudication":"not performed; independent structural/provenance checks required"},
          "cases":cases}
        available_rows=[row for pool in (*lex.nouns.values(),*lex.adjs.values(),*lex.verbs.values()) for row in pool]
        def lexical_key(row):return (row.get("lang"),row.get("pos"),row.get("lemma"),row.get("surface_form"),row.get("source_id"))
        available_lex={lexical_key(row) for row in available_rows if row.get("source_id")}
        used_lex={lexical_key(row) for case in cases for row in case.get("lexical_provenance",[]) if row.get("source_id")}
        def morph_key(row):return tuple(row.get(k) for k in ("lang","pos","mood","tense","person","number","gender"))
        available_morph={morph_key(row) for row in available_rows if row.get("source_id")}
        used_morph={morph_key(row) for case in cases for row in case.get("lexical_provenance",[]) if row.get("source_id")}
        dataset["coverage_metrics"]={
          "lexical_pool_rows_available":len(available_lex),"lexical_rows_used":len(used_lex & available_lex),
          "sampled_lexical_pool_coverage":len(used_lex & available_lex)/len(available_lex) if available_lex else 0.0,
          "morphology_feature_cells_available":len(available_morph),"morphology_feature_cells_used":len(used_morph & available_morph),
          "sampled_morphology_coverage":len(used_morph & available_morph)/len(available_morph) if available_morph else 0.0,
          "rule_profiles_available":len(PROFILE_SPECS),"rule_profiles_realized":len({case["family"] for case in cases}),
          "distinct_structures":len({(case["language"],case["family"],case["config"]["voice"],case["config"]["clause"],case["config"]["aspect"],case["config"]["complement"]) for case in cases}),
          "unique_surface_count":len({case["text"] for case in cases})}
        dataset["coverage_metrics"]["by_language"]={}
        for lang in ("fr","en"):
            avail=[row for row in available_rows if row.get("lang")==lang and row.get("source_id")]
            used=[row for case in cases if case["language"]==lang for row in case.get("lexical_provenance",[]) if row.get("source_id")]
            avail_l={lexical_key(row) for row in avail};used_l={lexical_key(row) for row in used}
            avail_m={morph_key(row) for row in avail};used_m={morph_key(row) for row in used}
            dataset["coverage_metrics"]["by_language"][lang]={
              "lexical_rows_available_in_sampled_pool":len(avail_l),"lexical_rows_used":len(avail_l&used_l),
              "lexical_pool_coverage":len(avail_l&used_l)/len(avail_l) if avail_l else 0.0,
              "morphology_cells_available_in_sampled_pool":len(avail_m),"morphology_cells_used":len(avail_m&used_m),
              "morphology_pool_coverage":len(avail_m&used_m)/len(avail_m) if avail_m else 0.0,
              "rule_profiles_realized":len({case["family"] for case in cases if case["language"]==lang}),
              "unique_surfaces":len({case["text"] for case in cases if case["language"]==lang})}
        verify_dataset_texts(cases)
        for c in cases:
            for r in c["oracle"]["scored_relations"]:
                if c["text"][r["span"][0]:r["span"][1]]!=r["surface"]:raise ValueError("X6_ORACLE_SPAN_INVALID")
        _,peak=tracemalloc.get_traced_memory();elapsed=time.perf_counter()-started
        dataset["generation_metrics"]={"elapsed_ms":round(elapsed*1000,3),"peak_tracemalloc_bytes":peak,
          "configurable_budget_seconds":budget_seconds,"configurable_budget_mib":budget_mib,
          "active_combinations":1,"base_configurations_requested":len(configs),"base_configurations_attempted":base_attempts,
          "cases_truncated_by_budget":max(0,len(configs)-base_attempts)}
        return dataset
    finally:lex.close();tracemalloc.stop()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--split",choices=("dev","validation"),required=True);ap.add_argument("--seed",type=int,required=True)
    ap.add_argument("--budget-seconds",type=float,default=180);ap.add_argument("--budget-mib",type=float,default=512)
    ap.add_argument("--mutation-budget",type=int,default=8);ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--dev-dataset",type=Path)
    args=ap.parse_args();dev=json.loads(args.dev_dataset.read_text(encoding="utf-8")) if args.dev_dataset else None
    data=generate(args.seed,split=args.split,budget_seconds=args.budget_seconds,budget_mib=args.budget_mib,mutation_budget=args.mutation_budget,dev_dataset=dev)
    args.output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(json.dumps({"split":args.split,"seed":args.seed,"case_count":data["case_count"],"language_counts":data["language_counts"],"generation_metrics":data["generation_metrics"],"sha256":sha(args.output)},ensure_ascii=True,indent=2))


if __name__=="__main__":main()
