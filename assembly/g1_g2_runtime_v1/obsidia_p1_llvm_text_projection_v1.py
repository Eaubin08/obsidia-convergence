"""Projection structurelle d'un texte LLVM, SANS outil LLVM (acquisition récupérée par P1-METADATA-04).

La version actuelle (`obsidia_translation_composition_v1`) fait analyser et vérifier le texte par la bibliothèque native LLVM : plus sûre, mais indisponible sans elle.
L'ancienne version lisait directement la syntaxe : blocs, successeurs, valeurs SSA. Les deux sont complémentaires et restent séparées : celle-ci ne vérifie PAS que le texte est du LLVM valide.
La fonction ci-dessous est le corps historique inchangé (LOT-a9f4df4cd7) ; `identique_a_la_source` le contrôle.
"""
from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path
from typing import Any

from obsidia_translation_composition_v1 import IR_SOURCE_SPEC_SHA256, IR_TOKENS, TranslationCompositionError, _sha

LOT = "LOT-a9f4df4cd7"
MODULE_SOURCE = "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_LLVM_MLIR_WASM_CONVERGENCE_20261214_EXTRACTED_REPLAY/assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py"


def _llvm_ir_to_operation_projection(value: Any, context: dict[str, Any]) -> dict[str, Any]:
    """Project explicit LLVM textual operations into historical IR tokens.

    This is a bounded P1 candidate binding, not a historical IR graph contract.
    It maps only syntax directly present in the LLVM IR text and makes no
    execution, semantic, temporal, or causal claim.
    """
    receipt=value if type(value) is dict else None
    text=receipt.get("native_output") if receipt and receipt.get("representation")=="LLVM_IR_TEXT" else value
    if type(text) is not str or len(text.encode("utf-8"))>2_000_000:
        raise TranslationCompositionError("LLVM_OPERATION_PROJECTION_INPUT_INVALID")
    nodes=[]; relations=[]; block_by_function={}; current_function=None; current_block=None
    value_nodes={}; block_nodes={}
    def add(primitive: str, payload: dict[str, Any], line: int) -> str:
        if primitive not in IR_TOKENS: raise TranslationCompositionError("IR_HISTORICAL_TOKEN_MISMATCH")
        node_id=f"n{len(nodes)}"
        nodes.append({"node_id":node_id,"sequence":len(nodes),"primitive":primitive,
            "payload":payload,"source_ref":f"{context.get('source_ref','input:llvm-ir')}#line:{line}",
            "producer":"LLVM_TEXTUAL_IR_STRUCTURE","epistemic_status":"STRUCTURE_PRESENT_IN_INPUT_TEXT",
            "execution_performed":False})
        if current_function is not None and not (primitive=="FLOW" and payload.get("structure")=="LLVM_BASIC_BLOCK"):
            if current_block is not None:
                relations.append({"from_node":node_id,"to_node":block_nodes[(current_function,current_block)],
                    "relation":"CONTAINED_IN_BASIC_BLOCK_CANDIDATE","basis":"LLVM_LABEL_SCOPE_IN_TEXT",
                    "causal":False,"canonical":False})
        return node_id
    def block_node(label: str, line: int) -> str:
        key=(current_function,label)
        if key not in block_nodes:
            block_nodes[key]=add("FLOW",{"structure":"LLVM_BASIC_BLOCK","function":current_function,
                "label":label,"declaration_line":line,"executed":False},line)
        return block_nodes[key]
    lines=text.splitlines()
    if len(lines)>100_000: raise TranslationCompositionError("LLVM_OPERATION_PROJECTION_LINE_LIMIT")
    for line_no,line in enumerate(lines,1):
        if len(line)>8192: raise TranslationCompositionError("LLVM_OPERATION_PROJECTION_LINE_LIMIT")
        fm=re.match(r"\s*define\b.*?@([^ (]+)\s*\(",line)
        if fm:
            current_function=fm.group(1); current_block="entry"; block_by_function[current_function]=set()
            block_by_function[current_function].add(current_block); block_node(current_block,line_no); continue
        if current_function is None: continue
        if re.match(r"\s*}\s*$",line): current_function=None; current_block=None; continue
        lm=re.match(r"^([A-Za-z$._][\w$.-]*):(?:\s*;.*)?$",line.strip())
        if lm:
            current_block=lm.group(1); block_by_function.setdefault(current_function,set()).add(current_block)
            block_node(current_block,line_no); continue
        stripped=line.strip()
        if not stripped or stripped.startswith(";"): continue
        assignment=re.match(r"(%[-\w.$]+)\s*=\s*(.*)$",stripped)
        result_name=assignment.group(1) if assignment else None
        opcode_text=assignment.group(2) if assignment else stripped
        op_node=None
        if re.search(r"\bcall\b",opcode_text):
            callee=re.search(r"@([^ (]+)\s*\(",opcode_text)
            op_node=add("CALL",{"operation":"call","callee":callee.group(1) if callee else None,
                "indirect":callee is None,"result":result_name,"llvm_text":stripped[:4096]},line_no)
        if re.match(r"ret\b",opcode_text):
            op_node=add("RETURN",{"operation":"ret","llvm_text":stripped[:4096]},line_no)
        branch_targets=re.findall(r"label\s+%([-\w.$]+)",opcode_text) if re.match(r"(?:br|switch)\b",opcode_text) else []
        if re.match(r"br\s+i1\b|switch\b",opcode_text):
            cond=re.search(r"(?:br\s+i1|switch\s+i\d+)\s+(%[-\w.$]+)",opcode_text)
            op_node=add("COND",{"operation":"conditional_branch","condition":cond.group(1) if cond else None,
                "targets":branch_targets,"llvm_text":stripped[:4096],"branch_taken":None},line_no)
        elif re.match(r"br\s+label\b",opcode_text):
            op_node=add("FLOW",{"operation":"branch","targets":branch_targets,
                "llvm_text":stripped[:4096],"executed":False},line_no)
        if re.search(r"\bload\b",opcode_text):
            op_node=add("READ",{"operation":"load","result":result_name,
                "llvm_text":stripped[:4096]},line_no)
        if re.match(r"store\b",opcode_text):
            op_node=add("WRITE",{"operation":"store","llvm_text":stripped[:4096],
                "mutation_executed":False},line_no)
        if result_name:
            value_id=value_nodes.get((current_function,result_name))
            if value_id is None:
                value_id=add("VALUE",{"ssa_name":result_name,"function":current_function,
                    "definition_line":line_no,"type_and_definition_text":stripped[:4096]},line_no)
                value_nodes[(current_function,result_name)]=value_id
            if op_node:
                relations.append({"from_node":op_node,"to_node":value_id,"relation":"DEFINES_SSA_VALUE_CANDIDATE",
                    "basis":"LLVM_RESULT_ASSIGNMENT_SYNTAX","causal":False,"canonical":False})
        for ref in dict.fromkeys(re.findall(r"%[-\w.$]+",opcode_text)):
            key=(current_function,ref)
            value_id=value_nodes.get(key)
            if value_id is None:
                value_id=add("VALUE",{"ssa_name":ref,"function":current_function,
                    "definition_line":None,"reference_only":True},line_no)
                value_nodes[key]=value_id
            if op_node and value_id!=op_node:
                relations.append({"from_node":op_node,"to_node":value_id,"relation":"REFERENCES_SSA_VALUE_CANDIDATE",
                    "basis":"LLVM_VALUE_REFERENCE_SYNTAX","causal":False,"canonical":False})
        if op_node and branch_targets:
            for label in branch_targets:
                relations.append({"from_node":op_node,"to_label":{"function":current_function,"label":label},
                    "relation":"CONTROL_FLOW_SUCCESSOR_CANDIDATE","basis":"LLVM_BRANCH_TARGET_SYNTAX",
                    "causal":False,"canonical":False})
    primitive_counts={token:sum(node["primitive"]==token for node in nodes) for token in sorted(IR_TOKENS)}
    body={"schema":"P1_IR_OPERATION_PROJECTION_CANDIDATE_V1",
        "contract_status":"CANDIDATE_BINDING_NOT_HISTORICAL_GRAPH_CANON",
        "source_ir_spec_sha256":IR_SOURCE_SPEC_SHA256,"ir_alphabet":sorted(IR_TOKENS),
        "source_representation":"LLVM_IR_TEXT","source_sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "source_epistemic_status":receipt.get("epistemic_status") if receipt else "INPUT_TEXT_DECLARED_OR_PROVIDED",
        "producer":"LLVM_NATIVE_COMPILER_TEXTUAL_IR","nodes":nodes,"relations":relations,
        "primitive_counts":primitive_counts,"unrepresented_primitives":[token for token,count in primitive_counts.items() if not count],
        "unknowns":["NO_PROGRAM_EXECUTION_OBSERVED","SEMANTIC_INTENT_NOT_INFERRED","CONTROL_FLOW_NOT_DYNAMICALLY_TAKEN",
            "IR_RELATIONS_ARE_CANDIDATE_BINDING_NOT_HISTORICAL_CANON","NO_CAUSALITY_CLAIM"],
        "information_loss":["LLVM_METADATA_AND_DEBUG_INFORMATION_NOT_PROJECTED","UNSUPPORTED_LLVM_INSTRUCTIONS_REMAIN_IN_SOURCE_TEXT"],
        "authority":{"decision_authority":"KX108_ONLY","allowed_to_decide":False,"allowed_to_act":False,
            "execution_authorized":False,"readonly":True},"source_executed":False}
    body["projection_sha256"]=_sha(body)
    return {"representation":"IR_OPERATIONAL_STRUCTURE","native_output":body,
        "source_sha256":body["source_sha256"],"producer":"P1_CANDIDATE_LLVM_TO_HISTORICAL_IR_TOKEN_BINDING",
        "source_executed":False,"execution_authorized":False,"allowed_to_act":False}


def projeter(texte: str, source_ref: str = "p1:llvm") -> dict:
    r = _llvm_ir_to_operation_projection(texte, {"source_ref": source_ref})
    return {**r, "verifie_par_llvm": False, "complementaire_de": "obsidia_translation_composition_v1 (analyse et vérification natives)"}


def identique_a_la_source() -> bool:
    """Le corps exécuté est-il exactement celui de la version conservée ?"""
    import obsidia_p1_reunification_state_v1 as S
    def corps(t: str) -> str:
        return next(ast.dump(n) for n in ast.parse(t).body if getattr(n, "name", "") == "_llvm_ir_to_operation_projection")
    return corps(Path(__file__).read_text(encoding="utf-8")) == corps(S._blobs([MODULE_SOURCE])[MODULE_SOURCE].decode("utf-8-sig"))
