# Rapport des Appels Natifs Réels & Refus Observés (V6)

## Artefacts BUILD07 vérifiés
- Dossier : `P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD07/`
- Qualification : `BUILD07_ARTIFACTS_VERIFIED` (`SHA256_MANIFEST.json` : 13+ entrées conformes).
- Module propriétaire raccordé : `obsidia_product_governed_execution_v1`.

## Appels natifs réellement effectués & Refus observés
1. `validate_mission_contract(valid_contract)` -> `NATIVE_CALL_OBSERVED` (`valid = true`).
2. `validate_mission_contract(invalid_contract)` -> `NATIVE_REFUSAL_OBSERVED` (`REQUIRED_FIELDS_MISSING`).
3. `evaluate_operation("INSPECT", ...)` -> `NATIVE_CALL_OBSERVED` (`ALLOWED_READ_ONLY`).
4. `evaluate_operation("CLIENT_WRITE", ...)` -> `NATIVE_REFUSAL_OBSERVED` (`REJECTED`).
5. `evaluate_operation("RESUME", ...)` sans preuves -> `NATIVE_REFUSAL_OBSERVED` (`HOLD`).
6. `invoke_native("PRE", preconditions={"eah_approved": False})` -> `NATIVE_AUTHORITY_REQUIRED` (`NATIVE_PRECONDITION_HOLD`, précondition EAH manquante).
7. `make_checkpoint` / `verify_checkpoint` -> `NATIVE_CALL_OBSERVED` (`valid = true`).
8. `substitute_executor(..., reviewed=False)` -> `NATIVE_REFUSAL_OBSERVED` ; `reviewed=True` -> `NATIVE_CALL_OBSERVED`.

## Chaîne d'autorité (`NATIVE_INVOCATION_MATRIX.json`)
- `PRE`, `KX108`, `POST`, `Binder`, `S22/C655` : `end_to_end_operational = false`, `eah_human_authorization_available = false`.
