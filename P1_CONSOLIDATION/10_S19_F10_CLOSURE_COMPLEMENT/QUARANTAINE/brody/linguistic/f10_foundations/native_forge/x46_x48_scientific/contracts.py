
from pathlib import Path
import csv

def load_family_contracts():
    path = Path(__file__).with_name(
        "complete_grammar_contracts.csv"
    )

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as stream:
        return list(csv.DictReader(stream))

def resolve_family_contract(family, language):
    matches = [
        row for row in load_family_contracts()
        if row["family"] == family
        and row["language"] == language
    ]

    if len(matches) != 1:
        raise LookupError(
            "FAMILY_LANGUAGE_CONTRACT_UNRESOLVED"
        )

    return matches[0]
