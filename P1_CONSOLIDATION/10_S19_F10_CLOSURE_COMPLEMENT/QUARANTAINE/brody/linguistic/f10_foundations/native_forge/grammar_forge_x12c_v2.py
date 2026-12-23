"""F10-X12C v2: quota-balanced corpus-backed sampling from existing X5 templates.

This version does not add grammar rules. It expands sampling across registered
families and preserves the source generator's explicit, source-bound oracle.
Final-blind evaluation is intentionally not exposed by this CLI.
"""
from __future__ import annotations
import argparse, hashlib, json, random, sys, time, tracemalloc
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Native package imports.
from . import grammar_forge_v1 as base
from ..unicode_integrity import normalize_and_verify, verify_dataset_texts

# Broad registry family -> compatible existing language-specific templates.
# This is a sampling plan, not a claim that each template exhausts the family.
PLAN = {
 "agreement": {"fr": ("fr_bad_agreement",), "en": ("en_bad_agreement",)},
 "ambiguity": {"fr": ("fr_ambiguous",), "en": ("en_ambiguous",)},
 "arguments": {"fr": ("fr_do", "fr_coi"), "en": ("en_do", "en_ditransitive")},
 "attributes": {"fr": ("fr_attribute",), "en": ("en_attribute",)},
 "clauses": {"fr": ("fr_coordination", "fr_relative", "fr_negative_do", "fr_negative_pp"),
             "en": ("en_coordination", "en_relative", "en_negative", "en_negative_pp")},
 "morphology": {"fr": ("fr_bad_agreement", "fr_do"), "en": ("en_bad_agreement", "en_do")},
 "noun_groups": {"fr": ("fr_do", "fr_pp"), "en": ("en_do", "en_pp")},
 "prepositions": {"fr": ("fr_pp", "fr_coi", "fr_negative_pp"), "en": ("en_pp", "en_negative_pp")},
 "transformations": {"fr": ("fr_passive",), "en": ("en_passive",)},
 "verbal_chains": {"fr": ("fr_passive", "fr_zero"),
                    "en": ("en_progressive", "en_passive", "en_zero")},
}



def _build_fr_negative_pp(lex, seed, index):
    b=base.Builder("fr","fr_negative_pp",seed,index); rng=lex.rng
    number=rng.choice(("sg","pl")); gender=rng.choice(("masc","fem"))
    _,_=base._np_fr(b,lex,gender=gender,number=number,role="SUBJECT")
    v=lex.verb("fr","marcher",mood="indicative",tense="present",number=number)
    b.feature_dimensions={"subject_number":number,"voice":"active","tense":"present","aspect":"simple",
                          "negation":True,"structure":"simple","complement_family":"prepositional"}
    b.add("ne"); b.add(v["surface_form"],role="PREDICATE",lexical=v); b.add("pas")
    start=b.length+1; b.add("dans"); _,span=base._np_fr(b,lex,role="PP_NP")
    base._relation(b,"PREPOSITIONAL_COMPLEMENT",(start,span[1]),"LOCATIVE_PP")
    return b.finish(construction="negative_intransitive_locative_pp",notes={"verified_fact":False})


def _build_en_negative_pp(lex, seed, index):
    b=base.Builder("en","en_negative_pp",seed,index); rng=lex.rng
    number=rng.choice(("sg","pl")); base._np_en(b,lex,number=number,role="SUBJECT")
    rows=lex.verbs[("en","walk")]
    forms=[r for r in rows if r["mood"].lower()=="infinitive"]
    if not forms: raise ValueError("NO_ATTESTED_EN_BASE_FORM:walk")
    v=forms[0]
    b.feature_dimensions={"subject_number":number,"voice":"active","tense":"past","aspect":"simple",
                          "negation":True,"structure":"simple","complement_family":"prepositional"}
    b.add("did",role="AUXILIARY"); b.add("not"); b.add(v["surface_form"],role="PREDICATE",lexical=v)
    start=b.length+1; b.add("through"); _,span=base._np_en(b,lex,role="PP_NP")
    base._relation(b,"PREPOSITIONAL_COMPLEMENT",(start,span[1]),"PATH_PP")
    return b.finish(construction="negative_intransitive_path_pp",notes={"verified_fact":False})


def _build_case(lex, seed, index, lang, template):
    if template=="fr_negative_pp": return _build_fr_negative_pp(lex,seed,index)
    if template=="en_negative_pp": return _build_en_negative_pp(lex,seed,index)
    return base._build_fr(lex,seed,index,template) if lang=="fr" else base._build_en(lex,seed,index,template)
def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha_file(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()


def generate(seed: int, per_family: int, *, split: str, budget_seconds: float=300,
             budget_mib: float=1024, reservoir_size: int=2500,
             excluded_text_hashes: set[str] | None=None) -> dict:
    if split not in {"train", "validation", "smoke"}:
        raise ValueError("FINAL_BLIND_GENERATION_DISABLED_UNTIL_PROTOCOL_SIGNOFF")
    if per_family < 1 or budget_seconds <= 0 or budget_mib <= 0:
        raise ValueError("INVALID_BUDGET")
    started=time.perf_counter(); tracemalloc.start()
    lex=base.Lexicon(base.DB, seed, reservoir_size=reservoir_size)
    cases=[]; seen=set(); excluded=excluded_text_hashes or set(); skipped={}
    schedule=[]
    schedule_rng=random.Random(seed ^ 0x58412C)
    for family, bylang in PLAN.items():
        for lang in ("fr","en"):
            templates=bylang.get(lang, ())
            if not templates:
                skipped[f"{lang}:{family}"]="NO_COMPATIBLE_TEMPLATE"
                continue
            # Deterministic balanced template cycling, shuffled by seed.
            templates=list(templates); schedule_rng.shuffle(templates)
            for n in range(per_family):
                schedule.append((family,lang,templates[n % len(templates)],n))
    try:
        for idx,(family,lang,template,n) in enumerate(schedule,1):
            elapsed=time.perf_counter()-started; _,peak=tracemalloc.get_traced_memory()
            if elapsed>budget_seconds or peak>budget_mib*1024*1024:
                raise RuntimeError("GENERATION_BUDGET_EXHAUSTED")
            case=_build_case(lex,seed,idx,lang,template)
            source=normalize_and_verify(case["text"])
            case["text"]=source
            th=sha_bytes(source.encode("utf-8"))
            if th in seen: raise ValueError("DUPLICATE_TEXT_WITHIN_SPLIT")
            if th in excluded: raise ValueError("TEXT_OVERLAP_WITH_PRIOR_SPLIT")
            seen.add(th)
            case["id"]=f"X12C-{split}-{seed}-{idx:05d}"
            case["coverage_family"]=family
            case["series_split"]=split
            case["oracle"]["coverage_family"]=family
            case["oracle"]["test_status_claim"]="UNSCORED"
            case["oracle"]["verified_fact"]=False
            # Existing source oracle remains visible; no parser output is read.
            cases.append(case)
        verify_dataset_texts(cases)
        elapsed=time.perf_counter()-started; _,peak=tracemalloc.get_traced_memory()
        expected=len(schedule)
        counts={f"{lang}:{family}":sum(c["language"]==lang and c["coverage_family"]==family for c in cases)
                for family,bylang in PLAN.items() for lang in ("fr","en") if bylang.get(lang)}
        signatures={f"{lang}:{family}":sorted({json.dumps(c["oracle"]["feature_dimensions"],sort_keys=True)
                    for c in cases if c["language"]==lang and c["coverage_family"]==family})
                    for family,bylang in PLAN.items() for lang in ("fr","en") if bylang.get(lang)}
        return {"schema":"F10_X12C_QUOTA_FORGE_V2","split":split,"seed":seed,
          "created_before_parser_execution":True,"case_count":len(cases),"target_per_family_per_language":per_family,
          "counts":counts,"language_counts":{"fr":sum(c["language"]=="fr" for c in cases),"en":sum(c["language"]=="en" for c in cases)},
          "unique_texts":len(seen),"text_sha256_set":sorted(seen),
          "structural_signature_count_by_family":{k:len(v) for k,v in signatures.items()},
          "template_ids_by_family":{f:{l:list(v) for l,v in langs.items()} for f,langs in PLAN.items()},
          "lexicon_sha256":sha_file(base.DB),"source_generator_sha256":sha_file(HERE/"grammar_forge_v1_source.py"),
          "unicode":{"encoding":"UTF-8 strict","normalization":"NFC","round_trip_verified":True,
                     "U+FFFD_rejected":True,"question_mark_substitution_rejected":True},
          "oracle":{"origin":"existing X5 generator structure/template fields","parser_independent":True,
                    "human_adjudication":"NOT_PERFORMED","final_blind":"NOT_GENERATED"},
          "metrics":{"elapsed_ms":round(elapsed*1000,3),"peak_tracemalloc_bytes":peak,
                     "budget_seconds":budget_seconds,"budget_mib":budget_mib,
                     "active_combinations":1,"truncated":0 if len(cases)==expected else expected-len(cases)},
          "skipped":skipped,"cases":cases}
    finally:
        lex.close(); tracemalloc.stop()


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--split",choices=("smoke","train","validation"),required=True)
    p.add_argument("--seed",type=int,required=True); p.add_argument("--per-family",type=int,default=1)
    p.add_argument("--budget-seconds",type=float,default=300); p.add_argument("--budget-mib",type=float,default=1024)
    p.add_argument("--output",type=Path,required=True); p.add_argument("--exclude-manifest",type=Path)
    a=p.parse_args(); excluded=set()
    if a.exclude_manifest: excluded=set(json.loads(a.exclude_manifest.read_text(encoding="utf-8"))["text_sha256_set"])
    payload=generate(a.seed,a.per_family,split=a.split,budget_seconds=a.budget_seconds,budget_mib=a.budget_mib,excluded_text_hashes=excluded)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(json.dumps({"split":payload["split"],"seed":payload["seed"],"case_count":payload["case_count"],
      "counts":payload["counts"],"unique_texts":payload["unique_texts"],"metrics":payload["metrics"],
      "sha256":sha_file(a.output)},ensure_ascii=True,indent=2))
if __name__=="__main__": main()





