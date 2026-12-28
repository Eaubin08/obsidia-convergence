"""Read-only pytest observation plugin. No change to collection, test outcomes,
fixtures, skips or authority. Persist only node IDs, outcomes and skip locations.
"""
import json,os
from pathlib import Path
from collections import defaultdict,Counter

_reports=defaultdict(list)
_collected=[]

def pytest_collection_finish(session):
    _collected.extend(x.nodeid for x in session.items)

def pytest_runtest_logreport(report):
    d={'phase':report.when,'outcome':report.outcome}
    if report.skipped and isinstance(report.longrepr,tuple) and len(report.longrepr)==3:
        d['skip_origin']=str(report.longrepr[0]).replace('\\','/')
        d['skip_line']=report.longrepr[1]
        # Keep only classification, not arbitrary output from test exceptions.
        text=str(report.longrepr[2])
        d['known_c132_hold']='RULELESS_VOTE_CANNOT_AUTHORIZE' in text and 'C132' in text
    _reports[report.nodeid].append(d)

def pytest_sessionfinish(session,exitstatus):
    output=Path(os.environ['S35_BASELINE_REPORT'])
    rows=[]
    for node in _collected:
        phases=_reports.get(node,[])
        failed=[r for r in phases if r['outcome']=='failed']
        skip=[r for r in phases if r['outcome']=='skipped']
        if failed:outcome='FAIL' if any(r['phase']=='call' for r in failed) else 'ERROR'
        elif skip:outcome='SKIP'
        elif any(r['phase']=='call' and r['outcome']=='passed' for r in phases):outcome='PASS'
        else:outcome='UNOBSERVED'
        rows.append({'nodeid':node,'outcome':outcome,'phases':phases})
    data={'schema':'P1_S35_NATIVE_NODE_INVENTORY_V1','exit_code':int(exitstatus),'collected':len(_collected),'outcomes':dict(Counter(r['outcome'] for r in rows)),'nodes':rows}
    with output.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,ensure_ascii=False)
