import importlib.util
from pathlib import Path
ROOT=Path(__file__).parent/'historical'
path=ROOT/'LOT06_PERSISTANCE_INTER_IA_20261229/moteur/lot06_reprise.py'
spec=importlib.util.spec_from_file_location('p1_lot06_historical',path)
L6=importlib.util.module_from_spec(spec)
spec.loader.exec_module(L6)
def controle(s,q,e):
    # No supplied identity or external registry is trusted.
    return {'scope':'NATIVE_READONLY_RULES', 'unknown_external_effect':L6.classify(dict(state='STARTED',outcome='UNKNOWN',external=True,expects=[],replay='MANUAL')), 'closure_authorized':False,'resume_authorized':False,'release':'HOLD'}
OPS={'patrimoine.continuite.controle':(controle,'LIRE',(),())}
