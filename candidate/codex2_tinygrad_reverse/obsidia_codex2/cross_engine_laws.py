"""Controlled cross-engine law probe; no user program execution."""
from __future__ import annotations

import pathlib
import re
import subprocess
import importlib.metadata


_LLVM_FIXTURE = """define i32 @add_zero(i32 %x) {
entry:
  %r = add i32 %x, 0
  ret i32 %r
}
"""


def qualify_additive_identity_transfer() -> dict[str, object]:
    """Compare Tinygrad simplification and LLVM InstCombine on the same law.

    The result is a bounded cross-engine profile. Tinygrad uses a symbolic
    integer variable with a declared range; LLVM uses an i32 SSA value. This
    does not establish a general mapping between all Tinygrad and LLVM ops.
    """
    result: dict[str, object] = {
        "law_candidate": "x + 0 = x",
        "tinygrad_version": None,
        "llvm_version": None,
        "mlir_opt": "NOT_CHECKED",
        "mlir_version": None,
        "tinygrad": {"status": "NOT_RUN"},
        "llvm": {"status": "NOT_RUN"},
        "common_contract": {"operation": "integer addition", "identity_element": 0,
                            "equivalence": "structural simplification under each native engine's own integer contract"},
        "status": "INCOMPLETE",
        "limits": ["bounded named identity only", "no full Tinygrad-to-LLVM lowering equivalence claimed",
                   "LLVM verifies and optimizes the fixture but does not execute it"],
    }
    try:
        tinygrad_version = importlib.metadata.version("tinygrad")
        from tinygrad.dtype import dtypes
        from tinygrad.uop.ops import UOp
        if tinygrad_version != "0.14.0":
            result["tinygrad"] = {"status": "VERSION_NOT_QUALIFIED", "observed_version": tinygrad_version}
        else:
            variable = UOp.variable("x", -100, 100, dtype=dtypes.int)
            zero = UOp.const(0, dtype=dtypes.int)
            source = variable + zero
            simplified = source.simplify()
            result["tinygrad_version"] = tinygrad_version
            result["tinygrad"] = {"status": "NATIVE_SIMPLIFICATION_OBSERVED" if simplified is variable else "LAW_NOT_OBSERVED",
                                  "source_op": source.op.name, "result_op": simplified.op.name,
                                  "same_native_variable_object": simplified is variable,
                                  "dtype": variable.dtype.name,
                                  "range": [-100, 100], "mechanism": "UOp.simplify / Tinygrad symbolic matcher",
                                  "realization_or_execution": False}
    except (ImportError, ValueError, AttributeError) as exc:
        result["tinygrad"] = {"status": "UNAVAILABLE_OR_REFUSED", "reason": type(exc).__name__ + ":" + str(exc)}

    try:
        wsl_version = subprocess.run(["wsl", "--exec", "opt", "--version"], capture_output=True,
                                     text=True, timeout=10, check=True).stdout.splitlines()[0]
        wsl_path = pathlib.Path(__file__).resolve().parents[1] / "qualification" / "add_zero_profile.ll"
        wsl_path.write_text(_LLVM_FIXTURE, encoding="ascii")
        try:
            translated = subprocess.run(["wsl", "--exec", "wslpath", "-a", str(wsl_path)], capture_output=True,
                                        text=True, timeout=10, check=True).stdout.strip()
            assembled = subprocess.run(["wsl", "--exec", "llvm-as", translated, "-o", "/dev/null"],
                                       capture_output=True, text=True, timeout=15)
            optimized = subprocess.run(["wsl", "--exec", "opt", "-passes=instcombine", "-S", translated, "-o", "-"],
                                       capture_output=True, text=True, timeout=20)
            body = optimized.stdout
            reduced = bool(re.search(r"ret\s+i32\s+%x", body))
            result["llvm_version"] = wsl_version
            result["llvm"] = {"status": "NATIVE_INSTCOMBINE_OBSERVED" if assembled.returncode == 0 and optimized.returncode == 0 and reduced else "VALIDATION_REFUSED_OR_LAW_NOT_OBSERVED",
                              "llvm_as_exit": assembled.returncode, "opt_exit": optimized.returncode,
                              "add_instruction_eliminated": reduced,
                              "mechanism": "llvm-as plus opt -passes=instcombine",
                              "source_fixture_sha256": __import__("hashlib").sha256(_LLVM_FIXTURE.encode("ascii")).hexdigest(),
                              "stderr": (assembled.stderr + optimized.stderr)[-1000:]}
        finally:
            wsl_path.unlink(missing_ok=True)
        mlir = subprocess.run(["wsl.exe", "--exec", "/usr/lib/llvm-18/bin/mlir-opt", "--version"],
                              capture_output=True, text=True, timeout=10)
        if mlir.returncode == 0 and mlir.stdout.strip():
            result["mlir_opt"] = "AVAILABLE_VERSIONED_PATH"
            result["mlir_version"] = mlir.stdout.splitlines()[0]
        else:
            result["mlir_opt"] = "NOT_AVAILABLE_AT_CONFIRMED_PATH"
    except (OSError, subprocess.SubprocessError) as exc:
        result["llvm"] = {"status": "UNAVAILABLE_OR_REFUSED", "reason": type(exc).__name__ + ":" + str(exc)}

    states = (result["tinygrad"].get("status"), result["llvm"].get("status"))
    result["status"] = ("CROSS_ENGINE_LAW_TRANSFER_BOUNDED" if states ==
                        ("NATIVE_SIMPLIFICATION_OBSERVED", "NATIVE_INSTCOMBINE_OBSERVED") else "PARTIAL_OR_UNQUALIFIED")
    result["transfer_statement"] = ("The same additive-identity law is independently applied by each native engine under its own stated integer contract; no blanket operation mapping is inferred."
                                    if result["status"] == "CROSS_ENGINE_LAW_TRANSFER_BOUNDED" else "Cross-engine transfer not established.")
    return result
