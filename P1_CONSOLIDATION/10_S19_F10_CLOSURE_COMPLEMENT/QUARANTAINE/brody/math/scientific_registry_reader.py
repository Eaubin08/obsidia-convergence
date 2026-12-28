"""Source-preserving scientific registry reader.

Historical contracts are not execution authorizations.
No dynamic imports from memory and no canonical promotion.
"""

from pathlib import Path
import hashlib
import json
import csv
import io


ROOT = (
    Path(__file__).resolve().parent
    / "scientific_registries"
)


def load_manifest():

    path = ROOT / "MANIFEST.json"

    data = json.loads(
        path.read_text(encoding="utf-8")
    )

    if data.get("schema") != "OBSIDIA_SCIENTIFIC_REGISTRIES_V1":
        raise ValueError("REGISTRY_SCHEMA_MISMATCH")

    return data


def list_registries(family=None):

    entries = load_manifest()["entries"]

    if family is None:
        return entries

    return [
        item for item in entries
        if family in item["families"]
    ]


def read_registry(digest):

    matches = [
        item
        for item in list_registries()
        if item["sha256"] == digest
    ]

    if len(matches) != 1:
        raise ValueError("REGISTRY_ID_NOT_UNIQUE")

    item = matches[0]

    path = (
        ROOT / item["relative_path"]
    ).resolve(strict=True)

    if ROOT.resolve() not in path.parents:
        raise ValueError("REGISTRY_PATH_ESCAPE")

    data = path.read_bytes()

    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("REGISTRY_INTEGRITY_FAILURE")

    text = data.decode("utf-8-sig")

    if path.suffix == ".json":
        return json.loads(text)

    if path.suffix == ".jsonl":
        return [
            json.loads(line)
            for line in text.splitlines()
            if line.strip()
        ]

    if path.suffix == ".csv":
        return list(
            csv.DictReader(io.StringIO(text))
        )

    raise ValueError("UNSUPPORTED_REGISTRY_FORMAT")


def query_registries(
    *,
    family,
    field,
    value,
    limit=20,
):

    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("INVALID_RESULT_LIMIT")

    if not isinstance(field, str) or not field:
        raise ValueError("FIELD_REQUIRED")

    matches = []
    errors = []

    for item in list_registries(family):

        try:
            content = read_registry(
                item["sha256"]
            )
        except (ValueError, OSError) as exc:

            errors.append({
                "registry_sha256": item["sha256"],
                "error": str(exc),
            })
            continue

        stack = [content]

        while stack:

            node = stack.pop()

            if isinstance(node, dict):

                if (
                    field in node
                    and node[field] == value
                ):
                    matches.append({
                        "record": node,
                        "registry_sha256": item["sha256"],
                        "source_refs": item["source_refs"],
                        "families": item["families"],
                        "execution_authorized": False,
                    })

                    if len(matches) >= limit:
                        break

                stack.extend(
                    reversed(list(node.values()))
                )

            elif isinstance(node, list):
                stack.extend(reversed(node))

        if len(matches) >= limit:
            break

    return {
        "matches": matches,
        "errors": errors,
        "readonly": True,
        "advisory_only": True,
        "memory_write": False,
        "emits_act": False,
        "decision_authority": "KX108_ONLY",
    }


def registry_summary():

    manifest = load_manifest()

    return {
        "families": manifest["family_counts"],
        "registry_count": len(manifest["entries"]),
        "source_archive": manifest["source_archive"],
        "runtime_execution_proven": False,
        "readonly": True,
        "decision_authority": "KX108_ONLY",
    }
