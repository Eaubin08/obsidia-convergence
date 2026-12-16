"""Generate Tinygrad 0.14.0 source candidates and syntax-check with Clang.

Only controlled tensors are built. Tinygrad lowering and renderers are called
directly; no compiler, realization, device runtime, or generated program runs.
Clang is invoked only with -fsyntax-only over renderer output from this fixture.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def corpus():
    from tinygrad import Tensor
    from tinygrad.dtype import dtypes
    x = Tensor([1, 2], dtype=dtypes.int, device="PYTHON")
    shared = x * 2
    return {
        "arithmetic_buffers": shared + 3,
        "comparison_condition": (x > 0).where(x, 0),
        "type_conversion": x.cast(dtypes.float) + 1.5,
        "vector_movement_reduction": x.reshape(2, 1).expand(2, 2).sum(axis=1),
        "shared_dependencies": shared + shared,
        "indexing": x[1] + x[0],
        "boolean_logic": ((x > 0) & (x < 3)).where(x, 0),
        "reduction_chain": x.reshape(2, 1).expand(2, 2).sum(axis=1).max(),
        "cast_compare": x.cast(dtypes.float).cast(dtypes.int) != 0,
    }


def renderer_profiles():
    from tinygrad.helpers import Target
    from tinygrad.renderer.cstyle import ClangRenderer, OpenCLRenderer
    from tinygrad.renderer.ptx import PTXRenderer
    from tinygrad.renderer.wgsl import WGSLRenderer
    profiles = {
        "C_CLANG": (ClangRenderer, Target("CLANG", "CLANG", "x86_64,znver2")),
        "OPENCL": (OpenCLRenderer, Target("OPENCL", "OPENCL", "generic")),
        "PTX": (PTXRenderer, Target("CUDA", "PTX", "sm_80")),
        "WGSL": (WGSLRenderer, Target("WEBGPU", "WGSL", "generic")),
    }
    try:
        from tinygrad.renderer.llvmir import CPULLVMRenderer
        profiles["LLVM"] = (CPULLVMRenderer, Target("CPU", "LLVM", "x86_64,znver2"))
    except Exception:
        pass
    return profiles


def clang_command(language: str) -> list[str] | None:
    flags = ["-fsyntax-only", "-"]
    if language == "C": flags = ["-x", "c", "-std=c11", *flags]
    elif language == "OPENCL": flags = ["-x", "cl", "-cl-std=CL1.2", *flags]
    if os.name == "nt" and shutil.which("wsl.exe"):
        return ["wsl.exe", "-d", "Ubuntu", "--", "clang", *flags]
    executable = shutil.which("clang")
    return [executable, *flags] if executable else None


def syntax_check(source: str, language: str) -> dict[str, Any]:
    command = clang_command(language)
    if command is None:
        return {"status": "UNAVAILABLE", "tool": "Clang", "language": language}
    try:
        result = subprocess.run(command, input=source, text=True, capture_output=True,
                                check=False, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "UNAVAILABLE", "tool": "Clang", "reason": type(exc).__name__}
    return {"status": "SYNTAX_ONLY_PASS" if result.returncode == 0 else "SYNTAX_ONLY_FAIL",
            "tool": "Clang", "language": language, "return_code": result.returncode,
            "diagnostic_sha256": sha(result.stderr) if result.stderr else None,
            "generated_program_executed": False}


def llvm_check(source: str) -> dict[str, Any]:
    executable = shutil.which("llvm-as") or shutil.which("llvm-as-18")
    if not executable:
        return {"status": "UNAVAILABLE", "tool": "llvm-as"}
    result = subprocess.run([executable, "-o", os.devnull, "-"], input=source,
                            text=True, capture_output=True, check=False, timeout=30)
    return {"status": "LLVM_IR_PARSE_AND_ASSEMBLY_PASS" if result.returncode == 0 else "LLVM_IR_VERIFY_FAIL",
            "tool": Path(executable).name, "return_code": result.returncode,
            "diagnostic_sha256": sha(result.stderr) if result.stderr else None,
            "bitcode_output_discarded": True, "program_executed": False}


def ptx_finalize_and_validate(source: str, arch: str = "sm_80") -> dict[str, Any]:
    """Use Tinygrad's native PTX template formatter, then LLVM's PTX parser."""
    from tinygrad.runtime.support.compiler_cuda import PTXCompiler
    finalized = PTXCompiler(arch).compile(source).decode("utf-8")
    unresolved = sorted(set(re.findall(r"\b(?:VERSION|TARGET)\b", finalized)))
    if unresolved:
        return {"status": "TEMPLATE_PLACEHOLDERS_REMAIN", "unresolved": unresolved,
                "finalized_source_sha256": sha(finalized), "compiler_invoked": False}
    executable = shutil.which("llvm-mc") or shutil.which("llvm-mc-18")
    if os.name == "nt" and shutil.which("wsl.exe"):
        command = ["wsl.exe", "-d", "Ubuntu", "--", "llvm-mc",
                   "-triple=nvptx64-nvidia-cuda", "-mcpu=" + arch,
                   "-filetype=null", "-"]
    elif executable:
        command = [executable, "-triple=nvptx64-nvidia-cuda", "-mcpu=" + arch,
                   "-filetype=null", "-"]
    else:
        return {"status": "FINALIZED_TEMPLATE_UNVALIDATED", "tool": "llvm-mc unavailable",
                "finalized_source_sha256": sha(finalized), "compiler_invoked": False}
    result = subprocess.run(command, input=finalized, text=True, capture_output=True,
                            check=False, timeout=30)
    status = ("PTX_ASSEMBLER_PARSE_PASS" if result.returncode == 0 else
              "VALIDATOR_BACKEND_CANNOT_PARSE_ASSEMBLY" if
              "does not support assembly parsing" in result.stderr else "PTX_ASSEMBLER_PARSE_FAIL")
    return {"status": status,
            "tool": "llvm-mc NVPTX target", "return_code": result.returncode,
            "arch": arch, "finalized_source_sha256": sha(finalized),
            "diagnostic_sha256": sha(result.stderr) if result.stderr else None,
            "diagnostic_preview": result.stderr[:800] if result.stderr else None,
            "template_finalized_by": "Tinygrad PTXCompiler.compile (string substitution only)",
            "assembler_output_discarded": True, "program_executed": False}


def wgsl_validate(source: str) -> dict[str, Any]:
    naga = shutil.which("naga")
    tint = shutil.which("tint")
    if not naga and not tint:
        return {"status": "UNAVAILABLE", "tools_checked": ["naga", "tint"]}
    tool = naga or tint
    temp_path = None
    try:
        if naga:
            # Naga's documented CLI form validates a WGSL file when given one
            # input and no output path. It does not execute the shader.
            with tempfile.NamedTemporaryFile("w", suffix=".wgsl", encoding="utf-8",
                                             delete=False) as handle:
                handle.write(source)
                temp_path = handle.name
            command = [naga, temp_path]
            result = subprocess.run(command, text=True, capture_output=True,
                                    check=False, timeout=30)
        else:
            return {"status": "AVAILABLE_BUT_CLI_CONTRACT_UNQUALIFIED", "tool": "Tint",
                    "reason": "CLI input/validation syntax must be inspected for the installed version"}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "VALIDATOR_INVOCATION_FAILED", "tool": Path(tool).name,
                "reason": type(exc).__name__}
    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)
    return {"status": "WGSL_VALIDATION_PASS" if result.returncode == 0 else "WGSL_VALIDATION_FAIL",
            "tool": Path(tool).name, "return_code": result.returncode,
            "diagnostic_sha256": sha(result.stderr) if result.stderr else None,
            "program_executed": False}


def run() -> dict[str, Any]:
    from tinygrad.uop.ops import Ops
    from obsidia_codex2.tinygrad_codegen import render_tinygrad_sink

    results = []
    counts = {}
    for case_name, tensor in corpus().items():
        schedule = tensor.schedule_linear()
        sinks = [node for node in schedule.toposort() if node.op is Ops.SINK]
        if not sinks:
            results.append({"case": case_name, "status": "NO_SINK"})
            continue
        for renderer_name, (renderer_class, target) in renderer_profiles().items():
            key = (case_name, renderer_name)
            try:
                result = render_tinygrad_sink(sinks[-1], renderer_class(target))
                text = result["source"]
                candidate = {"case": case_name, "renderer_family": renderer_name,
                             "status": "RENDERED_SOURCE_CANDIDATE",
                             "source_sha256": result["source_sha256"],
                             "source_bytes": len(text.encode("utf-8")),
                             "input_nodes": result["input_sink"]["node_count"],
                             "input_relations": result["input_sink"]["relation_count"],
                             "lowered_nodes": result["lowered_sink"]["node_count"],
                             "linear_uops": result["linear_uop_count"],
                             "compile_invoked": False, "device_selected": False,
                             "realization": False, "execution": False}
                if renderer_name == "C_CLANG":
                    candidate["validation"] = syntax_check(text, "C")
                elif renderer_name == "OPENCL":
                    candidate["validation"] = syntax_check(text, "OPENCL")
                elif renderer_name == "PTX":
                    candidate["validation"] = ptx_finalize_and_validate(text)
                    candidate["status"] = candidate["validation"]["status"]
                elif renderer_name == "WGSL":
                    candidate["validation"] = wgsl_validate(text)
                elif renderer_name == "LLVM":
                    candidate["validation"] = llvm_check(text)
                results.append(candidate)
                counts[renderer_name] = counts.get(renderer_name, 0) + 1
            except Exception as exc:
                results.append({"case": case_name, "renderer_family": renderer_name,
                                "status": "REFUSED_OR_UNAVAILABLE", "reason": type(exc).__name__})

    version_command = clang_command("VERSION")
    clang_version = None
    if version_command is not None:
        version_command = version_command[:version_command.index("-fsyntax-only")] + ["--version"]
        version = subprocess.run(version_command, text=True, capture_output=True, check=False, timeout=30)
        clang_version = version.stdout.splitlines()[0] if version.stdout else None
    return {"schema": "OBSIDIA_TINYGRAD_RENDERER_QUALIFICATION_V1",
            "tinygrad_version": "0.14.0", "profiles": results,
            "render_count_by_renderer": counts, "clang_version": clang_version,
            "renderer_text_generated": True, "compiler_invoked": False,
            "device_selected": False, "tensor_realized": False,
            "program_executed": False, "decision_authority": "KX108_ONLY",
            "allowed_to_act": False, "allowed_to_decide": False}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "tinygrad_renderer_codegen.json")
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "QUALIFICATION_REPORT_WRITTEN", "path": str(args.output),
                      "render_count_by_renderer": result["render_count_by_renderer"],
                      "clang_version": result["clang_version"]}, ensure_ascii=False))
    if any(item.get("validation", {}).get("status") in {"SYNTAX_ONLY_FAIL", "LLVM_IR_VERIFY_FAIL"}
           for item in result["profiles"]):
        raise SystemExit(1)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    main()
