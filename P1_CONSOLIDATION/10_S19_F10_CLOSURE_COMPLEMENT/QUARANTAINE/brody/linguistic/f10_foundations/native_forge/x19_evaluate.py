"""F10-X19 multidimensional scorer. Reads sealed X18 inputs; never edits them."""
from __future__ import annotations
import argparse, hashlib, json, re, sys, time, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# Native package imports; no path injection.
from brody.linguistic.french_grammar import parse_utterance
FAMILIES=["vocabulary","morphology","conjugation","agreement","noun_groups","subject_predicate","objects_recipients","prepositions_complements","coordination_subordination","active_passive","negation_interrogation","grammatical_ambiguity","pronouns_coreference","tense_aspect","grammar_correction","idioms","discourse_context","native_generation"]
CONTRACT={"vocabulary":"HOLD","morphology":"HOLD","conjugation":"DIAGNOSTIC","agreement":"DIAGNOSTIC","noun_groups":"DIAGNOSTIC","subject_predicate":"SCORABLE","objects_recipients":"DIAGNOSTIC","prepositions_complements":"DIAGNOSTIC","coordination_subordination":"HOLD","active_passive":"DIAGNOSTIC","negation_interrogation":"DIAGNOSTIC","grammatical_ambiguity":"HOLD","pronouns_coreference":"HOLD","tense_aspect":"DIAGNOSTIC","grammar_correction":"HOLD","idioms":"HOLD","discourse_context":"HOLD","native_generation":"HOLD"}
LEGACY_PROXY_EXCLUDE={"native_generation"}
CERT_REQUIRED={"subject_predicate":("subject_span","predicate_head_span","authority_boundary")}
def norm(s): return "".join(c for c in unicodedata.normalize("NFD",str(s or "")).casefold() if unicodedata.category(c)!="Mn")
def occ(text,phrase):
 if not phrase:return []
 return [m.span() for m in re.finditer(r"(?<!\w)"+re.escape(phrase)+r"(?!\w)",text,re.I)]
def reanchor(row):
 text=row["text"]; fs=[dict(x) for x in row.get("oracle",{}).get("features",[])]; by=defaultdict(list)
 for i,f in enumerate(fs):by[f.get("head_text","")].append(i)
 for phrase,inds in by.items():
  matches=occ(text,phrase)
  if len(matches)!=len(inds):return None,"HEAD_OCCURRENCE_MISMATCH"
  for i,span in zip(inds,matches):fs[i]["head_span"]=list(span)
 used=set(); prev=0
 for f in fs:
  h=f.get("head_span")
  if not h:return None,"HEAD_SPAN_MISSING"
  candidates=[x for x in occ(text,f.get("subject_text","")) if x[1]<=h[0] and x[0]>=prev and x not in used]
  if len(candidates)!=1:return None,"SUBJECT_OCCURRENCE_AMBIGUOUS"
  f["subject_span"]=list(candidates[0]); used.add(candidates[0]); prev=h[1]
 for f in fs:
  if text[f["subject_span"][0]:f["subject_span"][1]].casefold()!=f["subject_text"].casefold():return None,"SUBJECT_REANCHOR_VERIFY_FAIL"
  if text[f["head_span"][0]:f["head_span"][1]].casefold()!=f["head_text"].casefold():return None,"HEAD_REANCHOR_VERIFY_FAIL"
 return fs,"REANCHORED_FROM_AST_SURFACE"
def parse_relations(analysis):
 gs={g.get("id"):g for g in analysis.get("groups",[]) if g.get("id")}; ts={t.get("id"):t for t in analysis.get("tokens",[]) if t.get("id")}; out=set()
 for d in analysis.get("dependencies",[]):
  if d.get("relation")!="SUBJECT":continue
  h=gs.get(d.get("head"),{}); sub=gs.get(d.get("dependent"),{}); chain=h.get("verbal_chain") or {}
  ss=(chain.get("grammatical_subject") or {}).get("span") or sub.get("span")
  if analysis.get("language")=="en": ps=(chain.get("lexical_part") or {}).get("span") or (chain.get("finite_verb") or {}).get("span")
  else: ps=ts.get(h.get("head_token_ref"),{}).get("span") or (chain.get("lexical_part") or {}).get("span") or (chain.get("finite_verb") or {}).get("span")
  if ss and ps:out.add((tuple(ss),tuple(ps)))
 return out
def check_features(row,frame,fs):
 a=frame.structural_analysis or {}; gs=a.get("groups",[]); ts=a.get("tokens",[]); gd={g.get("id"):g for g in gs if g.get("id")}; td={t.get("id"):t for t in ts if t.get("id")}; units={u.id:u for u in frame.units}; out=defaultdict(list)
 for f in fs:
  hs=tuple(f["head_span"]); ss=tuple(f["subject_span"])
  def lexical_span(g):
   ch=g.get("verbal_chain") or {}
   lp=ch.get("lexical_part") or {}
   if lp.get("span"):return tuple(lp["span"])
   if ch.get("lexical_part",{}).get("span"):return tuple(ch["lexical_part"]["span"])
   return tuple(td.get(g.get("head_token_ref"),{}).get("span",()))
  pred_groups=[g for g in gs if g.get("kind") in {"VP","VERBAL_CHAIN"}]
  vp=next((g for g in pred_groups if lexical_span(g)==hs),None)
  subject=next((g for g in gs if g.get("function") in {"SUBJECT","GRAMMATICAL_SUBJECT"} and tuple(g.get("span",()))==ss),None)
  out["subject_span"].append(bool(subject)); out["predicate_head_span"].append(bool(vp))
  head=[t for t in ts if tuple(t.get("span",()))==hs]
  out["lexical_lemma"].append(any(norm(x.get("lemma"))==norm(f.get("lemma")) for t in head for x in t.get("nature_analyses",[])))
  if not vp:continue
  chain=vp.get("verbal_chain") or {}; unit=units.get(vp.get("predicate_ref"))
  lexical=chain.get("lexical_part") or {}
  projected_lemma=lexical.get("lemma") or vp.get("head")
  out["lemma_projection"].append(norm(projected_lemma)==norm(f.get("lemma")))
  funcs={g.get("function") for g in gs if g.get("predicate_ref")==vp.get("predicate_ref") and vp.get("predicate_ref")}
  kids=[gd.get(i,{}) for i in (vp.get("children") or [])]; funcs|={g.get("function") for g in kids}; kinds={g.get("kind") for g in kids}
  comp=f.get("complement")
  has_object=bool(chain.get("direct_object") or (unit and unit.objects) or "DIRECT_OBJECT" in funcs)
  has_pp=bool("OBLIQUE" in funcs or "PP" in kinds or any(getattr(x,"unit",None)==vp.get("predicate_ref") for x in frame.oblique_arguments))
  has_pred=bool(funcs & {"PREDICATIVE_COMPLEMENT","ATTRIBUTE","SUBJECT_COMPLEMENT"})
  if comp=="OBJECT":ok=has_object
  elif comp=="PP":ok=has_pp
  elif comp=="PREDICATIVE":ok=has_pred or bool(chain.get("predicative_complement"))
  elif comp=="NONE":ok=not (has_object or has_pp or has_pred)
  else:ok=None
  if ok is not None:out["complement_kind"].append(ok)
  if "negative" in chain: actual_neg=bool(chain.get("negative"))
  else:actual_neg=bool(unit and unit.polarity=="negative")
  if unit is not None or "negative" in chain:out["negation"].append(actual_neg==bool(f.get("negated")))
  av=chain.get("voice");ev=f.get("voice")
  if av and ev:out["voice"].append(av==ev)
  av=str(chain.get("aspect") or chain.get("tense_aspect") or (unit.tense_aspect if unit else "")).upper();ev=f.get("aspect")
  amap={"SIMPLE":{"PRESENT","SIMPLE","SIMPLE_PRESENT","SIMPLE_PAST","PAST","SIMPLE_PASSIVE"},"PAST":{"PAST","SIMPLE_PAST","COMPOUND_PAST","PAST_PERFECT"},"PERFECT":{"PERFECT","COMPOUND_PAST","PRESENT_PERFECT","PAST_PERFECT"},"PROGRESSIVE":{"PROGRESSIVE","PRESENT_PROGRESSIVE","PAST_PROGRESSIVE"}}
  if av and ev:out["tense_aspect"].append(av in amap.get(ev,{ev}))
  if subject:
   if "agreement" in chain: out["agreement"].append(chain.get("agreement")=="COMPATIBLE")
   else:
    ag=[x for x in a.get("agreements",[]) if x.get("kind")=="SUBJECT_VERB" and x.get("head")==subject.get("id") and x.get("dependent")==vp.get("id")]
    out["agreement"].append(bool(ag) and any(x.get("status")=="COMPATIBLE" for x in ag))
  if f.get("voice")=="PASSIVE" and f.get("agent_span"):
   agent_span=chain.get("agent",{}).get("span")
   if agent_span: out["passive_agent_span"].append(tuple(agent_span)==tuple(f["agent_span"]))
   else: out["passive_agent_span"].append(any(g.get("function")=="AGENT" and tuple(g.get("span",()))==tuple(f["agent_span"]) for g in gs))
  if f.get("voice")=="PASSIVE" and f.get("patient_span"):
   patient_span=chain.get("patient",{}).get("span")
   out["passive_patient_span"].append(tuple(patient_span)==tuple(f["patient_span"]) if patient_span else bool(subject and tuple(subject.get("span",()))==tuple(f["patient_span"])))
 b=a.get("boundary") or {};authority=b.get("decision_authority",a.get("authority"));verified=b.get("verified_fact",a.get("verified_fact"));out["authority_boundary"].append(authority=="KX108_ONLY" and verified is False)
 out["source_preservation"].append(a.get("original")==row["text"])
 return out
def sha_bundle(files):
 h=hashlib.sha256()
 for p in files:h.update(p.name.encode()+b"\0"+hashlib.sha256(p.read_bytes()).digest())
 return h.hexdigest()
def run(input_dir,split):
 files=sorted(Path(input_dir).glob("*.jsonl")); manifest=Path(input_dir)/"GENERATION_MANIFEST.json"
 if not files:raise ValueError("no JSONL input")
 m=json.loads(manifest.read_text(encoding="utf-8"));
 if m.get("families")!=FAMILIES:raise ValueError("family list mismatch")
 cells={}; dims=defaultdict(Counter); dcell=defaultdict(lambda:defaultdict(Counter)); counts=Counter(); oracle=Counter(); oracle_hold=Counter(); legacy=[0,0,0]; strict=[0,0,0]; total=0; start=time.perf_counter()
 for path in files:
  with path.open(encoding="utf-8",newline="") as stream:
   for lineno,line in enumerate(stream,1):
    r=json.loads(line); text=r["text"]
    if "\ufffd" in text or unicodedata.normalize("NFC",text)!=text:raise ValueError(f"Unicode integrity failure {path.name}:{lineno}")
    total+=1; frame=parse_utterance(text,language=r["language"]); a=frame.structural_analysis or {}; anchored,astat=reanchor(r);oracle[astat]+=1
    key=f"{r['family']}|{r['language']}|S{r['series']}"; c=cells.setdefault(key,{"family":r["family"],"language":r["language"],"series":r["series"],"cases":0,"certification":Counter(),"relation_cases":0,"tp":0,"fp":0,"fn":0}); c["cases"]+=1
    if anchored is None: oracle_hold[key]+=1; gold=set()
    else: gold={(tuple(f["subject_span"]),tuple(f["head_span"])) for f in anchored}
    pred=parse_relations(a);hit=gold&pred
    eligible=(anchored is not None and r.get("oracle",{}).get("status")=="SCORABLE" and r.get("family_status")!="HOLD" and r["family"] not in LEGACY_PROXY_EXCLUDE and a.get("status") in {"STRUCTURALLY_ANALYZED","GROUNDED_IN_PARSE"})
    if eligible:
     vals=(len(hit),len(pred-gold),len(gold-pred));legacy=[x+y for x,y in zip(legacy,vals)];c["tp"]+=vals[0];c["fp"]+=vals[1];c["fn"]+=vals[2];c["relation_cases"]+=1
    checks=check_features(r,frame,anchored or [])
    for name,items in checks.items():
     d=dims[name]; dc=dcell[name][key]; n=len(items); ok=sum(items)
     d.update(evaluated=n,correct=ok,errors=n-ok);dc.update(evaluated=n,correct=ok,errors=n-ok)
    status_contract=CONTRACT.get(r["family"],"HOLD")
    required=CERT_REQUIRED.get(r["family"],())
    measured=[checks.get(name,[]) for name in required]
    if anchored is None or status_contract!="SCORABLE" or r.get("oracle",{}).get("status")!="SCORABLE":status="HOLD"
    elif not required or any(not v for v in measured):status="HOLD"
    elif all(all(v) for v in measured):status="PASS"
    elif any(any(v) for v in measured):status="PARTIAL"
    else:status="FAIL"
    c["certification"][status]+=1;counts[status]+=1
    if anchored is not None and status_contract=="SCORABLE" and r.get("oracle",{}).get("status")=="SCORABLE":
     outcomes=[bool(v) and all(v) for v in checks.values()]
     strict[0]+=sum(outcomes);strict[1]+=sum(not x for x in outcomes);strict[2]+=0
 def prf(x):
  tp,fp,fn=x;p=tp/(tp+fp) if tp+fp else 0;r=tp/(tp+fn) if tp+fn else 0;return {"tp":tp,"fp":fp,"fn":fn,"precision":p,"recall":r,"f1":2*p*r/(p+r) if p+r else 0}
 for c in cells.values():
  c["certification"]=dict(c["certification"]);c["relation"]=prf((c.pop("tp"),c.pop("fp"),c.pop("fn")))
 return {"split":split,"cases":total,"elapsed_seconds":round(time.perf_counter()-start,3),"parser_sha256":hashlib.sha256((ROOT/"app/semantic/lattice/french_grammar.py").read_bytes()).hexdigest(),"dataset_sha256":sha_bundle(files),"manifest_sha256":hashlib.sha256(manifest.read_bytes()).hexdigest(),"counts":dict(counts),"oracle_reanchoring":{"counts":dict(oracle),"hold_cells":dict(oracle_hold)},"legacy_relation_proxy_reanchored":prf(legacy),"dimensions":{k:{"evaluated":v["evaluated"],"correct":v["correct"],"errors":v["errors"],"accuracy":v["correct"]/v["evaluated"] if v["evaluated"] else None,"cells":{ck:dict(cv) for ck,cv in dcell[k].items()}} for k,v in dims.items()},"cells":cells,"contract_status":CONTRACT,"certification_required_dimensions":CERT_REQUIRED,"feature_record_checks":{"all_available_feature_checks_pass":strict[0],"feature_records_evaluated":strict[0]+strict[1]}}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--input-dir',required=True);ap.add_argument('--split',required=True);ap.add_argument('--output',required=True);a=ap.parse_args();res=run(a.input_dir,a.split);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps({k:res[k] for k in ('split','cases','elapsed_seconds','counts','oracle_reanchoring','legacy_relation_proxy_reanchored','dataset_sha256','parser_sha256')},ensure_ascii=True))
if __name__=='__main__':main()
