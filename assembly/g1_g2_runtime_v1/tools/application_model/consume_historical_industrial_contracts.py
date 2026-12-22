"""Normalize and validate accessible historical COM/WinRT/GI/ETW declarations."""
import hashlib,json
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator

repo=Path(__file__).resolve().parents[4]
val=repo/"P1_CONSOLIDATION/07_VALIDATION"
campaign=val/"P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
sources={
 "COM":val/"P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json",
 "WinRT":val/"P1_WINMD_FAMILY_PROFILE_20261215.json",
 "GI":val/"P1_GOBJECT_FAMILY_PROFILE_20261215.json",
 "ETW":val/"P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json"}
schema={"type":"object","properties":{
 "family":{"enum":["COM","WinRT","GI","ETW"]},"descriptor_kind":{"type":"string","minLength":1},
 "native_identity":{"type":"string","minLength":1},"name":{"type":"string","minLength":1},
 "containing_type":{"type":"string"},"parameters":{"type":"array","items":{"type":"object","properties":{
   "name":{"type":"string"},"native_type":{"type":"string","minLength":1},"direction":{"type":"string"},"nullable":{"type":"boolean"}},
   "required":["name","native_type","direction","nullable"],"additionalProperties":False}},
 "return_type":{"type":"string","minLength":1},"cardinality":{"type":"integer","minimum":0},
 "metadata":{"type":"object"}},"required":["family","descriptor_kind","native_identity","name","containing_type","parameters","return_type","cardinality","metadata"],"additionalProperties":False}
validator=Draft202012Validator(schema)
stats={f:Counter() for f in sources}; samples={f:[] for f in sources}; shapes={f:Counter() for f in sources}; id_seen={f:set() for f in sources}
source_facts={}

def norm_params(raw, get_name, get_type, get_direction, get_nullable):
    out=[]
    for i,p in enumerate(raw if isinstance(raw,list) else []):
        if isinstance(p,dict):
            name,typ,direction,nullable=get_name(p),get_type(p),get_direction(p),get_nullable(p)
        else:
            name,typ,direction,nullable=f"arg{i}",p,"UNKNOWN",False
        out.append({"name":str(name or f"arg{i}"),"native_type":str(typ or "UNKNOWN"),
                    "direction":str(direction or "UNKNOWN"),"nullable":bool(nullable)})
    return out

def submit(family,kind,identity,name,container,params=None,ret="UNKNOWN",metadata=None):
    f=family; stats[f]["contracts_retrieved"]+=1
    c={"family":f,"descriptor_kind":str(kind or "UNKNOWN"),"native_identity":str(identity or "UNKNOWN:"+str(name)),
       "name":str(name or "UNKNOWN"),"containing_type":str(container or ""),"parameters":params or [],
       "return_type":str(ret or "UNKNOWN"),"cardinality":len(params or []),"metadata":metadata or {}}
    errs=list(validator.iter_errors(c))
    if errs:
        stats[f]["schema_refused"]+=1; return
    stats[f]["schema_formed"]+=1
    shape={"kind":c["descriptor_kind"],"arity":c["cardinality"],"types":[p["native_type"] for p in c["parameters"]],
           "directions":[p["direction"] for p in c["parameters"]],"return":c["return_type"],
           "nullable":[p["nullable"] for p in c["parameters"]]}
    shapes[f][hashlib.sha256(json.dumps(shape,sort_keys=True,separators=(",",":")).encode()).hexdigest()]+=1
    if c["native_identity"] in id_seen[f]: stats[f]["identity_collision_or_duplicate"]+=1
    id_seen[f].add(c["native_identity"])
    if len(samples[f])<24: samples[f].append(c)

for family,path in sources.items():
    raw=path.read_bytes(); d=json.loads(raw.decode("utf-8-sig")); source_facts[family]={"path":path.name,"sha256":hashlib.sha256(raw).hexdigest(),"schema":d.get("schema")}
    if family=="COM":
        stats[family]["libraries_recovered"]=len(d.get("records",[]))
        for lib in d.get("records",[]):
            result=lib.get("result") or {}; libid=result.get("library_guid") or lib.get("libid") or "UNKNOWN_LIB"
            if not lib.get("result"): continue
            stats[family]["types_available"]+=len(result.get("types_returned",[]))
            for t in result.get("types_returned",[]):
                tid=f"{libid}/{t.get('guid') or t.get('name')}"; tn=t.get("name") or "UNKNOWN"
                submit(family,"TYPE",tid,tn,lib.get("name"),metadata={"type_kind":t.get("type_kind"),"help":t.get("help"),"interfaces":t.get("implemented_interfaces",[])})
                for m in t.get("methods",[]):
                    ps=norm_params(m.get("parameters"),lambda p:p.get("name"),lambda p:p.get("type_name"),lambda p:p.get("parameter_flags"),lambda p:False)
                    submit(family,"METHOD",f"{tid}/memid:{m.get('memid')}",m.get("name"),tn,ps,m.get("return_type_name"),{"invocation_kind":m.get("invocation_kind")})
                for x in t.get("properties_or_fields",[]):
                    submit(family,"PROPERTY_OR_FIELD",f"{tid}/{x.get('memid',x.get('name'))}",x.get("name"),tn,[],x.get("type_name"),{"vartype":x.get("vartype"),"flags":x.get("flags")})
    elif family=="WinRT":
        stats[family]["assemblies_recovered"]=len(d.get("records",[]))
        for rec in d.get("records",[]):
            result=rec.get("result") or {}; assembly=result.get("assembly") or rec.get("assembly") or "UNKNOWN_ASSEMBLY"
            if not rec.get("result"): continue
            stats[family]["types_available"]+=len(result.get("types",[]))
            for t in result.get("types",[]):
                tn=f"{t.get('namespace','')}.{t.get('name','')}"; tid=f"{assembly}/{t.get('token')}"
                submit(family,"TYPE",tid,tn,assembly,metadata={"attributes":t.get("attributes"),"interfaces":t.get("interfaces",[])})
                for m in t.get("methods",[]):
                    ps=norm_params(m.get("parameters"),lambda p:p.get("name"),lambda p:p.get("type"),lambda p:p.get("direction"),lambda p:p.get("nullable",False))
                    submit(family,"METHOD",f"{tid}/token:{m.get('token')}",m.get("name"),tn,ps,m.get("returnType"),{"generic_parameter_count":m.get("genericParameterCount"),"attributes":m.get("attributes")})
                for prop in t.get("properties",[]): submit(family,"PROPERTY",f"{tid}/{prop.get('name')}",prop.get("name"),tn,[],prop.get("type"),{})
                for event in t.get("events",[]): submit(family,"EVENT",f"{tid}/{event.get('name')}",event.get("name"),tn,[],event.get("type"),{})
    elif family=="GI":
        stats[family]["namespaces_recovered"]=len(d.get("records",[]))
        for rec in d.get("records",[]):
            result=rec.get("result") or {}; ns=result.get("namespace") or rec.get("namespace") or "UNKNOWN_NS"
            if not rec.get("result"): continue
            stats[family]["types_available"]+=len(result.get("types",[]))
            for t in result.get("types",[]):
                tn=t.get("name") or "UNKNOWN"; tid=f"{ns}/{t.get('g_type_name') or t.get('info_type')}/{tn}"
                submit(family,"TYPE",tid,tn,ns,metadata={"g_type_name":t.get("g_type_name"),"info_type":t.get("info_type")})
                for m in t.get("methods",[]):
                    ps=norm_params(m.get("arguments"),lambda p:p.get("name"),lambda p:p.get("type_tag"),lambda p:p.get("direction"),lambda p:p.get("may_be_null",False))
                    submit(family,"METHOD",f"{tid}/{m.get('symbol') or m.get('name')}",m.get("name"),tn,ps,m.get("return_type_tag"),{"can_throw_gerror":m.get("can_throw_gerror"),"deprecated":m.get("deprecated")})
                for signal in t.get("signals",[]): submit(family,"SIGNAL",f"{tid}/signal:{signal.get('name')}",signal.get("name"),tn,[],signal.get("return_type_tag"),{})
                for prop in t.get("properties",[]): submit(family,"PROPERTY",f"{tid}/property:{prop.get('name')}",prop.get("name"),tn,[],prop.get("type_tag"),{"flags":prop.get("flags")})
            for fn in result.get("top_level_functions",[]):
                ps=norm_params(fn.get("arguments"),lambda p:p.get("name"),lambda p:p.get("type_tag"),lambda p:p.get("direction"),lambda p:p.get("may_be_null",False))
                submit(family,"FUNCTION",f"{ns}/{fn.get('symbol') or fn.get('name')}",fn.get("name"),ns,ps,fn.get("return_type_tag"),{"can_throw_gerror":fn.get("can_throw_gerror")})
    else:
        stats[family]["providers_recovered"]=len(d.get("catalog",{}).get("providers_returned",[]))
        for rec in d.get("profiles",[]):
            result=rec.get("result") or {}; provider=rec.get("provider") or result.get("provider") or "UNKNOWN_PROVIDER"
            for event in result.get("events",[]):
                identity=f"{provider}/{event.get('value')}/{event.get('version')}"
                submit(family,"EVENT_DESCRIPTOR",identity,"Event"+str(event.get("value")),provider,[],"UNKNOWN_PAYLOAD_SCHEMA",
                  {"version":event.get("version"),"opcode":event.get("opcode"),"channel":event.get("channel"),"level":event.get("level"),"task":event.get("task"),"keywords":event.get("keywords"),"message_template":event.get("message"),"payload_field_types":"NOT_PRESENT_IN_SOURCE_PROFILE"})
        for provider in d.get("catalog",{}).get("providers_returned",[]):
            submit(family,"PROVIDER_DECLARATION",f"ETW/{provider.get('guid')}",provider.get("name"),"Windows ETW provider catalog",[],"UNKNOWN_EVENT_SCHEMA",
                {"guid":provider.get("guid"),"status":provider.get("status"),"event_payload_schema":"NOT_PRESENT_IN_CATALOG"})

out={"schema":"IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_V1","source_profiles":source_facts,
 "native_invocations":False,"etl_trace_sessions_started":False,"event_data_captured":False,
 "families":{},"common_contract_schema_sha256":hashlib.sha256(json.dumps(schema,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
 "formation_engine":"jsonschema Draft 2020-12 validator applied to normalized declarations; raw type/ABI labels retained as native text or integer tags",
 "projection_boundary":"The normalized contract is a schema-valid mathematical candidate; identity hashes/strings do not authenticate native registrations.",
 "samples_by_family":samples}
for family in sources:
    out["families"][family]={**dict(stats[family]),"distinct_normalized_shapes":len(shapes[family]),"shape_frequency_top10":shapes[family].most_common(10),
      "contracts_available_to_next_native_projection":stats[family]["schema_formed"],"native_transformations_yet":0,"reverse_reconstructions_yet":0}
(campaign/"IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_20261216.json").write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({f:{"retrieved":stats[f]["contracts_retrieved"],"formed":stats[f]["schema_formed"],"refused":stats[f]["schema_refused"],"shapes":len(shapes[f])} for f in sources},ensure_ascii=False))
