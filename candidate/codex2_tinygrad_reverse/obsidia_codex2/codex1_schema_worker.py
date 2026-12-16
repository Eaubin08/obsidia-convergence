"""One-process bridge into the verified Codex 1 Draft 2020-12 engine."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import sys
import types
from pathlib import Path

source_path = Path(sys.argv[1])
expected_sha = sys.argv[2]
source = source_path.read_bytes()
actual_sha = hashlib.sha256(source).hexdigest()
if actual_sha != expected_sha:
    raise SystemExit("CODEX1_SCHEMA_WORKER_SOURCE_HASH_MISMATCH")
module = types.ModuleType("codex1_verified_schema_formation")
exec(compile(source.decode("utf-8-sig"), str(source_path), "exec"), module.__dict__)
print(json.dumps({"status": "READY", "source_sha256": actual_sha,
    "python": sys.version.split()[0],
    "jsonschema": importlib.metadata.version("jsonschema"),
    "lxml": importlib.metadata.version("lxml")}, separators=(",", ":")), flush=True)
for line in sys.stdin:
    request = json.loads(line)
    if request.get("shutdown"):
        break
    schema = request["schema"]
    # The archived Codex 1 producer emits its minimum witness (enum[0]).
    # Enumerate admissible alternatives deterministically by rotating only
    # explicitly declared finite domains before invoking that same producer.
    # The native validator still validates the original, unrotated schema.
    enum_offsets = request.get("enum_offsets", [])
    enum_fields = request.get("enum_fields", [])
    if len(enum_offsets) != len(enum_fields):
        raise ValueError("CODEX1_SCHEMA_ENUM_OFFSET_DIMENSION_MISMATCH")
    import copy
    generation_schema = copy.deepcopy(schema)
    for field, offset in zip(enum_fields, enum_offsets):
        property_schema = generation_schema.get("properties", {}).get(field, {})
        values = property_schema.get("enum")
        if values:
            if type(offset) is not int or not 0 <= offset < len(values):
                raise ValueError("CODEX1_SCHEMA_ENUM_OFFSET_OUT_OF_RANGE")
            property_schema["enum"] = values[offset:] + values[:offset]
    validator = module.Draft202012Validator(schema)
    module.Draft202012Validator.check_schema(schema)
    witness = module.generate_from_schema(generation_schema)
    errors = module.error_paths(validator, witness)
    print(json.dumps({"status": "VALID" if not errors else "INVALID",
        "witness": witness, "errors": errors}, separators=(",", ":")), flush=True)
