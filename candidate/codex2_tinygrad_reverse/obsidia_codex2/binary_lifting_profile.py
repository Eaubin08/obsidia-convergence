"""Controlled ELF object inspection using installed Clang/LLVM/Binutils tools."""
from __future__ import annotations

import hashlib
import pathlib
import re
import subprocess
from typing import Any


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _wsl(*args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["wsl.exe", "--exec", *args], capture_output=True, text=True,
                          timeout=timeout, check=False)


def _wsl_path(path: pathlib.Path) -> str:
    posix = path.as_posix()
    if len(posix) < 3 or posix[1:3] != ":/": raise ValueError("WINDOWS_DRIVE_PATH_REQUIRED")
    return f"/mnt/{posix[0].lower()}{posix[2:]}"


def build_controlled_elf_profile(root: pathlib.Path) -> dict[str, Any]:
    fixture = root / "fixtures" / "binary_lifting_controlled.c"
    out = root / "artifacts" / "binary_lifting" / "elf_x86_64"
    out.mkdir(parents=True, exist_ok=True)
    source = out / "controlled.c"
    source.write_bytes(fixture.read_bytes())
    obj = out / "controlled.o"
    llvm_ir = out / "controlled.ll"
    disassembly = out / "llvm_objdump.txt"
    readelf = out / "readelf.txt"
    commands = []

    def run(stage: str, *argv: str) -> subprocess.CompletedProcess[str]:
        result = _wsl(*argv)
        commands.append({"stage": stage, "argv": list(argv), "exit_code": result.returncode,
                         "stdout_sha256": _sha(result.stdout.encode()), "stderr": result.stderr[-1000:]})
        if result.returncode != 0: raise RuntimeError(f"ELF_PROFILE_{stage.upper()}_FAILED:{result.stderr[-600:]}")
        return result

    source_wsl, obj_wsl, ll_wsl = map(_wsl_path, (source, obj, llvm_ir))
    run("clang_emit_llvm", "/usr/bin/clang-18", "-target", "x86_64-pc-linux-gnu", "-O1", "-S", "-emit-llvm",
        source_wsl, "-o", ll_wsl)
    run("clang_compile_object", "/usr/bin/clang-18", "-target", "x86_64-pc-linux-gnu", "-O1", "-fno-stack-protector",
        "-fno-asynchronous-unwind-tables", "-c", source_wsl, "-o", obj_wsl)
    dis = run("llvm_objdump", "/usr/bin/llvm-objdump-18", "-d", "-r", "--triple=x86_64-pc-linux-gnu", obj_wsl)
    disassembly.write_text(dis.stdout, encoding="utf-8")
    elf = run("readelf", "/usr/bin/readelf", "-h", "-S", "-s", "-r", "-W", obj_wsl)
    readelf.write_text(elf.stdout, encoding="utf-8")
    commands_path = out / "commands.json"
    import json
    commands_path.write_text(json.dumps(commands, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    object_bytes = obj.read_bytes()
    if object_bytes[:4] != b"\x7fELF": raise RuntimeError("ELF_MAGIC_MISMATCH")
    function_names = ["add_i32", "sub_i32", "mul_i32"]
    function_rows = []
    for name in function_names:
        match = re.search(r"(?m)^\s*[0-9a-f]+ <" + re.escape(name) + r">:\s*$", dis.stdout)
        if not match: raise RuntimeError("ELF_FUNCTION_DISASSEMBLY_MISSING:" + name)
        next_header = re.search(r"(?m)^\s*[0-9a-f]+ <[^>]+>:\s*$", dis.stdout[match.end():])
        end = match.end() + next_header.start() if next_header else len(dis.stdout)
        block = dis.stdout[match.start():end]
        instruction_rows = []
        for line in block.splitlines()[1:]:
            parsed = re.match(r"^\s*([0-9a-f]+):\s*((?:[0-9a-f]{2}\s+)+)\s*([^\s]+)(?:\s+(.*?))?\s*$", line, re.I)
            if parsed:
                instruction_rows.append({"address": parsed.group(1), "bytes": parsed.group(2).split(),
                                         "mnemonic": parsed.group(3), "operands": parsed.group(4) or ""})
        function_rows.append({"function": name, "instruction_count": len(instruction_rows),
                              "instructions": instruction_rows,
                              "native_semantics": "UNLIFTED; bytes/mnemonic/operands extracted only",
                              "source_to_machine_equivalence_proved": False})
    artifacts = []
    for path in (source, llvm_ir, obj, disassembly, readelf, commands_path):
        artifacts.append({"path": path.relative_to(root).as_posix(), "size_bytes": path.stat().st_size,
                          "sha256": _sha(path.read_bytes())})
    return {"schema": "OBSIDIA_CONTROLLED_ELF_DISASSEMBLY_PROFILE_V1",
        "status": "ELF_OBJECT_DISASSEMBLY_AND_METADATA_EXTRACTED_NO_SEMANTIC_LIFT",
        "architecture": "x86_64-pc-linux-gnu", "object_kind": "ELF relocatable object",
        "elf_class_byte": object_bytes[4], "elf_data_byte": object_bytes[5], "elf_sha256": _sha(object_bytes),
        "functions": function_rows, "llvm_ir_sha256": _sha(llvm_ir.read_bytes()),
        "readelf_metadata_sha256": _sha(readelf.read_bytes()), "artifacts": artifacts,
        "commands": commands, "binary_executed": False,
        "qualification": "controlled source compiled to ELF object; LLVM objdump and readelf structures recovered; no Ghidra/P-code lifter used"}
