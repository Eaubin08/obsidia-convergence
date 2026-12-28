"""F10-X13 structure-composed grammar dataset forge.

Oracles are built from the generated source structure and corpus rows before
any parser runs. This is a bounded test oracle, not human linguistic adjudication.
"""
from __future__ import annotations
import hashlib, json, random, time, tracemalloc
from pathlib import Path
from . import grammar_forge_v1 as base
from . import grammar_forge_x12c_v2 as x12
from ..unicode_integrity import normalize_and_verify, verify_dataset_texts

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
DB=base.DB
FAMILIES=tuple(x12.PLAN.keys())
LANGS=("fr","en")
SPLITS={"train":2026111921,"validation":2026111922,"test_final":2026111923}
# Use diverse existing constructions. Templates are existing AST producers;
# the dimensions below compose those structures, they do not add parser rules.
TEMPLATES={
 "agreement":{"fr":("fr_do","fr_bad_agreement"),"en":("en_do","en_bad_agreement")},
 "ambiguity":{"fr":("fr_ambiguous",),"en":("en_ambiguous",)},
 "arguments":{"fr":("fr_do","fr_coi"),"en":("en_do","en_ditransitive")},
 "attributes":{"fr":("fr_attribute",),"en":("en_attribute",)},
 "clauses":{"fr":("fr_coordination","fr_relative","fr_negative_do"),"en":("en_coordination","en_relative","en_negative")},
 "morphology":{"fr":("fr_do","fr_bad_agreement"),"en":("en_do","en_bad_agreement")},
 "noun_groups":{"fr":("fr_do","fr_pp"),"en":("en_do","en_pp")},
 "prepositions":{"fr":("fr_pp","fr_negative_pp","fr_coi"),"en":("en_pp","en_negative_pp")},
 "transformations":{"fr":("fr_passive",),"en":("en_passive",)},
 "verbal_chains":{"fr":("fr_passive","fr_zero"),"en":("en_passive","en_progressive","en_zero")},
}

def sha_bytes(data:bytes)->str: return hashlib.sha256(data).hexdigest()
def sha_file(path:Path)->str:
 h=hashlib.sha256()
 with Path(path).open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
 return h.hexdigest()

def _source_tokens(text):
 core=text[:-1] if text.endswith((".","?","!")) else text
 tokens=[]; spans=[]; marks=[]; pos=0
 for raw in core.split(" "):
  token=raw; mark=""
  while token and token[-1] in ",;:":
   mark=token[-1]+mark; token=token[:-1]
  if not token: raise ValueError("SOURCE_TOKEN_EMPTY_AFTER_PUNCTUATION")
  start=pos; end=start+len(token); tokens.append(token); spans.append((start,end)); marks.append(mark); pos+=len(raw)+1
 return tokens,spans,marks

def _identity_entries(tokens, marks):
 entries=[]
 for i,token in enumerate(tokens):
  entries.append((i,token))
  if marks[i]: entries.extend((None,char) for char in marks[i])
 return entries

def _token_entry(index, token, mark):
 return [(index,token)]+([(None,char) for char in mark] if mark else [])

def _map_old_span(span, old_spans, new_spans):
 a,b=span
 ids=[i for i,(x,y) in enumerate(old_spans) if x>=a and y<=b]
 if not ids: raise ValueError("ORACLE_SPAN_HAS_NO_TOKENS")
 if any(old_spans[i][0]<a or old_spans[i][1]>b for i in ids): raise ValueError("ORACLE_SPAN_SPLITS_TOKEN")
 mapped=[new_spans[i] for i in ids if new_spans[i] is not None]
 if len(mapped)!=len(ids): raise ValueError("ORACLE_TOKEN_DROPPED")
 if any(mapped[j][1]!=mapped[j+1][0]-1 for j in range(len(mapped)-1)):
  raise ValueError("ORACLE_SPAN_BECAME_NONCONTIGUOUS")
 return [mapped[0][0],mapped[-1][1]]

def _rebuild(case, entries, punctuation=None, added_roles=None, added_lexical=None, lexical_replacements=None):
 """entries are (old token index or None, surface) pairs; old ranges reindexed."""
 old_text=case["text"]; old_tokens,old_spans,_old_marks=_source_tokens(old_text)
 rendered=""; old_to_new={}
 for old_idx,surface in entries:
  surface=normalize_and_verify(surface)
  if surface in {",",";",":","?","!","."}:
   if rendered: rendered=rendered.rstrip()+surface
   continue
  if rendered: rendered+=" "
  start=len(rendered); rendered+=surface; end=len(rendered)
  if old_idx is not None: old_to_new[old_idx]=(start,end)
 if punctuation is None:
  punctuation=old_text[-1] if old_text and old_text[-1] in ".?!" else "."
 rendered=rendered+punctuation
 rendered=normalize_and_verify(rendered)
 token_map=[None]*len(old_tokens)
 for old_idx,span in old_to_new.items():
  token_map[old_idx]=span
 # remap roles and relations through each source token span
 roles={}
 for role,old_ranges in case["oracle"]["roles"].items():
  roles[role]=[_map_old_span(r,old_spans,token_map) for r in old_ranges]
 relations=[]
 for rel in case["oracle"]["scored_relations"]:
  new_span=_map_old_span(rel["span"],old_spans,token_map)
  relations.append({**rel,"span":new_span,"surface":rendered[new_span[0]:new_span[1]]})
 lexical=[]; replacement_rows=lexical_replacements or {}
 for item in case.get("lexical_provenance",[]):
  old_index=next((i for i,s in enumerate(old_spans) if list(s)==item["span"]),None)
  nspan=_map_old_span(item["span"],old_spans,token_map)
  updated={**item,"span":nspan,"surface":rendered[nspan[0]:nspan[1]]}
  if old_index in replacement_rows:
   updated.update(replacement_rows[old_index]); updated["span"]=nspan; updated["surface"]=updated["surface_form"]
  lexical.append(updated)
 if added_roles:
  for role,span in added_roles.items(): roles.setdefault(role,[]).append(span)
 if added_lexical:
  for item in added_lexical: lexical.append(item)
 case["text"]=rendered
 case["oracle"]["roles"]=roles
 case["oracle"]["scored_relations"]=relations
 case["lexical_provenance"]=lexical
 # Validate every source-bound role and relation after transformation.
 for rel in relations:
  a,b=rel["span"]
  if rendered[a:b]!=rel["surface"]: raise ValueError("ORACLE_SPAN_ROUNDTRIP_MISMATCH")
 for item in lexical:
  a,b=item["span"]
  if rendered[a:b].casefold()!=item["surface_form"].casefold(): raise ValueError("LEXICAL_SPAN_ROUNDTRIP_MISMATCH")
 return case

def _front_pp(case):
 tokens,spans,marks=_source_tokens(case["text"]); roles=case["oracle"]["roles"]
 pps=roles.get("PREPOSITIONAL_COMPLEMENT",[]); subjs=roles.get("SUBJECT",[])
 if len(pps)!=1 or len(subjs)!=1: return case,False
 pa,pb=pps[0]; sa,sb=subjs[0]
 pp_ids=[i for i,(a,b) in enumerate(spans) if a>=pa and b<=pb]
 subj_ids=[i for i,(a,b) in enumerate(spans) if a>=sa and b<=sb]
 if not pp_ids or not subj_ids or pp_ids[0] <= subj_ids[-1]: return case,False
 rest=[i for i in range(len(tokens)) if i not in pp_ids]
 # Require a simple source clause, and front exactly one complete PP.
 pred_spans=roles.get("PREDICATE",[])
 if not pred_spans or len(pred_spans)>2: return case,False
 pp_entries=[entry for i in pp_ids for entry in _token_entry(i,tokens[i],marks[i])]
 rest_entries=[entry for i in range(len(tokens)) if i not in pp_ids for entry in _token_entry(i,tokens[i],marks[i])]
 entries=pp_entries+[(None,",")]+rest_entries
 # Correct orthography after movement; capitalization is not a lexical change.
 entries[0]=(entries[0][0],entries[0][1][:1].upper()+entries[0][1][1:])
 # Subject article was sentence-initial; make it lower case after fronting.
 for k,(i,tok) in enumerate(entries):
  if i==subj_ids[0]: entries[k]=(i,tok[:1].lower()+tok[1:])
 return _rebuild(case,entries),True

def _terminal_question(case):
 tokens,spans,marks=_source_tokens(case["text"])
 return _rebuild(case,_identity_entries(tokens,marks),punctuation="?")

def _change_simple_tense(case,lex,lang,requested):
 roles=case["oracle"]["roles"]
 pred=roles.get("PREDICATE",[])
 if len(pred)!=1: return case,False
 items=[x for x in case.get("lexical_provenance",[]) if x.get("span")==pred[0] and x.get("pos")=="verb"]
 if len(items)!=1: return case,False
 item=items[0]; lemma=item.get("lemma"); number=case["oracle"]["feature_dimensions"].get("subject_number","sg")
 if not lemma: return case,False
 if lang=="fr":
  rows=[r for r in lex.verbs.get(("fr",lemma),[]) if r["mood"].lower()=="indicative" and r["person"]=="3" and r["number"]==number and r["tense"].lower() in {"present","imperfect","future"}]
  eligible=[r for r in rows if r["tense"].lower()==requested]
 else:
  kind="past" if requested=="past" else ("present3pl" if number=="pl" else "present3sg")
  try: eligible=[lex.en_verb(lemma,kind)]
  except ValueError: eligible=[]
 if not eligible: return case,False
 row=lex.rng.choice(eligible); old_tokens,old_spans,old_marks=_source_tokens(case["text"])
 token_i=next(i for i,s in enumerate(old_spans) if list(s)==item["span"])
 entries=_identity_entries(old_tokens,old_marks)
 entries=[(i,row["surface_form"] if i==token_i else tok) if i is not None else (None,tok) for i,tok in entries]
 # replace lexical metadata while preserving source row identity
 rebuilt=_rebuild(case,entries,lexical_replacements={token_i:row})
 rebuilt["oracle"]["feature_dimensions"]["tense"]=requested
 return rebuilt,True

def _english_did_question(case,lex):
 """Corpus-backed do-support inversion for English simple past cases."""
 tokens,spans,marks=_source_tokens(case["text"]); roles=case["oracle"]["roles"]
 if case["language"]!="en" or case["oracle"]["feature_dimensions"].get("voice")!="active": return case,False
 if case["oracle"]["feature_dimensions"].get("tense")!="past": return case,False
 pred=roles.get("PREDICATE",[])
 if len(pred)!=1: return case,False
 item=next((x for x in case.get("lexical_provenance",[]) if x.get("span")==pred[0] and x.get("pos")=="verb"),None)
 if not item: return case,False
 lemma=item.get("lemma"); base_rows=[r for r in lex.verbs.get(("en",lemma),[]) if r["mood"].lower()=="infinitive"]
 aux_rows=[r for r in lex.con.execute("SELECT surface_form,lemma,lang,pos,mood,tense,person,number,gender,morpho_tag,source_id FROM inflections WHERE lang='en' AND pos='verb' AND lemma='do'").fetchall()]
 if not base_rows: return case,False
 # Re-query as dictionaries because the readonly corpus is authoritative provenance.
 cols=[x[0] for x in lex.con.execute("SELECT surface_form,lemma,lang,pos,mood,tense,person,number,gender,morpho_tag,source_id FROM inflections WHERE lang='en' AND pos='verb' AND lemma='do' LIMIT 0").description]
 aux_dicts=[dict(zip(cols,row)) for row in aux_rows]
 did=[r for r in aux_dicts if r["surface_form"].casefold()=="did" and r["mood"].lower()=="indicative"]
 if not did: return case,False
 base_row=lex.rng.choice(base_rows); aux_row=did[0]
 pi=next(i for i,s in enumerate(spans) if list(s)==item["span"])
 subj=roles.get("SUBJECT",[])
 if len(subj)!=1: return case,False
 subj_ids=[i for i,(a,b) in enumerate(spans) if a>=subj[0][0] and b<=subj[0][1]]
 if not subj_ids: return case,False
 entries=[(None,"Did")]+[(i,base_row["surface_form"] if i==pi else (tok[:1].lower()+tok[1:] if i==subj_ids[0] else tok)) if i is not None else (None,tok) for i,tok in _identity_entries(tokens,marks)]
 rebuilt=_rebuild(case,entries,punctuation="?",added_roles={"AUXILIARY": [0,3]},lexical_replacements={pi:base_row})
 # The auxiliary span is added after output layout is known.
 aux_span=[0,3]
 rebuilt["oracle"]["roles"]["AUXILIARY"]=[aux_span]
 rebuilt["lexical_provenance"].append({"surface":"Did","surface_form":"Did","span":aux_span,**aux_row})
 rebuilt["oracle"]["feature_dimensions"].update({"tense":"past","interrogation":"syntactic_do_support"})
 rebuilt["construction"]="english_do_support_yes_no_question"
 return rebuilt,True

def _build_case(lex,seed,index,lang,family,template):
 if template in {"fr_negative_pp","en_negative_pp"}: return x12._build_case(lex,seed,index,lang,template)
 return base._build_fr(lex,seed,index,template) if lang=="fr" else base._build_en(lex,seed,index,template)

def _compose(case,lex,lang,family,template,local_i,split):
 dims=case["oracle"]["feature_dimensions"]
 dims["interrogation"]="declarative"
 dims["surface_order"]="postposed_or_base"
 trace=[]
 # Vary tense only through corpus-attested forms and compatible simple clauses.
 if family in {"arguments","noun_groups","prepositions"} and template in {"fr_do","fr_pp","en_do","en_pp","fr_negative_do"}:
  options=("present","imperfect","future") if lang=="fr" else ("present","past")
  requested=options[local_i%len(options)]
  case,changed=_change_simple_tense(case,lex,lang,requested)
  if changed: trace.append("CORPUS_ATTESTED_TENSE_VARIANT")
 # PP order changes are structural and preserve the same PP/NP roles and spans.
 pp_templates={"fr_pp","en_pp","fr_negative_pp","en_negative_pp"}
 if template in pp_templates and (local_i%4 in {1,3}):
  case,changed=_front_pp(case)
  if changed:
   trace.append("WHOLE_PP_FRONTING_WITH_COMMA")
   case["oracle"]["feature_dimensions"]["surface_order"]="fronted_pp"
 # A question mark is an explicit intonational/echo-question variant, not claimed
 # as syntactic inversion. Some English past cases use actual corpus-backed inversion.
 if local_i%5==0:
  if lang=="en" and template in {"en_do","en_zero"} and local_i%10==0:
   case,changed=_english_did_question(case,lex)
   if changed: trace.append("CORPUS_BACKED_DID_INVERSION")
  if not trace or trace[-1]!="CORPUS_BACKED_DID_INVERSION":
   case=_terminal_question(case); case["oracle"]["feature_dimensions"]["interrogation"]="intonational_question"
   trace.append("TERMINAL_INTONATION_QUESTION")
 else:
  case["oracle"]["feature_dimensions"]["interrogation"]="declarative"
 case["oracle"]["feature_dimensions"]["template_id"]=template
 case["oracle"]["feature_dimensions"]["family_cell"]=f"{lang}:{family}"
 case["oracle"]["ambiguity_status"]="PRESERVED" if case["oracle"].get("ambiguity_alternatives") else "NONE_CLAIMED"
 case["oracle"]["oracle_source"]="X13 generator AST/template plus pinned lexical rows; parser outputs never consulted"
 case["oracle"]["human_adjudication"]="NOT_PERFORMED"
 case["oracle"]["verified_fact"]=False
 case["oracle"]["decision_authority"]="KX108_ONLY"
 case["oracle"]["memory_write"]=False
 case["oracle"]["emits_act"]=False
 case["mutation_trace"]=trace
 case["source_structure"]={"template_id":template,"roles":case["oracle"]["roles"],"relations":case["oracle"]["scored_relations"],"feature_dimensions":dict(case["oracle"]["feature_dimensions"])}
 case["text"]=normalize_and_verify(case["text"])
 return case

def collect_legacy_exclusions(paths):
 """Read only manifests from X12C smoke/preview, never X11 final artifacts."""
 hashes=set(); sources=[]
 for path in paths:
  p=Path(path); data=json.loads(p.read_text(encoding="utf-8")); values=data.get("text_sha256_set")
  if not isinstance(values,list): raise ValueError("LEGACY_EXCLUSION_MANIFEST_INVALID")
  hashes.update(values); sources.append({"path":str(p),"sha256":sha_file(p),"count":len(values)})
 return hashes,sources

def generate(split, per_family_language=100, excluded_hashes=None, budget_seconds=1800, budget_mib=2048, trace_memory=False):
 if split not in SPLITS or per_family_language<1: raise ValueError("SPLIT_OR_QUOTA_INVALID")
 started=time.perf_counter(); seed=SPLITS[split]; traced=False
 if trace_memory: tracemalloc.start(); traced=True
 lex=base.Lexicon(DB,seed,reservoir_size=2500); excluded=set(excluded_hashes or ()); seen=set(); cases=[]; attempts=0
 encoded_bytes=0
 schedule=[]
 for family in FAMILIES:
  for lang in LANGS:
   temps=TEMPLATES[family][lang]
   for i in range(per_family_language): schedule.append((family,lang,i,temps[i%len(temps)]))
 rng=random.Random(seed ^ 0x583133)
 rng.shuffle(schedule)
 cell_counts={f"{family}:{lang}":0 for family in FAMILIES for lang in LANGS}
 try:
  for family,lang,local_i,template in schedule:
   while True:
    attempts+=1
    if time.perf_counter()-started>budget_seconds: raise RuntimeError("X13_TIME_BUDGET_EXHAUSTED")
    peak=tracemalloc.get_traced_memory()[1] if traced else encoded_bytes
    if peak>budget_mib*1024*1024: raise RuntimeError("X13_MEMORY_BUDGET_EXHAUSTED")
    global_index=len(cases)+1
    case=_build_case(lex,seed,global_index,lang,family,template)
    case=_compose(case,lex,lang,family,template,local_i,split)
    text=normalize_and_verify(case["text"])
    # Identity and source integrity checked before this case is admitted to a set.
    if text!=case["text"]: raise ValueError("TEXT_NORMALIZATION_CHANGED")
    digest=sha_bytes(text.encode("utf-8"))
    if digest in seen or digest in excluded: continue
    verify_dataset_texts([case])
    case["id"]=f"X13-{split}-{seed}-{global_index:06d}"
    case["seed"]=seed; case["series_split"]=split
    case["coverage_family"]=family; case["language"]=lang
    case["oracle"]["coverage_family"]=family; case["oracle"]["language"]=lang
    case["oracle"]["test_status_claim"]="UNSCORED"
    case["text_sha256"]=digest
    seen.add(digest); cases.append(case); cell_counts[f"{family}:{lang}"]+=1
    encoded_bytes+=len(json.dumps(case,ensure_ascii=False,separators=(",",":")).encode("utf-8"))
    break
  elapsed=time.perf_counter()-started
  peak=tracemalloc.get_traced_memory()[1] if traced else encoded_bytes
  counts={f"{f}:{l}":sum(c["coverage_family"]==f and c["language"]==l for c in cases) for f in FAMILIES for l in LANGS}
  # Pairwise report is over observed admissible values; it is descriptive, not a claim of full Cartesian coverage.
  factor_values={}
  for c in cases:
   d=c["oracle"]["feature_dimensions"]
   for k,v in d.items(): factor_values.setdefault(k,set()).add(str(v))
  signatures={}
  for f in FAMILIES:
   for l in LANGS:
    group=[c for c in cases if c["coverage_family"]==f and c["language"]==l]
    signatures[f"{f}:{l}"]=sorted({json.dumps(c["oracle"]["feature_dimensions"],sort_keys=True,ensure_ascii=False) for c in group})
  return {"schema":"F10_X13_GENERATED_TEST_SET_V1","split":split,"seed":seed,
   "case_count":len(cases),"per_family_language_quota":per_family_language,"counts":counts,
   "language_counts":{l:sum(c["language"]==l for c in cases) for l in LANGS},
   "unique_texts":len(seen),"text_sha256_set":sorted(seen),"cases":cases,
   "dimensions_observed":{k:sorted(v) for k,v in factor_values.items()},
   "signature_counts_by_cell":{k:len(v) for k,v in signatures.items()},
   "lexicon_sha256":sha_file(DB),"source_generator_sha256":sha_file(HERE/"grammar_forge_x13.py"),
   "source_template_sha256":sha_file(HERE/"grammar_forge_v1_source.py"),
   "reference_x12c_sha256":sha_file(HERE/"grammar_forge_x12c_v2.py"),
   "oracle":{"origin":"independent X13 source AST/template + pinned lexical rows; P1/X2/X3 never read",
             "human_adjudication":"NOT_PERFORMED","verified_fact":False,
             "final_blind_generated":split=="test_final","final_blind_scored":False},
   "integrity":{"encoding":"UTF-8 strict","normalization":"NFC","round_trip":True,
                 "U+FFFD_rejected":True,"question_mark_word_substitution_rejected":True,
                 "legacy_and_prior_split_overlap_rejected":True},
   "metrics":{"elapsed_ms":round(elapsed*1000,3),"memory_bytes":peak,
               "memory_measurement":"TRACEMALLOC_PEAK" if traced else "SERIALIZED_DATASET_SIZE_PROXY_NOT_PROCESS_RAM",
               "attempts":attempts,"budget_seconds":budget_seconds,"budget_mib":budget_mib,
               "active_combinations":1,"truncated":0}}
 finally:
  lex.close()
  if traced: tracemalloc.stop()
