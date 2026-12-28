from brody.linguistic.communication import project_communication

def outcome(f, kind, expected):
    a=f.structural_analysis
    groups={g["id"]:g for g in a.get("groups",[])}
    nodes={**groups,**{t["id"]:t for t in a.get("tokens",[])}}
    if kind=="CLAUSES":
        return sum(g["kind"]=="CLAUSE" for g in groups.values())==expected
    if kind=="QUESTION":
        return (a.get("surface_act") in ("interrogative","question") or f.surface_act in ("QUESTION","INTERROGATIVE"))==expected
    if kind=="NEGATION":
        chains=[g["verbal_chain"] for g in sorted(groups.values(),key=lambda g:g["span"])
                if g.get("verbal_chain")]
        return [c.get("negative") for c in chains]==expected
    if kind=="PASSIVE_CANDIDATE":
        return any(f.raw[slice(*candidate["span"])]==expected
                   for g in groups.values()
                   if (candidate:=(g.get("verbal_chain") or {}).get("patient_candidate"))
                   and candidate["selected"] is False)
    if kind.startswith("DECLARED_"):
        context={"source_ref":"frozen_fixture","speaker_ids":["speaker-A"],
                 "receiver_ids":["receiver-B"],"situation":"laboratory utterance"}
        root=project_communication(f,context=context)["contexts"][0]
        role="speaker" if kind=="DECLARED_SPEAKER" else "receiver"
        return root["roles"][role]["refs"]==[expected] and root["situation"]==context["situation"]
    return any(d["relation"]==kind and
               f.raw[slice(*nodes[d["dependent"]]["span"])]==expected
               for d in a.get("dependencies",[]) if d["dependent"] in nodes)
