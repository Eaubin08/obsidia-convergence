from __future__ import annotations

def patch_noop(txt: str) -> str:
    return txt

def patch_preserve_verbless_que(txt: str) -> str:
    old = 'if not has_verb and merged and c.conn not in {"sans", "sans_que", "quand", "wh", "a_moins_que", "comparative"} \\'
    new = 'if not has_verb and merged and not (c.conn == "rel" and c.conn_toks and c.conn_toks[-1].low in {"que", "qu\'"}) and c.conn not in {"sans", "sans_que", "quand", "wh", "a_moins_que", "comparative"} \\'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_flat_split_without_binding(txt: str) -> str:
    txt = patch_preserve_verbless_que(txt)
    old = '    out = list(clauses)\n    k = 1'
    new = '    out = list(clauses)\n    idx_n = 0\n    while idx_n + 2 < len(out):\n        a1, rq, ri = out[idx_n], out[idx_n + 1], out[idx_n + 2]\n        if (rq.conn == "rel" and rq.conn_toks and rq.conn_toks[-1].low in {"que", "qu\'"}\n                and not any(_is_verb(rq.toks, j) for j in range(len(rq.toks)))\n                and ri.conn == "rel" and ri.conn_toks and ri.conn_toks[-1].low in {"qui", "que", "qu\'"}):\n            vs_i = [j for j in range(len(ri.toks)) if _is_verb(ri.toks, j)]\n            if vs_i:\n                end_i = _relative_chain_end(ri.toks, vs_i[0], raw, has_object=ri.conn_toks[-1].low not in {"que", "qu\'"})\n                rest_i = ri.toks[end_i:]\n                if rest_i:\n                    ri.toks = ri.toks[:end_i]\n                    out.insert(idx_n + 3, _Clause(list(rest_i), None, []))\n                    idx_n += 4\n                    continue\n        idx_n += 1\n    k = 1'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_e4_nested_relative_stack_and_object_gap(txt: str) -> str:
    """E4 General Primitive (TEACHER_SUPPLIED): NESTED_RELATIVE_STACK_AND_OBJECT_GAP_BINDER."""
    txt = patch_preserve_verbless_que(txt)
    old_split = '    out = list(clauses)\n    k = 1'
    new_split = '    out = list(clauses)\n    idx_n = 0\n    while idx_n + 2 < len(out):\n        a1, rq, ri = out[idx_n], out[idx_n + 1], out[idx_n + 2]\n        np1, np1_end = _np_from(a1.toks, 0) if a1.toks else (None, 0)\n        np2, np2_end = _np_from(rq.toks, 0) if rq.toks else (None, 0)\n        if (np1 is not None and np1_end == len(a1.toks)\n                and rq.conn == "rel" and rq.conn_toks and rq.conn_toks[-1].low in {"que", "qu\'"}\n                and np2 is not None and np2_end == len(rq.toks)\n                and ri.conn == "rel" and ri.conn_toks and ri.conn_toks[-1].low in {"qui", "que", "qu\'"}):\n            vs_i = [j for j in range(len(ri.toks)) if _is_verb(ri.toks, j)]\n            if vs_i:\n                end_i = _relative_chain_end(ri.toks, vs_i[0], raw, has_object=ri.conn_toks[-1].low not in {"que", "qu\'"})\n                rest_i = ri.toks[end_i:]\n                while rest_i and rest_i[-1].is_punct:\n                    rest_i = rest_i[:-1]\n                vs_outer = [j for j in range(len(rest_i)) if _is_verb(rest_i, j)]\n                if vs_outer:\n                    end_o = _relative_chain_end(rest_i, vs_outer[0], raw, has_object=False)\n                    main_rest = rest_i[end_o:]\n                    ri.toks = ri.toks[:end_i]\n                    ri.main_subject_argument = np2\n                    rq.toks = list(rq.toks) + list(rest_i[:end_o])\n                    rq.preposed_obj_np = np1\n                    a1.rel_carrier_resolved = True\n                    if main_rest:\n                        main_c = _Clause(list(main_rest), "si" if a1.conn == "si" else None, [],\n                                         embedding_parent=a1.embedding_parent)\n                        main_c.main_after_relative, main_c.after_rel = True, rq\n                        main_c.main_subject_argument = np1\n                        main_c.main_subject = " ".join(t.low for t in a1.toks if t.low not in _DETERMINERS)\n                        out.insert(idx_n + 3, main_c)\n                        idx_n += 4\n                        continue\n        idx_n += 1\n    k = 1'
    assert old_split in txt
    txt = txt.replace(old_split, new_split, 1)
    old_ante_chk = '        if c.conn != "rel" or c.rel_member or not c.conn_toks \\\n                or c.conn_toks[-1].low not in {"qui", "que", "qu\'"} or not ante.toks \\\n                or any(_is_verb(ante.toks, j) for j in range(len(ante.toks))):'
    new_ante_chk = '        _ante_np, _ante_end = _np_from(ante.toks, 0) if ante.toks else (None, 0)\n        _ante_is_bare_np = (_ante_np is not None and _ante_end == len(ante.toks))\n        if c.conn != "rel" or c.rel_member or not c.conn_toks \\\n                or getattr(ante, "rel_carrier_resolved", False) \\\n                or c.conn_toks[-1].low not in {"qui", "que", "qu\'"} or not ante.toks \\\n                or (any(_is_verb(ante.toks, j) for j in range(len(ante.toks))) and not _ante_is_bare_np):'
    assert old_ante_chk in txt
    txt = txt.replace(old_ante_chk, new_ante_chk, 1)
    old_m_chk = '        if not np_toks or not (nested_carrier or all(m and _bare_noun_phrase(m) for m in members)):'
    new_m_chk = '        if not np_toks or not (nested_carrier or all(m and (_bare_noun_phrase(m) or (_np_from(m, 0)[0] is not None and _np_from(m, 0)[1] == len(m))) for m in members)):'
    assert old_m_chk in txt
    txt = txt.replace(old_m_chk, new_m_chk, 1)
    old_unres = '        elif clause.conn not in {"quand", "rel", "a_moins_que"}'
    new_unres = '        if getattr(clause, \'rel_carrier_resolved\', False):\n            continue\n        elif clause.conn not in {"quand", "rel", "a_moins_que"}'
    assert old_unres in txt
    txt = txt.replace(old_unres, new_unres, 1)
    old_suj_pre = '    for ci,c in enumerate(clauses):\n        rg=clause_groups.get(ci)'
    new_suj_pre = '    frame = replace(frame, units=tuple(\n        replace(u, subject=clauses[u.clause].main_subject_argument.head, subject_ref=clauses[u.clause].main_subject_argument)\n        if (0 <= u.clause < len(clauses) and not u.subject and u.subject_ref is None and getattr(clauses[u.clause], "main_subject_argument", None) is not None)\n        else u\n        for u in frame.units\n    ))\n    for ci,c in enumerate(clauses):\n        rg=clause_groups.get(ci)'
    assert old_suj_pre in txt
    txt = txt.replace(old_suj_pre, new_suj_pre, 1)
    old_rel_att = '        if ci in preposed_object_candidates:\n            continue'
    new_rel_att = "        if ci in preposed_object_candidates or getattr(c, 'preposed_obj_np', None) is not None:\n            continue"
    assert old_rel_att in txt
    txt = txt.replace(old_rel_att, new_rel_att, 1)
    old_msa = '        if nested_carrier:\n            main.main_subject_argument = complete_np'
    new_msa = '        if nested_carrier or (len(members) == 1 and complete_np is not None and np_end == len(np_toks)):\n            main.main_subject_argument = complete_np\n        if last.conn == "rel" and last.conn_toks and last.conn_toks[-1].low in {"que", "qu\'"} and complete_np is not None and np_end == len(np_toks):\n            last.preposed_obj_np = complete_np'
    assert old_msa in txt
    txt = txt.replace(old_msa, new_msa, 1)
    old_ps = '        if reference is None and source_clause and source_clause.main_after_relative and source_clause.after_rel:\n            reference = source_clause.main_subject_argument'
    new_ps = '        if reference is None and getattr(source_clause, "main_subject_argument", None) is not None:\n            reference = source_clause.main_subject_argument\n        if reference is None and source_clause and source_clause.main_after_relative and source_clause.after_rel:\n            reference = source_clause.main_subject_argument'
    assert old_ps in txt
    txt = txt.replace(old_ps, new_ps, 1)
    old_obj_loop = "        for a in u.objects:\n            if a.span:\n                parent = vg['id'] if vg['span'][0] <= a.span[0] and a.span[1] <= vg['span'][1] else containing(a.span,u.clause)\n                ng=nominal(a.span,'DIRECT_OBJECT',parent,u.id,a.kind,a.reference,a.head)\n                dependence('DIRECT_OBJECT',vg['id'],ng['id'],u.id,'existing_predicate_object')"
    new_obj_loop = old_obj_loop + '\n        _u_clause = clauses[u.clause] if 0 <= u.clause < len(clauses) else None\n        _pre_obj = getattr(_u_clause, "preposed_obj_np", None) if _u_clause is not None else None\n        if not u.objects and _pre_obj is not None and _pre_obj.span:\n            ng = nominal(_pre_obj.span, \'DIRECT_OBJECT\', containing(_pre_obj.span, u.clause), u.id, _pre_obj.kind, _pre_obj.reference, _pre_obj.head)\n            dependence(\'DIRECT_OBJECT\', vg[\'id\'], ng[\'id\'], u.id, \'existing_relative_object_gap\')'
    assert old_obj_loop in txt
    txt = txt.replace(old_obj_loop, new_obj_loop, 1)
    return txt
