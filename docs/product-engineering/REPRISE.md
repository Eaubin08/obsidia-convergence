# Reprendre le chantier P1 Product Engineering

## Checkout isolé

```powershell
Set-Location C:\Users\User\obsidia-p1-product-engineering
git status --short --branch
```

La branche attendue est `p1-product-engineering`. Ne pas travailler depuis le dépôt source, le worktree natif BUILD11, ni les dossiers des campagnes actives.

## Lancer la console

Depuis `assembly/g1_g2_runtime_v1/apps/p1_governance_console` :

```powershell
./scripts/START_P1_CONSOLE.ps1 -BindHost 127.0.0.1 -Port 8412 -PythonExe python -Restart
```

Ouvrir `http://127.0.0.1:8412/v12`. Le script écrit son PID et les journaux sous `data/` (ignorés par Git) et vérifie `/api/health`. Si un interpréteur Python spécifique est requis, remplacer `python` par son chemin explicite.

## Vérifications ciblées autorisées

```powershell
Set-Location C:\Users\User\obsidia-p1-product-engineering\assembly\g1_g2_runtime_v1\apps\p1_governance_console
python -m pytest tests/test_p1_governance_console.py::test_90_v15_real_mcp_negotiation_discovery_and_errors tests/test_p1_governance_console.py::test_91_v16_real_http_openapi_vault_binding_and_lab_guardrails tests/test_p1_governance_console.py::test_92_v15_official_provider_scopes_no_mock_pass -q
```

La suite historique complète a été lancée dans cette reprise et a produit 72 PASS / 22 FAIL. Voir `AUDIT_ET_RECUPERATION.md`; ne pas convertir des absences natives en succès simulés.

## Invariants

`KX108_ONLY=TRUE`; `FRONTEND_AUTHORITY=NONE`; `KX108_AUTHORITY=UNCHANGED`; `SIGMA_AUTHORITY=CONSULTATIVE_ONLY`; `CONSTITUTION_MUTATION=FALSE`; `BRODY_SOVEREIGNTY=NONE`; `OBSIDURE_SOVEREIGNTY=NONE`; `NO_CLIENT_REAL_EFFECT=TRUE`; `FREEZE=HOLD`; `RELEASE=HOLD`; `VOIE_B=HOLD`.

Les dossiers sources primaires sont conservés dans `docs/product-engineering/sources/`; leurs empreintes sont dans `SOURCE_MANIFEST.json`.
