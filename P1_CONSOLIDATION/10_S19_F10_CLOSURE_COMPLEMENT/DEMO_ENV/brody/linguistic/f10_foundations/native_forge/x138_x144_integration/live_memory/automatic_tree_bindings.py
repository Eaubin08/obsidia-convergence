
"""Source-bound cognitive tree association producer.

Canonical registry names are preserved.
Lexical matches produce advisory candidates only.
No semantic truth or knowledge admission is inferred.
"""

from pathlib import Path
from collections import defaultdict
from copy import deepcopy
from importlib import import_module

import hashlib
import json
import re
import unicodedata


HERE = Path(__file__).resolve().parent

CONTRACT_HASH = "b9047d3060b3d39df5a262c25b566110ccbba922134b212876e8dc1be827f587"

MAX_LINKS = 4096
MAX_BINDINGS = 512


def _digest(value):

    return hashlib.sha256(

        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

    ).hexdigest()


def _normalize(value):

    value = unicodedata.normalize("NFKD", value)

    value = "".join(

        char for char in value

        if not unicodedata.combining(char)
    )

    value = value.casefold()

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        value,
    ).strip()


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _hold(reason, **details):

    return {

        "status": "HOLD",

        "reason": reason,

        **details,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# 3. LOAD REAL NATIVE REGISTRY
# ==================================================

def load_native_tree_registry():

    raw = (
        HERE / "NATIVE_TREE_ASSOCIATION_CONTRACT.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != CONTRACT_HASH:

        raise ValueError("TREE_CONTRACT_HASH_FAILURE")

    contract = json.loads(raw)

    path = _root() / contract["registry_path"]

    if hashlib.sha256(path.read_bytes()).hexdigest() != (
        contract["registry_sha256"]
    ):

        raise ValueError("CANONICAL_TREE_REGISTRY_CHANGED")

    module = import_module(
        contract["registry_module"]
    )

    if Path(module.__file__).resolve() != path.resolve():

        raise ValueError("TREE_REGISTRY_ORIGIN_DIVERGENCE")

    native = module.get_all_trees()

    rows = []

    for entry in native:

        rows.append({

            "id": entry.id,

            "name": entry.name,

            "domain": entry.domain,

            "source_reference": getattr(
                entry,
                "source_reference",
                None,
            ),

            "compilation_status": getattr(
                entry,
                "compilation_status",
                None,
            ),
        })

    identity = [

        {

            "id": row["id"],

            "name": row["name"],

            "domain": row["domain"],
        }

        for row in rows
    ]

    if identity != contract["trees"]:

        raise ValueError(
            "NATIVE_TREE_REGISTRY_IDENTITY_DIVERGENCE"
        )

    return rows


# ==================================================
# 4. CANONICAL NAME INDEX
# ==================================================

def build_tree_name_index(registry):

    aliases = defaultdict(list)

    for row in registry:

        name = row["name"]

        canonical = _normalize(name)

        # Derive only existing canonical names.

        forms = {

            canonical,

            _normalize("ARBRE_" + str(row["id"]).zfill(2)),
        }

        if "__" in name:

            suffix = name.split("__", 1)[1]

            forms.add(_normalize(suffix))

        for form in sorted(forms):

            if form:

                aliases[form].append({

                    "tree_id": row["id"],

                    "tree_name": name,

                    "domain": row["domain"],

                    "source_reference":
                        row["source_reference"],

                    "basis":
                        "CANONICAL_REGISTRY_NAME",
                })

    return dict(aliases)


# ==================================================
# 5. ACTIVE RELATION PROVENANCE
# ==================================================

def _relation_references(active_graph):

    layer = active_graph["active_layer"]

    nodes = layer["nodes"]

    links = layer["links"]

    if not isinstance(nodes, dict):

        raise TypeError("ACTIVE_NODE_MAPPING_REQUIRED")

    if not isinstance(links, list):

        raise TypeError("ACTIVE_LINK_LIST_REQUIRED")

    if len(links) > MAX_LINKS:

        raise ValueError("ACTIVE_LINK_BUDGET_EXCEEDED")

    references = defaultdict(set)

    for link in links:

        if not isinstance(link, dict):

            continue

        if link.get("governance") != "KX108_ONLY":

            continue

        if link.get("type") in {

            "CONFLICT",

            "HYPOTHETICAL",
        }:

            continue

        ref = link.get("evidence")

        if not isinstance(ref, str) or not ref:

            continue

        for entity in (

            link.get("source"),

            link.get("target"),
        ):

            if isinstance(entity, str) and entity in nodes:

                references[entity].add(ref)

    return nodes, references


# ==================================================
# 6. AUTOMATIC ASSOCIATION RESOLUTION
# ==================================================

def produce_native_tree_bindings(
    activation_context,
    node_features=None,
    existing_bindings=None,
):

    try:

        if not isinstance(activation_context, dict):

            return _hold("FRACTAL_ACTIVATION_REQUIRED")

        if activation_context.get("status") != (

            "ACTIVE_FRACTAL_CONTEXT_AVAILABLE"
        ):

            return _hold("ACTIVE_FRACTAL_CONTEXT_REQUIRED")

        registry = load_native_tree_registry()

        aliases = build_tree_name_index(registry)

        graph = activation_context["active_graph"]

        nodes, references = _relation_references(graph)

        produced = []

        ambiguous = []

        unmatched = []

        for entity in sorted(nodes):

            if not isinstance(entity, str):

                continue

            key = _normalize(entity)

            matches = aliases.get(key, [])

            ids = {

                match["tree_id"]

                for match in matches
            }

            if len(ids) > 1:

                ambiguous.append({

                    "entity": entity,

                    "candidate_tree_ids": sorted(ids),
                })

                continue

            if len(ids) != 1:

                unmatched.append(entity)

                continue

            match = matches[0]

            for evidence in sorted(references[entity]):

                if len(produced) >= MAX_BINDINGS:

                    break

                produced.append({

                    "entity": entity,

                    "tree_id": match["tree_id"],

                    "evidence_ref": evidence,

                    "binding_basis":
                        "EXACT_CANONICAL_TREE_NAME",

                    "canonical_tree_name":
                        match["tree_name"],

                    "tree_registry_source_ref":
                        match["source_reference"],

                    "relation_reference_active": True,

                    "semantic_identity_certified": False,

                    "decision_authority": "KX108_ONLY",
                })

        external = []

        if isinstance(existing_bindings, list):

            external = deepcopy(
                existing_bindings[:MAX_BINDINGS]
            )

        combined = []

        identities = set()

        for row in produced + external:

            if not isinstance(row, dict):

                continue

            identity = (

                row.get("entity"),

                row.get("tree_id"),

                row.get("evidence_ref"),
            )

            entity, tree_id, evidence = identity

            if not isinstance(entity, str):

                continue

            if type(tree_id) is not int:

                continue

            if not isinstance(evidence, str):

                continue

            if identity in identities:

                continue

            if len(combined) >= MAX_BINDINGS:

                break

            identities.add(identity)

            combined.append(row)

        return {

            "schema":
                "F10_AUTOMATIC_TREE_BINDINGS_V1",

            "status": (

                "TREE_BINDING_CANDIDATES_AVAILABLE"

                if combined

                else "NO_NATIVE_TREE_ASSOCIATION"
            ),

            "bindings": combined,

            "automatically_produced_bindings":
                produced,

            "external_candidate_count":
                len(external),

            "ambiguous_entities": ambiguous,

            "unmatched_entities": unmatched,

            "canonical_tree_count": len(registry),

            "native_registry_invoked": True,

            "native_tree_identifiers_preserved": True,

            "automatic_semantic_mapping": False,

            "arbitrary_tree_ids_created": False,

            "node_features_received":
                isinstance(node_features, dict),

            "node_features_used_as_truth": False,

            "proof_authenticity_verified": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:1024],
        )
