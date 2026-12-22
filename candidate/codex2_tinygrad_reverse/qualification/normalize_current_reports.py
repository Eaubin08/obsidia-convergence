"""Repair current Codex 2 report-generation text and stale status strings."""
from __future__ import annotations
import pathlib, re
ROOT=pathlib.Path(__file__).resolve().parents[1]
builder=ROOT/"build_artifacts.py"
text=builder.read_text(encoding="utf-8")
start=text.index("    comparison_md = [")
end=text.index("    for item in pack_comparison:",start)
clean=("    comparison_md = [\"# \\u00c9carts entre le pack natif et le WIP Codex 1\", \"\",\n"
       "                     \"Comparaison exacte des snapshots IR/Kernel Language relus dans le d\\u00e9p\\u00f4t canonique avec les membres homonymes du ZIP natif SHA256 `036bd8f7\\u2026`. Codex 2 n'a pas appliqu\\u00e9 ces changements.\", \"\",\n"
       "                     \"| Snapshot actuel | Membre du pack natif | R\\u00e9sultat | SHA256 actuelle | SHA256 pack |\", \"|---|---|---|---|---|---|\"]\n")
clean=clean.encode("ascii").decode("unicode_escape")
text=text[:start]+clean+text[end:]
boundary=("Tinygrad 0.14.0 exercised on nine controlled corpus cases across Clang C, OpenCL, PTX, WGSL and LLVM renderers (45 render profiles) without realization or execution. Clang validated 9/9 C and 9/9 OpenCL outputs; llvm-as validated 9/9 LLVM outputs. Tinygrad PTXCompiler finalized its placeholders; ptxas is absent. WGSL is unvalidated; Naga is absent. Python AST reconstruction, Roslyn IOperation/CFG/dataflow, Clang JSON AST, TypeScript Compiler API 6.0.2 and Tree-sitter CST for 21 exercised grammars (426 catalogued, 405 not exercised) are bounded candidates. Java javac/javap controlled profile passes on JDK 17.0.18. The 79-operation IR sufficiency matrix and token-only counterexamples are research evidence, not proof of alphabet insufficiency. Kernel source review found no general software-operation language or UOp action mapping. No arbitrary program execution, generated shader execution, GPU execution, PRE fabrication or KX108 mother mutation occurred.")
text=re.sub(r'("qualification_boundary": ").*?(",\n\s*"historical_kernel_discovery_report")',lambda m:m.group(1)+boundary+m.group(2),text,count=1,flags=re.S)
builder.write_text(text,encoding="utf-8")
generator=ROOT/"qualification/generate_ir_sufficiency_research.py"
gtext=generator.read_text(encoding="utf-8")
marker='(ROOT/"IR_SUFFICIENCY_RESEARCH_REPORT.md").write_text(report,encoding="utf-8")'
note='report += f"\\n\\nAuthentic Tinygrad 0.14.0 source: `references/tinygrad/uop_init_0_14_0.py`, copied from the supplied MIT wheel, SHA-256 `{source_sha}`. All 79 registry entries link to this source in the matrix.\\n"\n'
if "Authentic Tinygrad 0.14.0 source:" not in gtext:
    gtext=gtext.replace(marker,note+marker,1)
generator.write_text(gtext,encoding="utf-8")
readme=ROOT/"README_FR.md"
content=readme.read_text(encoding="utf-8")
content=content.replace("\\.\\qualification\\qualify_java_javac_javap.py", "\\qualification\\qualify_java_javac_javap.py")
readme.write_text(content,encoding="utf-8")
print("CURRENT_REPORT_TEXT_NORMALIZED")
