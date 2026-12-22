# Guide utilisateur P1 — parcours administratif local

## Prérequis

- Windows PowerShell et Python 3.10+ avec la bibliothèque standard.
- Exécuter depuis une copie locale du dépôt. Aucun paquet supplémentaire, privilège administrateur, accès réseau ou service Windows n'est requis.
- La démonstration utilise uniquement des identifiants synthétiques, dans `P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD05/BUILD05_DEMO_INPUT.json`.

## Aide

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_admin_cli_v1.py --help
```

Chaque commande exige un fichier d'entrée BUILD01–04 et une date explicite avec fuseau. Exemple :

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_admin_cli_v1.py overview `
  --input .\P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json `
  --at 2026-12-15T10:00:00Z --format text
```

Le contrat d'entrée est `P1_PRODUCT_ADMIN_DATA_V1`; il contient exactement le snapshot C1 et les extensions BUILD02, BUILD03 et BUILD04. Une demande optionnelle séparée suit `P1_PRODUCT_ADMIN_REQUEST_V1`. L'identifiant de demande est dérivé de façon déterministe si absent. Les références d'organisation et de snapshot doivent correspondre exactement.

## Commandes

Les opérations disponibles sont `overview`, `completeness`, `structure`, `units`, `actors`, `actor`, `roles`, `assignments`, `responsibilities`, `resources`, `missions`, `mission`, `tasks`, `delegations`, `dependencies`, `impacts`, `project-change`, `compare`, `eligibility`, `review`, `explain`, `evidence`, `replay` et `export`.

Filtres disponibles : `--organization`, `--actor`, `--unit`, `--mission`, `--resource`. Utiliser `--transition` pour une projection, `--changed-actor`/`--changed-resource` pour les impacts, `--format json|text|markdown`, puis `--output` pour créer explicitement un fichier neuf.

### Projection documentaire

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_admin_cli_v1.py project-change `
  --input .\P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json `
  --at 2026-12-18T10:00:00Z --transition transition:replace-ada --format json
```

### Préparation de revue et refus natif

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_admin_cli_v1.py review `
  --input .\P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json `
  --at 2026-12-15T10:00:00Z --actor actor:ada --mission mission:admin-review `
  --assignment assignment:ada --prepare-native-mandate-candidate --format json
```

Le résultat natif `EXPLICIT_PARENT_MANDATE_REQUIRED` reste intact. BUILD05 explique la condition manquante; il ne fabrique pas de mandat parent et ne remplace pas le refus.

### Export explicite

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_admin_cli_v1.py export `
  --input .\P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json `
  --at 2026-12-15T10:00:00Z --mission mission:admin-review `
  --output .\admin-review.md
```

L'export échoue si le fichier existe déjà; il ne l'écrase jamais. Les formats texte, JSON et Markdown sont disponibles. Les réponses et exports n'affichent pas de chemin absolu interne.

## Démonstration complète

Depuis la racine du dépôt :

```powershell
.\RUN_P1_ADMIN_DEMO.ps1
```

Par défaut, le script crée un nouveau dossier horodaté sous `P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD05/DEMO_RUN_...`. Il refuse de réutiliser un dossier existant. Pour conserver les sorties ailleurs :

```powershell
.\RUN_P1_ADMIN_DEMO.ps1 -OutputDirectory "$env:TEMP\P1_ADMIN_DEMO_RUN"
```

Chaque étape relance réellement le CLI en sous-processus, capture sa sortie standard et son code de retour, et écrit un fichier `STEP_nn.txt`. Le dernier export produit `ADMIN_REVIEW.md`; la dernière commande `replay` recalcule et compare un résultat documentaire. Les sorties représentent des déclarations et projections synthétiques seulement.

## Codes de sortie

- `0` : lecture, projection documentaire ou export effectué.
- `2` : entrée technique invalide, JSON/schema/paramètre/date non valide, ou commande non prise en charge.
- `3` : incohérence fonctionnelle, référence inconnue, conflit d'organisation/snapshot ou export déjà existant.

## Limites

Le CLI ne charge jamais de code contenu dans les données et ne fait aucun accès réseau. L'isolation vérifiée est logique et locale; elle ne constitue pas un contrôle d'accès de production. Une identité déclarée n'est pas authentifiée. La compatibilité et le statut `STRUCTURALLY_READY_FOR_REVIEW` ne sont pas une autorisation; ce CLI n'émet ni `ALLOW`, ni `ACT`, ni `EXECUTE`. Il n'écrit pas dans C655/C675/C875, n'active pas de mandat ou délégation, n'appelle pas PRE/Binder/Sigma et n'exécute aucune opération client.
