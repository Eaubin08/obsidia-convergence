"""Independent scene variations for X71, shared by the exam compilers."""
import random

PROFILES={
    "en": ("the guard","the doctor","the teacher","the farmer","the child","the dog"),
    "fr": ("le gardien","le voisin","le professeur","le chien","le chat","l'enfant"),
}


def scene(lang,rng,mode):
    """Generate the scope first, then realize the declared entity mentions."""
    first,second,third=rng.sample(PROFILES[lang],3)
    verbs=("waits","walks") if lang=="en" else ("attend","marche")
    query=("He "+rng.choice(verbs)+".") if lang=="en" else ("Il "+rng.choice(verbs)+".")
    pron=query.split()[0]
    rel=" and " if lang=="en" else " et "
    has_context=mode!="no_inventory"
    split=rng.choice((False,True))
    order=rng.choice((False,True))
    plans=[(first,"e1",True),(second,"e2",mode=="ambiguous")]
    if order:
        plans.reverse()

    def turn(tid,sid,slots,position):
        clauses=[]
        mentions=[]
        start=0
        for i,(np,ref,allowed) in enumerate(slots):
            clauses.append(np+" "+verbs[(i+position)%2])
            mentions.append(dict(entity_ref=ref,span=[start,start+len(np)],features={"number":"sg"},
                                 pronoun_forms=[pron if allowed else "she" if lang=="en" else "elle"],
                                 provenance=f"independent_scene:{tid}:{ref}"))
            start+=len(clauses[-1])+len(rel)
        text=rel.join(clauses)
        return dict(id=tid,scope_id=sid,text=text[0].upper()+text[1:]+".",mentions=mentions)

    turns=[]
    if has_context:
        turns=([turn("prior-first","scene",plans[:1],0),turn("prior-second","scene",plans[1:],1)]
               if split else [turn("prior-together","scene",plans,0)])
    turns.insert(rng.randrange(len(turns)+1),turn("distractor","another_scene",[(third,"outside",True)],1))
    complete=mode in {"unique","ambiguous"}
    candidates=["e1","e2"] if mode=="ambiguous" else ["e1"] if has_context else []
    return dict(scope_id="scene",query=query,inventory_complete=complete,turns=turns,
                ast=dict(mode=mode,ordered_mentions=plans,split_turns=split,
                         scopes=["scene","another_scene"],focus="third_person_subject"),
                oracle=dict(candidates=candidates,selected="e1" if mode=="unique" else None,
                            exhaustive=complete,mention_span=[0,len(pron)]))


def validate_scene(c):
    assert len({t["id"] for t in c["turns"]})==len(c["turns"])
    pron=c["query"].split()[0]
    projected=set()
    for turn in c["turns"]:
        for m in turn["mentions"]:
            assert m["span"][1]>m["span"][0]>=0 and m["span"][1]<=len(turn["text"])
            assert turn["text"][slice(*m["span"])].casefold() in {
                s for inventory in PROFILES.values() for s in inventory}
            assert m["features"]["number"]=="sg"
            if turn["scope_id"]==c["scope_id"] and pron in m["pronoun_forms"]:
                projected.add(m["entity_ref"])
    assert sorted(projected)==c["oracle"]["candidates"]
    expect=sorted(projected)[0] if c["inventory_complete"] and len(projected)==1 else None
    assert c["oracle"]["selected"]==expect
