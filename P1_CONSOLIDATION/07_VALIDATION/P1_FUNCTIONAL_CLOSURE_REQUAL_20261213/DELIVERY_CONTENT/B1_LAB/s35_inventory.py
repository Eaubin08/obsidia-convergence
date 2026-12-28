"""Map observed native skips to the documented S32 source groups.
Only report an exact mapping if counts, locations and membership match.
"""
import ast,json,re
from collections import Counter
from pathlib import Path

def functions(path):
    return [n for n in ast.parse(path.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
def source_group(node):
    file=node.split('::')[0].replace('\\','/');name=node.rsplit('::',1)[-1].split('[')[0]
    return file,name

def reconcile(report,root,pack):
    old=json.loads((pack/'BASELINE_SKIP_SOURCE_MAP.json').read_text(encoding='utf-8'))
    c2='tests/cli/test_governed_content_apply_c2_v0.py';k1='tests/cli/test_k1_governed_singlewrite_v1.py';post='tests/cli/test_kx108_post_pre_binding_v0.py';pre='tests/cli/test_kx108_pre_execution_gate_v0.py';red='tests/cli/test_k1_pre_action_binding_red_v1.py';bind='tests/cli/test_k1_pre_action_binding_positive_v1.py';tickets='tests/test_kx108_k1_ticket_decision_binding.py'
    expected={c2:{n.name for n in functions(root/c2) if any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=='_world' for c in ast.walk(n))},k1:{n.name for n in functions(root/k1)},post:{n for x in old['source_locations'] if x['path']==post for n in x['function']},pre:{'test_16_17_real_clean_approved_pre_state_yields_allow'},red:{'test_canonical_pre_cannot_authorize_unrelated_action'},bind:{n.name for n in functions(root/bind)},tickets:set(ast.literal_eval(next(n.value for n in ast.parse((pack/'test_missing_k1_ticket.py').read_bytes()).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='NAMES' for t in n.targets))))}
    target_counts={c2:22,k1:56,post:21,pre:1,red:1,bind:11,tickets:12}
    all_skips=[r for r in report['nodes'] if r['outcome']=='SKIP']
    counts=Counter();locations=Counter();seen= {f:set() for f in expected};unexpected=[]
    for row in all_skips:
        file,name=source_group(row['nodeid'])
        if file not in expected or name not in expected[file]:unexpected.append(row['nodeid']);continue
        counts[file]+=1;seen[file].add(name)
        s=[p for p in row['phases'] if p.get('outcome')=='skipped']
        if len(s)!=1 or not s[0].get('known_c132_hold'):
            unexpected.append(row['nodeid']);continue
        origin=s[0].get('skip_origin','');matches=[f for f in old['counts'] if origin.lower().endswith(f.lower())]
        if len(matches)==1:locations[matches[0],s[0]['skip_line']]+=1
        else:unexpected.append(row['nodeid'])
    missing={f:sorted(expected[f]-seen[f]) for f in expected if expected[f]-seen[f]}
    exp_locations=Counter()
    for r in old['source_locations']:exp_locations[r['path'],r['line']]+=r['count']
    # Pytest reports skip lines directly; preserve differences instead of
    # quietly normalizing away a mismatch.
    loc_ok=locations==exp_locations
    mapped=(not unexpected and not missing and counts==Counter(target_counts) and loc_ok and len(all_skips)==124)
    return {'native_skip_count':len(all_skips),'node_counts':dict(counts),'expected_node_counts':target_counts,'unexpected_node_ids':unexpected,'missing_expected_functions':missing,'skip_origins_exact_match':loc_ok,'observed_skip_origins':[{'path':f,'line':line,'count':n} for (f,line),n in sorted(locations.items())],'baseline_node_id_mapping_verified':mapped,'native_historical_skip_lifted':0}
