def profiles(conn,word):
    data=conn.execute("""SELECT DISTINCT pos,number,gender,source_id FROM inflections
                     WHERE surface_form=? AND lang='fr'""",(word,))
    return [tuple(r) for r in data]

def annotate(row,conn):
    row["nominal_contracts"]=[]
    if row["language"]!="fr":
        return
    for c,leaf in zip(row["clauses"],row["ast"]["clauses"],strict=True):
        subject=leaf["subject"]
        if subject["noun"] not in {"voisin","voisins"} or not subject["mods"]:
            continue
        np=c["nominals"][0]
        spans=[*np["modifiers"],np["head"]]
        forms=[row["text"][slice(*s)].casefold() for s in spans]
        traces=[profiles(conn,w) for w in forms]
        num=subject["number"]
        assert subject["det"] in ({"le","ce"} if num=="sg" else {"les","ces"})
        branches=[]
        for i,t in enumerate(traces):
            mods=[j for j in range(len(forms)) if j!=i]
            support=sorted({entry[3] for entry in t if entry[:3]==("noun",num,"masc")})
            if support and all(any(a[:3]==("adj",num,"masc") for a in traces[j]) for j in mods):
                branches.append(dict(head=spans[i],modifiers=[spans[j] for j in mods],number=num,
                                     gender="masc",sources=support))
        assert len(branches)>=2 and any(b["head"]==np["head"] for b in branches)
        row["nominal_contracts"].append(dict(span=np["span"],determiner=np["determiner"],
            governor=c["predicate"],clause=c["span"],number=num,selected=None,branches=branches,
            admissibility="WRITTEN_NOMINAL_MORPHOSYNTAX",source_forms=forms))
