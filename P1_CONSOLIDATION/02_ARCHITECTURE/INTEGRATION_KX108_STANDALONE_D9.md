# Contrat d'admissibilité constitutionnelle autonome KX108 — D9

## Portée

Le composant autonome est `assembly/g1_g2_runtime_v1/scripts/obsidia_kx108_constitutional_input_contract_candidate_v1.py`. Il réutilise les vérificateurs natifs G4Q, C655, C675, C875 et C132. Il évalue les préconditions constitutionnelles d'une opération et émet un résultat non autorisant. Il n'appelle ni PRE ni le noyau KX108, ne produit aucun ACT, n'active aucune autorité et ne modifie aucun registre souverain.

La décision architecturale D9 est consignée séparément. Les actes signés D1–D8, leur signature originale et leur politique restent inchangés.

## Entrée V1

Le JSON doit utiliser `OBSIDIA_KX108_CONSTITUTIONAL_ADMISSIBILITY_INPUT_V1` et un schéma fermé : référence d'évaluation, horodatage explicite avec fuseau, référence de transaction, opération (transaction, acteur, fonction, juridiction, opération et périmètre), références des contraintes et preuves, puis entrées natives brutes, dont une politique C132 distincte lorsque nécessaire. Les marqueurs caller tels que `recognized`, `authorized`, `issuer_trusted` ou un verdict sont interdits. La politique G4Q signée doit fournir la ligne de contraintes exacte; les listes caller doivent lui correspondre exactement.

Les chemins C655 sont contrôlés par le contrat natif et limités au registre candidat G4Q. Le magasin anti-rejeu C132 est limité à `candidate_artifacts/p1_standalone_admissibility`. Les journaux du composant sont également confinés à ce dossier. Ils fournissent une chaîne d'intégrité locale et ne prouvent pas la résistance au rollback.

## Résultat et interprétation

Le résultat est déterministe pour des entrées, références natives et instant de vérification identiques. Il conserve les causes, références, empreintes et dépendances. Les états incluent notamment contraintes satisfaites (sans autorisation), contraintes insatisfaites, preuve insuffisante, divergence, restriction, expiration, révocation et HOLD localisé. Une référence requise n'est satisfaite que si un vérificateur natif a fourni la même empreinte sous la forme `sha256:<hex>`. Les références de contrainte doivent correspondre à des lignes signées et typées de politique (`RIGHT_PRESENT`, `DUTY_PRESENT`, `LIMIT_PRESENT`, `RIGHT_ABSENT`, `OPERATION_IN_SCOPE`, `JURISDICTION_MATCH` ou `QUALIFICATION_STATE_IN`). Une référence sans prédicat déterministe accepté reste preuve insuffisante; le composant ne lui attribue pas une sémantique implicite.

Les sorties de laboratoire portent `LAB_` et sont rejetées par les adaptateurs Sigma et PRE. Les adaptateurs de production sont des liaisons référentielles seulement : ils n'ajoutent ni vote ni mesure, ne changent aucun état Sigma, ne rendent aucun verdict PRE et exigent une nouvelle validation native. `precondition_satisfied` reste nul. La décision et l'admissibilité d'exécution appartiennent toujours à KX108.

## Correspondance préparée

| Source de qualification | Destination préparée | Garantie avant convergence native |
|---|---|---|
| G4Q politique épinglée et preuves G4Q | Contraintes et références de confiance | Signature/pin revérifiés; l'admission civile reste distincte |
| C655 registre candidat et reçu | Mandat, titulaire, cycle de vie, droits | Reçu vérifié contre la politique; état candidat seul non souverain |
| C675 requête et reçu d'ancrage | Empreinte du mandat, registre, Merkle et fraîcheur | Signature et intégrité revérifiées; identifiant du témoin lié à l'empreinte de sa clé via la politique épinglée; chaîne courante/témoin absents = HOLD |
| C875 résolveur natif | Juridiction, fonction, opération, délégation et restrictions effectives | Résolution candidate uniquement; aucun pouvoir activé |
| C132 attestation + challenge + mesure | Preuve indépendante requise par la politique signée | Signature, politique et rejeu vérifiés dans le magasin candidat; indépendance réelle non inférée |
| Résultat autonome | Sigma `unknowns`/`contradictions`/`risk_flags`; binding PRE référentiel | Aucun vote, mutation, verdict, ACT ou appel noyau |

## Invocation locale

Depuis `assembly/g1_g2_runtime_v1`, avec un fichier d'entrée candidat documenté :

```powershell
python -m scripts.obsidia_kx108_constitutional_admissibility_cli evaluate .\candidate_artifacts\p1_standalone_admissibility\request.json --output .\candidate_artifacts\p1_standalone_admissibility\result.json --journal .\candidate_artifacts\p1_standalone_admissibility\evaluations.jsonl
python -m scripts.obsidia_kx108_constitutional_admissibility_cli verify-result .\candidate_artifacts\p1_standalone_admissibility\result.json
python -m scripts.obsidia_kx108_constitutional_admissibility_cli verify-journal .\candidate_artifacts\p1_standalone_admissibility\evaluations.jsonl
```

La sortie CLI affiche le statut et l'empreinte, ainsi que `execution_authorized=false` et `consumed_by_kx108=false`. Un fichier de résultat existant n'est jamais écrasé.

## Limites d'intégration

Le noyau mère, `sigma/contracts.py`, Guard, PRE, ToolingBuildState et Writer ne sont pas modifiés au titre de D9. Les preuves dont le vérificateur natif exige un service courant, un registrar reconnu, un témoin C675, une admission civile ou une attestation C132 indépendante restent HOLD. L'absence de ces preuves ne transforme pas les sorties autonomes en autorisations ni en preuves de consommation native.


## Exploitation du contrat par les r?gles contextuelles S9

Le contrat D9 expose maintenant `compile_contextual_rule_constraint_rows` et `evaluate_contextual_rule_laboratory`. Le parcours r?utilise `prepare_contextual_rule_candidate` et `consume_contextual_rule_candidate`, puis traduit les droits, devoirs, limites, l'op?ration et la juridiction vers les pr?dicats ferm?s d?j? ex?cut?s par D9 contre le mandat r?solu par C655/C675/C875. Les conditions de la r?gle sont ?valu?es par le consommateur S9 et leur trace est li?e au r?sultat D9. Les pr?conditions `qualification_state` exprim?es en `EQ` ou `IN` sont aussi converties en pr?dicat `QUALIFICATION_STATE_IN`, puis v?rifi?es contre l??tat effectif du dossier C655; une valeur d?clar?e par le contexte caller ne peut pas satisfaire ce contr?le.

Cette traduction traite les termes de la r?gle comme des exigences ? v?rifier sur le mandat, jamais comme des droits accord?s par la r?gle. L'origine d?clar?e doit correspondre ? l'autorit? explicitement marqu?e laboratoire dans la r?solution C875 synth?tique. Le contexte est li? ? l'acteur, ? la fonction, ? l'op?ration, ? la juridiction, au p?rim?tre et ? la transaction de l'entr?e D9. Une r?gle invalide, hors contexte, suspendue, une origine divergente ou une exigence de mandat absente produit HOLD/refus.

Le compilateur ne certifie pas l'origine et ne signe aucune politique. Sa seule consommation est le parcours de laboratoire isol?; les lignes de production continuent de provenir exclusivement de la politique G4Q authentifi?e et v?rifi?e par D9. Les sorties `LAB_*` restent refus?es par les adaptateurs de production Sigma/PRE. La campagne cibl?e consolid?e du 9 d?cembre 2026 a pass? 63 tests relatifs ? D9 et aux organes r?utilis?s; elle ne constitue ni une d?monstration souveraine ni une cl?ture des 38 dispositions partielles.
