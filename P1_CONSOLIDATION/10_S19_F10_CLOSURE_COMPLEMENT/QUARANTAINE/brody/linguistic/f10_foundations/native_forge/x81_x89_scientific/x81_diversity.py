import hashlib
import json

def _np_shape(np_dict):
    if not np_dict:
        return None
    return (np_dict.get("det", ""), len(np_dict.get("mods", [])), np_dict.get("number", ""), np_dict.get("role", ""))

def _extract_individual_dims(row):
    text = row["text"]
    c = row.get("contract73") or {}
    kind = c.get("kind", "")
    sub = c.get("subtype", "")
    oracle = row.get("oracle") or {}
    tree = row.get("tree") or {}
    ast_sig = row.get("tree_signature_sha256") or hashlib.sha256(
        json.dumps({"kind": kind, "sub": sub, "tree": tree}, sort_keys=True).encode("utf8")
    ).hexdigest()[:16]
    clause_struct = f"{row['family']}:{kind}:{sub}"
    dep_cfg = tuple(sorted(oracle.keys())) if isinstance(oracle, dict) else (type(oracle).__name__,)
    # NP / VP / depth / ambiguity / reference approximations from contract73 & oracle
    np_type = f"{kind}:{sub}:n_spans={sum(1 for k in c if 'span' in k)}"
    vp_type = f"{kind}:{sub}:{c.get('polarity', '')}:{c.get('tense', '')}:{c.get('voice', '')}"
    role_combo = tuple(sorted(k for k in c if k.endswith("_span") or k in {"subject", "object", "recipient", "agent"}))
    ambig_cfg = f"{kind}:{c.get('regime', '')}:{len(c.get('candidates', [])) if isinstance(c.get('candidates'), list) else 0}"
    ref_ctx = f"{c.get('antecedent_span', '')}:{c.get('pronoun_span', '')}"
    depth = 1 + (1 if tree.get("clauses") else 0) + (len(tree.get("clauses", [])) if isinstance(tree.get("clauses"), list) else 0)
    inter = f"{row['family']}|{row['series']}|{kind}"
    order = f"toks={len(text.split())}"
    return {
        "surface": text,
        "ast_sig": ast_sig,
        "order": order,
        "clause_struct": clause_struct,
        "dep_cfg": str(dep_cfg),
        "np_type": np_type,
        "vp_type": vp_type,
        "role_combo": str(role_combo),
        "ambig_cfg": ambig_cfg,
        "ref_ctx": ref_ctx,
        "depth": str(depth),
        "interaction": inter,
    }

def _extract_crossed_dims(row):
    text = row["text"]
    ast = row["ast"]
    clauses = ast["clauses"]
    ast_sig = hashlib.sha256(json.dumps(
        {
            "joiners": ast.get("joiners"),
            "temporal": ast.get("temporal"),
            "clauses": [(cl.get("kind"), cl.get("aspect"), cl.get("negative"), cl.get("comp"),
                         bool(cl.get("object")), bool(cl.get("agent"))) for cl in clauses],
        },
        sort_keys=True,
    ).encode("utf8")).hexdigest()[:16]
    order = "|".join(f"{cl.get('kind')}:{cl.get('comp')}" for cl in clauses)
    clause_struct = f"n={len(clauses)}|join={ast.get('joiners')}|temp={ast.get('temporal')}|{row.get('geometry')}"
    dep_cfg = "|".join(f"{cl.get('kind')}:{cl.get('aspect')}:{cl.get('negative')}:{cl.get('comp')}" for cl in clauses)
    np_types = tuple(_np_shape(cl.get(slot)) for cl in clauses for slot in ("subject", "object", "agent") if cl.get(slot))
    vp_types = tuple((cl.get("kind"), cl.get("aspect"), cl.get("negative")) for cl in clauses)
    role_combo = tuple(sorted({slot for cl in clauses for slot in ("subject", "object", "agent") if cl.get(slot)}))
    ambig_cfg = f"scope={row.get('scope_extension')}|nom={len(row.get('nominal_contracts', []))}"
    ctx = row.get("context") or {}
    ref_ctx = f"ctx_keys={sorted(ctx.keys())}|clauses={len(clauses)}"
    depth = len(clauses) + (1 if ast.get("temporal") else 0)
    inter = f"{row['family']}|{row.get('geometry')}|{row.get('scope_extension')}"
    return {
        "surface": text,
        "ast_sig": ast_sig,
        "order": order,
        "clause_struct": clause_struct,
        "dep_cfg": dep_cfg,
        "np_type": str(np_types),
        "vp_type": str(vp_types),
        "role_combo": str(role_combo),
        "ambig_cfg": ambig_cfg,
        "ref_ctx": ref_ctx,
        "depth": str(depth),
        "interaction": inter,
    }
