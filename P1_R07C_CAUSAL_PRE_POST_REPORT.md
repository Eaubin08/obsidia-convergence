# P1-R07C ? Causalit?, PRE et POST

`build_action_effect_record` s?pare intention d?clar?e, action, effets directs/indirects et r?f?rences de preuve. `evaluate_causal_responsibility` conserve les contributions ascendantes et descendantes, ne fait pas d?allocation ?gale et n??tablit pas de faute. La revue organisationnelle consomme ces contributions. `prepare_transaction_causal_trace` lie le dossier ? la proposition, aux hashes du patch, identifiants batch/child et empreinte d?autorit?; approbation, verdict KX108, Writer, POST et effets restent inconnus tant que non observ?s.

Le parcours natif de pr?paration Obsidure ? CandidatePatchSpec ? dossier Sigma ? PRE pr?pare le sidecar causal dans un dossier PRE candidat frais. Aucun nouvel approval, C132, qualification canonique, Writer ou effet n?a ?t? cr??. Le test du trace builder valide le contrat sur un fixture; il ne prouve pas de POST r?el apr?s ?criture autoris?e.

| Stade | Donn?es/contrat | Consommation | ?tat R07C |
|---|---|---|---|
| Intention / proposition | r?f?rences distinctes; CandidatePatchSpec et proposition Obsidure | contexte action-effet et trace | Candidate; intention non v?rifi?e |
| Contraintes / d?cision humaine | limites, casquette, approval contextualis? | dossier PRE et approval_id natif | approbation historique conserv?e dans son p?rim?tre initial; nouvelle absente |
| Sigma / C132 | mesures, votes, META et contr?le ind?pendant | Sigma Guard / challenges C132 | candidates; r?gles non promues; attestation absente |
| PRE KX108 | context id/hash, authority hash, proposal/approval binding | PRE natif | HOLD demeure; KX108 non modifi? |
| Writer / effets | verdict li?, p?rim?tre, hashes avant/apr?s | Writer gouvern? / trace | Writer r?el inactif; effets inconnus; aucune ?criture |
| POST | verdict, Writer receipt, ?tat et hashes finals | POST natif | pas de POST r?el; aucun re?u r?el d?clar? |

La trace est un ?l?ment de contexte/preuve, jamais permission ni d?cision de responsabilit? juridique.
