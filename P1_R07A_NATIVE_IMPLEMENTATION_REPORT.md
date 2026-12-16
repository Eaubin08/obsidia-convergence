# P1-R07A — Rapport d'implémentation native

## Résultat de passe

La passe ajoute trois changements techniques ciblés au worktree candidat. Elle ne modifie pas le noyau KX108, ne touche pas le worktree d'exécution, ne signe rien, ne crée aucune déclaration fondatrice et ne réexécute pas G4P. Les documents R01–R06B et le WIP initial restent présents.

### Raccordements construits

1. **Import du reçu G4P déjà acquis** : `import_g4p_possession_receipt` vérifie le SHA-256 attendu, le schéma fermé et les valeurs non autorisantes du rapport PC2. La commande `founder g4p-import` l'expose à la CLI P1. L'import n'ouvre pas le magasin anti-rejeu et ne consomme pas le nonce. Il retourne `IMPORTED_HASH_MATCHED_VERIFIER_REPORT_UNAUTHENTICATED`; le résultat cryptographique est rapporté par le reçu, mais n'est pas réexécuté ni authentifié par la machine émettrice. Le consommateur Genesis garde donc un blocage de provenance et ne traite pas `fresh_possession=true` comme une preuve autonome.
2. **Délégation candidate** : le mandat porte explicitement la conservation de la responsabilité causale du délégant et la contribution du délégué, sans prétendre répartir la responsabilité d'un cas non examiné. Une juridiction enfant n'est acceptée que si son inclusion dans celle du parent est démontrée par égalité; faute d'algèbre de sous-ensembles, une extension est refusée.
3. **Cycle de vie du mandat parent** : la résolution bloque les mandats parent absents, invalides dans le temps, suspendus, révoqués, non enregistrés ou sans ancrage/consommation exigés. La validation de format n'active pas le mandat et ne constitue pas un reçu C655/C675/C875.

La suite `tests/integration/test_p1_r07a_constitution_connections_v1.py` couvre l'intégrité et le refus d'un faux contenu de reçu, l'absence de reconsommation du nonce, les limites de juridiction/délégation, l'expiration parentale et l'absence d'autorité d'exécution du rôle fondateur. Le raccordement des protections d'autorité réutilise `scripts/obsidia_doctrine_authority_boundary_v1.py` et l'adaptateur PRE KX108 existants.

## Fichiers modifiés par R07A

- `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_genesis_g4q_v1.py`
- `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_admin_cli_v1.py`
- `assembly/g1_g2_runtime_v1/scripts/obsidia_founder_genesis_candidate_v1.py`
- `assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r07a/g4p/pc2_receipt_import_candidate.json` (artefact de consommation non authentifié; pas une preuve d'autorité)
- `assembly/g1_g2_runtime_v1/tests/integration/test_p1_genesis_g4q_convergence_v1.py`
- `assembly/g1_g2_runtime_v1/tests/integration/test_p1_r07a_constitution_connections_v1.py` (nouveau)
- `P1_R07A_CONSTITUTION_IMPLEMENTATION_MATRIX.md`
- `P1_R07A_AUTHORITY_JURISDICTION_MAP.md` (nouveau)
- `P1_R07A_NATIVE_IMPLEMENTATION_REPORT.md` (nouveau)
- `P1_R07A_REMAINING_EXTERNAL_BLOCKERS.md` (nouveau)
- `P1_R07A_REGRESSION_RESULTS.md` (nouveau)

Cette liste est celle des changements de cette passe, pas une liste exhaustive du WIP déjà présent. `git status` comprend de nombreux autres changements et fichiers candidats préexistants, qui sont préservés.

## Couverture constitutionnelle

`P1_R07A_CONSTITUTION_IMPLEMENTATION_MATRIX.md` reprend les 99 articles et six extensions dans leur formulation DOCX, y compris les corps absents et les formulations éditoriales. Les états sont exclusifs; leur somme doit être 105. Les statuts de maturité qualifient les preuves et raccordements réellement trouvés, pas la ratification.

| Compteur | Valeur |
|---|---:|
| TOTAL_DISPOSITIONS | 105 |
| DOCUMENTED_ONLY | 19 |
| CONTRACT_DEFINED | 3 |
| IMPLEMENTED_NOT_CONNECTED | 18 |
| CONNECTED_NOT_DEMONSTRATED | 27 |
| FUNCTIONALLY_DEMONSTRATED | 7 |
| FORMALLY_PROVEN | 0 |
| EXTERNAL_DEPENDENCY | 9 |
| CONSTITUENT_DECISION_REQUIRED | 22 |
| IMPLEMENTATIONS_ADDED | 3 |
| NATIVE_CONNECTIONS_COMPLETED | 3 |

`IMPLEMENTATIONS_ADDED=3` compte l'import vérifié par hash du reçu (sans authentification), la représentation de responsabilité causale et le contrôle de validité/juridiction parentale. `NATIVE_CONNECTIONS_COMPLETED=3` compte la commande CLI vers Genesis, le lien parent→enfant dans le résolveur de mandat et l'exercice des barrières de doctrine/exécution par les tests R07A. Ce compteur ne désigne pas trois promotions ou autorités enregistrées.

## Juridictions

`P1_R07A_AUTHORITY_JURISDICTION_MAP.md` distingue les acteurs humains, les fonctions non linéaires et les composants. Les archives associent historiquement OS0–OS4 à des labels de couche, mais les contrats OS0–OS3 n'ont pas tous été retrouvés dans le runtime. Les étiquettes historiques ne sont donc pas traitées comme des interfaces exécutables. Brody et Obsidure proposent; Sigma qualifie; Writer est gated; POST distingue fixture et transaction réelle; KX108 reste l'unique décision d'admissibilité d'exécution.

## Frontières conservées

- Reçu importé à son hash attendu : `6261864f7b0480ec129f634fdd72073d2646f3433f9eab9aa5a5c4e9bbdd26fe`.
- G4P n'a pas été relancé et le nonce existant n'a pas été consommé une seconde fois.
- `civil_identity_verified=false`, `identity_key_binding=false`, `issuer_trusted=false`, `machine_identity_authenticated=false`, `rollback_resistance=false`, `time_authority=LOCAL_CLOCK_ONLY` restent inchangés.
- Le résultat d'import n'est ni une attestation authentifiée PC2 ni une ancre souveraine.
- Pas de déclaration constituante fabriquée malgré `DECLARATIONS_FOUND=0` dans la recherche T90 rapportée.
- Sigma candidates et règle sans autorisation canonique ne peuvent autoriser KX108; C132 reste requis lorsque le contrat l'exige.
- Pas d'activation Writer, de Voie B, d'approbation synthétique, de promotion souveraine ou de changement canonique.
- Constitution V0.3 non ratifiée, validation juridique en attente, freeze et release HOLD.
