
from copy import deepcopy
import re

from .. import construction

from .x63_x65_native_bridge import (
    x65_crossed_oracle_compile,
    x65_crossed_fact_evaluate,
    _geometry,
)


CONNECTORS = {
    "fr": {
        "AND": "et",
        "BUT": "mais",
        "WHEN": "quand",
        "BECAUSE": "parce que",
        "IF": "si",
        "ALTHOUGH": "bien que",
        "WHILE": "pendant que",
    },
    "en": {
        "AND": "and",
        "BUT": "but",
        "WHEN": "when",
        "BECAUSE": "because",
        "IF": "if",
        "ALTHOUGH": "although",
        "WHILE": "while",
    },
}

COORDINATORS = {"AND", "BUT"}


class GeometryHold(ValueError):
    pass


def _span(value, length):

    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or any(type(v) is not int for v in value)
        or not 0 <= value[0] < value[1] <= length
    ):
        raise GeometryHold("INVALID_INDEPENDENT_SPAN")

    return tuple(value)


def _trim(text, start, end):

    while start < end and text[start].isspace():
        start += 1

    while end > start and (
        text[end - 1].isspace()
        or text[end - 1] in ",.;!?"
    ):
        end -= 1

    if start >= end:
        raise GeometryHold("EMPTY_CLAUSE_CONTENT")

    return [start, end]


def compile_independent_geometry(row):

    if not isinstance(row, dict):
        raise TypeError("CASE_ROW_REQUIRED")

    text = row.get("text")
    language = row.get("language")
    tree = row.get("tree")
    oracle = row.get("oracle")

    if language not in CONNECTORS:
        raise GeometryHold("LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise GeometryHold("SOURCE_TEXT_INVALID")

    if not isinstance(tree, dict):
        raise GeometryHold("INDEPENDENT_TREE_REQUIRED")

    if not isinstance(oracle, dict):
        raise GeometryHold("INDEPENDENT_ORACLE_REQUIRED")

    topology = tree.get("type")

    if topology not in {
        "SUBORD_CHAIN",
        "COORD_CHAIN",
    }:
        raise GeometryHold("UNSUPPORTED_TOPOLOGY")

    count = tree.get("clause_count")

    clauses = tree.get("clauses")
    features = oracle.get("features")

    if (
        type(count) is not int
        or not 2 <= count <= 32
        or not isinstance(clauses, list)
        or len(clauses) != count
        or not isinstance(features, list)
        or len(features) != count
    ):
        raise GeometryHold("CLAUSE_COVERAGE_INVALID")

    # Independent grammatical anchors.
    # No parser or native projection is imported here.

    anchors = []

    for feature in features:

        if not isinstance(feature, dict):
            raise GeometryHold("INVALID_FEATURE")

        subject = _span(
            feature.get("subject_span"),
            len(text),
        )

        head = _span(
            feature.get("head_span"),
            len(text),
        )

        start = min(subject[0], head[0])
        end = max(subject[1], head[1])

        for key in (
            "complement_span",
            "object_span",
        ):

            value = feature.get(key)

            if value is not None:

                a, b = _span(value, len(text))

                start = min(start, a)
                end = max(end, b)

        anchors.append([start, end])

    for left, right in zip(
        anchors, anchors[1:]
    ):

        if left[1] > right[0]:

            raise GeometryHold(
                "INDEPENDENT_ANCHORS_OVERLAP"
            )

    # Connector order must be explicitly declared.
    # Never infer the expected topology from P1.

    connectors = tree.get("connectors")

    if connectors is None:

        connector = tree.get("connector")

        if isinstance(connector, str):

            connectors = [connector] * (count - 1)

    if (
        not isinstance(connectors, list)
        or len(connectors) != count - 1
        or any(
            not isinstance(item, str)
            for item in connectors
        )
    ):
        raise GeometryHold(
            "INDEPENDENT_CONNECTORS_REQUIRED"
        )

    connectors = [
        item.upper()
        for item in connectors
    ]

    connector_spans = [[0, 0]]
    links = []
    evidence = []

    for index, connector in enumerate(
        connectors
    ):

        surface = CONNECTORS[language].get(
            connector
        )

        if surface is None:

            raise GeometryHold(
                "CONNECTOR_UNSUPPORTED:" + connector
            )

        is_coord = connector in COORDINATORS

        if (
            topology == "COORD_CHAIN"
            and not is_coord
        ):

            raise GeometryHold(
                "COORDINATION_CONNECTOR_DIVERGENCE"
            )

        if (
            topology == "SUBORD_CHAIN"
            and is_coord
        ):

            raise GeometryHold(
                "SUBORDINATION_CONNECTOR_DIVERGENCE"
            )

        gap_start = anchors[index][1]
        gap_end = anchors[index + 1][0]

        gap = text[gap_start:gap_end]

        pattern = (
            r"(?<!\w)"
            + r"\s+".join(
                re.escape(word)
                for word in surface.split()
            )
            + r"(?!\w)"
        )

        matches = list(
            re.finditer(
                pattern,
                gap,
                flags=re.IGNORECASE,
            )
        )

        if len(matches) != 1:

            raise GeometryHold(
                "CONNECTOR_OCCURRENCE_NOT_UNIQUE:"
                + str(index)
            )

        match = matches[0]

        span = [
            gap_start + match.start(),
            gap_start + match.end(),
        ]

        connector_spans.append(span)

        evidence.append({
            "connector": connector,
            "surface": text[span[0]:span[1]],
            "span": span,
            "left_clause": index,
            "right_clause": index + 1,
        })

    # Attachment orientation is not inferred from
    # linear adjacency for subordinate clauses.
    # The independent AST must provide it.

    declared_links = tree.get("links")

    if declared_links is None:
        declared_links = oracle.get("links")

    if declared_links is not None:

        if (
            not isinstance(declared_links, list)
            or len(declared_links) != count - 1
        ):

            raise GeometryHold(
                "INDEPENDENT_LINK_COUNT_INVALID"
            )

        links = deepcopy(declared_links)

    elif topology == "COORD_CHAIN":

        links = [
            ["COORDINATION", i, i + 1]
            for i in range(count - 1)
        ]

    else:

        raise GeometryHold(
            "SUBORDINATE_ATTACHMENT_ORIENTATION_REQUIRED"
        )

    expected_relation = (
        "COORDINATION"
        if topology == "COORD_CHAIN"
        else "SUBORDINATION"
    )

    edges = set()
    adjacency = {
        index: set()
        for index in range(count)
    }

    for link in links:

        if (
            not isinstance(link, (list, tuple))
            or len(link) != 3
            or link[0] != expected_relation
            or any(
                type(v) is not int
                or not 0 <= v < count
                for v in link[1:]
            )
            or link[1] == link[2]
        ):

            raise GeometryHold(
                "INVALID_INDEPENDENT_ATTACHMENT"
            )

        a, b = link[1:]

        edge = tuple(sorted((a, b)))

        if edge in edges:

            raise GeometryHold(
                "DUPLICATE_ATTACHMENT"
            )

        edges.add(edge)

        adjacency[a].add(b)
        adjacency[b].add(a)

    visited = set()
    stack = [0]

    while stack:

        index = stack.pop()

        if index in visited:
            continue

        visited.add(index)

        stack.extend(
            adjacency[index] - visited
        )

    if len(visited) != count:

        raise GeometryHold(
            "DISCONNECTED_CLAUSE_TOPOLOGY"
        )

    bounds = []

    for index in range(count):

        start = (
            0 if index == 0
            else connector_spans[index][1]
        )

        end = (
            len(text)
            if index == count - 1
            else connector_spans[index + 1][0]
        )

        bound = _trim(text, start, end)

        anchor = anchors[index]

        if not (
            bound[0] <= anchor[0]
            < anchor[1] <= bound[1]
        ):

            raise GeometryHold(
                "CLAUSE_ANCHOR_OUTSIDE_BOUNDARY"
            )

        bounds.append(bound)

    geometry = {
        "clause_content_spans": bounds,
        "connector_spans": connector_spans,
        "links": links,
    }

    # Existing X65 bridge validates the final shape.
    geometry = _geometry(row, geometry)

    return {
        "geometry": geometry,
        "connector_evidence": evidence,
        "independent_anchors": anchors,
        "clause_count": count,
        "topology": topology,
    }


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "geometry_from_parser": False,
            "method_promoted": False,
            "candidate_selection": None,
        }
    )


def x65_independent_geometry(row):

    try:

        result = compile_independent_geometry(
            deepcopy(row)
        )

    except GeometryHold as exc:

        return _envelope(
            "X65_INDEPENDENT_GEOMETRY",
            {
                "status": "HOLD",
                "reason": str(exc),
                "producer_executed": False,
            }
        )

    return _envelope(
        "X65_INDEPENDENT_GEOMETRY",
        {
            **result,
            "status": "GEOMETRY_AVAILABLE",
            "geometry_sha256":
                construction._digest(
                    result["geometry"]
                ),
            "source": "INDEPENDENT_AST_AND_WRITTEN_SPANS",
            "producer_executed": False,
        }
    )


def _automatic(row, operation, evaluator):

    row = deepcopy(row)

    try:

        result = compile_independent_geometry(
            row
        )

    except GeometryHold as exc:

        return _envelope(
            operation,
            {
                "status": "HOLD",
                "reason": str(exc),
                "producer_executed": False,
            }
        )

    geometry = result["geometry"]

    digest = construction._digest(geometry)

    native_result = evaluator(
        row=row,
        geometry=deepcopy(geometry),
    )

    if (
        not isinstance(native_result, dict)
        or native_result.get("schema")
            != "F10_NATIVE_CONSTRUCTION_V1"
        or native_result.get("decision_authority")
            != "KX108_ONLY"
        or native_result.get("memory_write")
            is not False
        or native_result.get("execution_authorized")
            is not False
        or native_result.get("verified_fact")
            is not False
    ):

        raise ValueError(
            "NATIVE_EVALUATION_BOUNDARY_INVALID"
        )

    payload = native_result.get("result")

    if not isinstance(payload, dict):

        return _envelope(
            operation,
            {
                "status": "HOLD",
                "reason": "NATIVE_RESULT_UNAVAILABLE",
                "native_result": native_result,
                "geometry_sha256": digest,
            }
        )

    if construction._digest(payload) != native_result.get(
        "result_sha256"
    ):

        raise ValueError(
            "NATIVE_RESULT_HASH_DIVERGENCE"
        )

    return _envelope(
        operation,
        {
            "status": payload.get("status", "HOLD"),
            "geometry": geometry,
            "geometry_sha256": digest,
            "connector_evidence":
                result["connector_evidence"],
            "native_evaluation": native_result,
            "oracle_before_producer": True,
        }
    )


def x65_automatic_oracle_compile(row):

    return _automatic(
        row,
        "X65_AUTOMATIC_ORACLE_COMPILE",
        x65_crossed_oracle_compile,
    )


def x65_automatic_fact_evaluate(row):

    return _automatic(
        row,
        "X65_AUTOMATIC_FACT_EVALUATE",
        x65_crossed_fact_evaluate,
    )
