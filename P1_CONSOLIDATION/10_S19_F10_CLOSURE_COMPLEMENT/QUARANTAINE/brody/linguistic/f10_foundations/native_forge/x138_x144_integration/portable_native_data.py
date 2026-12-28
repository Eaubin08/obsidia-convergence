
"""Portable source-bound native data resolution."""

from pathlib import Path
import hashlib
import json


HERE = Path(__file__).resolve().parent

CONTRACT_HASH = "a6fe84eb332d07a14a0ee258288aef041dc0a56276dd1ff04ec3bf5dc875f3e7"


def repository_root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/learning/native_grammar_construction.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def load_data_contract():

    raw = (
        HERE / "PORTABLE_NATIVE_DATA_CONTRACT.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != CONTRACT_HASH:

        raise ValueError("DATA_CONTRACT_INTEGRITY_FAILURE")

    return json.loads(raw)


def _file_sha(path):

    h = hashlib.sha256()

    with path.open("rb") as stream:

        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):

            h.update(block)

    return h.hexdigest()


def resolve_native_data(name):

    if name not in {
        "native_memory_index",
        "freedict_corpus",
    }:

        raise ValueError("ACTIVE_NATIVE_DATA_NOT_REGISTERED")

    contract = load_data_contract()

    record = contract["sources"][name]

    root = repository_root()

    path = (root / record["path"]).resolve()

    if not path.is_relative_to(root.resolve()):

        raise ValueError("DATA_PATH_OUTSIDE_CANONICAL_ROOT")

    if not path.is_file():

        raise FileNotFoundError("CANONICAL_DATA_MISSING:" + name)

    if path.stat().st_size != record["bytes"]:

        raise ValueError("DATA_SIZE_CHANGED:" + name)

    if _file_sha(path) != record["sha256"]:

        raise ValueError("DATA_HASH_CHANGED:" + name)

    return path


def native_memory_index():

    return resolve_native_data("native_memory_index")


def freedict_corpus():

    return resolve_native_data("freedict_corpus")
