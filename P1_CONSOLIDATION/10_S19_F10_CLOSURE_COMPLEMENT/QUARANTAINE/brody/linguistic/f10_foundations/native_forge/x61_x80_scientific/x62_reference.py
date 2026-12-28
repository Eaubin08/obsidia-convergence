import re

CONNECTORS={"en":{"AND":"and","BUT":"but","WHEN":"when"},"fr":{"AND":"et","BUT":"mais","WHEN":"quand"}}

OBJECT={"en":"the door","fr":"la porte"}

PP={"en":"near ","fr":"près de "}

VERBS={"en":{"walk":"walks","wait":"waits","open":"opens"},
       "fr":{"marcher":("marche","marchent"),"attendre":("attend","attendent"),"ouvrir":("ouvre","ouvrent")}}

def clause_connector(tree):
    return CONNECTORS[tree["lang"]].get(tree["connector"],"")

def clause_bounds(text,tree):
    shape=tree["type"]
    end=len(text.rstrip(".?! "))
    if shape=="SIMPLE":
        return [(0,end)]
    conn=clause_connector(tree)
    if shape=="COORD":
        match=re.search(r" "+conn+r" ",text,re.I)
        return [(0,match.start()),(match.end(),end)]
    assert shape=="SUBORD" and text.lower().startswith(conn+" ")
    stop=text.index(", ")
    return [(len(conn)+1,stop),(stop+2,end)]

def spans(text,span):
    a,b=span
    return [[a+m.start(),a+m.end()] for m in re.finditer(r"\S+",text[a:b])]

def lexical_span(text,bound,p):
    if not text[bound[0]:bound[1]].endswith(p):
        raise ValueError("SOURCE_COMPLEMENT_MISMATCH")
    return [bound[1]-len(p),bound[1]]

def role_reference(text,tree,features,bounds):
    out=[]
    for clause,feat,bound in zip(tree["clauses"],features,bounds,strict=True):
        subject=feat["subject_span"]
        assert text[slice(*subject)].casefold()==feat["subject_text"].casefold()
        assert bound[0]<=subject[0]<subject[1]<=bound[1]
        spec=clause["predicate"]
        if spec["voice"]!="ACTIVE":
            raise ValueError("UNSUPPORTED_VOICE")
        comp=spec["complement"]
        if comp not in {"NONE","OBJECT","PP","PREDICATIVE"}:
            raise ValueError("UNSPECIFIED_COMPLEMENT")
        if feat["noun_kind"]=="NP":
            parts=spans(text,subject)
            num=len(clause["subject"]["shape"].removeprefix("MODIFIED_").split("_")) if clause["subject"]["shape"].startswith("MODIFIED_") else 0
            if len(parts)!=num+2:
                raise ValueError("NOMINAL_AST_SURFACE_MISMATCH")
            out.append(dict(role="SUBJECT",span=subject,head=parts[-1],determiner=parts[0],
                            modifiers=parts[1:-1],governor=feat["head_span"],clause=list(bound)))
        if comp in {"OBJECT","PP"}:
            obj=OBJECT[tree["lang"]]
            phrase=PP[tree["lang"]]+obj if comp=="PP" else obj
            extent=lexical_span(text,bound,phrase)
            np=lexical_span(text,bound,obj)
            parts=spans(text,np)
            out.append(dict(role="DIRECT_OBJECT" if comp=="OBJECT" else "OBLIQUE_COMPLEMENT",
                            span=np,head=parts[-1],determiner=parts[0],modifiers=[],
                            governor=feat["head_span"] if comp=="OBJECT" else extent,clause=list(bound)))
    return out

def generation_reference(text,tree,features):
    lang=tree["lang"]
    leaves=[]
    words=[]
    for feat in features:
        if feat["voice"]!="ACTIVE" or tree["question"]:
            raise ValueError("INTERROGATIVE_OR_VOICE_REFERENCE_MISSING")
        subj,lemma,num=(feat[k] for k in ("subject_text","lemma","number"))
        neg=feat["negated"]
        asp=feat["aspect"]
        comp=feat["complement"]
        tense="present"
        aspect={"SIMPLE":"simple","PAST":"simple","PROGRESSIVE":"progressive","PERFECT":"perfect"}[asp]
        obj={"OBJECT":OBJECT[lang],"PP":PP[lang]+OBJECT[lang],"NONE":"","PREDICATIVE":""}[comp]
        if comp=="PREDICATIVE":
            if tree.get("predicate_form")!="ADJECTIVE":
                raise ValueError("PARTICIPIAL_INTERPRETATION_NOT_PROVIDED")
            if lang=="en":
                lemma="be"
                obj="ready"
                finite,tail={
                    "SIMPLE":("is",""),"PAST":("was",""),"PROGRESSIVE":("is","being"),"PERFECT":("has","been"),
                }[asp] if num=="sg" else {
                    "SIMPLE":("are",""),"PAST":("were",""),"PROGRESSIVE":("are","being"),"PERFECT":("have","been"),
                }[asp]
                if asp=="PAST": tense="past"
            else:
                lemma="être"
                feminine=subj.lower().split()[-1] in {"porte","portes","elle","elles"}
                obj=("prête" if feminine else "prêt")+("s" if num=="pl" else "")
                finite,tail={
                    "SIMPLE":("est",""),"PAST":("était",""),"PROGRESSIVE":("est","en train d'être"),"PERFECT":("a","été"),
                }[asp] if num=="sg" else {
                    "SIMPLE":("sont",""),"PAST":("étaient",""),"PROGRESSIVE":("sont","en train d'être"),"PERFECT":("ont","été"),
                }[asp]
                if asp=="PAST": tense="imperfect"
        elif lemma not in VERBS[lang]:
            raise ValueError("UNSPECIFIED_LEMMA")
        elif lang=="en":
            base=lemma
            past=lemma+"ed"
            if asp in {"PROGRESSIVE","PERFECT"}:
                finite=("is" if num=="sg" else "are") if asp=="PROGRESSIVE" else ("has" if num=="sg" else "have")
                tail=lemma+"ing" if asp=="PROGRESSIVE" else past
            elif asp=="PAST":
                tense="past"
                finite,tail=("did",base) if neg else (past,"")
            else:
                finite,tail=(("does" if num=="sg" else "do"),base) if neg else (VERBS[lang][lemma] if num=="sg" else base,"")
        else:
            if asp in {"PAST","PERFECT"}:
                aspect="perfect"
                finite="a" if num=="sg" else "ont"
                tail={"marcher":"marché","attendre":"attendu","ouvrir":"ouvert"}[lemma]
            elif asp=="PROGRESSIVE":
                finite="est" if num=="sg" else "sont"
                tail="en train "+("d'" if lemma[0] in "aeiou" else "de ")+lemma
            else:
                finite,tail=VERBS[lang][lemma][num=="pl"],""
        if neg:
            finite=finite+" not" if lang=="en" else ("n'" if finite[0] in "aeéêiouy" else "ne ")+finite+" pas"
        leaves.append(dict(subject=subj,verb_lemma=lemma,obj=obj,number=num,polarity="negative" if neg else "affirmative",
                           tense=tense,aspect=aspect))
        words.append(" ".join(part for part in (subj,finite,tail,obj) if part))
    conn=clause_connector(tree)
    if len(words)==1:
        gold=words[0]
        request=leaves[0]
    elif tree["type"]=="SUBORD":
        gold=conn+" "+words[0]+", "+words[1]
        request=dict(connector="when",left=leaves[0],right=leaves[1])
    else:
        gold=(" "+conn+" ").join(words)
        request=dict(connector=tree["connector"].lower(),left=leaves[0],right=leaves[1])
    gold=gold[0].upper()+gold[1:]+"."
    if gold!=text:
        raise ValueError("INDEPENDENT_REALIZATION_DISAGREES_WITH_SURFACE")
    return {"request":request,"expected":gold,"leaves":leaves}

