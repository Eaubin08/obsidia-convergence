from __future__ import annotations
import hashlib, itertools, json, random, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SEEDS = {1: 230231, 2: 230232, 3: 230233}

# Independent clause trees first; lexical realization is attached only afterward.
TEMPLATES = {
    "en": {
        "matrix": [
            {"id":"m_simple","text":"The child walks","subject":"The child","head":"walks","lemma":"walk","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"m_neg","text":"The child does not walk","subject":"The child","head":"walk","lemma":"walk","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":True},
            {"id":"m_pp","text":"The guard walks near the door","subject":"The guard","head":"walks","lemma":"walk","aspect":"SIMPLE","complement":"PP","complement_text":"near the door","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"m_object","text":"The child opens the door","subject":"The child","head":"opens","lemma":"open","aspect":"SIMPLE","complement":"OBJECT","complement_text":"the door","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"m_passive","text":"The letter was opened by the guard","subject":"The letter","head":"opened","lemma":"open","aspect":"PAST","complement":"NONE","number":"sg","voice":"PASSIVE","negated":False,"agent_text":"the guard","patient_text":"The letter"},
            {"id":"m_copular","text":"The child is ready","subject":"The child","head":"is","lemma":"be","aspect":"SIMPLE","complement":"PREDICATIVE","complement_text":"ready","number":"sg","voice":"ACTIVE","negated":False},
        ],
        "subordinate": [
            {"id":"s_simple","text":"the guard waits","subject":"the guard","head":"waits","lemma":"wait","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"s_neg","text":"the guard does not wait","subject":"the guard","head":"wait","lemma":"wait","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":True},
            {"id":"s_pp","text":"the guard walks near the door","subject":"the guard","head":"walks","lemma":"walk","aspect":"SIMPLE","complement":"PP","complement_text":"near the door","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"s_object","text":"the guard opens the door","subject":"the guard","head":"opens","lemma":"open","aspect":"SIMPLE","complement":"OBJECT","complement_text":"the door","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"s_copular","text":"the guard is ready","subject":"the guard","head":"is","lemma":"be","aspect":"SIMPLE","complement":"PREDICATIVE","complement_text":"ready","number":"sg","voice":"ACTIVE","negated":False},
        ],
        "connectors": [(x,"SUBORDINATION") for x in ("when","while","because","although","if")],
    },
    "fr": {
        "matrix": [
            {"id":"m_simple","text":"Le chien marche","subject":"Le chien","head":"marche","lemma":"marcher","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"m_neg","text":"Le chien ne marche pas","subject":"Le chien","head":"marche","lemma":"marcher","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":True},
            {"id":"m_pp","text":"Le garde marche pr\u00e8s de la porte","subject":"Le garde","head":"marche","lemma":"marcher","aspect":"SIMPLE","complement":"PP","complement_text":"pr\u00e8s de la porte","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"m_object","text":"Le chien ouvre la porte","subject":"Le chien","head":"ouvre","lemma":"ouvrir","aspect":"SIMPLE","complement":"OBJECT","complement_text":"la porte","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"m_passive","text":"La lettre a \u00e9t\u00e9 ouverte par le garde","subject":"La lettre","head":"ouverte","lemma":"ouvrir","aspect":"PAST","complement":"NONE","number":"sg","voice":"PASSIVE","negated":False,"agent_text":"le garde","patient_text":"La lettre"},
            {"id":"m_copular","text":"Le chien est pr\u00eat","subject":"Le chien","head":"est","lemma":"?tre","aspect":"SIMPLE","complement":"PREDICATIVE","complement_text":"pr\u00eat","number":"sg","voice":"ACTIVE","negated":False},
        ],
        "subordinate": [
            {"id":"s_simple","text":"le garde attend","subject":"le garde","head":"attend","lemma":"attendre","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"s_neg","text":"le chien ne marche pas","subject":"le chien","head":"marche","lemma":"marcher","aspect":"SIMPLE","complement":"NONE","number":"sg","voice":"ACTIVE","negated":True},
            {"id":"s_pp","text":"le garde marche pr\u00e8s de la porte","subject":"le garde","head":"marche","lemma":"marcher","aspect":"SIMPLE","complement":"PP","complement_text":"pr\u00e8s de la porte","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"s_object","text":"le chien ouvre la porte","subject":"le chien","head":"ouvre","lemma":"ouvrir","aspect":"SIMPLE","complement":"OBJECT","complement_text":"la porte","number":"sg","voice":"ACTIVE","negated":False},
            {"id":"s_copular","text":"le garde est pr\u00eat","subject":"le garde","head":"est","lemma":"?tre","aspect":"SIMPLE","complement":"PREDICATIVE","complement_text":"pr\u00eat","number":"sg","voice":"ACTIVE","negated":False},
        ],
        "connectors": [("quand","TEMPORAL_ANCHOR"),("lorsque","TEMPORAL_ANCHOR"),("pendant que","OVERLAPS"),("parce que","CAUSES"),("si","CONDITIONS")],
    },
}

def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def span_in(text: str, phrase: str, start: int = 0, end: int | None = None) -> list[int]:
    hi = len(text) if end is None else end
    pos = text.find(phrase, start, hi)
    if pos < 0:
        raise ValueError(f"oracle anchor missing: {phrase!r} in {text!r}")
    return [pos, pos + len(phrase)]

def make_case(lang: str, series: int, pair_id: str, pair_index: int, matrix: dict, sub: dict,
              connector: str, connector_kind: str, layout: str) -> dict:
    if layout == "POSTPOSED":
        text = f"{matrix['text']}, {connector} {sub['text']}."
        matrix_start = 0
        sub_start = len(matrix['text']) + 2 + len(connector) + 1
    else:
        prefix = connector + " "
        text = f"{prefix}{sub['text']}, {matrix['text']}."
        sub_start = len(prefix)
        matrix_start = len(prefix) + len(sub['text']) + 2
    # sentence periods are excluded from clause spans; spans come from the AST realization offsets.
    clauses = []
    role_order = [("matrix", matrix, matrix_start), ("subordinate", sub, sub_start)]
    for role, spec, base in role_order:
        subject_span = span_in(text, spec["subject"], base, base + len(spec["text"]))
        head_span = span_in(text, spec["head"], base, base + len(spec["text"]))
        feature = {k: spec[k] for k in ("subject","head","lemma","aspect","complement","number","voice","negated")}
        feature.update(subject_text=spec["subject"], head_text=spec["head"],
                       subject_span=subject_span, head_span=head_span, role=role,
                       clause_span=[base, base + len(spec["text"])])
        if spec.get("complement_text"):
            feature["complement_span"] = span_in(text, spec["complement_text"], base, base + len(spec["text"]))
        if spec.get("agent_text"):
            feature["agent_span"] = span_in(text, spec["agent_text"], base, base + len(spec["text"]))
            feature["patient_span"] = span_in(text, spec["patient_text"], base, base + len(spec["text"]))
        clauses.append(feature)
    # Oracle feature order is surface order; relation direction remains role-bound.
    if layout == "POSTPOSED":
        clauses = [clauses[0], clauses[1]]
    else:
        clauses = [clauses[1], clauses[0]]
    ast = {"type":"SUBORDINATION", "lang":lang, "matrix_template":matrix["id"],
           "subordinate_template":sub["id"], "connector":connector, "layout":layout,
           "depth":2, "pair_id":pair_id,
           "matrix":{k:v for k,v in matrix.items()}, "subordinate":{k:v for k,v in sub.items()}}
    families = ["subject_predicate","coordination_subordination"]
    for spec in (matrix, sub):
        if spec["complement"] in {"PP","OBJECT","PREDICATIVE"}:
            families.append("prepositions_complements" if spec["complement"] == "PP" else
                            "objects_recipients" if spec["complement"] == "OBJECT" else "subject_predicate")
        if spec["voice"] == "PASSIVE": families.append("active_passive")
        if spec["negated"]: families.append("negation_interrogation")
        if spec["aspect"] != "SIMPLE": families.append("tense_aspect")
    case_id=f"x23-{lang}-s{series}-{pair_index:03d}-{layout.lower()}"
    result={"schema":"F10_X23_AST_TEST_V1", "id":case_id, "pair_id":pair_id,
            "language":lang, "series":series, "seed":SEEDS[series], "text":text,
            "families":sorted(set(families)), "method_tags":["FSO_AST_FIRST","CLAVAGE_INVARIANTS","PF_CONTROLLED_PERTURBATION"],
            "tree":ast, "oracle":{"basis":"independent AST + deterministic surface realization; parser not consulted",
               "status":"SCORABLE", "relation":{"kind":connector_kind,"matrix_head_span":next(c["head_span"] for c in clauses if c["role"]=="matrix"),
                  "subordinate_head_span":next(c["head_span"] for c in clauses if c["role"]=="subordinate"),
                  "matrix_role":"MATRIX","subordinate_role":"SUBORDINATE","semantic_relation_selected":connector_kind!="SUBORDINATION"},
               "clauses":clauses}}
    payload=json.dumps(ast,ensure_ascii=False,sort_keys=True,separators=(",",":" )).encode("utf-8")
    result["tree_signature_sha256"]=sha_bytes(payload)
    return result

def build():
    all_rows=[]; series_signatures={}
    for lang, data in TEMPLATES.items():
        pairs=[]
        for matrix, sub, (connector, kind) in itertools.product(data["matrix"],data["subordinate"],data["connectors"]):
            sig=f"{lang}|{matrix['id']}|{sub['id']}|{connector}|{kind}"
            pairs.append((sig,matrix,sub,connector,kind))
        assert len(pairs)==150
        seed_assignments={}
        # One frozen seeded partition guarantees disjoint sets; each series seed controls its internal order.
        partitioned=sorted(pairs,key=lambda x: sha_bytes(f"partition-230230|{x[0]}".encode("utf-8")))
        for series,seed in SEEDS.items():
            selected=partitioned[(series-1)*50:series*50]
            selected=sorted(selected,key=lambda x: sha_bytes(f"{seed}|{x[0]}".encode("utf-8")))
            assert len(selected)==50
            seed_assignments[series]=[p[0] for p in selected]
            for offset,(sig,matrix,sub,connector,kind) in enumerate(selected,1):
                pair_id=sha_bytes(sig.encode("utf-8"))[:16]
                for layout in ("FRONTED","POSTPOSED"):
                    all_rows.append(make_case(lang,series,pair_id,offset,matrix,sub,connector,kind,layout))
        series_signatures[lang]=seed_assignments
    paths=[]
    for series in (1,2,3):
        target=OUT/f"series{series}.jsonl"
        rows=[r for r in all_rows if r["series"]==series]
        # deterministic order independent of parser and scorer
        rows.sort(key=lambda r:(r["language"],r["pair_id"],r["tree"]["layout"]))
        for row in rows:
            if unicodedata.normalize("NFC",row["text"])!=row["text"] or "\ufffd" in row["text"]:
                raise ValueError("Unicode integrity check failed")
            if "?" in row["text"] and not row["text"].endswith("?"):
                raise ValueError("possible substitution question mark in token")
        target.write_text("".join(json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n" for r in rows),encoding="utf-8",newline="\n")
        paths.append(target)
    bundle=hashlib.sha256()
    for path in paths:
        bundle.update(path.name.encode()+b"\0"+bytes.fromhex(sha_bytes(path.read_bytes())))
    manifest={"schema":"F10_X23_GENERATION_MANIFEST_V1","generator":"evals/x23/generate_x23_suite.py",
      "generator_sha256":sha_bytes(Path(__file__).read_bytes()),"series_seeds":SEEDS,
      "languages":["fr","en"],"tests_per_language_series":100,"total_cases":600,
      "pair_signatures_per_language":150,"pair_signatures_per_language_series":50,
      "pair_invariant_fronted_postposed":True,"old_final_opened":False,
      "oracle_provenance":"AST templates and exact source offsets constructed before parser execution; no parser imports in generator",
      "series_signature_partition_sha256":{lang:{str(s):sha_bytes("\n".join(v[s]).encode("utf-8")) for s in v} for lang,v in series_signatures.items()},
      "series_files":{p.name:{"sha256":sha_bytes(p.read_bytes()),"cases":sum(1 for _ in p.open(encoding='utf-8'))} for p in paths},
      "bundle_sha256":bundle.hexdigest(),"method_qualification":{"FSO":"X23 AST-first operationalization; historical executable contract not verified",
      "CLAVAGE":"X23 invariant audit; historical source is documentation-only, not runtime",
      "PF>":"X23 seeded perturbation campaign; historical 2025 algorithm not located"}}
    (OUT/"generation_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(json.dumps({"total":len(all_rows),"per_series":{str(s):sum(r['series']==s for r in all_rows) for s in (1,2,3)},
      "by_language_series":{f"{lang}:{s}":sum(r['language']==lang and r['series']==s for r in all_rows) for lang in TEMPLATES for s in (1,2,3)},
      "bundle_sha256":bundle.hexdigest()},ensure_ascii=True))
if __name__=="__main__": build()
