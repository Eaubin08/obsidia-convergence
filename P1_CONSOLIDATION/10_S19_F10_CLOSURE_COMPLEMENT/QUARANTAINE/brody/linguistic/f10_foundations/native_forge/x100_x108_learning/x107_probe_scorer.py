from __future__ import annotations
from typing import Any, Dict, List
import hashlib
import json

def score_probe(cases: List[Dict[str, Any]], obs_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    passed = 0
    neg_ok = True
    details = {}
    for c, o in zip(cases, obs_list):
        if c['expected_status'] == 'VALID':
            ok = o['status'] in ('STRUCTURALLY_ANALYZED', 'PARTIAL') and o['subject'] == c['expected_subject'] and (o['direct_object'] == c['expected_object']) and (not o['missing'])
            if ok:
                passed += 1
        elif c['expected_status'] == 'AMBIGUOUS':
            ok = bool(o['unselected_alts'])
            if ok:
                passed += 1
            else:
                neg_ok = False
        else:
            ok = o['status'] != 'STRUCTURALLY_ANALYZED' or (o['subject'] == 0 and o['direct_object'] == 0)
            if ok:
                passed += 1
            else:
                neg_ok = False
        details[c['case_id']] = {'ok': ok, 'subj': o['subject'], 'obj': o['direct_object'], 'missing': o['missing']}
    return {'passed': passed, 'total': len(cases), 'neg_ok': neg_ok, 'details': details}
