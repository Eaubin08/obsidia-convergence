"""Observation only: exception classes and relative source frame coordinates.
No locals, exception messages, captured output or key/store content exported.
"""
import os,json
from pathlib import Path
import pytest
rows=[]
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item,call):
    out=yield
    report=out.get_result()
    if report.failed and call.excinfo is not None:
        root=Path(os.environ['S35_FRAME_ROOT']).resolve()
        frames=[]
        for entry in call.excinfo.traceback:
            try:
                path=Path(str(entry.path)).resolve().relative_to(root).as_posix()
            except (OSError,ValueError):continue
            frames.append({'file':path,'line':int(entry.lineno)+1,'function':str(entry.name)})
        rows.append({'nodeid':item.nodeid,'phase':report.when,'exception':call.excinfo.type.__name__,'frames':frames[-20:]})

def pytest_sessionfinish(session,exitstatus):
    with Path(os.environ['S35_FRAME_REPORT']).open('x',encoding='utf-8') as f:json.dump(rows,f,indent=2)
