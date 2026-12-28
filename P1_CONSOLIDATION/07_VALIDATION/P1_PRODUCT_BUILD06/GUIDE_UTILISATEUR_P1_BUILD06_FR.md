# Guide utilisateur BUILD06 (français)

## Portée

BUILD06 ajoute une qualification d'identité synthétique limitée au laboratoire local, un contexte de session en mémoire et une liaison de consultation aux fonctions du parcours BUILD05. Ce n'est pas une authentification cliente externe ni un mécanisme d'autorisation. Les clés d'émetteur et de sujet sont éphémères, gardées en mémoire par le processus de démonstration et ne sont jamais exportées.

## Démonstration complète

Depuis la racine du dépôt, dans PowerShell :

```powershell
.\RUN_P1_AUTHENTICATED_ADMIN_DEMO.ps1
```

La démonstration génère un dossier unique sous `P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD06\`. Elle exécute le démonstrateur BUILD06 et rejoue les 20 commandes BUILD05. Pour choisir le dossier :

```powershell
.\RUN_P1_AUTHENTICATED_ADMIN_DEMO.ps1 -OutputDirectory .\P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD06\DEMO_PERSONNELLE
```

Le dossier de sortie doit être nouveau. Les données lues sont synthétiques.

## Aide CLI

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_authenticated_admin_v1.py --help
```

## Consultation BUILD05 dans un contexte de labo

Le CLI `consult` reçoit un fichier de représentation multi-organisation, une preuve synthétique, le contexte de confiance labo et l'instantané de révocation labo. Ces fichiers doivent être produits temporairement par un scénario de qualification. Exemple de forme :

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_authenticated_admin_v1.py consult `
  --input .\fixture.json --proof .\proof.json --trust .\trust.json --revocation .\revocation.json `
  --organization org:synthetic --actor actor:ada --operation overview `
  --at 2026-12-15T10:00:00Z --lab-qualification --output .\receipt.json
```

Une preuve de labo hors du mode explicite de qualification est refusée. Le fichier de sortie doit être nouveau. La session ne survit pas au processus et aucun jeton de session n'est exporté.

## Soumission candidate native

La commande `candidate` transmet une affectation au préparateur natif existant. Sans mandat parent explicite, le refus `EXPLICIT_PARENT_MANDATE_REQUIRED` est conservé. Un candidat préparé demeure documentaire et non activé : aucune permission ne découle de l'identité, du rôle, de l'affectation ou du candidat.

```powershell
python .\assembly\g1_g2_runtime_v1\obsidia_product_authenticated_admin_v1.py candidate `
  --input .\fixture.json --proof .\proof.json --trust .\trust.json --revocation .\revocation.json `
  --organization org:synthetic --actor actor:ada --assignment assignment:ada `
  --at 2026-12-15T10:00:00Z --lab-qualification
```

## Codes de sortie

- `0` : consultation synthétique lue ou candidat documentaire préparé par le composant natif.
- `2` : erreur technique, d'entrée ou de contrat; aucun écrasement n'a lieu.
- `3` : identité, contexte, session, politique de restitution ou précondition native maintient la demande en HOLD.

## Limites

Le dépôt local ne fournit pas de fournisseur générique d'identité cliente, de session de production, de résolution d'appartenance authentifiée ou de politique de permission de consultation. Le composant machine identity natif est un inventaire non fiable. Le parcours Genesis/G4Q est lié à des préconditions de fondateur et ne sert pas de fournisseur générique. L'adaptateur ne contacte aucun service réseau et n'appelle aucun registre réel. L'évaluation S22/C655 en labo reste en `UNQUALIFIED_HOLD` quand les preuves externes manquent.

L'isolation démontrée est une séparation logique locale entre fixtures synthétiques. Elle ne prouve pas l'isolation d'un déploiement multi-client.
