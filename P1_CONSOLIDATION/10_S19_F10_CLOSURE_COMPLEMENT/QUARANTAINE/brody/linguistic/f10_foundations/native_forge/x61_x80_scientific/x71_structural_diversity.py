
import json
import re

from collections import Counter

def intern(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False)

def projected_plan(a):
    # Retain forms only as grammatical shapes (number, determiner
    # type, modifier count, role, aspect, polarity and voice).
    return [a["kind"],a["aspect"],a["negative"],a.get("comp","NONE"),
            a["subject"]["number"],len(a["subject"]["mods"]),
            a["subject"]["det"].lower() in {"this","these","ce","cet","ces"},
            bool(a.get("agent"))]

def one(r):
    text=r["text"]
    if "ast" in r and "joiners" in r["ast"]:
        a=r["ast"];cl=r["clauses"]
        abstract=intern([a["temporal"],a["joiners"],[projected_plan(p) for p in a["clauses"]]])
        roles=intern([r["geometry"]["links"],[(p["voice"],p["complement"],tuple(n["role"] for n in p["nominals"])) for p in cl]])
        flags=bool(r.get("nominal_contracts") or r["scope_extension"] or any(p["voice"]=="PASSIVE_OR_RESULT" for p in cl))
        order="PREPOSED_TEMPORAL" if a["temporal"] else "COORDINATED_SEQUENCE"
        ctx=r["context"]
        shape=intern([len(ctx["turns"]),[t["scope_id"] for t in ctx["turns"]],ctx["inventory_complete"],
                      len(ctx["oracle"]["candidates"])])
        return abstract,roles,order,len(cl),flags,intern(ctx),shape,text
    a=r["tree"]
    cl=r["oracle"]["features"]
    abstract=intern(a)
    roles=intern([(f["voice"],f["complement"],f["noun_kind"]) for f in cl])
    ctx=r.get("contract71",{}).get("scene")
    return abstract,roles,a["type"],len(cl),a.get("predicate_form")=="PARTICIPIAL_AMBIGUOUS",intern(ctx) if ctx else "",ctx["ast"]["mode"] if ctx else "",text

def stats(cohort,rows,language,scope):
    d=[one(r) for r in rows]
    shapes=Counter(r[0] for r in d)
    return dict(cohort=cohort,language=language,scope=scope,cases=len(d),abstract_asts=len(shapes),
                max_ast_repetition=max(shapes.values()),relation_signatures=len({r[1] for r in d}),
                written_order_types=intern(Counter(r[2] for r in d)),
                clauses_histogram=intern(Counter(r[3] for r in d)),
                ambiguity_markers=sum(r[4] for r in d),distinct_contexts=len({r[5] for r in d if r[5]}),
                context_shapes=len({r[6] for r in d if r[6]}),
                unique_surface_tokens=len({t for r in d for t in re.findall(r"[^\W\d_]+",r[7].casefold())}))
