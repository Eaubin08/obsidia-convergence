# Témoin C26 sur une machine indépendante

**C26 n'est pas qualifiée.** Ce protocole n'a tourné qu'avec les deux rôles sur un seul poste. Il complète `P1_FUNCTIONAL_02/TEMOIN.md`.

## Qui peut servir de témoin

Toute machine avec Python 3.10 ou plus et le module `cryptography`. Aucun nom de machine n'est attendu. Elle est indépendante si :
- elle est physiquement distincte : WSL ou une machine virtuelle sur le même poste ne compte pas ;
- son disque n'est ni sauvegardé ni restauré avec celui de P1 ;
- une autre personne la tient, ou à défaut un autre compte protégé.

P1 ne sait pas vérifier ces trois points. La personne qui mène l'essai les atteste par écrit.

Les échanges sont des fichiers. Aucun port n'est ouvert. Côté P1, les commandes se lancent avec `python obsidia_p1_cli_v1.py`, depuis `assembly/g1_g2_runtime_v1`.

## 1. Installer et reconnaître

1. Témoin : copier `p1_temoin_portable_v1.py` seul, vérifier son empreinte dans `25_MANIFESTE_ET_REJEU.json`, puis
   `python p1_temoin_portable_v1.py initialiser --dossier D --id temoin:NOM --sortie fiche.json`
2. P1 : `fonctions temoin declarer fiche.json`
3. Comparer la clé publique **de vive voix**, puis `fonctions temoin reconnaitre temoin:NOM`

## 2. Ancrer

1. P1 : `fonctions temoin demande --sortie demande.json`
2. Témoin : `python p1_temoin_portable_v1.py recevoir --dossier D --demande demande.json --sortie reponse.json`
3. P1 : `fonctions temoin enregistrer reponse.json --demande demande.json`

## 3. Contrôler la fraîcheur

Une réponse ancienne peut être rejouée. P1 tire donc un défi neuf à chaque contrôle.

1. P1 : `fonctions temoin demande --controle --sortie defi.json`
2. Témoin : `python p1_temoin_portable_v1.py attester --dossier D --demande defi.json --sortie attestation.json`
3. P1 : `fonctions temoin fraicheur --reponse attestation.json`

Le défi vaut sept jours et ne sert qu'une fois.

## 4. Les essais qui qualifieront C26

| # | Essai | Attendu |
|---|---|---|
| 1 | Sauvegarder P1, continuer à travailler, ancrer, restaurer l'ancienne sauvegarde, porter un défi neuf | `ROLLBACK_SUSPECTE`, restauration refusée |
| 2 | Présenter la réponse gardée avec l'ancienne sauvegarde | `REJEU_NON_EXCLU` |
| 3 | Restaurer **tout le disque** de P1 par une image système, puis porter un défi neuf | `ROLLBACK_SUSPECTE` |
| 4 | Restaurer un ancien état du témoin | `TEMOIN_EN_RECUL` |
| 5 | Modifier un octet dans le dossier du témoin | `ETAT_DU_TEMOIN_ALTERE` |
| 6 | Éteindre le témoin | verdict `INCONNU`, jamais « à jour » |
| 7 | Remplacer le témoin, avec puis sans sa dernière déclaration | continuité, puis rupture écrite |
| 8 | Révoquer le témoin, puis présenter une de ses réponses | refus |

Après une restauration, demandez toujours un défi neuf. Une copie brute du dossier, faite hors de la commande `restaurer`, ramène avec elle les défis qui attendaient.

## 5. À rapporter

Pour chaque essai : date, machines, personne, commande, sortie complète. Puis une phrase signée par la personne qui tient le témoin, sur les trois conditions d'indépendance.

**Résolu quand** l'essai 3 est refusé grâce à une réponse venue de l'autre machine.

Un témoin atteste. Il n'autorise rien : KX108 reste seul à décider.
