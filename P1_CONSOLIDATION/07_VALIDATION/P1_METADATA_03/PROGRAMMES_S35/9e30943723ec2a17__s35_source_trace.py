"""Observe source paths accessed by the five original Article 11 tests; no contents."""
import os,sys,json,importlib.util
from pathlib import Path
root=os.path.normcase(os.path.abspath(os.environ['S35_TRACE_REPO']))
runtime=os.path.normcase(os.path.abspath(os.environ['S35_FRAME_ROOT']))
seen=set()
def trace(event,args):
    if event!='open' or not args or not isinstance(args[0],(str,bytes)):return
    try:
        p=os.path.abspath(os.fsdecode(args[0])); low=os.path.normcase(p)
        if not low.startswith(root+os.sep) or low.startswith(runtime+os.sep):return
        if p.endswith('.pyc'):
            try:p=importlib.util.source_from_cache(p)
            except ValueError:return
        if p.endswith('.py') and len(seen)<256:seen.add(os.path.relpath(p,root).replace(os.sep,'/'))
    except (ValueError,OSError):pass
sys.addaudithook(trace)
def pytest_sessionfinish(session,exitstatus):
    with Path(os.environ['S35_TRACE_REPORT']).open('x',encoding='utf-8') as f:json.dump(sorted(seen),f,indent=2)
