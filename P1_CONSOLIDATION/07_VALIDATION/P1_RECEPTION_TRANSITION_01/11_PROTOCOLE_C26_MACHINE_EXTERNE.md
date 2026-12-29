# Protocole C26 — Témoin extérieur dynamique sur machine tierce (LOT R03)

**Statut** : Préparé et exécutable. **C26 reste NON QUALIFIÉE** tant qu'aucun témoin physiquement distinct n'a exécuté les essais 1 à 10 et n'a été reconnu par le Fondateur.

## 0. Distinction impérative des niveaux

| Niveau | Nature | Ce qu'il prouve |
|---|---|---|
| **Témoin simulé** | Double rôle en mémoire / test unitaire | Logique interne uniquement |
| **Témoin local** | Processus séparé sur le même poste / WSL | Format et protocole ; **ne détecte pas une restauration complète du disque** |
| **Témoin sur une autre machine physique** | Machine distincte détenue par le Fondateur | **Séparation physique** (détecte la restauration disque de O) ; **ne prouve pas l'indépendance administrative** |
| **Témoin administrativement indépendant** | Machine distincte tenue par un tiers indépendant | Séparation physique ET administrative |
| **Témoin reconnu par le Fondateur** | Clé publique reconnue par acte personnel (`fonctions temoin reconnaitre`) | Seul statut ouvrant la confiance C26 |

Aucune machine (PC1, PC2) n'est figée dans l'architecture : la machine porteuse est désignée dynamiquement au moment du déploiement.

## 1. Désignation et préparation de la machine porteuse

Prérequis sur la machine témoin : Python >= 3.10 et module `cryptography`. Aucun port réseau ouvert (échanges par fichiers).

1. **Diagnostic en lecture seule** (sur la machine témoin) :
```powershell
.\13_DIAGNOSTIC_MACHINE.ps1 -Role Temoin
```
2. **Transférer uniquement le composant nécessaire** :
   - Fichier unique : `assembly/g1_g2_runtime_v1/p1_temoin_portable_v1.py`
   - Empreinte SHA-256 attendue : `e13ae86d915b1c0ab9419b85cab57b32d1aba64db7a1ea36854fc1531434045b`
   - Vérification sur la machine témoin :
```powershell
(Get-FileHash .\p1_temoin_portable_v1.py -Algorithm SHA256).Hash.ToLower()
```

## 2. Démarrage, déclaration et reconnaissance

1. **Sur la machine témoin** (initialiser un dossier dédié `$DossierTemoin` hors dépôt) :
```powershell
$IdTemoin = "temoin:machine-externe-01"
python .\p1_temoin_portable_v1.py initialiser --dossier $DossierTemoin --id $IdTemoin --sortie .\fiche_temoin.json
```
2. **Transférer `fiche_temoin.json` vers P1** (jamais la clé privée).
3. **Sur P1** (`assembly/g1_g2_runtime_v1`) — déclarer, comparer l'empreinte de clé publique de vive voix / hors bande, puis reconnaître par acte personnel du Fondateur :
```powershell
python .\obsidia_p1_cli_v1.py fonctions temoin declarer .\fiche_temoin.json
# Comparer la clé publique, puis acte personnel du Fondateur :
python .\obsidia_p1_cli_v1.py fonctions temoin reconnaitre $IdTemoin
```

## 3. Ancrage, défis, signatures et monotonie

```powershell
# 1. P1 prépare la demande d'ancrage
python .\obsidia_p1_cli_v1.py fonctions temoin demande --sortie .\demande.json
# 2. Témoin signe l'ancrage (compteur strictement croissant)
python .\p1_temoin_portable_v1.py recevoir --dossier $DossierTemoin --demande .\demande.json --sortie .\reponse.json
# 3. P1 vérifie la signature et enregistre l'ancre
python .\obsidia_p1_cli_v1.py fonctions temoin enregistrer .\reponse.json --demande .\demande.json
```

## 4. Contrôle de fraîcheur et production d'un reçu auditable

```powershell
# 1. P1 tire un défi neuf (valide 7 jours, usage unique)
python .\obsidia_p1_cli_v1.py fonctions temoin demande --controle --sortie .\defi.json
# 2. Témoin atteste
python .\p1_temoin_portable_v1.py attester --dossier $DossierTemoin --demande .\defi.json --sortie .\attestation.json
# 3. P1 vérifie fraîcheur, signature et monotonie -> produit le verdict JSON auditable
python .\obsidia_p1_cli_v1.py fonctions temoin fraicheur --reponse .\attestation.json
```

## 5. Matrice des 10 essais de qualification (refus, restaurations, indisponibilité, remplacement, révocation)

| # | Scénario | Commande / geste | Résultat attendu |
|---|---|---|---|
| 1 | Restauration d'une ancienne sauvegarde P1 puis défi neuf | `sauvegarde restaurer` puis `fraicheur` | `ROLLBACK_SUSPECTE`, restauration refusée |
| 2 | Rejeu d'une ancienne réponse du témoin | `fraicheur --reponse ancienne_attestation.json` | `REJEU_NON_EXCLU` |
| 3 | **Restauration complète du disque P1** puis défi neuf | Restauration image système de O, puis `demande --controle` -> `attester` -> `fraicheur` | `ROLLBACK_SUSPECTE` |
| 4 | Restauration d'un ancien état du témoin | Copier ancien `$DossierTemoin`, puis `fraicheur` | `TEMOIN_EN_RECUL` |
| 5 | Altération d'un octet dans `$DossierTemoin` | Modifier 1 octet, puis `attester` / `fraicheur` | `ETAT_DU_TEMOIN_ALTERE` |
| 6 | Témoin indisponible / éteint | Sans réponse fraîche | Verdict `INCONNU`, jamais « à jour » |
| 7 | Remplacement du témoin (avec / sans dernière déclaration) | Initialiser nouveau témoin, déclarer, reconnaître | Continuité avec déclaration, rupture écrite sans |
| 8 | Révocation du témoin | `fonctions temoin revoquer $IdTemoin`, puis présenter réponse | Refus |
| 9 | Ancienne base recopiée seule (service arrêté) | Redémarrer service P1 | `A_RECONNAITRE` (`BASE_PLUS_ANCIENNE_QUE_LA_MARQUE`) |
| 10 | Image complète du dossier P1 remise en place + défi neuf | `demande --controle` -> `attester` -> `fraicheur` | P1 seul ne voit rien ; témoin répond `ROLLBACK_SUSPECTE` |

**Règle** : L'agent ne reconnaît jamais le témoin à la place du Fondateur.
