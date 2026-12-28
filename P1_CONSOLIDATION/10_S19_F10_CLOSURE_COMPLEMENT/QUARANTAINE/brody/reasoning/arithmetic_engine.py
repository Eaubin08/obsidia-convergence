"""brody/reasoning/arithmetic_engine.py — Solveur arithmétique exact déterministe.

Fournit des calculs arithmétiques stricts, reproductibles et vérifiables,
sans arrondi flottant opaque et sans appel à un modèle génératif.
"""
from __future__ import annotations

import ast
import hashlib
import operator
import re
from fractions import Fraction
from typing import Any

from brody.reasoning.contracts import REASONING_BOUNDARY, ReasoningResult

_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_MAX_EXPONENT = 100
_MAX_RESULT_DIGITS = 1000


class ArithmeticEvaluationError(ValueError):
    """Erreur levée lors d'un calcul arithmétique invalide ou non autorisé."""


class ExactArithmeticEvaluator:
    """Solveur d'expressions arithmétiques pures par AST sécurisé."""

    def __init__(self, *, max_exponent: int = _MAX_EXPONENT):
        self.max_exponent = max_exponent

    def evaluate_expression(self, expression: str) -> dict[str, Any]:
        """Évalue une expression arithmétique pure et retourne un résultat prouvable."""
        cleaned = expression.strip()
        if not cleaned:
            raise ArithmeticEvaluationError("EMPTY_EXPRESSION")

        try:
            tree = ast.parse(cleaned, mode="eval")
        except SyntaxError as exc:
            raise ArithmeticEvaluationError(f"SYNTAX_ERROR:{exc.msg}") from exc

        val = self._eval_node(tree.body)

        # Calcul de l'empreinte de preuve
        proof_payload = f"ARITHMETIC_PROOF:{cleaned}={val}"
        proof_hash = hashlib.sha256(proof_payload.encode("utf-8")).hexdigest()

        return {
            "expression": cleaned,
            "result": val,
            "result_str": str(val),
            "is_exact_integer": isinstance(val, int),
            "is_rational": isinstance(val, (int, Fraction)),
            "proof_hash": proof_hash,
            **REASONING_BOUNDARY,
        }

    def _eval_node(self, node: ast.AST) -> int | float | Fraction:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ArithmeticEvaluationError(f"UNSUPPORTED_CONSTANT_TYPE:{type(node.value).__name__}")

        if isinstance(node, ast.UnaryOp):
            op_func = _SAFE_OPERATORS.get(type(node.op))
            if op_func is None:
                raise ArithmeticEvaluationError(f"UNSUPPORTED_UNARY_OPERATOR:{type(node.op).__name__}")
            operand = self._eval_node(node.operand)
            return op_func(operand)

        if isinstance(node, ast.BinOp):
            op_func = _SAFE_OPERATORS.get(type(node.op))
            if op_func is None:
                raise ArithmeticEvaluationError(f"UNSUPPORTED_BINARY_OPERATOR:{type(node.op).__name__}")

            left = self._eval_node(node.left)
            right = self._eval_node(node.right)

            if isinstance(node.op, ast.Pow):
                if isinstance(right, int) and right > self.max_exponent:
                    raise ArithmeticEvaluationError(f"EXPONENT_TOO_LARGE:{right}")
                if isinstance(right, int) and right < 0:
                    return Fraction(1, left ** abs(right))

            if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                if right == 0:
                    raise ArithmeticEvaluationError("ZERO_DIVISION")

            # Maintien de l'exactitude rationnelle pour les divisions entières
            if isinstance(node.op, ast.Div):
                if isinstance(left, int) and isinstance(right, int):
                    if left % right == 0:
                        return left // right
                    return Fraction(left, right)

            res = op_func(left, right)
            if isinstance(res, int) and len(str(res)) > _MAX_RESULT_DIGITS:
                raise ArithmeticEvaluationError("RESULT_OVERFLOW")
            return res

        raise ArithmeticEvaluationError(f"FORBIDDEN_AST_NODE:{type(node).__name__}")


def extract_arithmetic_expression(query: str) -> str | None:
    """Extrait l'expression mathématique d'une requête en langage naturel (FR/EN)."""
    norm = str(query or "").strip()
    # Supprimer les mots de commande usuels
    prefixes = (
        r"^(?:combien\s+font|combien\s+vaut|calcule[rz]?|évalue[rz]?|calculer|évaluer|quelle\s+est\s+la\s+valeur\s+de|quel\s+est\s+le\s+résultat\s+de)\s+",
        r"^(?:calculate|compute|evaluate|what\s+is|how\s+much\s+is)\s+",
    )
    for p in prefixes:
        norm = re.sub(p, "", norm, flags=re.IGNORECASE).strip()

    # Supprimer les signes de ponctuation finale
    norm = norm.rstrip("?.! ")

    # Normalisation des opérateurs verbaux FR/EN vers opérateurs AST
    verbal_ops = (
        (r"\bmultipli[ée]e?s?\s+par\b", "*"),
        (r"\bmultiplied\s+by\b", "*"),
        (r"\bfois\b", "*"),
        (r"\btimes\b", "*"),
        (r"×", "*"),
        (r"\bdivis[ée]e?s?\s+par\b", "/"),
        (r"\bdivided\s+by\b", "/"),
        (r"÷", "/"),
        (r"\badditionn[ée]e?s?\s+[àa]\b", "+"),
        (r"\bplus\b", "+"),
        (r"\bmoins\b", "-"),
        (r"\bminus\b", "-"),
        (r"\bmodulo\b", "%"),
        (r"\bmod\b", "%"),
        (r"\b[àa]\s+la\s+puissance\b", "**"),
        (r"\bto\s+the\s+power\s+of\b", "**"),
        (r"\bpuissance\b", "**"),
        (r"\bau\s+carr[ée]\b", "** 2"),
        (r"\bsquared\b", "** 2"),
        (r"\bau\s+cube\b", "** 3"),
        (r"\bcubed\b", "** 3"),
    )
    for pattern, op in verbal_ops:
        norm = re.sub(pattern, f" {op} ", norm, flags=re.IGNORECASE)

    norm = re.sub(r"\s+", " ", norm).strip()

    # Si ce qui reste ressemble à une expression arithmétique
    if re.search(r"^[0-9\s\+\-\*\/\(\)\.\,\%]+$", norm) and re.search(r"[0-9]", norm):
        # Convertir les virgules décimales si nécessaire
        expr = norm.replace(",", ".")
        return expr
    return None


def solve_arithmetic_query(query: str) -> ReasoningResult:
    """Résout une demande de calcul arithmétique et génère une enveloppe de résultat vérifiable."""
    expr = extract_arithmetic_expression(query)
    evaluator = ExactArithmeticEvaluator()

    if not expr:
        return ReasoningResult(
            reasoning_type="ARITHMETIC",
            status="FAIL_CLOSED",
            query=query,
            result_text="Aucune expression arithmétique valide détectée.",
            restitution_ready=False,
            unknowns=["ARITHMETIC_EXPRESSION_MISSING"],
        )

    try:
        eval_result = evaluator.evaluate_expression(expr)
        result_val = eval_result["result"]
        result_text = f"Le résultat exact de {expr} est {result_val}."

        return ReasoningResult(
            reasoning_type="ARITHMETIC",
            status="SUCCESS",
            query=query,
            result_text=result_text,
            structured_payload=eval_result,
            premises_count=1,
            conclusions_count=1,
            proof_hash=eval_result["proof_hash"],
            restitution_ready=True,
        )
    except ArithmeticEvaluationError as exc:
        return ReasoningResult(
            reasoning_type="ARITHMETIC",
            status="FAIL_CLOSED",
            query=query,
            result_text=f"Calcul arithmétique impossible : {exc}",
            structured_payload={"expression": expr, "error": str(exc)},
            restitution_ready=False,
            unknowns=[f"ARITHMETIC_ERROR:{exc}"],
        )


def find_embedded_arithmetic_expression(query: str) -> dict[str, Any] | None:
    """Détecte une expression mathématique explicite ou un problème arithmétique verbal au sein d'une phrase."""
    q = str(query or "").strip()

    # Masquage des dates ISO (ex: 2026-11-19) pour éviter de les confondre avec des soustractions
    q_no_dates = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", q)

    # 1. Expression directe
    direct = extract_arithmetic_expression(q_no_dates)
    if direct:
        evaluator = ExactArithmeticEvaluator()
        try:
            eval_res = evaluator.evaluate_expression(direct)
            has_epistemic = bool(re.search(
                r"\b(comment\s+(?:le\s+)?sais|how\s+do\s+you\s+know|quelle\s+est\s+ta\s+source|source|certitude|d[\'e]ou|pourquoi|justifie)\b",
                q_no_dates,
                re.IGNORECASE,
            ))
            return {
                "expression": direct,
                "result": eval_res["result"],
                "proof_hash": eval_res["proof_hash"],
                "is_word_problem": False,
                "has_epistemic_inquiry": has_epistemic,
            }
        except Exception:
            pass

    # 2. Expression arithmétique entre parenthèses ou avec opérateurs au milieu de texte
    # Ex: "calculer (25 * 4) + 50 et m'expliquer"
    # Recherche d'expressions du type (25 * 4) + 50 ou 45 * 12 + 180 / 3 ou 2 ** 8 + 14
    math_patterns = (
        r"\([0-9\s\+\-\*\/\*\*\^]+\)(?:\s*(?:\*\*|[\+\-\*\/])\s*[0-9]+)+",
        r"\b[0-9]+(?:\s*(?:\*\*|[\+\-\*\/])\s*[0-9]+)+",
    )
    for mp in math_patterns:
        m = re.search(mp, q_no_dates)
        if m:
            candidate = m.group(0).strip()
            evaluator = ExactArithmeticEvaluator()
            try:
                eval_res = evaluator.evaluate_expression(candidate)
                has_epistemic = bool(re.search(
                    r"\b(comment\s+(?:le\s+)?sais|how\s+do\s+you\s+know|quelle\s+est\s+ta\s+source|source|certitude|d[\'e]ou|pourquoi|justifie)\b",
                    q_no_dates,
                    re.IGNORECASE,
                ))
                return {
                    "expression": candidate,
                    "result": eval_res["result"],
                    "proof_hash": eval_res["proof_hash"],
                    "is_word_problem": False,
                    "has_epistemic_inquiry": has_epistemic,
                }
            except Exception:
                continue

    # 2b. Problème de division à parts égales (ex: "144 paquets répartis en 12 caisses égales, combien ... par caisse ?")
    if re.search(r"\b(?:r[ée]partis?|partag[ée]s?|divis[ée]s?)\s+en\b", q_no_dates, re.I) and re.search(r"\b(?:par\s+[a-zà-ÿ]+|chacun|chaque|égales?|egales?)\b", q_no_dates, re.I):
        nums = [int(n) for n in re.findall(r"\b\d+\b", q_no_dates)]
        if len(nums) >= 2 and nums[1] != 0:
            total, parts = nums[0], nums[1]
            expr = f"{total} / {parts}" if total % parts != 0 else f"{total} // {parts}"
            eval_res = ExactArithmeticEvaluator().evaluate_expression(expr)
            return {
                "expression": expr,
                "result": eval_res["result"],
                "proof_hash": eval_res["proof_hash"],
                "is_word_problem": False,
                "has_epistemic_inquiry": False,
            }

    # 2c. Problème d'accumulation multi-périodes (ex: "produit 37 ... et 28 ... pendant 4 jours, combien ... au total ?")
    if re.search(r"\bpendant\s+\d+\s+", q_no_dates, re.I) and re.search(r"\b(?:au\s+total|total)\b", q_no_dates, re.I):
        nums = [int(n) for n in re.findall(r"\b\d+\b", q_no_dates)]
        if len(nums) == 3:
            expr = f"({nums[0]} + {nums[1]}) * {nums[2]}"
            eval_res = ExactArithmeticEvaluator().evaluate_expression(expr)
            return {
                "expression": expr,
                "result": eval_res["result"],
                "proof_hash": eval_res["proof_hash"],
                "is_word_problem": False,
                "has_epistemic_inquiry": False,
            }

    # 3. Problème arithmétique soustractif en langage naturel (FR & EN)
    has_remainder_inquiry = bool(re.search(
        r"\b(?:combien\s*(?:reste\w*|restent|d\'|de|y\s+a-t-il|sont)?|how\s+many)\b",
        q_no_dates,
        re.IGNORECASE,
    )) and not re.search(r"\b(?:par\s+[a-zà-ÿ]+|au\s+total|pendant)\b", q_no_dates, re.IGNORECASE)
    if has_remainder_inquiry:
        nums = [int(n) for n in re.findall(r"\b\d+\b", q_no_dates)]
        if len(nums) >= 2:
            n1, n2 = nums[0], nums[1]
            total = max(n1, n2)
            subset = min(n1, n2)
            diff = total - subset
            expr = f"{total} - {subset}"
            evaluator = ExactArithmeticEvaluator()
            eval_res = evaluator.evaluate_expression(expr)

            has_epistemic_inquiry = bool(re.search(
                r"\b(comment\s+(?:le\s+)?sais|how\s+do\s+you\s+know|quelle\s+est\s+ta\s+source|d[\'e]ou\s+(?:tiens|le\s+sais)?|certitude|pourquoi|justifie)\b",
                q_no_dates,
                re.IGNORECASE,
            ))

            # Extraction de l'entité restante
            entity_rest = ""
            _stop_ent = {"et", "and", "are", "reste", "restent", "reste-t-il", "restent-ils", "restent-elles", "y", "a", "t", "l", "is", "est", "il", "ils", "sont", "-t-il", "t-il"}
            m_fr = re.search(r"combien\s+(?:reste-t-il|restent-ils|restent-elles|reste|restent|y\s+a-t-il)?\s*(?:d\'|de\s+)?([a-zA-Zà-ÿ_]+(?:\s+[a-zA-Zà-ÿ_]+){0,4}?)(?=\s*(?:et\b|comment\b|d\'ou\b|d\'où\b|pourquoi\b|\?|$))", q_no_dates, re.IGNORECASE)
            if m_fr:
                raw_ent = m_fr.group(1).strip()
                words = [w for w in raw_ent.split() if w.lower() not in _stop_ent and len(w) > 1]
                entity_rest = " ".join(words)
            if not entity_rest:
                m_fr2 = re.search(r"combien\s+(?:reste-t-il|restent-ils|restent-elles|reste|restent|y\s+a-t-il)?\s*(?:d\'|de\s+)?([a-zA-Zà-ÿ_]+(?:\s+[a-zA-Zà-ÿ_]+)?)", q_no_dates, re.IGNORECASE)
                if m_fr2:
                    raw_ent = m_fr2.group(1).strip()
                    words = [w for w in raw_ent.split() if w.lower() not in _stop_ent and len(w) > 1]
                    entity_rest = " ".join(words)
            if not entity_rest:
                m_en = re.search(r"how\s+many\s+([a-zA-Z_]+(?:\s+[a-zA-Z_]+){0,4}?)(?=\s*(?:and\b|how\b|why\b|are\b|is\b|\?|$))", q_no_dates, re.IGNORECASE)
                if m_en:
                    raw_ent = m_en.group(1).strip()
                    words = [w for w in raw_ent.split() if w.lower() not in {"et", "and", "are", "sont", "there", "is", "were"} and len(w) > 1]
                    entity_rest = " ".join(words)

            # Détection de prémisse catégorielle (FR / EN)
            # Ex: "et les autres sont des abeilles", "répartis exclusivement entre fourmis et abeilles", "and the rest are bees"
            has_categorical_premise = bool(re.search(
                r"\b(?:et\s+(?:le\s+reste|les\s+autres)\s+(?:sont|est|seront)|le\s+reste\s+[ée]tant|les\s+autres\s+[ée]tant|r[ée]partis?\s+exclusivement\s+entre|exclusivement\s+r[ée]partis?\s+entre|exclusivement\s+(?:entre|compos[ée]e?s?\s+de)|partitionn[ée]e?s?\s+entre|and\s+the\s+(?:rest|remainder|others)\s+(?:are|is)|with\s+the\s+rest\s+being|divided\s+exclusively\s+between)\b",
                q_no_dates,
                re.IGNORECASE,
            ))

            # Extraction de l'entité totale (ex: "23 agents" -> "agents", "40 véhicules" -> "véhicules")
            m_total_ent = re.search(rf"\b{total}\s+([a-zA-Zà-ÿ_]+)", q_no_dates, re.IGNORECASE)
            total_entity = m_total_ent.group(1).strip() if m_total_ent else "agents"

            # Extraction de l'entité du sous-ensemble (ex: "9 sont des fourmis" -> "fourmis", "15 sont des camions" -> "camions")
            m_sub_ent = re.search(rf"\b{subset}\s+(?:sont\s+(?:des\s+)?|are\s+)?([a-zA-Zà-ÿ_]+)", q_no_dates, re.IGNORECASE)
            subset_entity = m_sub_ent.group(1).strip() if m_sub_ent else "sous-groupe"

            # Détection d'hypothèse manquante : entité restante demandée (ou catégorie non identifiée) sans prémisse de partition
            is_missing_hypothesis = False
            if not has_categorical_premise:
                if (entity_rest and entity_rest.lower() not in total_entity.lower()) or not entity_rest:
                    is_missing_hypothesis = True
                    if not entity_rest:
                        entity_rest = "catégorie inconnue"

            return {
                "expression": expr,
                "result": diff,
                "proof_hash": eval_res["proof_hash"],
                "is_word_problem": True,
                "total": total,
                "total_entity": total_entity,
                "subset": subset,
                "subset_entity": subset_entity,
                "entity_rest": entity_rest,
                "has_categorical_premise": has_categorical_premise,
                "is_missing_hypothesis": is_missing_hypothesis,
                "has_epistemic_inquiry": has_epistemic_inquiry,
            }

    return None

