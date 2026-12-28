from __future__ import annotations

import copy

from typing import Tuple

def passive_scope(graph: dict) -> Tuple[dict, dict]:
    """Méthode historique R28 : Composition portée passive sur VP unique après AGENT."""
    out = copy.deepcopy(graph)
    deps = out.setdefault('dependencies', [])
    if not any((d.get('relation') == 'AGENT' for d in deps)):
        return (out, {'applied': False, 'reason': 'AGENT_PREREQUISITE_MISSING'})
    vps = [g for g in out.get('groups', []) if g.get('kind') == 'VP']
    if len(vps) != 1:
        return (out, {'applied': False, 'reason': 'VP_NOT_UNIQUE'})
    if any((d.get('relation') == 'PASSIVE_SCOPE' for d in deps)):
        return (out, {'applied': False, 'reason': 'ALREADY_PRESENT'})
    vp = vps[0]
    deps.append({'relation': 'PASSIVE_SCOPE', 'dependent': vp.get('id'), 'governor': vp.get('id'), 'dependent_span': vp.get('span'), 'governor_span': vp.get('span'), 'source_rule': 'R28_CODEX_ASSISTED_PASSIVE_SCOPE'})
    return (out, {'applied': True, 'reason': 'AGENT_AND_UNIQUE_VP'})

def derived_scope(graph: dict) -> Tuple[dict, dict]:
    """Méthode historique R29 : Dérivation portée passive depuis le gouverneur VP de l'agent."""
    out = copy.deepcopy(graph)
    deps = out.setdefault('dependencies', [])
    if not any((d.get('relation') == 'AGENT' for d in deps)):
        return (out, {'applied': False, 'reason': 'AGENT_PARENT_MISSING'})
    if any((d.get('relation') == 'PASSIVE_SCOPE' for d in deps)):
        return (out, {'applied': False, 'reason': 'ALREADY_PRESENT'})
    agent = next((d for d in deps if d.get('relation') == 'AGENT'))
    target = agent.get('governor')
    vp = next((g for g in out.get('groups', []) if g.get('id') == target and g.get('kind') == 'VP'), None)
    if vp is None:
        return (out, {'applied': False, 'reason': 'AGENT_GOVERNOR_NOT_VP'})
    deps.append({'relation': 'PASSIVE_SCOPE', 'dependent': vp.get('id'), 'governor': vp.get('id'), 'dependent_span': vp.get('span'), 'governor_span': vp.get('span'), 'source_rule': 'R29_DERIVED_SCOPE_FROM_AGENT_GOVERNOR'})
    return (out, {'applied': True, 'reason': 'DERIVED_AGENT_GOVERNOR_SCOPE'})
