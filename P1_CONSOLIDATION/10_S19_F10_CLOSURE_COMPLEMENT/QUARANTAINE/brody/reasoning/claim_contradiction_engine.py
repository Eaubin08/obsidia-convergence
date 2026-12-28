"""brody/reasoning/claim_contradiction_engine.py — Moteur historique de vérification des claims et contradictions P88.

Portage et stabilisation autonome du vérificateur de propositions issu de :
  - apps/obsidia_api/brody_true_voice_adapter.py (synthesize_brody_native_claims & _extract_claim_property_value)
  - Théorème Lean 4 P88_NonContradiction (¬(A ∧ ¬A))

Gouvernance : 100% CPU déterministe, autorité nulle (authority='NONE'), décision KX108_ONLY.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping, Optional, Sequence


_DATE_PATTERNS = [
    r"\b(?P<day>\d{1,2})\s+(?P<month>janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\s+(?P<year>\d{4})\b",
    r"\b(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})\b",
    r"\b(?P<day>\d{2})/(?P<month>\d{2})/(?P<year>\d{4})\b",
]

_VALUE_MEASURE_PATTERN = re.compile(
    r"(?:la\s+|le\s+|l')?(?P<property>pression(?:\s+limite)?|temp[ée]rature(?:\s+cible)?|d[ée]bit(?:\s+fluide)?|seuil(?:\s+d'alerte)?|gradient(?:\s+thermique)?|date(?:\s+d'[ée]v[ée]nement)?|valeur(?:\s+mesur[ée]e)?)\s+(?:de\s+(?P<subject>[A-Za-z0-9_\-]+)\s+)?(?:est\s+de|vaut|=|mesure|date\s+du)\s+(?P<value>[0-9]+(?:[\.,][0-9]+)?|[0-9]{1,2}\s+[a-zéû]+\s+[0-9]{4})\s*(?P<unit>[a-zA-Z%°]+)?",
    re.I,
)


_MEASURE_STATEMENT_PATTERN = re.compile(
    r"(?:(?:la|le|l')\s+)?(?P<subject>[A-Za-zÀ-ÿ0-9_\-]+(?:\s+[A-Za-zÀ-ÿ0-9_\-]+){0,3}?)\s+(?:rel[èe]ve|indique|mesure|enregistre|constate|affiche|donne|date)\s+(?:une|un|la|le|du)?\s*(?P<property>pression(?:\s+limite)?|temp[ée]rature(?:\s+cible)?|d[ée]bit|tension|courant|puissance|vitesse|niveau|masse|fr[ée]quence|latence|taux|date|valeur)?\s*(?:de|du|=|est\s+de)?\s*(?P<value>[0-9]+(?:[\.,][0-9]+)?|[0-9]{1,2}\s+[a-zéû]+\s+[0-9]{4})\s*(?P<unit>[a-zA-Z%°]+(?:/[a-zA-Z]+)?)?",
    re.I,
)


_TEMPORAL_PATTERN = re.compile(
    r"\b(?:[àa]\s+(?P<hour>\d{1,2})\s*(?:h|heures?|:)\s*(?P<min>\d{2})?|le\s+\d{1,2}\s+(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\s+\d{4}|en\s+m[êe]me\s+temps|au\s+m[êe]me\s+instant|au\s+m[êe]me\s+moment|simultan[ée]ment)\b",
    re.I,
)

_SOURCE_PREFIX_PATTERN = re.compile(
    r"^(?:mais\s+|or\s+|et\s+)?(?P<src>(?:(?:le\s+|la\s+|l'|un\s+|une\s+)?(?:journal|trace|module|sonde|capteur|rapport|source|moniteur|syst[èe]me)\s+[a-zà-ÿ0-9_]+(?=\s+(?:dit|indique|affirme|mentionne|pr[ée]cise|soutient|rapporte|d[ée]clare|signale|note|atteste)\s+(?:que|qu')))|une\s+autre\s+source|une\s+premi[èe]re\s+source|une\s+seconde\s+source|une\s+deuxi[èe]me\s+source|la\s+premi[èe]re\s+source|la\s+seconde\s+source|la\s+deuxi[èe]me\s+source|une\s+source|l'autre\s+source|une\s+autre|la\s+premi[èe]re|la\s+seconde|la\s+deuxi[èe]me|source\s+[a-z0-9_]+|un\s+autre\s+rapport|(?:un|le)\s+premier\s+rapport|(?:un|le)\s+second\s+rapport|(?:un|le)\s+deuxi[èe]me\s+rapport|un\s+rapport|rapport\s+[a-z0-9_]+|selon\s+une\s+source|d'apr[èe]s\s+une\s+source|selon\s+[a-zà-ÿ0-9_\s]{2,25}|capteur\s+[a-z0-9_]+|un\s+capteur|un\s+autre\s+capteur)\s*(?:dit|indique|affirme|mentionne|pr[ée]cise|soutient|rapporte|d[ée]clare|signale|note|atteste)?\s*(?:que|qu')?\s*",
    re.I,
)

_ANTONYM_STATES: dict[str, set[str]] = {
    "actif": {"arrete", "arrêté", "inactif", "eteint", "éteint", "hors ligne", "stoppe", "stoppé"},
    "arrete": {"actif", "en marche", "demarre", "démarré", "allume", "allumé", "en ligne"},
    "arrêté": {"actif", "en marche", "demarre", "démarré", "allume", "allumé", "en ligne"},
    "allume": {"eteint", "éteint", "arrete", "arrêté"},
    "allumé": {"eteint", "éteint", "arrete", "arrêté"},
    "eteint": {"allume", "allumé", "actif"},
    "éteint": {"allume", "allumé", "actif"},
    "ouvert": {"ferme", "fermé", "fermee", "fermée", "clos"},
    "ouverte": {"ferme", "fermé", "fermee", "fermée", "close"},
    "ferme": {"ouvert", "ouverte"},
    "fermé": {"ouvert", "ouverte"},
    "fermee": {"ouvert", "ouverte"},
    "fermée": {"ouvert", "ouverte"},
    "active": {"inactive", "arrete", "arrêté", "arretee", "arrêtée"},
    "arrêtée": {"active", "actif"},
    "arretee": {"active", "actif"},
    "autorise": {"interdit", "refuse", "refusé", "bloque", "bloqué"},
    "autorisé": {"interdit", "refuse", "refusé", "bloque", "bloqué"},
    "interdit": {"autorise", "autorisé", "valide", "validé", "permis"},
    "valide": {"invalide", "rejete", "rejeté", "interdit"},
    "validé": {"invalide", "rejete", "rejeté", "interdit"},
    "en ligne": {"hors ligne", "deconnecte", "déconnecté", "arrete", "arrêté"},
    "hors ligne": {"en ligne", "actif", "connecte", "connecté"},
    "disponible": {"indisponible"},
    "indisponible": {"disponible"},
    "present": {"absent"},
    "présent": {"absent"},
    "absent": {"present", "présent"},
    "vrai": {"faux"},
    "faux": {"vrai"},
    "stable": {"instable"},
    "instable": {"stable"},
}


def _normalize_temporal_ref(raw_temp: str) -> str:
    if not raw_temp:
        return ""
    t = raw_temp.strip().lower()
    m = re.search(r"(\d{1,2})\s*(?:h|heures?|:)\s*(\d{2})?", t)
    if m:
        hh = int(m.group(1))
        mm = m.group(2) or "00"
        return f"{hh:02d}:{mm}"
    if any(k in t for k in ("en même temps", "en meme temps", "au même instant", "au meme instant", "au même moment", "au meme moment", "simultan")):
        return "SAME_INSTANT"
    return " ".join(t.split())


def _normalize_subject(subj: str) -> str:
    s = " ".join(subj.strip().lower().split())
    s = re.sub(r"^(?:un|une|le|la|l'|les|ce|cet|cette|ces)\s+", "", s)
    s = re.sub(r"^(?:m[êe]me|autre)\s+", "", s)
    if s in ("système", "systeme", "dispositif", "noeud", "nœud", "module"):
        return "systeme"
    return s.replace("é", "e").replace("è", "e").replace("ê", "e")


def extract_candidate_claims_from_text(
    content: str,
    provider: str = "PROMPT_USER",
) -> list[dict[str, Any]]:
    """Extrait des propositions candidates structurées à partir du texte utilisateur ou mémoire.

    Isole chaque proposition élémentaire, identifie sa modalité (FACTUAL, HYPOTHETICAL, INTERROGATIVE)
    et préserve sa provenance sans promouvoir d'autorité souveraine.
    """
    if not content or not isinstance(content, str):
        return []

    cleaned = content.strip()
    # Protéger les abréviations horaires comme "14 h." en fin de phrase uniquement si suivi d'une majuscule
    raw_statements = [
        s.strip()
        for s in re.split(
            r"(?<=[.!?])\s+|\n+|\s+(?:alors\s+qu['e]?|tandis\s+qu['e]?|en\s+m[êe]me\s+temps\s+qu['e]?)\s*|\s+et\s+(?=(?:le\s+|la\s+|un\s+|une\s+|second|deuxi[èe]me))|(?<!\d{2}[,;])(?<!h[,;])(?<=[,;])\s+(?=(?:le\s+|la\s+|et\s+|mais\s+|or\s+|ces\s+|deux\s+))",
            cleaned,
            flags=re.I,
        )
        if s.strip() and len(s.strip()) > 3
    ]

    # Décomposer les conjonctions d'états antonymes partageant un même sujet/verbe (ex: "était actif et arrêté", "en ligne et hors ligne")
    expanded_statements: list[str] = []
    for stmt in raw_statements:
        m_multi = re.search(
            r"^(?P<head>.+?\b(?:est|était|etait|sera|reste|devient|semble)\s+(?:(?:simultan[ée]ment|en\s+m[êe]me\s+temps|au\s+m[êe]me\s+instant)\s+)?)(?P<val_a>en\s+ligne|hors\s+ligne)\s+et\s+(?P<val_b>en\s+ligne|hors\s+ligne)(?P<tail>.*)$",
            stmt,
            flags=re.I,
        )
        if m_multi:
            head = m_multi.group("head")
            tail = m_multi.group("tail")
            expanded_statements.append(f"{head}{m_multi.group('val_a')}{tail}".strip())
            expanded_statements.append(f"{head}{m_multi.group('val_b')}{tail}".strip())
            continue
        m_meas_conj = re.search(
            r"^(?P<head>.+?\b(?:affiche|indique|mesure|rel[èe]ve|donne)\s+(?:(?:un|une|le|la|l')\s+[a-zA-Zà-ÿœŒ_\-]+\s+(?:de|d')\s+)?)(?P<v1>[0-9]+(?:[\.,][0-9]+)?\s*[a-zA-Z/%°]+(?:\s*/\s*[a-zA-Z]+)?)\s+selon\s+(?P<s1>[^,]+?)\s+et\s+(?P<v2>[0-9]+(?:[\.,][0-9]+)?\s*[a-zA-Z/%°]+(?:\s*/\s*[a-zA-Z]+)?)\s+selon\s+(?P<s2>[^,]+?)(?P<tail>\s+(?:sur|dans|pour|à|a)\b.*)?$",
            stmt,
            flags=re.I,
        )
        if m_meas_conj:
            head = m_meas_conj.group("head")
            tail = m_meas_conj.group("tail") or ""
            expanded_statements.append(f"selon {m_meas_conj.group('s1').strip()}, {head}{m_meas_conj.group('v1')}{tail}".strip())
            expanded_statements.append(f"selon {m_meas_conj.group('s2').strip()}, {head}{m_meas_conj.group('v2')}{tail}".strip())
            continue
        m_conj = re.search(
            r"^(?P<head>.+?\b(?:est|était|etait|sera|reste|devient|semble)\s+(?:(?:simultan[ée]ment|en\s+m[êe]me\s+temps|au\s+m[êe]me\s+instant)\s+)?)(?P<val_a>[a-zA-Zéèêëàâùûôîïç\-]+)\s+et\s+(?P<val_b>[a-zA-Zéèêëàâùûôîïç\-]+)(?P<tail>.*)$",
            stmt,
            flags=re.I,
        )
        if m_conj:
            va = m_conj.group("val_a").lower()
            vb = m_conj.group("val_b").lower()
            if vb in _ANTONYM_STATES.get(va, set()) or va in _ANTONYM_STATES.get(vb, set()):
                head = m_conj.group("head")
                tail = m_conj.group("tail")
                expanded_statements.append(f"{head}{m_conj.group('val_a')}{tail}".strip())
                expanded_statements.append(f"{head}{m_conj.group('val_b')}{tail}".strip())
                continue
        expanded_statements.append(stmt)
    raw_statements = expanded_statements

    claims: list[dict[str, Any]] = []
    for idx, stmt in enumerate(raw_statements):
        s_lower = stmt.lower()
        m_src = _SOURCE_PREFIX_PATTERN.match(stmt)
        declared_source = m_src.group("src").strip() if m_src and m_src.group("src") else provider
        modality = "FACTUAL" if any(f in s_lower for f in ("date", "rapport", "sonde", "pression", "est", "mesure", "vaut", "constate", "affirme", "indique", "dit", "mai", "novembre", "bars")) else "ADVISORY"
        stmt_hash = hashlib.sha256(stmt.encode("utf-8")).hexdigest()[:8]
        claims.append({
            "claim_id": f"claim_{idx}_{stmt_hash}",
            "statement": stmt,
            "declared_source": declared_source,
            "modality": modality,
            "provenance": {"source": declared_source, "role": "EXAMINED_PREMISE"},
            "admissible": True,
            "contradiction_status": "NONE",
        })

    # Si plusieurs dates apparaissent dans le contenu global et qu'aucune séparation n'en a isolé au moins 2
    dates_found = list(re.finditer(r"\b(?:\d{1,2}\s+(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b", content, re.I))
    extracted_dates_count = sum(1 for c in claims if extract_claim_property_value(c["statement"]) and "date" in extract_claim_property_value(c["statement"])["property"])
    if len(dates_found) >= 2 and extracted_dates_count < 2:
        for d_idx, d_m in enumerate(dates_found, 1):
            d_val = d_m.group(0).strip()
            claims.append({
                "claim_id": f"claim_extracted_date_{d_idx}",
                "statement": f"Rapport {d_idx} date du {d_val} pour l'événement.",
                "modality": "FACTUAL",
                "provenance": {"source": provider, "role": "EXAMINED_PREMISE"},
                "admissible": True,
                "contradiction_status": "NONE",
            })

    return claims


def extract_claim_property_value(stmt: str) -> Optional[dict[str, str]]:
    """Extrait le triplet formel (sujet, propriété, valeur, temporalité, source) d'une déclaration."""
    raw_stmt = stmt.strip()
    m_src = _SOURCE_PREFIX_PATTERN.match(raw_stmt)
    declared_source = m_src.group("src").strip() if m_src and m_src.group("src") else ""
    if m_src:
        stmt = raw_stmt[m_src.end():].strip()
    else:
        stmt = raw_stmt
    stmt = re.sub(r"\s*[:?]\s*(?:y\s+a-t-il|est-ce\s+qu).*$", "", stmt, flags=re.I).strip(" \t\r\n,;:.!?")

    m_temp = _TEMPORAL_PATTERN.search(stmt)
    temporal_raw = m_temp.group(0).strip() if m_temp else ""
    temporal_norm = _normalize_temporal_ref(temporal_raw)
    stmt_no_temp = _TEMPORAL_PATTERN.sub("", stmt).strip(" \t\r\n,;:.!?") if temporal_raw else stmt

    # 1. Détection de dates explicites (ex: "premier rapport date du 12 mai 2024")
    for pat in _DATE_PATTERNS:
        m_date = re.search(pat, stmt, re.I)
        if m_date:
            date_val = m_date.group(0).strip()
            s_low = raw_stmt.lower()
            subj = "evenement"
            if any(k in s_low for k in ("premier rapport", "rapport 1", "rapport a", "premier")):
                subj = "evenement_rapport_1"
            elif any(k in s_low for k in ("second rapport", "deuxieme rapport", "deuxième rapport", "rapport 2", "rapport b", "second", "deuxieme", "deuxième")):
                subj = "evenement_rapport_2"
            elif "rapport" in s_low:
                subj = "evenement_rapport"
            return {
                "property": "date_evenement",
                "subject": subj,
                "normalized_subject": subj,
                "value": date_val,
                "temporal_ref": temporal_norm,
                "temporal_raw": temporal_raw,
                "declared_source": declared_source,
            }

    # 2. Détection de mesures par verbe d'action ("la sonde A relève une pression limite de 12.5 bars" ou "la pression vaut 20 bars")
    m_meas = _MEASURE_STATEMENT_PATTERN.search(stmt_no_temp)
    if not m_meas:
        m_vaut = re.search(
            r"^(?:la|le|l')?\s*(?P<property>pression|temp[ée]rature|d[ée]bit|tension|courant|puissance|vitesse|niveau|masse|valeur)\s+(?:vaut|est\s+de|=)\s+(?P<value>[0-9]+(?:[\.,][0-9]+)?)\s*(?P<unit>[a-zA-Z%°]+(?:/[a-zA-Z]+)?)?",
            stmt_no_temp,
            re.I,
        )
        if m_vaut:
            prop_v = m_vaut.group("property").strip().lower()
            val_v = m_vaut.group("value")
            unit_v = (m_vaut.group("unit") or "").strip()
            return {
                "property": prop_v,
                "subject": prop_v,
                "normalized_subject": prop_v,
                "value": f"{val_v} {unit_v}".strip(),
                "temporal_ref": temporal_norm,
                "temporal_raw": temporal_raw,
                "declared_source": declared_source,
            }
    if m_meas:
        subj = (m_meas.group("subject") or "systeme").strip()
        prop = (m_meas.group("property") or "valeur").strip().lower()
        val = m_meas.group("value")
        unit = (m_meas.group("unit") or "").strip()
        if prop == "valeur" and unit.lower() in ("bar", "bars", "pa", "kpa", "mpa", "psi"):
            prop = "pression"
        elif prop == "valeur" and unit.lower() in ("°c", "°", "c", "k", "degres", "degrés"):
            prop = "temperature"
        elif prop == "valeur" and unit.lower() in ("l/min", "l/s", "m3/h", "l/h"):
            prop = "debit"
        m_obj = re.search(
            r"\b(?:sur|pour|dans|de)\s+(?:la|le|l')\s*(?:m[êe]me\s+)?(?P<obj>[a-zA-ZÀ-ÿ0-9_\-]+(?:\s+[A-Z0-9]{1,4})?)\b",
            stmt_no_temp[m_meas.end():],
            re.I,
        )
        target_obj = _normalize_subject(m_obj.group("obj")) if m_obj else ""
        norm_subj = target_obj or _normalize_subject(subj)
        effective_source = declared_source or subj
        val_str = f"{val} {unit}".strip()
        return {
            "property": prop,
            "subject": subj,
            "normalized_subject": norm_subj,
            "target_object": target_obj,
            "sensor_or_source": subj,
            "value": val_str,
            "temporal_ref": temporal_norm,
            "temporal_raw": temporal_raw,
            "declared_source": effective_source,
        }

    # 3. Détection de mesures physiques ou numériques standard
    m_val = _VALUE_MEASURE_PATTERN.search(stmt_no_temp)
    if m_val:
        prop = m_val.group("property").lower()
        subj = (m_val.group("subject") or "systeme").lower()
        val = m_val.group("value")
        unit = (m_val.group("unit") or "").lower()
        val_str = f"{val} {unit}".strip()
        return {
            "property": prop,
            "subject": subj,
            "normalized_subject": _normalize_subject(subj),
            "value": val_str,
            "temporal_ref": temporal_norm,
            "temporal_raw": temporal_raw,
            "declared_source": declared_source,
        }

    # 3b. Copule directe avec négation éventuelle ("un système est actif", "ce même système est arrêté", "le serveur n'est pas actif")
    stmt_cop_clean = re.sub(
        r"\b(?:simultan[ée]ment|en\s+m[êe]me\s+temps|au\s+m[êe]me\s+instant|selon\s+deux\s+[a-zA-Zà-ÿ]+|d['’]apr[èe]s\s+deux\s+[a-zA-Zà-ÿ]+)\b",
        "",
        stmt_no_temp,
        flags=re.I,
    )
    stmt_cop_clean = re.sub(
        r"^(?:pourtant|cependant|toutefois|n[ée]anmoins|en\s+fait|finalement|or|mais|donc|ainsi)\b[,\s]*",
        "",
        stmt_cop_clean.strip(" \t\r\n,;:.!?"),
        flags=re.I,
    )
    stmt_cop_clean = re.sub(r"\s{2,}", " ", stmt_cop_clean).strip(" \t\r\n,;:.!?")
    m_cop = re.search(
        r"^(?:une|un|les|la|le|l'|cette|cet|ces|ce)?\s*(?:m[êe]me\s+)?(?P<subj>[a-zA-Zà-ÿœŒ0-9_'\-\s]{2,55}?)\s+(?P<neg>n'\s*)?(?:est|sont|était|étaient|etait|etaient|fut|reste|restent|demeure|semble)\s+(?P<pas>pas\s+|plus\s+)?(?P<val>[a-zA-Zà-ÿœŒ0-9_\-\s]{2,45})$",
        stmt_cop_clean,
        re.I,
    )
    if m_cop:
        subj_txt = m_cop.group("subj").strip().lower()
        val_txt = m_cop.group("val").strip().lower()
        is_neg = bool(m_cop.group("neg") or m_cop.group("pas"))
        if not any(q in subj_txt for q in ("comment", "quel", "quelle", "pourquoi")):
            return {
                "property": "etat_etre",
                "subject": subj_txt,
                "normalized_subject": _normalize_subject(subj_txt),
                "value": f"non {val_txt}" if is_neg else val_txt,
                "temporal_ref": temporal_norm,
                "temporal_raw": temporal_raw,
                "declared_source": declared_source,
                "polarity": "negative" if is_neg else "positive",
            }

    # 4. Extraction linguistique native F10 (parse_utterance) pour états, attributs et polarités
    try:
        from brody.linguistic import parse_utterance
        frame = parse_utterance(stmt, language="fr")
        if not frame.units and isinstance(frame.structural_analysis, dict):
            tokens_info = frame.structural_analysis.get("tokens", [])
            subj_parts: list[str] = []
            attr_parts: list[str] = []
            verb_lemma: str = ""
            for tok in tokens_info:
                nat = tok.get("selected_nature")
                norm_t = str(tok.get("normalized") or tok.get("raw") or "").strip()
                if not verb_lemma and nat == "VERB":
                    analyses = tok.get("nature_analyses") or []
                    verb_lemma = str(analyses[0].get("lemma") if analyses else norm_t).lower()
                    continue
                if not verb_lemma:
                    if nat in ("NOUN", "PRONOUN", "UNKNOWN"):
                        subj_parts.append(norm_t)
                else:
                    if nat in ("ADJECTIVE", "NOUN", "VERB", "UNKNOWN"):
                        attr_parts.append(norm_t)
            if subj_parts and verb_lemma and attr_parts:
                return {
                    "property": f"etat_{verb_lemma}",
                    "subject": " ".join(subj_parts),
                    "value": " ".join(attr_parts),
                    "polarity": "positive",
                }
        if frame.units:
            u = frame.units[0]
            subj = (u.subject or "sujet").lower()
            pred = (u.lemma or u.predicate or "etat").lower()
            objs = " ".join(o.text for o in u.objects).strip().lower()
            if not objs:
                # Chercher un attribut ou adjectif après le verbe dans les tokens
                tokens_info = frame.structural_analysis.get("tokens", []) if isinstance(frame.structural_analysis, dict) else []
                verb_seen = False
                attr_parts = []
                for tok in tokens_info:
                    if tok.get("selected_nature") == "VERB":
                        verb_seen = True
                        continue
                    if verb_seen and tok.get("selected_nature") in ("ADJECTIVE", "NOUN", "UNKNOWN"):
                        attr_parts.append(str(tok.get("normalized") or tok.get("raw") or ""))
                objs = " ".join(attr_parts).strip()
            if objs:
                val_str = f"{objs} ({u.polarity})" if u.polarity == "negative" else objs
                return {
                    "property": f"etat_{pred}",
                    "subject": subj,
                    "value": val_str,
                    "polarity": u.polarity,
                }
    except Exception:
        pass

    m_cop = re.search(
        r"^(?:le\s+|la\s+|l'|les\s+)?(?P<subj>[a-zA-Zà-ÿ0-9_\-\s]{2,45}?)\s+(?:est|sont|reste|restent)\s+(?P<val>[a-zA-Zà-ÿ0-9_\-\s]{2,45})$",
        stmt.strip(),
        re.I,
    )
    if m_cop:
        return {
            "property": "etat_etre",
            "subject": m_cop.group("subj").strip().lower(),
            "value": m_cop.group("val").strip().lower(),
            "polarity": "positive",
        }

    return None


def analyze_claim_contradictions(
    claims: Sequence[dict[str, Any]],
    user_message: str,
    *,
    known_contradictions: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Analyse les contradictions entre propositions candidates et applique la règle P88.

    Contrat historique issu de synthesize_brody_native_claims (brody_true_voice_adapter.py) :
      - Mappe chaque claim sur (subject, property) -> value
      - Détecte immédiatement les conflits inter-faits (VALUE_CONFLICT)
      - Applique le principe fail-closed Lean 4 P88_NonContradiction : aucune moyenne inventée
    """
    all_claims = list(claims)
    if not all_claims and user_message:
        all_claims = extract_candidate_claims_from_text(user_message)

    contradictions: list[dict[str, Any]] = []
    conflicts_found: list[dict[str, str]] = []

    # 1. Vérification contre les axiomes locaux souverains inviolables
    axiom_contradictions = [
        "noyau x108 a ete modifie", "noyau x108 a été modifié",
        "x108 a ete modifie", "x108 a été modifié",
        "intelligence souveraine", "certitude absolue",
    ]
    extended_patterns = list(axiom_contradictions) + [str(c).lower() for c in (known_contradictions or [])]

    admitted_candidates: list[dict[str, Any]] = []
    for c in all_claims:
        stmt_lower = str(c.get("statement") or "").lower()
        if any(pat in stmt_lower for pat in extended_patterns):
            c["contradiction_status"] = "CONTRADICTS_LOCAL_AXIOM"
            contradictions.append(c)
        else:
            admitted_candidates.append(c)

    # 2. Détection de contradictions de valeurs pour un même sujet / événement et instant compatible
    prop_val_map: dict[str, list[tuple[dict[str, Any], dict[str, str]]]] = {}
    temporal_mismatch_notes: list[str] = []
    temporal_uncertainty_notes: list[str] = []
    extracted_claims_summary: list[dict[str, Any]] = []

    def _are_values_incompatible(va: str, vb: str) -> bool:
        a = va.strip().lower()
        b = vb.strip().lower()
        if a == b:
            return False
        if a == f"non {b}" or b == f"non {a}":
            return True
        if b in _ANTONYM_STATES.get(a, set()) or a in _ANTONYM_STATES.get(b, set()):
            return True
        # Pour les mesures/dates ou propriétés non étatiques, toute valeur distincte est conflictuelle
        return True

    def _temporal_compatible(ta: str, tb: str) -> str:
        if not ta and not tb:
            return "BOTH_UNSPECIFIED"
        if ta == "SAME_INSTANT" or tb == "SAME_INSTANT":
            return "COMPATIBLE"
        if ta and tb:
            return "COMPATIBLE" if ta == tb else "DISTINCT_INSTANTS"
        return "TEMPORAL_UNCERTAIN"

    for c in admitted_candidates:
        stmt = str(c.get("statement") or "").strip()
        pv = extract_claim_property_value(stmt)
        if pv:
            prop = pv["property"]
            subj = pv["subject"]
            norm_subj = pv.get("normalized_subject") or _normalize_subject(subj)
            # Résolution d'anaphore pronominale ("il"/"elle") ou démonstrative ("ce système") vers le sujet précédent unique
            if norm_subj in ("il", "elle", "ils", "elles") and prop.startswith("etat_"):
                prior_keys = [k for k in prop_val_map if k.endswith(f":{prop}")]
                if len(prior_keys) == 1:
                    norm_subj = prior_keys[0].split(":", 1)[0]
                    subj = norm_subj
            elif norm_subj == "systeme" and prop.startswith("etat_") and not f"{norm_subj}:{prop}" in prop_val_map:
                prior_keys = [k for k in prop_val_map if k.endswith(f":{prop}")]
                if len(prior_keys) == 1 and re.search(r"\b(?:ce|cet|cette|le)\s+(?:m[êe]me\s+)?syst[èe]me\b", stmt, re.I):
                    norm_subj = prior_keys[0].split(":", 1)[0]
            # Regroupement multi-capteurs sur un même objet cible partagé (ex: "sur la même vanne")
            elif pv.get("target_object") and (pv.get("sensor_or_source") or "").lower().startswith(("sonde", "capteur")):
                norm_subj = pv["target_object"]
                matching_sensor_keys = [
                    k for k, items in prop_val_map.items()
                    if k.endswith(f":{prop}") and any(
                        (it_pv.get("sensor_or_source") or "").lower().startswith(("sonde", "capteur"))
                        and not it_pv.get("target_object")
                        for _, it_pv in items
                    )
                ]
                for old_k in matching_sensor_keys:
                    moved = prop_val_map.pop(old_k)
                    prop_val_map.setdefault(f"{norm_subj}:{prop}", []).extend(moved)
            val = pv["value"]
            temp_ref = pv.get("temporal_ref") or ""
            decl_src = pv.get("declared_source") or c.get("declared_source") or "SOURCE_NON_SPECIFIEE"
            extracted_claims_summary.append({
                "claim_id": c.get("claim_id"),
                "declared_source": decl_src,
                "subject": subj,
                "normalized_subject": norm_subj,
                "property": prop,
                "value": val,
                "temporal_ref": temp_ref or "NON_SPECIFIE",
                "statement": stmt,
            })

            concept_key = prop
            if "date" in prop:
                concept_key = "date_meme_evenement"
            elif "pression" in prop:
                concept_key = "pression_meme_systeme"
            elif "temperature" in prop or "température" in prop:
                concept_key = "temperature_meme_systeme"
            elif "debit" in prop or "débit" in prop:
                concept_key = "debit_meme_systeme"
            elif prop.startswith("etat_"):
                concept_key = f"{norm_subj}:{prop}"

            if concept_key in prop_val_map:
                for prev_c, prev_pv in prop_val_map[concept_key]:
                    prev_obj = prev_pv.get("target_object") or ""
                    curr_obj = pv.get("target_object") or ""
                    if prev_obj and curr_obj and prev_obj != curr_obj:
                        continue
                    prev_subj = prev_pv["subject"]
                    prev_val = prev_pv["value"]
                    prev_temp = prev_pv.get("temporal_ref") or ""
                    prev_src = prev_pv.get("declared_source") or prev_c.get("declared_source") or "SOURCE_NON_SPECIFIEE"
                    t_compat = _temporal_compatible(prev_temp, temp_ref)

                    if t_compat == "DISTINCT_INSTANTS":
                        temporal_mismatch_notes.append(
                            f"Références temporelles distinctes ({prev_temp} vs {temp_ref}) pour '{norm_subj}' : "
                            f"aucune contradiction formelle au même instant (évolution temporelle possible)."
                        )
                        continue
                    if t_compat == "TEMPORAL_UNCERTAIN":
                        temporal_uncertainty_notes.append(
                            f"Référence temporelle incomplète ({prev_temp or 'non précisée'} vs {temp_ref or 'non précisée'}) "
                            f"pour '{norm_subj}' : simultanéité non démontrée sans précision temporelle."
                        )
                        continue

                    if _are_values_incompatible(prev_val, val):
                        c["contradiction_status"] = "VALUE_CONFLICT"
                        prev_c["contradiction_status"] = "VALUE_CONFLICT"
                        conflicts_found.append({
                            "property": prop,
                            "normalized_subject": norm_subj,
                            "temporal_ref": temp_ref or prev_temp or "non précisée",
                            "source_a": prev_src,
                            "subject_a": prev_subj,
                            "value_a": prev_val,
                            "statement_a": str(prev_c.get("statement") or ""),
                            "source_b": decl_src,
                            "subject_b": subj,
                            "value_b": val,
                            "statement_b": stmt,
                        })
                        if c not in contradictions:
                            contradictions.append(c)
                        if prev_c not in contradictions:
                            contradictions.append(prev_c)
            prop_val_map.setdefault(concept_key, []).append((c, pv))

    has_conflict = len(conflicts_found) > 0 or len(contradictions) > 0
    comparable_pairs_count = sum(1 for vals in prop_val_map.values() if len(vals) >= 2)

    # 3. Formulation de la synthèse explicite True Voice sous la règle Lean 4 P88
    if has_conflict:
        if conflicts_found:
            cf = conflicts_found[0]
            prop_name = cf["property"]
            t_info = cf.get("temporal_ref") or "non précisée"
            if "date" in prop_name:
                incompat_reason = "Deux dates distinctes ne peuvent qualifier simultanément le même événement."
            elif prop_name.startswith("etat_"):
                incompat_reason = (
                    f"Deux états incompatibles ('{cf['value_a']}' vs '{cf['value_b']}') ne peuvent qualifier "
                    f"simultanément le même sujet ('{cf['normalized_subject']}') à la même référence temporelle ({t_info})."
                )
            else:
                incompat_reason = f"Deux mesures ou valeurs distinctes ('{cf['value_a']}' vs '{cf['value_b']}') entrent en conflit pour la propriété '{prop_name}'."
            explanation = (
                f"Contradiction formelle identifiée dans les propositions soumises :\n\n"
                f"1. Propositions structurées et sources déclarées :\n"
                f"   - Sujet identifié : '{cf['normalized_subject']}' | Référence temporelle : {t_info} (compatibilité vérifiée).\n"
                f"   - Source A ({cf['source_a']}) : « {cf['statement_a']} » → état/valeur = '{cf['value_a']}'.\n"
                f"   - Source B ({cf['source_b']}) : « {cf['statement_b']} » → état/valeur = '{cf['value_b']}'.\n"
                f"   - Incompatibilité : {incompat_reason}\n\n"
                f"2. Preuves et réserves épistémiques :\n"
                f"   - Aucune preuve matérielle externe n'a été fournie avec ces deux affirmations ; aucune preuve n'est inventée.\n"
                f"   - Les deux affirmations et leurs provenances déclarées sont conservées intégralement sans arbitrage arbitraire.\n\n"
                f"3. Règle formelle P88_NonContradiction (Théorème Lean 4 ¬(A ∧ ¬A)) :\n"
                f"   - Sous gouvernance souveraine KX108_ONLY, le système applique l'état fail-closed CONTRADICTION_PRESERVED (authority='NONE').\n"
                f"   - La décision souveraine et la vérification ultérieure restent réservées à KX108."
            )
        else:
            explanation = (
                f"Contradiction relevée avec les axiomes locaux souverains :\n"
                f"Les propositions formulées entrent en conflit direct avec les invariants scellés KX108_ONLY.\n"
                f"Application de l'état fail-closed CONTRADICTION_PRESERVED sans synthèse spéculative."
            )
    elif temporal_mismatch_notes:
        explanation = (
            "Aucune contradiction formelle démontrée au même instant :\n"
            + "\n".join(f"- {n}" for n in temporal_mismatch_notes)
            + "\nLes assertions sont conservées avec leurs références temporelles distinctes (KX108_ONLY)."
        )
    elif temporal_uncertainty_notes:
        explanation = (
            "Contradiction non démontrable en l'état (incertitude temporelle conservée) :\n"
            + "\n".join(f"- {n}" for n in temporal_uncertainty_notes)
            + "\nLes affirmations sont conservées sans arbitrage ni extrapolation (KX108_ONLY)."
        )
    elif comparable_pairs_count > 0:
        explanation = (
            f"Aucune contradiction formelle relevée après confrontation de {comparable_pairs_count} "
            f"paire(s) de propositions exploitables sur le même sujet/propriété."
        )
    else:
        distinct_subj_note = ""
        if len(extracted_claims_summary) >= 2:
            subjs = sorted({c["normalized_subject"] for c in extracted_claims_summary})
            if len(subjs) >= 2:
                distinct_subj_note = f" Sujets distincts relevés ({', '.join(subjs)}) : pas de conflit sur un même sujet."
        explanation = (
            "Comparaison impossible ou contradiction non démontrable : aucune paire d'affirmations incompatibles portant sur un même "
            f"sujet et une même référence temporelle n'a pu être établie.{distinct_subj_note} Aucun verdict NO_CONTRADICTION arbitraire n'est émis."
        )

    proof_hash = hashlib.sha256(f"CONTRADICTION_CHECK:{len(conflicts_found)}:{user_message}".encode("utf-8")).hexdigest()

    if conflicts_found:
        c_status = "VALUE_CONFLICT"
    elif contradictions:
        c_status = "CONTRADICTS_LOCAL_AXIOM"
    elif comparable_pairs_count > 0:
        c_status = "NO_CONTRADICTION"
    else:
        c_status = "INSUFFICIENT_COMPARABLE_PROPOSITIONS"

    return {
        "schema": "OBSIDIA_CLAIM_CONTRADICTION_RESULT_V1",
        "contradiction_detected": has_conflict,
        "contradiction_status": c_status,
        "comparable_pairs_count": comparable_pairs_count,
        "conflicts_count": len(conflicts_found),
        "conflicts": conflicts_found,
        "extracted_claims": extracted_claims_summary,
        "temporal_mismatch_notes": temporal_mismatch_notes,
        "temporal_uncertainty_notes": temporal_uncertainty_notes,
        "admitted_claims_count": len([c for c in all_claims if c.get("contradiction_status") == "NONE"]),
        "contradictory_claims_count": len(contradictions),
        "synthesis_text": explanation,
        "rule": "P88_NON_CONTRADICTION",
        "proof_hash": proof_hash,
        "governance": {
            "decisionAuthority": "KX108_ONLY",
            "authority": "NONE",
            "fail_closed": True,
            "memory_write": False,
            "emits_act": False,
        },
    }
