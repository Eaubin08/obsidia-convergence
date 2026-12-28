

def shape(frame):
    a=frame.structural_analysis
    return {"clauses":[(g["id"],g["span"],g["raw"]) for g in a["groups"] if g["kind"]=="CLAUSE"],
            "predicates":[(g["id"],g.get("parent"),g.get("verbal_chain")) for g in a["groups"]
                          if g.get("verbal_chain")],
            "relevant_edges":[e for e in a["dependencies"] if e["relation"] in {"SUBJECT","SUBORDINATION"}]}
