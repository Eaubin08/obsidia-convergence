"""Generate audit manifests, a complete new-file diff and an isolated ZIP."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import zipfile


ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parents[1]
CANONICAL = pathlib.Path(r"C:\Users\User\obsidia-convergence-p1-build-repair")
ZIP_NATIVE = CANONICAL / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_NATIVE_OPERATIONAL_RECONSTRUCTION_20261214.zip"
ZIP_CODEX1_FINAL = CANONICAL / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_NATIVE_OPERATIONAL_RECONSTRUCTION_20261214_FINAL.zip"
ZIP_CODEX1_PATHWAYS = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_USER_PATHWAYS_OPERATIONAL_REVERSE_20261214.zip")
ZIP_CODEX1_MATH = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAW_EXTRACTION_CONVERGENCE_20261215.zip")
ZIP_CODEX1_STRUCTURAL = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_STRUCTURAL_LEARNING_AND_APPLICATION_CONVERGENCE_20261215.zip")
CODEX1_STRUCTURAL_SHA256 = "4d470bbe39c2ccadf67edcc0a6ae460b98081e1be5572376cb3cd4615db3456d"
ZIP_CODEX1_STRUCTURAL_LAW = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_AND_MATHEMATICAL_COMPOSITION_20261215.zip")
CODEX1_STRUCTURAL_LAW_SHA256 = "74ab61cf5de030d09647a997c76ef91144a5e2abdc6229cf462921cd6ddadb91"
ZIP_CODEX1_CONSTRAINTS = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_AND_NATIVE_CONVERGENCE_20261215.zip")
CODEX1_CONSTRAINTS_SHA256 = "d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920"
ZIP_CODEX1_RECURSIVE = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_RECURSIVE_REPRESENTATION_LEARNING_AND_MATHEMATICAL_CONVERGENCE_20261215.zip")
CODEX1_RECURSIVE_SHA256 = "d832576a0563ac71633a697a222fbe8a988a8fd19f8c011481a7b753a6568fa2"
ZIP_CODEX1_ACTIVE_GRAMMAR = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_AND_NATIVE_LAW_COMPOSITION_20261215.zip")
CODEX1_ACTIVE_GRAMMAR_SHA256 = "49cfa1dfa3b88998e9acda2feac212b4cd89a0eef62710a3ec6d84c6ab95d549"
ZIP_CODEX1_NATIVE_GRAMMAR = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
CODEX1_NATIVE_GRAMMAR_SHA256 = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
ZIP_REVERSE = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_STRUCTURAL_REVERSE_KX108_PRODUCT_CONVERGENCE_20261214.zip")
ZIP_UNIVERSAL = pathlib.Path(r"C:\Users\User\Downloads\P1_UNIVERSAL_TRANSLATOR_INDUSTRIAL_KX108_20261214.zip")
ZIP_C515_KX108 = pathlib.Path(r"C:\Users\User\Downloads\OBSIDIA_P1_C515001_C525000_OBSIDURE_NATIVE_CONTRACT.zip")
ZIP_C525_PRE = pathlib.Path(r"C:\Users\User\Downloads\OBSIDIA_P1_C525001_C535000_NATIVE_PRE_KX108_BRIDGE.zip")
ZIP_P0_ACTION = pathlib.Path(r"C:\Users\User\Downloads\KX108_P0_ACTION_BINDING_V1.zip")
MASSIVE_PREVIOUS_PACK = REPO / "P1_TRANSLATOR_CODEX2_MASSIVE_INDUSTRIAL_LAW_ACQUISITION_20261215.zip"
MASSIVE_PREVIOUS_PACK_SHA256 = "f3f75bc69b3fd72ba28b5967b4f9f88d438ff007a07759891677e27f290f19af"
GENERIC_PREVIOUS_PACK = REPO / "P1_TRANSLATOR_CODEX2_GENERIC_MATHEMATICAL_LAW_ACQUISITION_AND_TRANSFER_20261215.zip"
GENERIC_PREVIOUS_PACK_SHA256 = "6a463e66ce7392b6ccef98b17759cfcde4922b6c767d00ebeab3f80aa906af1c"
ACTIVE_PREVIOUS_PACK = REPO / "P1_TRANSLATOR_CODEX2_ACTIVE_INDUSTRIAL_KNOWLEDGE_AND_LAW_TRANSFER_20261215.zip"
ACTIVE_PREVIOUS_PACK_SHA256 = "accb2c0d00a4cd085ba0960d8836ec866595966e147119b70d6f124dfc586862"
CONV_1 = pathlib.Path(r"C:\Users\User\Downloads\conversation partie  1.txt")
CONV_2 = pathlib.Path(r"C:\Users\User\Downloads\conversation partie  2.txt")
PACK_NAME = "P1_TRANSLATOR_CODEX2_GENERIC_MATHEMATICAL_LAW_ACQUISITION_AND_PERSISTENT_LEARNING_20261216.zip"
LATEST_AUDITED_PACK = REPO / "P1_TRANSLATOR_CODEX2_ACTIVE_NATIVE_LAW_CAPITALIZATION_AND_MASSIVE_INDUSTRIAL_TRANSFER_20261216.zip"
LATEST_AUDITED_PACK_SHA256 = "c6ff18f33603589af86ad939edb7b81eebb55e581e53451a90df24c0b8bea457"
BASE_PACK = REPO / "P1_TRANSLATOR_CODEX2_AUTOMATIC_LAW_REUSE_AND_INDUSTRIAL_CONVERGENCE_20261215.zip"
BASE_PACK_SHA256 = "583b7adee47c4f1fe6e208e2afdd5814137d9da9ccc15de3823d77e9d7a8cb9c"
PREVIOUS_BASE_PACK = REPO / "P1_TRANSLATOR_CODEX2_SYMBOLIC_MATHEMATICAL_LAW_SYNTHESIS_CONVERGENCE_20261215.zip"
PREVIOUS_BASE_PACK_SHA256 = "49f38624982e78125b8e6dcfbc13691f85d79f1f2c0d3d5e945dbb83c5d23715"
OLDER_BASE_PACK = REPO / "P1_TRANSLATOR_CODEX2_MATHEMATICAL_LAW_EXTRACTION_CONVERGENCE_20261215.zip"
OLDER_BASE_PACK_SHA256 = "fe5d94949b766f14f728622bc8f17fc7c2af9164ec13da8c1ae8e150efa9e1a3"
EARLIER_BASE_PACK = REPO / "P1_TRANSLATOR_CODEX2_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215.zip"
EARLIER_BASE_PACK_SHA256 = "8f7a9a0cb5c827b21a5f112bffc9dd940f97db3376b5aa0fea5cb11b6fcd74a0"
PRIOR_CONTINUATION = REPO / "P1_TRANSLATOR_TINYGRAD_PROGRAM_TRANSFORMATION_REVERSE_KERNEL_CONVERGENCE_CONTINUATION_20261214.zip"
PRIOR_CONTINUATION_SHA256 = "ed79d512a49224fb6b462b7ec4e28d47d03bf3b44bb7951a7c239864f118c696"
CODEX1_FINAL_SHA256 = "8108207dfa3da5a36575a7eb9fdd3b42117a44e281f05676f7204db7feab2d2d"
CODEX1_PATHWAYS_SHA256 = "dc4ea03fba3c9c6da96c0b211fb4fd8fee79dd3b0c45761e4d28da4e8fe480b8"
CODEX1_FINAL_MEMBERS = [
    "assembly/g1_g2_runtime_v1/obsidia_ir_l2_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_trace_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_kx108_readonly_context_bridge_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_kernel_language_binding_candidate_v1.py",
    "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/evidence/reverse_os_interlanguage_canon_v1.json",
    "assembly/g1_g2_runtime_v1/tests/fixtures/p1_kx108_historical/context_packet_builder_v2.py",
    "assembly/g1_g2_runtime_v1/tests/fixtures/p1_kx108_historical/x108_context_boundary.py",
    "assembly/g1_g2_runtime_v1/tests/fixtures/p1_kx108_historical/CONTEXT_PACKET_TO_X108_READONLY_INGRESS_V1.md",
]
EXCLUDED_DIRS = {".venv", "__pycache__", "bin", "obj", "node_modules"}


def package_files(exclude: set[pathlib.Path] | None = None) -> list[pathlib.Path]:
    excluded = exclude or set()
    return [path for path in sorted(ROOT.rglob("*")) if path.is_file()
            and path not in excluded
            and not any(part in EXCLUDED_DIRS for part in path.relative_to(ROOT).parts)]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: pathlib.Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                    encoding="utf-8")


def historical_excerpt(source: pathlib.Path, ranges: list[tuple[int, int]], label: str) -> str:
    lines = source.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    result = [f"## {label}", f"Source: `{source}`", ""]
    for first, last in ranges:
        result += [f"### Lignes {first}–{last}", "", "```text"]
        result.extend(lines[first - 1:last])
        result += ["```", ""]
    return "\n".join(result)


def collect_reference_hashes() -> list[dict[str, str]]:
    results = []
    for path in sorted((ROOT / "references").rglob("*")):
        if path.is_file() and ".venv" not in path.parts:
            rel = path.relative_to(ROOT).as_posix()
            reference_key = path.relative_to(ROOT / "references").as_posix()
            # The references are grouped for inspection; resolve their exact
            # upstream paths explicitly so future readers can compare hashes.
            origins = {
                "kernel_language/ObsidiaKernelLanguageBoundaryV1_1.lean": CANONICAL / "assembly/g1_g2_runtime_v1/contracts/ObsidiaKernelLanguageBoundaryV1_1.lean",
                "kernel_language/P1_IR_KERNEL_LANGUAGE_HISTORICAL_BINDING_V1.lean": CANONICAL / "assembly/g1_g2_runtime_v1/contracts/P1_IR_KERNEL_LANGUAGE_HISTORICAL_BINDING_V1.lean",
                "kernel_language/P1_KERNEL_LANGUAGE_BINDING_CANDIDATE_V1.lean": CANONICAL / "assembly/g1_g2_runtime_v1/contracts/P1_KERNEL_LANGUAGE_BINDING_CANDIDATE_V1.lean",
                "kernel_language/obsidia_kernel_language_binding_candidate_v1.py": CANONICAL / "assembly/g1_g2_runtime_v1/obsidia_kernel_language_binding_candidate_v1.py",
                "ir_reverse/obsidia_ir_operation_graph_v1.py": CANONICAL / "assembly/g1_g2_runtime_v1/obsidia_ir_operation_graph_v1.py",
                "ir_reverse/OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1.schema.json": CANONICAL / "assembly/g1_g2_runtime_v1/contracts/OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1.schema.json",
                "ir_reverse/obsidia_ir_l2_v1.py": CANONICAL / "assembly/g1_g2_runtime_v1/obsidia_ir_l2_v1.py",
                "ir_reverse/obsidia_ir_trace_v1.py": CANONICAL / "assembly/g1_g2_runtime_v1/obsidia_ir_trace_v1.py",
            }
            source_data = path.read_bytes()
            record: dict[str, object] = {"pack_path": rel, "sha256": sha256(source_data)}
            if reference_key in origins:
                origin = origins[reference_key]
                origin_hash = file_hash(origin) if origin.is_file() else None
                record.update({"origin_path": str(origin), "origin_sha256": origin_hash,
                               "byte_identical_to_current_canonical_source": origin_hash == sha256(source_data)})
            else:
                archive_source = {
                    "reverse_os/README.md": (ZIP_NATIVE, "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/README.md"),
                    "reverse_os/reverse_os_interlanguage_canon_v1.json": (ZIP_NATIVE, "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/evidence/reverse_os_interlanguage_canon_v1.json"),
                    "reverse_os/EVIDENCE_MAP.json": (ZIP_NATIVE, "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/index/EVIDENCE_MAP.json"),
                    "reverse_os/MANIFEST_SHA256.json": (ZIP_NATIVE, "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/MANIFEST_SHA256.json"),
                    "os3/os_trad_ir_reverse.py": (ZIP_UNIVERSAL, "P1_UNIVERSAL_TRANSLATOR_INDUSTRIAL_KX108_20261214/references/os3/os_trad_ir_reverse.py"),
                }
                if reference_key in archive_source:
                    archive_path, member = archive_source[reference_key]
                    with zipfile.ZipFile(archive_path) as archive:
                        archive_hash = sha256(archive.read(member))
                    record.update({"origin_archive": str(archive_path), "origin_member": member,
                                   "origin_sha256": archive_hash,
                                   "byte_identical_to_archive_member": archive_hash == sha256(source_data)})
                else:
                    continue
            results.append(record)  # type: ignore[arg-type]
    return results


def archive_info(path: pathlib.Path) -> dict[str, object]:
    if not path.is_file():
        return {"path": str(path), "availability": "MISSING"}
    with zipfile.ZipFile(path, "r") as archive:
        names = archive.namelist()
    return {"path": str(path), "sha256": file_hash(path), "entry_count": len(names)}


def main() -> None:
    extract_dir = ROOT / "references" / "historical_extracts"
    extract_dir.mkdir(parents=True, exist_ok=True)
    extracts = []
    if CONV_1.is_file():
        data = historical_excerpt(CONV_1, [(35660, 35690), (36290, 36310)], "Conversation partie 1 — Tinygrad compute")
        p = extract_dir / "tinygrad_conversation_part1_excerpt.md"
        p.write_text(data, encoding="utf-8")
        extracts.append({"path": str(p.relative_to(ROOT)), "origin": str(CONV_1),
                         "ranges": [[35660, 35690], [36290, 36310]], "sha256": file_hash(p)})
    if CONV_2.is_file():
        data = historical_excerpt(CONV_2, [(1814, 1985), (2430, 2500)], "Conversation partie 2 — Tinygrad adjacency")
        p = extract_dir / "tinygrad_conversation_part2_excerpt.md"
        p.write_text(data, encoding="utf-8")
        extracts.append({"path": str(p.relative_to(ROOT)), "origin": str(CONV_2),
                         "ranges": [[1814, 1985], [2430, 2500]], "sha256": file_hash(p)})

    canonical_status = subprocess.run(
        ["git", "-C", str(CANONICAL), "status", "--porcelain=v1"],
        text=True, capture_output=True, check=True).stdout.splitlines()
    canonical_head = subprocess.run(
        ["git", "-C", str(CANONICAL), "rev-parse", "HEAD"],
        text=True, capture_output=True, check=True).stdout.strip()
    relevant = [line for line in canonical_status if "TRANSLATOR" in line.upper()
                or "obsidia_ir_" in line.lower() or "kernel_language" in line.lower()]
    worktree_head = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "HEAD"],
        text=True, capture_output=True, check=True).stdout.strip()
    worktree_branch = subprocess.run(
        ["git", "-C", str(REPO), "branch", "--show-current"],
        text=True, capture_output=True, check=True).stdout.strip() or "DETACHED"

    native = archive_info(ZIP_NATIVE)
    if native.get("sha256") != "036bd8f7ceaa750cd4e6d9017d9c78db2ba3cda4f56848fc98c8956b1fcc120a":
        raise SystemExit("Native reference ZIP hash does not match the founder-supplied digest")
    codex1_final = archive_info(ZIP_CODEX1_FINAL)
    if codex1_final.get("sha256") != CODEX1_FINAL_SHA256:
        raise SystemExit("Final Codex 1 ZIP hash does not match the independently supplied digest")
    codex1_pathways = archive_info(ZIP_CODEX1_PATHWAYS)
    if codex1_pathways.get("sha256") != CODEX1_PATHWAYS_SHA256:
        raise SystemExit("User-pathways Codex 1 ZIP hash does not match the supplied digest")
    codex1_math = archive_info(ZIP_CODEX1_MATH)
    if codex1_math.get("sha256") != "b0dde24cb36276e8da7519d606e3cc5c53daa17cefc68465a35887560497c34f":
        raise SystemExit("Codex 1 mathematical formation-law ZIP does not match the supplied digest")
    codex1_structural = archive_info(ZIP_CODEX1_STRUCTURAL)
    if codex1_structural.get("sha256") != CODEX1_STRUCTURAL_SHA256:
        raise SystemExit("Codex 1 structural-learning reference ZIP does not match its supplied digest")
    codex1_structural_law = archive_info(ZIP_CODEX1_STRUCTURAL_LAW)
    if codex1_structural_law.get("sha256") != CODEX1_STRUCTURAL_LAW_SHA256:
        raise SystemExit("Codex 1 structural-law ZIP does not match its supplied digest")
    with zipfile.ZipFile(ZIP_CODEX1_STRUCTURAL_LAW, "r") as archive:
        if archive.testzip() is not None:
            raise SystemExit("Codex 1 structural-law ZIP CRC failure")
        manifest_rows = [line for line in archive.read("campaign/MANIFEST.sha256").decode("utf-8-sig").splitlines() if line.strip()]
        for line in manifest_rows:
            digest, member = line.split(None, 1)
            member = member.strip().lstrip("* ")
            if hashlib.sha256(archive.read(member)).hexdigest() != digest:
                raise SystemExit("Codex 1 structural-law internal manifest mismatch: " + member)
    codex1_structural_law["manifest_entries_verified"] = len(manifest_rows)
    codex1_structural_law["read_only"] = True
    if len(manifest_rows) != 77:
        raise SystemExit("Codex 1 structural-law manifest entry count changed")
    structural_law_copy = ROOT / "references/codex1_structural_law_20261215/original_pack.zip"
    structural_law_copy.parent.mkdir(parents=True, exist_ok=True)
    if structural_law_copy.exists():
        if file_hash(structural_law_copy) != CODEX1_STRUCTURAL_LAW_SHA256:
            raise SystemExit("Refusing to overwrite a divergent Codex 1 structural-law copy")
    else:
        shutil.copy2(ZIP_CODEX1_STRUCTURAL_LAW, structural_law_copy)
    codex1_structural_law["packed_copy"] = structural_law_copy.relative_to(ROOT).as_posix()
    codex1_constraints = archive_info(ZIP_CODEX1_CONSTRAINTS)
    if codex1_constraints.get("sha256") != CODEX1_CONSTRAINTS_SHA256:
        raise SystemExit("Codex 1 mathematical-constraint ZIP does not match its supplied digest")
    codex1_recursive = archive_info(ZIP_CODEX1_RECURSIVE)
    if codex1_recursive.get("sha256") != CODEX1_RECURSIVE_SHA256:
        raise SystemExit("Codex 1 recursive-representation ZIP does not match its supplied digest")
    codex1_active_grammar = archive_info(ZIP_CODEX1_ACTIVE_GRAMMAR)
    if codex1_active_grammar.get("sha256") != CODEX1_ACTIVE_GRAMMAR_SHA256:
        raise SystemExit("Codex 1 active-grammar ZIP does not match its supplied digest")
    codex1_native_grammar = archive_info(ZIP_CODEX1_NATIVE_GRAMMAR)
    if codex1_native_grammar.get("sha256") != CODEX1_NATIVE_GRAMMAR_SHA256:
        raise SystemExit("Codex 1 native-grammar ZIP does not match its supplied digest")
    active_previous_pack = archive_info(ACTIVE_PREVIOUS_PACK)
    if active_previous_pack.get("sha256") != ACTIVE_PREVIOUS_PACK_SHA256:
        raise SystemExit("Immediately preceding active-law Codex 2 pack changed from its supplied digest")
    massive_previous_pack = archive_info(MASSIVE_PREVIOUS_PACK)
    if massive_previous_pack.get("sha256") != MASSIVE_PREVIOUS_PACK_SHA256:
        raise SystemExit("Immediately preceding Codex 2 audited pack changed from the supplied digest")
    generic_previous_pack = archive_info(GENERIC_PREVIOUS_PACK)
    if generic_previous_pack.get("sha256") != GENERIC_PREVIOUS_PACK_SHA256:
        raise SystemExit("Latest audited Codex 2 pack changed from the supplied digest")
    c515_kx108 = archive_info(ZIP_C515_KX108)
    if c515_kx108.get("sha256") != "5e93b961ae602b3480803b08a34b1a2dddec55f1b58096aff175d4d2eecba0ba":
        raise SystemExit("C515 KX108 ABI archive changed from the inspected source")
    c525_pre = archive_info(ZIP_C525_PRE)
    if c525_pre.get("sha256") != "4f90fb907402413027517ffddba3b9264c8379029a7215ca16a5058ce760ef1b":
        raise SystemExit("C525 PRE archive changed from the inspected source")
    p0_action = archive_info(ZIP_P0_ACTION)
    if p0_action.get("sha256") != "0c06baa50e5efaf6687b69426145756098c4f18d5a550edcb2f73397966361f1":
        raise SystemExit("P0 action-binding archive changed from the inspected source")
    base_pack = archive_info(BASE_PACK)
    if base_pack.get("sha256") != BASE_PACK_SHA256:
        raise SystemExit("The latest audited Codex 2 ZIP is missing or no longer matches its digest")
    latest_audited_pack = archive_info(LATEST_AUDITED_PACK)
    if latest_audited_pack.get("sha256") != LATEST_AUDITED_PACK_SHA256:
        raise SystemExit("The immediately preceding audited Codex 2 ZIP is missing or changed")
    previous_base_pack = archive_info(PREVIOUS_BASE_PACK)
    if previous_base_pack.get("sha256") != PREVIOUS_BASE_PACK_SHA256:
        raise SystemExit("The immediate predecessor Codex 2 ZIP is missing or no longer matches its digest")
    older_base_pack = archive_info(OLDER_BASE_PACK)
    if older_base_pack.get("sha256") != OLDER_BASE_PACK_SHA256:
        raise SystemExit("The earlier audited Codex 2 ZIP is missing or no longer matches its digest")
    earlier_base_pack = archive_info(EARLIER_BASE_PACK)
    if earlier_base_pack.get("sha256") != EARLIER_BASE_PACK_SHA256:
        raise SystemExit("The earlier binary-representation Codex 2 ZIP is missing or no longer matches its digest")
    prior_continuation = archive_info(PRIOR_CONTINUATION)
    if prior_continuation.get("sha256") != PRIOR_CONTINUATION_SHA256:
        raise SystemExit("The audited 2026-12-14 continuation ZIP is missing or no longer matches its digest")
    codex1_members = []
    with zipfile.ZipFile(ZIP_CODEX1_FINAL, "r") as archive:
        for member in CODEX1_FINAL_MEMBERS:
            local = ROOT / "references" / "codex1_final" / pathlib.PurePosixPath(member)
            if not local.is_file() or file_hash(local) != sha256(archive.read(member)):
                raise SystemExit(f"Codex 1 extracted reference does not match its ZIP member: {member}")
            codex1_members.append({"archive_member": member,
                                   "pack_path": local.relative_to(ROOT).as_posix(),
                                   "sha256": file_hash(local), "byte_identical": True})
    pathways_source = ROOT / "references/codex1_user_pathways/assembly/g1_g2_runtime_v1/obsidia_ir_trace_v1.py"
    with zipfile.ZipFile(ZIP_CODEX1_PATHWAYS, "r") as archive:
        pathways_member = "assembly/g1_g2_runtime_v1/obsidia_ir_trace_v1.py"
        if not pathways_source.is_file() or file_hash(pathways_source) != sha256(archive.read(pathways_member)):
            raise SystemExit("Codex 1 user-pathways trace source changed from its audited archive")
        codex1_members.append({"archive_member": pathways_member,
                               "pack_path": pathways_source.relative_to(ROOT).as_posix(),
                               "sha256": file_hash(pathways_source), "byte_identical": True})
    reference_snapshots = collect_reference_hashes()
    pack_comparison = []
    delta_dir = ROOT / "references" / "current_vs_native_pack"
    delta_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_NATIVE, "r") as archive:
        native_names = set(archive.namelist())
        for item in reference_snapshots:
            if "origin_path" not in item:
                continue
            origin = pathlib.Path(item["origin_path"])
            try:
                native_member = origin.relative_to(CANONICAL).as_posix()
            except ValueError:
                continue
            if native_member not in native_names:
                pack_comparison.append({"current_source": item["pack_path"],
                                        "native_pack_member": native_member,
                                        "status": "NOT_PRESENT_IN_NATIVE_PACK",
                                        "current_sha256": item["sha256"]})
                continue
            baseline = archive.read(native_member)
            baseline_hash = sha256(baseline)
            status = "BYTE_IDENTICAL" if baseline_hash == item["sha256"] else "DIVERGED_FROM_NATIVE_PACK"
            record = {"current_source": item["pack_path"], "native_pack_member": native_member,
                      "status": status, "current_sha256": item["sha256"],
                      "native_pack_sha256": baseline_hash}
            if status == "DIVERGED_FROM_NATIVE_PACK":
                try:
                    before = baseline.decode("utf-8").splitlines(keepends=True)
                    after = pathlib.Path(item["origin_path"]).read_text(encoding="utf-8").splitlines(keepends=True)
                    patch = "".join(difflib.unified_diff(before, after,
                        fromfile=f"native-pack/{native_member}", tofile=f"current-canonical/{native_member}"))
                    delta_path = delta_dir / (pathlib.Path(native_member).name + ".diff")
                    delta_path.write_text(patch, encoding="utf-8")
                    record["diff_path"] = str(delta_path.relative_to(ROOT).as_posix())
                except UnicodeDecodeError:
                    record["text_diff"] = "NOT_GENERATED_BINARY_REFERENCE"
            pack_comparison.append(record)

    comparison_md = ["# Écarts entre le pack natif et le WIP Codex 1", "",
                     "Comparaison exacte des snapshots IR/Kernel Language relus dans le dépôt canonique avec les membres homonymes du ZIP natif SHA256 `036bd8f7…`. Codex 2 n'a pas appliqué ces changements.", "",
                     "| Snapshot actuel | Membre du pack natif | Résultat | SHA256 actuelle | SHA256 pack |", "|---|---|---|---|---|---|"]
    for item in pack_comparison:
        comparison_md.append("| `{}` | `{}` | `{}` | `{}` | `{}` |".format(
            item["current_source"], item["native_pack_member"], item["status"],
            item.get("current_sha256", ""), item.get("native_pack_sha256", "")))
    (ROOT / "DELTA_FROM_NATIVE_PACK.md").write_text("\n".join(comparison_md) + "\n", encoding="utf-8")

    source_manifest = {
        "schema": "OBSIDIA_CODEX2_SOURCE_MANIFEST_V1",
        "generated_from": str(ROOT),
        "reference_archives": [native, codex1_final, base_pack, previous_base_pack, older_base_pack, earlier_base_pack, prior_continuation,
                               archive_info(ZIP_REVERSE), archive_info(ZIP_UNIVERSAL), codex1_pathways, codex1_math,
                               c515_kx108, c525_pre, p0_action, codex1_structural, codex1_constraints, massive_previous_pack,
                               generic_previous_pack, active_previous_pack, codex1_recursive, codex1_active_grammar,
                               latest_audited_pack, codex1_native_grammar, codex1_structural_law],
        "latest_audited_codex2_pack": latest_audited_pack,
        "historical_codex2_pack_chain_anchor": latest_audited_pack,
        "latest_codex1_structural_learning_reference": codex1_structural,
        "latest_codex1_structural_law_reference": codex1_structural_law,
        "latest_codex1_mathematical_constraint_reference": codex1_constraints,
        "latest_codex1_recursive_representation_reference": codex1_recursive,
        "latest_codex1_active_grammar_reference": codex1_active_grammar,
        "latest_codex1_native_grammar_reference": codex1_native_grammar,
        "codex1_final_reference_members": codex1_members,
        "historical_extracts": extracts,
        "canonical_observation": {
            "path": str(CANONICAL), "branch_expected": "repair/p1-governed-build-convergence",
            "head": canonical_head,
            "dirty_entry_count": len(canonical_status),
            "translator_ir_related_status_entries": relevant,
            "read_only": True,
        },
        "isolated_worktree": {"path": str(REPO), "head": worktree_head,
                               "branch": worktree_branch},
        "reference_snapshots": reference_snapshots,
        "native_pack_comparison": pack_comparison,
        "dependency_artifacts": [{
            "path": "references/dependencies/tinygrad-0.14.0-py3-none-any.whl",
            "sha256": file_hash(ROOT / "references/dependencies/tinygrad-0.14.0-py3-none-any.whl"),
            "size_bytes": (ROOT / "references/dependencies/tinygrad-0.14.0-py3-none-any.whl").stat().st_size,
            "release": "tinygrad 0.14.0",
            "license": "MIT",
            "source": "PyPI artifact",
        }] + [{"path": p.relative_to(ROOT).as_posix(), "sha256": file_hash(p),
               "size_bytes": p.stat().st_size, "license":
               "MIT (Tree-sitter core; grammar licenses are separately enumerated)" if "tree_sitter" in p.name else
               "Apache-2.0 (TypeScript 6.0.2)" if p.suffix == ".tgz" else "see package metadata",
               "source": "local pinned dependency artifact"}
              for p in sorted((ROOT / "references/dependencies").glob("*")) if p.is_file()],
        "technology_sources": [
            {"url": "https://docs.tinygrad.org/developer/uop/", "status": "DOCUMENTED", "checked": "2026-12-14"},
            {"url": "https://github.com/tinygrad/tinygrad/blob/master/docs/developer/developer.md", "status": "DOCUMENTED", "checked": "2026-12-14"},
            {"url": "https://github.com/tinygrad/tinygrad/blob/master/tinygrad/uop/ops.py", "status": "DOCUMENTED", "checked": "2026-12-14"},
            {"url": "https://rustc-dev-guide.rust-lang.org/mir/index.html", "status": "DOCUMENTED", "checked": "2026-12-14"},
            {"url": "https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Features/Decompiler/src/main/java/ghidra/app/decompiler/DecompInterface.java", "status": "DOCUMENTED", "checked": "2026-12-14"},
        ],
        "qualification_boundary": "This continuation preserves the preceding audited Codex 2 pack and adds generic recursive typed-expression acquisition over all 37 extracted closed pairs, multivariate Int normalization, finite Bool callback proofs, bounded BitVec checks, 23 Lean 4.36 obligations, and 22 MLIR 18.1.3 verified source/result module pairs. These remain model and structural results, not behavioral equivalence or new end-to-end law transfers. A two-process Codex 1 formation replay produced zero eligible persistent native refusal constraints; prior 16 local exclusions were requalified and retired. No generated program or GPU kernel is executed, no canonical adoption occurs, Codex 1 worktree remains untouched, and KX108 mother remains intact.",
        "ir_grammar_model": "obsidia_codex2/ir_grammar_model.py",
        "ir_formal_model": "references/formal/IR_STRUCTURED_GRAMMAR_MODEL_V2.lean",
        "lean_qualification_evidence": "reports/lean_ir_formal_qualification_20261215.txt",
        "ir_sufficiency_report": "IR_SUFFICIENCY_RESEARCH_REPORT.md",
        "historical_kernel_discovery_report": "reports/kernel_language_discovery_20261215.json",
        "kernel_native_contract_index": "matrices/kernel_native_contracts_20261215.json",
        "tinygrad_renderer_matrix": "matrices/tinygrad_renderers_20261215.json",
    }
    write_json(ROOT / "SOURCE_MANIFEST.json", source_manifest)

    # This worktree begins at the known old base. All Codex 2 changes live in
    # this isolated candidate directory; present them as an explicit add-file
    # diff that can be reviewed or applied selectively at reunification.
    diff_lines = []
    excluded = {ROOT / "DIFF_CODEX2.patch", ROOT / "MANIFEST_SHA256.json"}
    files = package_files(excluded)
    for path in files:
        rel = path.relative_to(REPO).as_posix()
        if path.suffix in {".whl", ".tgz"}:
            diff_lines.append(f"Binary file added (see checksum manifest): {rel} SHA256={file_hash(path)}\n")
            continue
        content = path.read_text(encoding="utf-8", errors="replace")
        diff_lines.extend(difflib.unified_diff(
            [], content.splitlines(keepends=True), fromfile="/dev/null", tofile=rel,
            lineterm="\n"))
    (ROOT / "DIFF_CODEX2.patch").write_text("".join(diff_lines), encoding="utf-8")

    files = package_files({ROOT / "MANIFEST_SHA256.json"})
    manifest = {
        "schema": "OBSIDIA_CODEX2_SHA256_MANIFEST_V1",
        "files": {p.relative_to(ROOT).as_posix(): file_hash(p) for p in files},
    }
    write_json(ROOT / "MANIFEST_SHA256.json", manifest)

    pack_path = REPO / PACK_NAME
    sidecar_path = REPO / f"{PACK_NAME}.sha256"
    if pack_path.exists():
        expected = f"{file_hash(pack_path)}  {PACK_NAME}"
        if not sidecar_path.is_file() or sidecar_path.read_text(encoding="ascii").strip() != expected:
            raise SystemExit(f"Refusing to replace an archive not verified as this Codex 2 build: {pack_path}")
    temp_pack_path = REPO / f"{PACK_NAME}.codex2-tmp"
    if temp_pack_path.exists():
        raise SystemExit(f"Refusing to overwrite an existing temporary pack: {temp_pack_path}")
    files = package_files()
    with zipfile.ZipFile(temp_pack_path, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=1) as archive:
        for path in files:
            archive.write(path, pathlib.PurePosixPath("codex2_tinygrad_reverse") /
                          pathlib.PurePosixPath(path.relative_to(ROOT).as_posix()),
                          compress_type=zipfile.ZIP_STORED if path.suffix.lower() == ".zip" else zipfile.ZIP_DEFLATED)
    os.replace(temp_pack_path, pack_path)
    (REPO / f"{PACK_NAME}.sha256").write_text(
        f"{file_hash(pack_path)}  {PACK_NAME}\n", encoding="ascii")
    downloads = pathlib.Path(r"C:\Users\User\Downloads")
    downloads_pack = downloads / PACK_NAME
    downloads_sidecar = downloads / f"{PACK_NAME}.sha256"
    if downloads_pack.exists():
        existing_hash = file_hash(downloads_pack)
        if not downloads_sidecar.is_file() or downloads_sidecar.read_text(encoding="ascii").split()[0] != existing_hash:
            raise SystemExit(f"Refusing to overwrite an unverified Downloads archive: {downloads_pack}")
    shutil.copy2(pack_path, downloads_pack)
    downloads_sidecar.write_text(f"{file_hash(downloads_pack)}  {PACK_NAME}\n", encoding="ascii")
    print(f"Pack: {pack_path}")
    print(f"SHA256: {file_hash(pack_path)}")
    print(f"Entries: {len(files)}")
    print(f"Downloads copy: {downloads_pack}")


if __name__ == "__main__":
    main()
