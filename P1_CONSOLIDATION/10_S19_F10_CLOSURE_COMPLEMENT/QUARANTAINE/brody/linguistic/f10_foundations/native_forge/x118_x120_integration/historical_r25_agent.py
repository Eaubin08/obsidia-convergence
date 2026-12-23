from __future__ import annotations
import copy

def transform_agent(graph: dict) -> tuple[dict, dict]:
    out = copy.deepcopy(graph)
    groups = out.get('groups', [])
    deps = out.setdefault('dependencies', [])
    if any((d.get('relation') == 'AGENT' for d in deps)):
        return (out, {'applied': False, 'reason': 'AGENT_ALREADY_PRESENT'})
    pps = [g for g in groups if g.get('kind') == 'PP' and str(g.get('raw', '')).lower().startswith('par ')]
    nps = [g for g in groups if g.get('kind') == 'NP' and any((g.get('span') == p.get('span') or p.get('span', [0, 0])[0] <= g.get('span', [0, 0])[0] < g.get('span', [0, 0])[1] <= p.get('span', [0, 0])[1] for p in pps))]
    vps = [g for g in groups if g.get('kind') == 'VP']
    if len(pps) != 1 or len(nps) != 1 or len(vps) != 1:
        return (out, {'applied': False, 'reason': 'PRECONDITION_NOT_UNIQUE', 'pp_count': len(pps), 'np_count': len(nps), 'vp_count': len(vps)})
    pp, np, vp = (pps[0], nps[0], vps[0])
    deps.append({'relation': 'AGENT', 'dependent': np.get('id'), 'governor': vp.get('id'), 'dependent_span': np.get('span'), 'governor_span': vp.get('span'), 'source_rule': 'R25_CODEX_ASSISTED_PASSIVE_AGENT'})
    return (out, {'applied': True, 'reason': 'PASSIVE_PAR_NP_AGENT_PROJECTION', 'dependent': np.get('id'), 'governor': vp.get('id')})
