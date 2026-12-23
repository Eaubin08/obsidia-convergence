# C26 — Protocole de déploiement d'un témoin indépendant (anti-rollback)

**Statut : protocole préparé. Rien n'est installé, activé ni contacté.** L'installation d'une infrastructure exige une décision du Fondateur (section 6). L'indépendance du témoin n'est démontrée par aucune commande P1.

## 1. Le problème, en une phrase
Si l'on restaure un ancien état complet du disque (état + journaux + compteur local), P1 ne voit rien : tout est cohérent, mais ancien. Un compteur **stocké au même endroit que ce qu'il surveille** est restauré avec lui. La seule détection possible consiste à comparer l'état local à ce qu'un **tiers**, dont l'état ne se restaure pas avec le nôtre, a vu en dernier.

## 2. Ce qui existe déjà (construit, non reconstruit)
| Brique | Commande | Ce qu'elle garantit | Limite |
|---|---|---|---|
| Vérifier une déclaration signée | `fonctions ancrage enregistrer` | signature Ed25519 de la clé reconnue ; tête d'état liée ; compteur strictement croissant ; refus du rejeu, du fork, de la falsification | le « plus haut compteur » est enregistré **localement** : il ne protège pas contre une restauration complète |
| Détecter une restauration | `fonctions ancrage fraicheur --temoin-courant …` | compare l'état local à une déclaration **fraîche** du témoin : `A_JOUR`, `ROLLBACK_SUSPECTE` (le témoin a vu plus récent), `FORK_SUSPECT`, `INDETERMINE` | n'a de valeur que si la déclaration fraîche vient d'un témoin hors poste |
| Contrat | `fonctions ancrage contrat` | rappelle les préconditions | — |

## 3. Format de la déclaration du témoin (portable, indépendant de toute machine)
`P1_C26_MONOTONIC_WITNESS_V1` : `witness_id`, `counter` (entier strictement croissant), `state_head_sha256` (tête d'état ancrée), `issued_at_utc`, `signature_b64` (Ed25519 sur le JSON canonique des cinq premiers champs). Aucun champ ne dépend d'une machine : le témoin peut être déplacé, remplacé ou répliqué sans changer P1.

## 4. Protocole
1. **Ancrer** : P1 calcule la tête d'état (dernière empreinte du journal versionné) et la soumet au témoin.
2. Le témoin **incrémente son compteur dans son propre stockage monotone**, signe et renvoie la déclaration.
3. P1 la vérifie et l'enregistre (`ancrage enregistrer`).
4. **À chaque reprise ou restauration** (démarrage, retour de sauvegarde, changement de machine) : P1 demande au témoin sa **dernière** déclaration et lance `ancrage fraicheur`. Tout verdict autre que `A_JOUR` interrompt la reprise et appelle une décision humaine.
5. **Rotation / perte** : un changement de clé du témoin, ou la perte du témoin, est un acte du Fondateur (nouvelle « époque » signée, compteur reparti de zéro avec ancrage de l'ancienne tête). Aucune reprise automatique.

## 5. Modèles d'assurance possibles et leurs limites
| Modèle | Ce que ça apporte | Limites à connaître |
|---|---|---|
| **A. Compteur matériel** (TPM 2.0 à compteur NV, clé de sécurité, élément sécurisé) | état monotone hors du disque, non restaurable avec lui | lié à une machine physique (peu portable) ; réinitialisation ou remplacement du matériel ; ne protège pas contre un attaquant qui contrôle la machine et le matériel |
| **B. Service témoin tiers** (serveur indépendant que vous ou un tiers exploitez) | portable, simple, rotation de clés possible | confiance dans l'exploitant ; disponibilité réseau ; ses propres sauvegardes ne doivent **pas** être restaurées avec les nôtres |
| **C. Horodatage / registre public** (autorité d'horodatage RFC 3161, ancrage public) | preuve d'existence datée, vérifiable par tous | prouve « existait à telle date », pas « c'est le plus récent » : il faut interroger la dernière entrée ; dépendance externe ; coût |
| **D. Témoin humain / hors ligne** (deuxième personne ou support papier tenant le dernier compteur) | indépendance forte, aucun matériel | manuel, lent, sujet à l'erreur humaine, peu adapté à une fréquence élevée |
| **E. Quorum k sur n témoins** (plusieurs des précédents) | supprime le point de défaillance unique | plus complexe ; il faut décider de la règle de quorum et de la gestion des désaccords |
Recommandation de principe (non engageante) : commencer par B ou D pour la première qualification (aucun achat), prévoir A ou E si le niveau d'assurance exigé par un client le requiert.

## 6. Décisions du Fondateur nécessaires avant toute installation
1. Modèle d'assurance retenu (A à E) et niveau d'assurance cible.
2. Exploitant du témoin et lieu d'exploitation (hors de ce poste et de son stockage).
3. Clé publique du témoin (à fournir) ; politique de rotation et de perte.
4. Fréquence d'ancrage et événements qui l'imposent (reprise, sauvegarde, promotion).
5. Règle en cas de désaccord (qui arbitre, quelle trace).

## 7. Ce qui reste NON démontré
L'indépendance, l'exploitation hors poste, l'absence de restauration simultanée, la disponibilité et la rotation. `P1_FINAL_RECEIPT.json` conserve ce blocage en « infrastructure externe ».
