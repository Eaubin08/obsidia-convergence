import hashlib
import os
import json
from pathlib import Path
from datetime import datetime

DECISION_AUTHORITY = "NONE"
MUTATION_AUTHORITY = "NONE"
LEGACY_RUNTIME_MODE = "READ_ONLY"

def get_file_hash(filepath):
    hasher = hashlib.sha256()
    with open(filepath, 'rb') as f:
        buf = f.read()
        hasher.update(buf)
    return hasher.hexdigest()

def build_merkle_root(hashes):
    if not hashes: return None
    # Copie pour ne pas modifier la liste originale
    current_level = list(hashes)
    while len(current_level) > 1:
        if len(current_level) % 2 != 0:
            current_level.append(current_level[-1])
        new_level = []
        for i in range(0, len(current_level), 2):
            combined = current_level[i] + current_level[i+1]
            new_level.append(hashlib.sha256(combined.encode()).hexdigest())
        current_level = new_level
    return current_level[0]

def build_merkle_inclusion_proof(hashes, index):
    """Build a read-only inclusion path using the historical 4A1 root rule.

    Leaves are already SHA-256 digests. Odd-width levels duplicate their last
    digest, matching ``build_merkle_root`` exactly. This helper creates no seal
    file and grants no authority.
    """
    if not isinstance(hashes, list) or not hashes:
        raise ValueError("MERKLE_DIGESTS_REQUIRED")
    if any(not isinstance(value, str) or len(value) != 64
           or any(ch not in "0123456789abcdefABCDEF" for ch in value)
           for value in hashes):
        raise ValueError("MERKLE_DIGEST_INVALID")
    if type(index) is not int or index < 0 or index >= len(hashes):
        raise ValueError("MERKLE_INDEX_INVALID")
    original_index = index
    position = index
    layer = [value.lower() for value in hashes]
    siblings = []
    while len(layer) > 1:
        if len(layer) % 2:
            layer.append(layer[-1])
        sibling_index = position - 1 if position % 2 else position + 1
        siblings.append({"side": "LEFT" if position % 2 else "RIGHT",
                         "sha256": layer[sibling_index]})
        layer = [hashlib.sha256((layer[i] + layer[i + 1]).encode("ascii")).hexdigest()
                 for i in range(0, len(layer), 2)]
        position //= 2
    return {"algorithm": "OBSIDIA_MERKLE_PAIRWISE_DUPLICATE_LAST_V1",
            "leaf_index": original_index, "leaf_count": len(hashes),
            "leaf_sha256": hashes[original_index].lower(),
            "root_sha256": layer[0], "siblings": siblings,
            "authorizing": False}

def verify_merkle_inclusion_proof(proof):
    """Verify a proof generated with the read-only 4A1 pair rule."""
    if not isinstance(proof, dict) or proof.get("algorithm") != "OBSIDIA_MERKLE_PAIRWISE_DUPLICATE_LAST_V1":
        return False
    leaf = proof.get("leaf_sha256")
    root = proof.get("root_sha256")
    siblings = proof.get("siblings")
    if (not isinstance(leaf, str) or len(leaf) != 64
            or not isinstance(root, str) or len(root) != 64
            or not isinstance(siblings, list)
            or type(proof.get("leaf_count")) is not int or proof["leaf_count"] < 1
            or type(proof.get("leaf_index")) is not int
            or not 0 <= proof["leaf_index"] < proof["leaf_count"]):
        return False
    current = leaf.lower()
    position = proof["leaf_index"]
    width = proof["leaf_count"]
    level = 0
    while width > 1:
        if level >= len(siblings) or not isinstance(siblings[level], dict):
            return False
        sibling = siblings[level]
        expected_side = "LEFT" if position % 2 else "RIGHT"
        digest = sibling.get("sha256")
        if (sibling.get("side") != expected_side or not isinstance(digest, str)
                or len(digest) != 64
                or any(ch not in "0123456789abcdefABCDEF" for ch in digest)):
            return False
        left, right = (digest.lower(), current) if position % 2 else (current, digest.lower())
        current = hashlib.sha256((left + right).encode("ascii")).hexdigest()
        position //= 2
        width = (width + 1) // 2
        level += 1
    return level == len(siblings) and current == root.lower()

def run_audit():
    # Chemin vers les preuves
    path = "./MonProjet/allData"
    if not os.path.exists(path):
        print(f"ERROR: Directory {path} not found.")
        return

    files = sorted([os.path.join(path, f) for f in os.listdir(path) if f.endswith('.json')])

    if not files:
        print("INFO: No JSON proofs found in allData.")
        return

    print(f"AUDIT: Processing {len(files)} proof files...")
    file_hashes = [get_file_hash(f) for f in files]

    root_hash = build_merkle_root(file_hashes)

    # Generation de la date actuelle (Format: 2026-04-27 15:30:00)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Generation du sceau final
    seal = {
        "status": "INTEGRITY_VERIFIED",
        "audit_date": now_str,
        "total_proofs_count": len(files),
        "merkle_root": root_hash,
        "first_proof": os.path.basename(files[0]),
        "last_proof": os.path.basename(files[-1])
    }

    # Legacy compatibility helper only.
    #
    # Critical Cryptographic Seal V2 removed
    # all physical mutation authority from this helper.
    #
    # The terrain kernel still consumes ROOT HASH
    # from stdout every 60 seconds.
    #
    # This helper therefore computes and reports
    # the legacy root but MUST NOT write merkle_seal.json.
    print("\n--- LEGACY MERKLE AUDIT READ_ONLY ---")
    print(f"ROOT HASH : {root_hash}")
    print(f"AUDIT DATE: {now_str}")
    print("READ_ONLY: merkle_seal.json NOT modified.")

    return seal

if __name__ == "__main__":
    run_audit()
