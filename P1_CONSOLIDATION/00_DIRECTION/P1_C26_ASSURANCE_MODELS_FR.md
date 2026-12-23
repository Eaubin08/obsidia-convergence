# P1 — C26 : modèles d'assurance anti-rollback (présentation pour décision)

PRÉSENTATION POUR DÉCISION : rien n'est installé, aucun matériel (ni TPM, ni emplacement NV) n'est modifié, aucun témoin n'est exploité.

**Ce qui existe** : vérificateur construit et qualifié ; client de témoin NON construit ; indépendance du témoin NON établie ; D8 : primitives TPM déclarées par le Fondateur, ANTI_ROLLBACK_PROVEN = faux.

## M1 — Témoin indépendant sur une autre machine (par exemple votre autre poste)

Une seconde machine que vous possédez garde le dernier compteur signé (Ed25519) ; P1 vérifie la déclaration par `ancrage fraicheur`.

- **Indépendance** : Moyenne : indépendante du stockage de CE poste, mais même exploitant, même réseau domestique, mêmes sauvegardes possibles.
- **Anti-rollback** : Détecte la restauration de CE poste si la seconde machine n'est PAS restaurée avec lui ; ne protège pas si les deux sont restaurées ensemble ou si un attaquant contrôle les deux.
- **Portabilité** : Bonne : un fichier de déclaration signé, indépendant de la machine ; la machine témoin est remplaçable.
- **Récupération** : Perte de la machine témoin : le dernier compteur est perdu ; réinitialisation possible par décision humaine (rupture de chaîne à consigner). Clé du témoin à sauvegarder séparément.
- **Coût** : Aucun matériel à acheter (vous avez déjà deux postes) ; coût = discipline d'exploitation ; aucun prix inventé.
- **Dépendances** : Un client de témoin (à construire : non construit aujourd'hui) ou transfert manuel des déclarations ; clé publique du témoin fournie par vous ; allumage de la 2e machine.
- **Limites** : Disponibilité liée à une machine personnelle ; aucune preuve d'indépendance au sens d'un tiers.
- (Modèle du protocole : D (hors ligne) ou B (tiers) selon le degré d'automatisation)

## M2 — Témoin distant indépendant (service que vous ou un tiers exploitez, ou autorité d'horodatage)

Un serveur hors de vos postes garde le dernier compteur ; variante : horodatage public RFC 3161 ou registre d'ancrage.

- **Indépendance** : Forte si l'exploitant est un tiers et ses sauvegardes ne sont pas restaurées avec les vôtres ; moyenne si vous l'exploitez.
- **Anti-rollback** : Bonne : le compteur vit hors de vos disques. Un horodatage seul prouve l'existence à une date, pas que l'état est le plus récent : il faut interroger la dernière entrée.
- **Portabilité** : Très bonne : indépendante de la machine et du lieu.
- **Récupération** : Rotation de clés possible ; si le service disparaît il faut un autre témoin et consigner la rupture ; la clé publique du témoin doit être conservée hors ligne.
- **Coût** : Variable selon l'exploitant (abonnement, hébergement ou service d'horodatage) : à demander ; aucun prix inventé.
- **Dépendances** : Réseau ; confiance dans l'exploitant ; client de témoin à construire (non construit) ; exploitant et clé publique à décider ; effet réseau sortant à autoriser explicitement.
- **Limites** : Disponibilité réseau ; confiance dans l'exploitant ; donnée envoyée à un service externe (seulement des empreintes et compteurs) ; non qualifié tant que non exploité.
- (Modèle du protocole : B et C)

## M3 — Ancrage matériel TPM 2.0 (compteur NV)

Un compteur monotone dans le TPM de la machine, non restaurable avec le disque.

- **Indépendance** : Moyenne : indépendant du DISQUE mais contrôlé par la même machine et la même personne ; ne protège pas contre qui contrôle machine ET matériel.
- **Anti-rollback** : Bonne contre la simple restauration du disque ou d'une sauvegarde : le compteur matériel ne recule pas.
- **Portabilité** : Faible : lié à UN poste physique ; un changement de carte mère ou une réinitialisation du TPM perd le compteur ; non utilisable depuis l'autre machine.
- **Récupération** : Réinitialisation, remplacement ou effacement du TPM : le compteur disparaît ; il faut prévoir une procédure de ré-ancrage humaine et un second témoin.
- **Coût** : Pas d'achat si le TPM est présent (D8 : TPM 2.0 Intel sur le portable, déclaré par le Fondateur) ; coût = travail de construction et de qualification.
- **Dépendances** : D8 (12/12) signale NV_DefineSpace, NV_Increment, NV_Read, NV_ReadPublic et NV_Certify disponibles, 12 emplacements NV existants, MAIS aucun emplacement choisi ni défini et OWNER_AUTH_AVAILABLE = faux : définir un emplacement modifie l'état du TPM et exige votre autorisation propriétaire. Un client TPM (non construit) est nécessaire.
- **Limites** : Non vérifié par l'assistant (déclaration du Fondateur) ; état du TPM non modifié ; l'autre poste n'est pas documenté.
- (Modèle du protocole : A)

## M4 — Combinaisons

Plusieurs mécanismes en même temps : par exemple TPM + témoin sur l'autre machine, ou témoin distant + témoin hors ligne, avec une règle de quorum k sur n.

- **Indépendance** : La plus forte : supprime le point de défaillance unique si les témoins ont des exploitants et des supports différents.
- **Anti-rollback** : La plus forte : il faut défaire tous les témoins requis pour faire reculer l'état ; chaque témoin détecte à son tour.
- **Portabilité** : Dépend des composants (le TPM reste lié à son poste).
- **Récupération** : Plus de cas : perte d'un témoin tolérée par le quorum ; règle de désaccord et de remplacement à définir.
- **Coût** : Somme des coûts des composants + complexité d'exploitation.
- **Dépendances** : Tout ce qui précède pour chaque composant ; règle de quorum et d'arbitrage à décider (qui arbitre, quelle trace).
- **Limites** : Plus complexe donc plus d'erreurs possibles ; plus long à qualifier ; rien n'est construit.
- (Modèle du protocole : E)

## Lecture comparative

Aucun modèle n'est « le bon » : le choix dépend du niveau d'assurance exigé (client, audit) et de ce que vous acceptez d'exploiter. M1 et M2 n'exigent aucun matériel nouveau ; M3 exige votre autorisation propriétaire sur le TPM ; M4 se construit par étapes.

## Décisions à prendre avant toute installation

1. modèle ou combinaison retenus et niveau d'assurance cible
2. exploitant et lieu d'exploitation du témoin (hors de ce poste et de son stockage)
3. clé publique du témoin, politique de rotation et de perte
4. fréquence d'ancrage et événements qui l'imposent (reprise, sauvegarde, promotion)
5. règle en cas de désaccord ou de rupture de chaîne
6. pour M3 seulement : autorisation propriétaire du TPM et choix de l'emplacement NV

Aucune installation, aucune modification de matériel ou du TPM n'a été faite.
