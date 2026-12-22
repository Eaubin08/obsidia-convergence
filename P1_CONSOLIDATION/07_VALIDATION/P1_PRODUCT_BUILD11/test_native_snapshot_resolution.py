import hashlib
import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "P1_PRODUCT_BUILD10" / "build_build10.py"
SPEC = importlib.util.spec_from_file_location("build10_native_generator", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_historical_console_input_resolves_to_pinned_native_snapshot():
    logical = (
        "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/"
        "CONSTITUTION_SOURCE_MANIFEST.json"
    )
    resolved = MODULE.native_reference_input(logical)
    assert resolved == MODULE.BUILD11_INPUTS / "CONSTITUTION_SOURCE_MANIFEST.json"
    assert "apps/p1_governance_console" not in str(resolved)
    assert hashlib.sha256(resolved.read_bytes()).hexdigest() == (
        "10aa790afea301d9bc7f287e97e5ab341f8d6a02d7f84b0441173e5101658965"
    )

