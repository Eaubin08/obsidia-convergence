# P1 — Articles 91 à 99 : droits, devoirs, responsabilités, fautes, sanctions (état réel au 22/12/2026)

Source : `CONSTITUTION_IMPLEMENTATION_MATRIX.md` (campagnes S14 à S28), `CONSTITUTION_ARTICLE_NATIVE_MAPPING.json`, `scripts/obsidia_constitutional_jurisdiction_v1.py` et ses tests. **Rien n'a été reconstruit** : ce document relit ce qui existe.

| Article | Sujet | Statut matrice | Mécanisme natif existant | Limite déclarée |
|---|---|---|---|---|
| 91 | Fautes et violations | FUNCTIONALLY_DEMONSTRATED (classification rapportée) | `classify_incident_candidate` (8 catégories d'incident, chevauchements permis) | Les catégories sont des étiquettes, pas des constats ; `fault_assigned = False` ; preuves partielles → « inconnu en attente de preuves » |
| 92 | Droit à l'erreur | FUNCTIONALLY_DEMONSTRATED | Enregistrement de la correction avec conservation de l'historique ; l'erreur seule ne vaut pas sanction | Application contextuelle hors cadre technique : revue requise |
| 93 | Régimes de protection renforcée | FUNCTIONALLY_DEMONSTRATED (candidat) ; décision constituante requise | Classification/refus existants | Politiques et autorités qualifiées manquantes selon contexte |
| 94 | Activités criminelles graves | FUNCTIONALLY_DEMONSTRATED (candidat, revue seule) | `prepare_serious_harm_response_candidate`, caisson et pont consommateur | Aucune voie légale ni action externe prouvée ; signalement non exécuté |
| 95 | Réhabilitation conditionnelle | FUNCTIONALLY_DEMONSTRATED (candidat) ; décision constituante requise | Revue candidate (article 90) | Décisions réelles = autorité légalement compétente |
| 96 | Traçabilité renforcée | FUNCTIONALLY_DEMONSTRATED (candidat) | `prepare_enhanced_traceability_candidate` | Références exigées ; aucune levée d'identité activée |
| 97 | Primauté du contexte | FUNCTIONALLY_DEMONSTRATED (candidat) | `prepare_contextual_review` : 7 axes (juridiction, acteurs, intentions, circonstances, obligations, causalité, conséquences) ; axe manquant → HOLD | Autorité et politique non authentifiées |
| 98 | Autorité ≠ capacité | FUNCTIONALLY_DEMONSTRATED | Vérification de genèse et autorité de mission (`obsidia_bounded_mission_v0`, `obsidia_mission_authority_v0`) | Ne jamais convertir identité, mandat ou approbation en autorisation |
| 99 | Législation contextuelle des manquements | FUNCTIONALLY_DEMONSTRATED (candidat) | `prepare_contextual_review` traversant caisson et pont | « Aucune faute ni sanction n'est déterminée » ; pas de loi propre à l'usage appliquée |

**Constat honnête sur les sanctions** : il n'existe PAS de mécanisme natif qui prononce ou exécute une sanction. Les producteurs conservent faits et causalité séparés et préparent des revues candidates ; ils « n'attribuent ni faute juridique, ni responsabilité civile ou pénale, ni sanction » (matrice, lignes 91-99). C'est cohérent avec les invariants (KX108 seul décide ; NO_CLIENT_REAL_EFFECT). Mandats et habilitations : couverts par les fonctions C08 à C10 (tests de cycle de vie des mandats, éligibilité contextuelle).

**Démonstration** : les étapes « Articles 91 et 92 » et « Articles 97 et 99 » de `p1 demo` appellent ces fonctions natives avec des entrées synthétiques.
