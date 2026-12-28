# P1 — Fautes, responsabilités et sanctions : ce qui existe, ce qui est absent (articles 89 à 99)

**But** : identifier précisément ce qui existe et ce qui reste absent, sans inventer de régime de sanctions et sans transformer une qualification de laboratoire en pouvoir de sanction. **Rien n'a été construit pour sanctionner.** Constitution V0.3 candidate, non ratifiée.

## 1. Ce que dit la Constitution (V0.3)

| Article | Contenu | État courant S31 (laboratoire) |
|---|---|---|
| 89 | La disparition d'une autorité n'efface pas la responsabilité historique : la révocation n'efface pas l'histoire causale | démontrée en laboratoire |
| 90 | Une autorité suspendue ou révoquée peut être restaurée, ni automatiquement ni arbitrairement impossible | démontrée en laboratoire |
| 91 | Huit situations distinctes (erreur humaine, erreur technique, insuffisance de compétence, négligence, abus d'autorité, détournement de capacité, corruption, acte nuisible intentionnel), jamais confondues automatiquement | démontrée en laboratoire |
| 92 | Droit à l'erreur : apprentissage et correction, jamais à elle seule un motif de retrait d'autorité | démontrée en laboratoire |
| 93 | Régimes de protection renforcée (sept domaines, orientations constituantes) | démontrée au niveau candidat ; **décision constituante requise** |
| 94 | Activités criminelles graves : protection des victimes, conservation légitime des preuves, signalement ; ni surveillance, ni poursuite, ni sanction extrajudiciaire autonomes | démontrée en revue seulement : aucun signalement n'est exécuté |
| 95 | Réhabilitation conditionnelle (sept situations et régimes candidats) | démontrée au niveau candidat ; **décision constituante requise** |
| 96 | Traçabilité renforcée limitée, proportionnée, réévaluable ; distinction anonymisation, identité vérifiée, traçabilité, divulgation | démontrée au niveau références ; aucune traçabilité ni divulgation exécutée |
| 97 | Primauté du contexte : aucune qualification hors contexte | démontrée en laboratoire |
| 98 | Distinction autorité / capacité / habilitation / autorisation | démontrée en laboratoire |
| 99 | Les fautes, sanctions, restrictions et réhabilitations relèvent des législations et contrats applicables à chaque domaine, sans universalisation constitutionnelle | démontrée : références de contexte liées ; **aucune faute ni sanction déterminée** |

« Démontrée » = comportement candidat explicitement défini, démontré en laboratoire (reçu S31, 12/12) ; ce n'est ni une preuve formelle (0), ni une ratification, ni une activation.

## 2. Les sept étapes demandées : existant et absent

| # | Étape | Existe réellement (fonctions natives, candidats non souverains) | Test | Absent |
|---|---|---|---|---|
| 1 | Qualification des faits | `classify_incident_candidate` : sépare signalement, état de preuve (non vérifié, partiel, vérifié) et revue compétente ; sans preuve vérifiée : `UNKNOWN_PENDING_EVIDENCE` ; une catégorie grave exige une revue compétente même prouvée ; ne fixe ni faute, ni violation légale, ni sanction. `receive_external_report`, `qualify_external_report` (références de revue, aucune authentification des pièces) | `test_p1_faults_responsibility_chain_v1` | authentification des sources et des preuves ; revue compétente réelle |
| 2 | Qualification contextuelle des fautes | `build_context_envelope` (axes de contexte par références, aucune donnée du monde collectée) puis `prepare_contextual_review` : refus (HOLD) sans autorité compétente, sans version de politique ou si l'enveloppe est altérée ; `prepare_error_correction_record` (droit à l'erreur, historique conservé) | idem | autorité compétente et politique réelles (décisions constituantes 1 à 7) |
| 3 | Attribution des responsabilités | `evaluate_causal_responsibility` : chaîne causale avec preuves ; ni répartition égale, ni responsabilité de toute la hiérarchie, ni effacement du délégant ou du délégué ; `build_action_effect_record` / `prepare_transaction_causal_trace` | idem | toute détermination de responsabilité juridique (`legal_liability_determined = false`) |
| 4 | Examen contradictoire | **RIEN** : aucune fonction d'audition, de droit de réponse ou de débat contradictoire n'existe ; seuls des drapeaux « appel non résolu » (`appeal_resolved = false`) et la conservation de l'historique | test d'inventaire négatif | forme, délais, droits de la personne concernée, instance : à décider |
| 5 | Proposition de mesures | **RIEN de sanctionnateur** : tous les candidats portent `sanction_selected = false` ; la demande de sanction autonome est REFUSÉE (`AUTONOMOUS_SURVEILLANCE_PURSUIT_OR_SANCTION_FORBIDDEN`) ; existent seulement des états de droits déclarés (suspendu, révoqué) via l'organisation, sans valeur de sanction | test d'inventaire négatif + test art. 94 | catalogue de mesures, proportionnalité par domaine (art. 99 : relève des législations et contrats applicables) |
| 6 | Décision souveraine | KX108 seule autorité (`decision_authority = KX108_ONLY`) ; `route_incident_review_to_sigma` (Sigma consultatif) ; routage vers C875 de revues candidates | tests de routage existants | autorité compétente reconnue (racine, registrar) : non reconnue aujourd'hui |
| 7 | Application effective | **RIEN** : aucun Writer n'est invoqué ; `execution_authorized = false` partout ; FREEZE et RELEASE en HOLD | invariants | tout |

## 3. Réhabilitation, traçabilité renforcée (articles 90, 95, 96)

- `lifecycle_effect` et le cycle de vie déclaré (suspension, révocation, expiration, levée) existent pour les droits ; la levée d'une suspension est tracée, jamais automatique.
- `prepare_enhanced_traceability_candidate` : traçabilité renforcée comme enveloppe de revue (références obligatoires) ; aucune divulgation d'identité, aucune collecte exécutée.
- Les sept situations de l'article 95 (fausse qualification, recherche légitime mal interprétée, erreur de bonne foi, dépassement d'habilitation, détournement volontaire établi, récidive malveillante, retour après violation) sont des **régimes candidats** du texte, non ratifiés.

## 4. Décisions constitutionnelles nécessaires (non prises)

| # | Décision | Pourquoi | Conséquence si absente |
|---|---|---|---|
| E1 | Régimes de protection renforcée de l'article 93 : domaines retenus et orientations | marqué décision constituante requise | les orientations restent candidates ; aucun domaine n'est activé |
| E2 | Régimes de réhabilitation de l'article 95 : lesquels ratifier | idem | les régimes restent candidats |
| E3 | Forme de l'examen contradictoire (instance, délais, droit de réponse) | n'existe nulle part dans le texte V0.3 ni dans le code | aucune mesure ne peut être proposée avec garanties |
| E4 | Autorité compétente pour proposer puis décider des mesures, et son articulation avec KX108 | dépend de la reconnaissance de la racine (décisions 1 à 7) | aucune décision souveraine |
| E5 | Catalogue de mesures et proportionnalité par domaine | l'article 99 renvoie aux législations et contrats applicables et interdit de les transformer en lois constitutionnelles universelles | P1 ne contient aucun régime de sanctions, par construction constitutionnelle |
| E6 | Validation juridique du dispositif (avis qualifié) | distincte de la ratification | pas de mise en œuvre |

## 5. Ce que P1 peut déjà faire sans trancher

Qualifier des faits comme candidats, lier une revue à un contexte, conserver la chaîne causale, préparer une correction, router une revue vers une instance compétente, et **refuser** toute demande de sanction autonome. Cela n'établit ni une faute, ni une responsabilité, ni une mesure.

## 6. Rejeu

`python -m pytest -q -p no:cacheprovider tests/integration/test_p1_faults_responsibility_chain_v1.py` (depuis `assembly\g1_g2_runtime_v1`, environnement isolé) : 6 tests, dont un inventaire négatif qui échouera si une fonction de sanction, d'audition contradictoire ou d'application apparaît sans décision. KX108_ONLY ; FREEZE, RELEASE, VOIE_B = HOLD.
