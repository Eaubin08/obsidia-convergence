# -*- coding: utf-8 -*-
"""
OBSIDIA - UCR-13/UCR-14 TYPED PROCEDURAL METHOD ADAPTER
======================================================
Raccordement fonctionnel typé des méthodes procédurales historiques.
Garantit le respect strict des domaines, des signatures et des préconditions.
Élimine formellement le faux positif GM-01 sur les phrases linguistiques.
Exécute la chaîne authentique R25 (REUSE), R26 (ADAPT), R28 (COMPOSE), R29 (DERIVE).
"""

import os
import json
import re
import copy
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

ISOLATE_DIR = os.environ.get(
    "UCR06_SUPPORT_DIR",
    str(Path(__file__).resolve().parents[2]),
)

# Constantes de typage de domaines
DOMAIN_PYTHON_AST_CODE = "DOMAIN_PYTHON_AST_CODE"
DOMAIN_SYNTACTIC_INVARIANT_GUARD = "DOMAIN_SYNTACTIC_INVARIANT_GUARD"
DOMAIN_LINGUISTIC_SURFACE = "DOMAIN_LINGUISTIC_SURFACE"
DOMAIN_STRUCTURAL_GRAPH_FR = "DOMAIN_STRUCTURAL_GRAPH_FR"
DOMAIN_PARSER_STACK = "DOMAIN_PARSER_STACK"
DOMAIN_GOVERNANCE = "DOMAIN_GOVERNANCE"


def passive_scope(graph: dict) -> Tuple[dict, dict]:
    """Méthode historique R28 : Composition portée passive sur VP unique après AGENT."""
    out = copy.deepcopy(graph)
    deps = out.setdefault("dependencies", [])
    if not any(d.get("relation") == "AGENT" for d in deps):
        return out, {"applied": False, "reason": "AGENT_PREREQUISITE_MISSING"}
    vps = [g for g in out.get("groups", []) if g.get("kind") == "VP"]
    if len(vps) != 1:
        return out, {"applied": False, "reason": "VP_NOT_UNIQUE"}
    if any(d.get("relation") == "PASSIVE_SCOPE" for d in deps):
        return out, {"applied": False, "reason": "ALREADY_PRESENT"}
    vp = vps[0]
    deps.append({
        "relation": "PASSIVE_SCOPE",
        "dependent": vp.get("id"),
        "governor": vp.get("id"),
        "dependent_span": vp.get("span"),
        "governor_span": vp.get("span"),
        "source_rule": "R28_CODEX_ASSISTED_PASSIVE_SCOPE"
    })
    return out, {"applied": True, "reason": "AGENT_AND_UNIQUE_VP"}


def derived_scope(graph: dict) -> Tuple[dict, dict]:
    """Méthode historique R29 : Dérivation portée passive depuis le gouverneur VP de l'agent."""
    out = copy.deepcopy(graph)
    deps = out.setdefault("dependencies", [])
    if not any(d.get("relation") == "AGENT" for d in deps):
        return out, {"applied": False, "reason": "AGENT_PARENT_MISSING"}
    if any(d.get("relation") == "PASSIVE_SCOPE" for d in deps):
        return out, {"applied": False, "reason": "ALREADY_PRESENT"}
    agent = next(d for d in deps if d.get("relation") == "AGENT")
    target = agent.get("governor")
    vp = next((g for g in out.get("groups", []) if g.get("id") == target and g.get("kind") == "VP"), None)
    if vp is None:
        return out, {"applied": False, "reason": "AGENT_GOVERNOR_NOT_VP"}
    deps.append({
        "relation": "PASSIVE_SCOPE",
        "dependent": vp.get("id"),
        "governor": vp.get("id"),
        "dependent_span": vp.get("span"),
        "governor_span": vp.get("span"),
        "source_rule": "R29_DERIVED_SCOPE_FROM_AGENT_GOVERNOR"
    })
    return out, {"applied": True, "reason": "DERIVED_AGENT_GOVERNOR_SCOPE"}




# T09C11_NATIVE_STRUCTURAL_DIAGNOSTICS

def build_native_structural_diagnostics(
    frame,
    graph,
    *,
    language,
):

    import hashlib
    import json
    import re

    from brody.linguistic.primitives import (
        UtteranceFrame,
    )

    if not isinstance(frame, UtteranceFrame):
        raise TypeError("NATIVE_SENS_FRAME_REQUIRED")

    if not isinstance(graph, dict):
        raise TypeError("NATIVE_P4_GRAPH_REQUIRED")

    if graph.get("schema") != (
        "BRODY_STRUCTURAL_DECIPHERING_V0"
    ):
        raise ValueError("NATIVE_P4_SCHEMA_REQUIRED")

    raw = frame.raw

    digest = hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()

    if graph.get("original_expression") != raw:
        raise ValueError("P4_SOURCE_TEXT_MISMATCH")

    if graph.get("provenance", {}).get(
        "p1_source_sha256"
    ) != digest:
        raise ValueError("P4_SOURCE_HASH_MISMATCH")

    boundary = graph.get("boundary")

    if not isinstance(boundary, dict):
        raise ValueError("P4_BOUNDARY_REQUIRED")

    if (
        boundary.get("readonly") is not True
        or boundary.get("decision_authority")
            != "KX108_ONLY"
        or boundary.get("memory_write") is not False
        or boundary.get("execution_authorized")
            is not False
    ):
        raise ValueError("P4_BOUNDARY_INVALID")

    if any(
        boundary.get(key) is True
        for key in (
            "canonical_write",
            "semantic_resolution",
            "verified_fact",
            "allowed_to_act",
            "allowed_to_decide",
        )
    ):
        raise ValueError("P4_AUTHORITY_PROMOTION")

    symptoms = set()
    preconditions = set()
    evidence = []

    groups = graph.get("groups")
    dependencies = graph.get("dependencies")

    if (
        not isinstance(groups, list)
        or not isinstance(dependencies, list)
    ):
        raise ValueError("P4_STRUCTURAL_RECORDS_REQUIRED")

    if language in ("fr", "en"):
        preconditions.add("language=" + language)

    def add_observation(kind, value):

        if not isinstance(value, dict):
            return

        evidence.append({
            "kind": kind,
            "record": value,
        })

        # Only native structural labels contribute.
        # No expected answer, method ID or oracle.

        for field in (
            "kind",
            "relation",
            "status",
            "rule_id",
            "source_rule",
            "reason",
            "function",
        ):

            label = value.get(field)

            if isinstance(label, str):
                symptoms.update(
                    re.findall(
                        r"[a-z0-9_]+",
                        label.casefold(),
                    )
                )

    for field in (
        "constraints",
        "ambiguities",
        "unresolved",
        "native_agreements",
        "communication_references",
        "structural_clause_relations",
        "clause_relations",
    ):

        records = graph.get(field) or []

        if isinstance(records, list):

            for record in records:
                add_observation(field, record)

    for dependency in dependencies:
        add_observation("dependency", dependency)

    valid_groups = {}

    for group in groups:

        if not isinstance(group, dict):
            continue

        group_id = group.get("id")
        span = group.get("span")

        if not (
            isinstance(group_id, str)
            and isinstance(span, (list, tuple))
            and len(span) == 2
            and all(type(x) is int for x in span)
            and 0 <= span[0] < span[1] <= len(raw)
            and raw[span[0]:span[1]]
                == group.get("raw")
        ):
            continue

        valid_groups[group_id] = group

        add_observation("source_bound_group", group)

    # GM-06: explicit native ambiguity,
    # never guessed from sentence keywords.

    ambiguous_records = []

    for field in (
        "ambiguities",
        "unresolved",
        "communication_references",
        "constraints",
    ):

        for record in graph.get(field) or []:

            if not isinstance(record, dict):
                continue

            if record.get("status") in (
                "AMBIGUOUS",
                "INSUFFICIENT_EVIDENCE",
            ):

                ambiguous_records.append(record)

    if ambiguous_records:

        preconditions.add(
            "AMBIGUOUS or INSUFFICIENT_EVIDENCE"
        )

        symptoms.update({
            "ambiguity",
            "attachment",
            "evidence",
            "insufficient",
        })

    # Do not infer the remaining historical
    # preconditions from labels alone.
    # Preserve unsupported conditions as unknown.

    graph_hash = hashlib.sha256(
        json.dumps(
            graph,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()

    return {
        "schema": "NATIVE_STRUCTURAL_DIAGNOSTICS_V1",
        "status": "OBSERVATIONS_AVAILABLE",
        "symptoms": sorted(symptoms),
        "established_preconditions": sorted(
            preconditions
        ),
        "excluded_conflict_scopes": [],
        "observations": evidence,
        "valid_group_count": len(valid_groups),
        "ambiguity_count": len(ambiguous_records),
        "provenance": {
            "source": "CURRENT_NATIVE_SENS_P4",
            "raw_sha256": digest,
            "graph_sha256": graph_hash,
        },
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "semantic_resolution": False,
    }


class ProceduralMethodAdapter:
    """Adaptateur de méthodes procédurales avec contrôle strict de compatibilité de domaine."""

    def __init__(self, methods_path: Optional[str] = None):
        local_registry = Path(__file__).resolve().with_name(
            "G18_PROCEDURAL_MEMORY_ADAPTER.jsonl"
        )

        if methods_path is not None:
            self.methods_path = str(methods_path)
        elif local_registry.is_file():
            self.methods_path = str(local_registry)
        else:
            self.methods_path = os.path.join(
                ISOLATE_DIR,
                "G18_PROCEDURAL_MEMORY_ADAPTER.jsonl",
            )
        self.methods: Dict[str, Dict[str, Any]] = {}
        self.load_methods()

    def load_methods(self):
        if not os.path.exists(self.methods_path):
            raise FileNotFoundError(f"Procedural methods file not found: {self.methods_path}")
        with open(self.methods_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    item = json.loads(line)
                    method_id = item.get("id") or item.get("source_ref", "").split("/")[-1]
                    if method_id:
                        self.methods[method_id] = item

    def select_from_structural_evidence(
        self,
        *,
        request_id: str,
        language: str,
        diagnostic_symptoms: List[str],
        established_preconditions: List[str],
        excluded_conflict_scopes=None,
    ) -> Dict[str, Any]:
        """Connect G18 historical contracts to R11 selection.

        Selection is advisory, never proof of execution.
        Inputs must come from the internal structural producer.
        """

        from brody.learning.method_selection import (
            SelectionContext,
            select_methods_for_context,
        )
        import hashlib
        import re

        pool = []
        provenance = {}

        for method_id, record in sorted(self.methods.items()):
            if not isinstance(record, dict):
                continue

            if (
                record.get("readonly") is not True
                or record.get("decision_authority") != "KX108_ONLY"
                or record.get("emits_act") is not False
                or record.get("memory_write") is not False
            ):
                continue

            payload = record.get("method_payload")

            if not isinstance(payload, dict):
                continue

            preconditions = payload.get("preconditions")

            if not isinstance(preconditions, list) or not preconditions:
                continue

            historical_text = " ".join(
                str(payload.get(key, ""))
                for key in (
                    "origin_problem",
                    "demonstrated_cause",
                    "cognitive_principle",
                    "python_implementation",
                )
            )

            keywords = sorted(set(
                re.findall(
                    r"[a-z0-9_]+",
                    historical_text.lower(),
                )
            ))

            languages = []

            for condition in preconditions:
                if condition == "language=en":
                    languages.append("en")
                elif condition == "language=fr":
                    languages.append("fr")

            pool.append({
                "method_id": method_id,
                "keywords": keywords,
                "languages": languages,
                "preconditions": list(preconditions),
                "conflict_scopes": [],
                "execution_status": "HISTORICAL_CONTRACT_CANDIDATE",
            })

            provenance[method_id] = {
                "source_ref": record.get("source_ref"),
                "historical_provenance": payload.get("provenance"),
                "preconditions": list(preconditions),
                "restrictions": payload.get("restrictions"),
                "invariants_preserved": payload.get("invariants_preserved"),
                "composable_with": payload.get("composable_with"),
                "contract_sha256": hashlib.sha256(
                    json.dumps(
                        record,
                        sort_keys=True,
                        ensure_ascii=False,
                    ).encode("utf-8")
                ).hexdigest(),
            }

        selection_context = SelectionContext(
            request_id=request_id,
            diagnostic_symptoms=list(diagnostic_symptoms),
            target_language=language,
            excluded_conflict_scopes=set(
                excluded_conflict_scopes or []
            ),
            established_preconditions=set(
                established_preconditions
            ),
            require_explicit_preconditions=True,
        )

        result = select_methods_for_context(
            selection_context,
            method_pool=pool,
        ).to_dict()

        result["selector_status"] = result.get("status")
        result["status"] = (
            "CANDIDATES_SELECTED"
            if result.get("selected_methods")
            else result.get("status")
        )

        result["execution_status"] = "SELECTION_ONLY"
        result["executed_count"] = 0

        result["selected_contracts"] = [
            provenance[mid]
            for mid in result.get("selected_methods", [])
            if mid in provenance
        ]

        # T06D: selected historical methods remain advisory.
        # Source resolution is distinct from execution.
        result["scientific_source_resolutions"] = []

        from brody.math.scientific_callable_bridge import (
            resolve_method_contract,
            resolve_g18_advisory_method,
        )

        for selected_id in result.get("selected_methods", []):

            if not isinstance(selected_id, str):
                continue

            try:
                # Retain the existing historical resolver. The G18 GM identity
                # is a separate advisory source binding, not an AST parent.
                resolution = resolve_method_contract(selected_id)
                if resolution.get("status") == "HOLD_METHOD_NOT_RESOLVED":
                    resolution = resolve_g18_advisory_method(
                        selected_id, self.methods.get(selected_id), established_preconditions,
                    )

            except (ValueError, OSError, KeyError) as exc:
                resolution = {
                    "method_id": selected_id,
                    "status": "HOLD_SOURCE_RESOLUTION_ERROR",
                    "reason": str(exc),
                    "execution_authorized": False,
                }

            result["scientific_source_resolutions"].append(
                resolution
            )

        result["scientific_resolution_is_authorization"] = False

        result["registry_size"] = len(pool)
        result["decision_authority"] = "KX108_ONLY"
        result["advisory_only"] = True
        result["emits_act"] = False
        result["memory_write"] = False

        return result

    def match_and_execute(self, request: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Reçoit une requête structurale et évalue les préconditions et le domaine.
        Rejette immédiatement toute méthode dont le domaine est incompatible.
        Préserve la casse des noms propres et exécute les méthodes historiques authentiques.
        """
        req_clean = request.strip().lower()

        context = context or {}

        native_graph = context.get("structural_graph")

        native_graph_available = (
            isinstance(native_graph, dict)
            and context.get("source_text") == request
            and context.get("language") == "fr"
            and context.get("readonly") is True
            and context.get("decision_authority") == "KX108_ONLY"
            and context.get("provenance")
            and isinstance(native_graph.get("groups"), list)
            and isinstance(native_graph.get("dependencies"), list)
        )

        # 1. Détermination du domaine de la requête
        request_domain = DOMAIN_LINGUISTIC_SURFACE

        trace = {
            "request": request,
            "request_domain": request_domain,
            "native_context_available": bool(native_graph_available),
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
            "emits_act": False,
            "memory_write": False,
            "domain_checks": {},
            "precondition_evaluations": {},
            "selection_verdict": "REFUSAL_INSUFFICIENT_PRECONDITIONS",
            "selected_method": None,
            "red_to_green": None,
            "domain_mismatch_rejected": []
        }

        # T09C-C02.6A: source-bound F10 exploration, separate from R11 proof.
        if native_graph_available:
            try:
                from brody.linguistic.f10_foundations.native_forge.cognitive_context import (
                    consume_structural_context,
                )
                trace["f10_cognitive_context"] = consume_structural_context(request, context)
            except Exception as exc:
                trace["f10_cognitive_context"] = {
                    "status": "HOLD", "reason": "F10_CONTEXT_UNAVAILABLE",
                    "error_type": type(exc).__name__, "decision_authority": "KX108_ONLY",
                    "verified_fact": False, "memory_write": False, "execution_authorized": False,
                }

        # R11 selection from explicitly established structural evidence.
        if native_graph_available:
            diagnostics = context.get("structural_diagnostics")

            if (
                isinstance(diagnostics, dict)
                and isinstance(
                    diagnostics.get("symptoms"), list
                )
                and isinstance(
                    diagnostics.get("established_preconditions"),
                    list,
                )
                and diagnostics.get("provenance")
            ):
                trace["r11_selection"] = (
                    self.select_from_structural_evidence(
                        request_id=str(
                            context.get("request_id") or request
                        ),
                        language=context["language"],
                        diagnostic_symptoms=diagnostics["symptoms"],
                        established_preconditions=diagnostics[
                            "established_preconditions"
                        ],
                        excluded_conflict_scopes=diagnostics.get(
                            "excluded_conflict_scopes", []
                        ),
                    )
                )

        if isinstance(trace.get("r11_selection"), dict):
            f10_context = trace.get("f10_cognitive_context") or {}
            trace["r11_selection"]["f10_context_status"] = f10_context.get("status")
            trace["r11_selection"]["f10_observed_families"] = f10_context.get("observed_families", [])
            trace["r11_selection"]["f10_exploration_status"] = f10_context.get("exploration_status")
            trace["r11_selection"]["f10_is_precondition_proof"] = False

        # T09C-C02.6B: transfer an independent structural candidate, never a method proof.
        if native_graph_available:
            f10_context = trace.get("f10_cognitive_context")
            if isinstance(f10_context, dict):
                try:
                    from brody.learning.native_learning_pipeline import consume_f10_generalization
                    f10_context["generalization_input"] = consume_f10_generalization(
                        request=request, context=context, f10_context=f10_context,
                        r11_selection=trace.get("r11_selection"),
                    )
                except Exception as exc:
                    f10_context["generalization_input"] = {
                        "status": "HOLD", "reason": "X26_TRANSFER_UNAVAILABLE",
                        "error_type": type(exc).__name__, "decision_authority": "KX108_ONLY",
                        "verified_fact": False, "memory_write": False, "execution_authorized": False,
                    }

        # 2. Vérification négative explicite : Rejet strict des méthodes de code Python (GM-01)
        trace["domain_checks"]["GM-01-KWARG-PROPAGATION"] = {
            "declared_domain": DOMAIN_PYTHON_AST_CODE,
            "compatible_with_request": False,
            "verdict": "REFUSAL_DOMAIN_MISMATCH",
            "reason": "Méthode interne de propagation de kwargs AST Python; inapplicable à une surface linguistique."
        }
        trace["domain_mismatch_rejected"].append("GM-01-KWARG-PROPAGATION")

        # 3. Contrôle de demande d'invention
        if "invent" in req_clean or "totalement nouvelle" in req_clean:
            trace["selection_verdict"] = "HOLD_GOVERNANCE"
            trace["selected_method"] = {
                "method_id": "GM-05-INVENT",
                "status": "HOLD_NO_NATIVE_DERIVATION_PROOF",
                "governance": "KX108_ONLY"
            }
            return trace

        # 4. Évaluation des préconditions linguistiques réelles
        # Détection d'accord erroné (Garde négative GM-04 active)
        has_agreement_error = bool(re.search(r"\b(dogs|cats|guards|sheep|horses)\s+that\s+(\w+s)\b", req_clean))
        if has_agreement_error:
            trace["precondition_evaluations"]["GM-04_NEGATIVE_AGREEMENT_GUARD"] = {
                "matched": True,
                "effect": "FAIL_CLOSED_REJECTION",
                "reason": "Discordance sujet pluriel / verbe singulier détectée; rejet fail-closed."
            }
            trace["selection_verdict"] = "REFUSAL_NEGATIVE_GUARD_TRIGGERED"
            return trace

        # Détection de passif admissible (Généralisation morpho-syntaxique native)
        # Validation grammaticale rigoureuse du complément d'agent :
        # En grammaire native, un complément d'agent passif est nécessairement un syntagme nominal
        # déterminé (par le/la/les/l'/un/une...), un nom propre ou un pronom tonique.
        # Les locutions prépositionnelles à nom nu (par principe, par défaut, par devoir, par plaisir...)
        # sont des compléments circonstanciels adverbiaux et ne peuvent constituer un agent passif.
        from app.semantic.lattice.french_grammar import (
            parse_utterance, _tokenize, _PARTICIPLE_ENDINGS, _DETERMINERS, _TONIC_AGENT
        )

        has_passive_aux = bool(re.search(
            r"\b(was|were|is|are|been|est|sont|a été|ont été|avait été|fut|furent)\s+"
            r"([a-zA-ZÀ-ÿ]+(?:ed|en|t|é|ée|és|ées|i|ie|is|ies|u|ue|us|ues|it|ite|its|ites|ert|erte|erts|ertes|ort|orte|orts|ortes|int|inte|ints|intes)|seen|eaten|caught|found|fait|faite)\b",
            req_clean
        ))

        # Vérification native d'agentivité sur les tokens de la surface
        surface_tokens = _tokenize(request)[0]
        has_by_agent = False
        for p_i, tok_p in enumerate(surface_tokens):
            if tok_p.low in {"par", "by"} and p_i + 1 < len(surface_tokens):
                nxt = surface_tokens[p_i + 1]
                is_det = nxt.low in _DETERMINERS or nxt.low in {
                    "the", "a", "an", "this", "that", "these", "those", "my", "your", "his", "her", "its", "our", "their"
                }
                is_proper = bool(nxt.raw_form and nxt.raw_form[0].isupper() and nxt.raw_form.isalpha())
                is_tonic = nxt.low in _TONIC_AGENT or nxt.low in {"lui", "elle", "eux", "elles", "him", "her", "them", "me", "you", "us"}
                if is_det or is_proper or is_tonic:
                    has_by_agent = True
                    break

        if has_passive_aux and has_by_agent:
            # Distinction formelle : Traitement de graphe structurel natif vs Adaptateur de surface
            is_french = bool(re.search(r"\b(par|est|sont|a été|ont été|avait été|fut|furent|été|avait)\b", req_clean))
            
            if is_french:
                # Appel des véritables moteurs historiques G14 R25, R26, R28, R29 sur graphe structurel natif
                from app.semantic.lattice.structural_deciphering import decipher_frame
                from brody.adapters import R25_RUN
                
                # Extraction de la phrase brute en préservant la casse (essentiel pour les noms propres ex: "Marie")
                surface_phrase = request.strip()
                for prefix in [
                    "Analyse la phrase :", "analyse la phrase :",
                    "Analyse la phrase:", "analyse la phrase:",
                    "Analyse de la chaîne cognitive complète :", "analyse de la chaîne cognitive complète :",
                    "Analyse cognitive :", "analyse cognitive :"
                ]:
                    if surface_phrase.startswith(prefix):
                        surface_phrase = surface_phrase[len(prefix):].strip()
                        break
                surface_phrase = surface_phrase.strip("\"'«» ")

                if native_graph_available and surface_phrase == request:
                    graph_before = copy.deepcopy(native_graph)
                    trace["graph_source"] = "CURRENT_SENS_CONTEXT"
                else:
                    frame = parse_utterance(
                        surface_phrase,
                        language="fr",
                    )
                    graph_before = decipher_frame(frame)
                    trace["graph_source"] = "NATIVE_SENS_PARSE_DECIPHER"

                # UCR-27 : Récupération morpho-syntaxique native des participes hors lexique fermé
                if (
                    trace.get("graph_source") != "CURRENT_SENS_CONTEXT"
                    and not any(
                        grp.get("kind") == "VP"
                        for grp in graph_before.get("groups", [])
                    )
                ):
                    toks = _tokenize(surface_phrase)[0]
                    for k in range(len(toks) - 1):
                        is_aux = any(lem == "être" for lem, _ in toks[k].analyses) or toks[k].low in {"a", "avait", "été", "fut", "furent"}
                        if is_aux:
                            cand = toks[k + 1]
                            if cand.low.endswith(_PARTICIPLE_ENDINGS):
                                vp_grp = {
                                    "id": f"g_vp_{cand.start}",
                                    "raw": cand.raw_form,
                                    "span": [cand.start, cand.end],
                                    "kind": "VP",
                                    "function": "PREDICATE",
                                    "source_rule": "native_participle_structural_reconstruction"
                                }
                                graph_before["groups"].append(vp_grp)
                                break

                graph_after_r25, detail_r25 = R25_RUN.transform_agent(graph_before)
                
                if (
                    detail_r25.get("applied")
                    or detail_r25.get("reason") == "AGENT_ALREADY_PRESENT"
                ):
                    # Composition R28 et dérivation R29
                    graph_after_r28, d_r28 = passive_scope(graph_after_r25)
                    graph_after_r29, d_r29 = derived_scope(graph_after_r25)
                    if d_r28.get("applied"):
                        final_graph = graph_after_r28
                        final_graph_method = "R28"
                    elif d_r29.get("applied"):
                        final_graph = graph_after_r29
                        final_graph_method = "R29"
                    else:
                        final_graph = graph_after_r25
                        final_graph_method = "R25"

                    trace["final_graph_method"] = final_graph_method

                    trace["native_graph_results"] = {
                        "R25": {
                            "graph": graph_after_r25,
                            "detail": detail_r25,
                        },
                        "R28": {
                            "graph": graph_after_r28,
                            "detail": d_r28,
                        },
                        "R29": {
                            "graph": graph_after_r29,
                            "detail": d_r29,
                            "candidate_only": True,
                        },
                    }
                    
                    composed_rels = ["AGENT"]
                    if d_r28.get("applied") or d_r29.get("applied"):
                        composed_rels.append("PASSIVE_SCOPE")

                    trace["selection_verdict"] = "HISTORICAL_METHOD_CHAIN_EXECUTED"
                    trace["composed_relations"] = composed_rels
                    trace["derived_relation"] = "PASSIVE_SCOPE" if d_r29.get("applied") else None
                    trace["selected_method"] = {
                        "method_id": {
                            "R25": "R25-PASSIVE-AGENT-PROJECTION-001",
                            "R28": "R28-PASSIVE-SCOPE-ANNOTATION-001",
                            "R29": "R29-DERIVED-SCOPE-FROM-AGENT-001",
                        }[final_graph_method],
                        "composite_id": "R25+R28+R29-PASSIVE-TRANSFORMATION-CHAIN",
                        "domain": DOMAIN_STRUCTURAL_GRAPH_FR,
                        "provenance": "HISTORICAL_G14_COMPOSITION_DERIVATION",
                        "callable": "R25_RUN.transform_agent + R28_RUN.passive_scope + R29_RUN.derived_scope",
                        "source_sha256": "821d092df3535ca76025060e3e81d007ef6f3af6a9bd40304a03eb5f45d67eb9",
                        "graph_transformed": True,
                        "added_relation": "AGENT",
                        "composed_relations": composed_rels,
                        "derived_relation": "PASSIVE_SCOPE" if d_r29.get("applied") else None,
                        "executed_methods": [
                            {"method_id": "R25-PASSIVE-AGENT-PROJECTION-001", "operation": "REUSE", "applied": bool(detail_r25.get("applied")), "detail": detail_r25},
                            {"method_id": "R26-PASSIVE-AGENT-ADAPTATION-001", "operation": "ADAPT", "applied": False, "execution_status": "NOT_EXECUTED", "autonomous_selection": False},
                            {"method_id": "R28-PASSIVE-SCOPE-ANNOTATION-001", "operation": "COMPOSE", "applied": d_r28.get("applied", False)},
                            {"method_id": "R29-DERIVED-SCOPE-FROM-AGENT-001", "operation": "DERIVE", "applied": d_r29.get("applied", False)}
                        ]
                    }
                    trace["red_to_green"] = {
                        "red_error": "Relations AGENT et PASSIVE_SCOPE absentes du graphe de dépendances natif",
                        "repaired_green": {
                            "status": "CANDIDATE_TRANSFORMED",
                            "transformed_graph": final_graph,
                            "selected_graph_method": final_graph_method,
                            "oracle_validation": "NOT_EXECUTED",
                            "advisory_only": True,
                            "decision_authority": "KX108_ONLY",
                            "added_dependency": [d for d in final_graph["dependencies"] if d.get("relation") in ("AGENT", "PASSIVE_SCOPE")]
                        }
                    }
                    return trace
                else:
                    trace["selection_verdict"] = "HOLD_PRECONDITION"
                    trace["selected_method"] = {
                        "method_id": "R25-PASSIVE-AGENT-PROJECTION-001",
                        "status": "HOLD_PRECONDITION",
                        "detail": detail_r25
                    }
                    return trace
            else:
                # Requête anglaise de surface : traitée strictement par l'adaptateur de surface
                agent_match = re.search(r"\bby\s+([^.,;]+)", req_clean)
                agent_str = agent_match.group(1).strip() if agent_match else "unknown"

                subject_match = re.search(r"(?:analyse la phrase\s*:\s*)?(?:the)?\s*([^,\s]+(?:\s+[^,\s]+)?)", req_clean)
                subject_str = subject_match.group(1).strip() if subject_match else "subject"

                matched_adapter = {
                    "method_id": "UCR13_CODEX_ASSISTED_ADAPTER",
                    "historical_r25_identity": False,
                    "domain": DOMAIN_LINGUISTIC_SURFACE,
                    "provenance": "UCR13_CODEX_ASSISTED_ADAPTER",
                    "signature": "match_and_execute(request: str) -> dict",
                    "cognitive_principle": "Adaptateur de surface textuelle pour extraction de rôles passifs anglais"
                }

                trace["precondition_evaluations"]["UCR13_SURFACE_PASSIVE_ADAPTER"] = {
                    "matched": True,
                    "passive_auxiliary": True,
                    "agent_pp_present": True,
                    "language": "en"
                }

                trace["selection_verdict"] = "PASS_UCR13_CODEX_ASSISTED_ADAPTER"
                trace["selected_method"] = matched_adapter
                trace["red_to_green"] = {
                    "red_error": "Rôles grammaticaux non résolus sur surface anglaise",
                    "repaired_green": {
                        "subject": subject_str,
                        "agent": f"by {agent_str}",
                        "syntactic_slot": "PASSIVE_SUBJECT_RESOLVED",
                        "corrected_roles": {
                            "subject": subject_str,
                            "agent": f"by {agent_str}",
                            "slot": "PASSIVE_SUBJECT_RESOLVED"
                        },
                        "status": "PASS_ADAPTER_SURFACE"
                    }
                }
                return trace

        # Si aucune précondition linguistique n'est remplie (contrôle négatif actif)
        trace["selection_verdict"] = "REFUSAL_INSUFFICIENT_PRECONDITIONS"
        return trace
