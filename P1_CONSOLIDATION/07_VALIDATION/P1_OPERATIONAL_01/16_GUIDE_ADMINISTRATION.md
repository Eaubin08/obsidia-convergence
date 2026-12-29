# Guide d'administration

Installer, configurer, sauvegarder, mettre à jour, réparer, retirer.

## Installer

Il faut Python 3.11 ou plus récent, avec `cryptography` et `jsonschema`. Le paquet ne télécharge rien et nomme ce qui manque.

```
python obsidia_p1_cli_v1.py fonctions paquet construire --sortie P1.zip
python obsidia_p1_cli_v1.py fonctions paquet installer P1.zip C:\P1
C:\P1\p1.cmd zones
```

| Dossier | Contenu |
|---|---|
| `versions\` | une version par sous-dossier, jamais modifiée |
| `donnees\` | base, sauvegardes, fichiers locaux ; aucune commande du paquet ne le supprime |
| `courant.json` | la version servie |

**Ne publiez pas le paquet : il contient des sources du noyau.**

Deux réglages : `OBSIDIA_P1_LAB` pour les données hors installation, `OBSIDIA_P1_CONFIANCE` pour le dossier de confiance du Fondateur. WSL n'est nécessaire que pour essayer les outils construits.

## Chaque semaine

```
fonctions maintenance etat
fonctions sauvegarde creer DOSSIER_NEUF
fonctions sauvegarde verifier DOSSIER_NEUF
```

`etat` relit toutes les chaînes de preuves et rend le code 2 si quelque chose est altéré. Copiez les sauvegardes sur un autre disque : P1 ne le fait pas.

## Mettre à jour

1. Arrêter les travailleurs : `fonctions ordonnanceur arreter`.
2. `fonctions paquet mettre-a-jour NOUVEAU.zip C:\P1`.

La commande vérifie le paquet, sauvegarde, migre, contrôle, puis bascule en dernier. Interrompue, elle laisse l'ancienne version en service : relancez-la.

## Revenir en arrière

| Situation | Geste | Données |
|---|---|---|
| l'ancienne version sait lire la base | `fonctions paquet revenir C:\P1` | inchangées |
| la base a été migrée | `fonctions sauvegarde creer S`, `fonctions maintenance migrer --sauvegarde S --vers 1`, puis `paquet revenir` | inchangées |
| la base est abîmée | `fonctions maintenance revenir SAUVEGARDE DOSSIER_NEUF` | celles de la sauvegarde |

Dans le troisième cas, l'état quitté reste intact. Les accès, mandats et accords retirés depuis la sauvegarde **restent retirés**. Si l'état quitté est illisible, ce report est annoncé `NON_ETABLI` : refaites ces retraits à la main avant `fonctions sauvegarde reconnaitre`.

## Diagnostiquer

| Constat | Cause probable | Geste |
|---|---|---|
| `SCHEMA_INCOMPATIBLE` | base plus récente que le programme | installer la version qui l'a écrite |
| `integre: false` | fichier altéré ou incomplet | ne rien écrire, revenir à une sauvegarde |
| `TRAVAILLEURS_ACTIFS` | tâche de fond en marche | `fonctions ordonnanceur arreter` |
| `SAUVEGARDE_D_UN_AUTRE_ETAT` | la base a changé depuis la sauvegarde | en refaire une |
| `paquet etat` : `MODIFIE` | un fichier du programme a été touché | réinstaller dans un dossier neuf |

## Plusieurs organisations

Une même installation les sépare : données, droits, quotas, journaux. Limites mesurées dans `11_EXPLOITATION_MULTI_ORGANISATIONS.json`. Un outil physique partagé entre deux organisations n'est pas arbitré.

Une installation par organisation est préférable si l'effacement complet est exigé : l'historique est immuable, seule la suppression de la base efface.

## Retirer P1

`fonctions paquet desinstaller C:\P1` retire les fichiers du programme restés identiques. Il garde `donnees\` et tout fichier modifié ou ajouté. Supprimer les données reste un geste séparé.
