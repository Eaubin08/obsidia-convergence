# F4 et F5 : contrats et procédures préparés

Rien n'est installé, contacté ni activé. Ces deux phases attendent des décisions du Fondateur.

## F4 — Témoin externe

**But.** Détecter, depuis une autre machine, qu'un historique P1 a été ramené en arrière. Le témoin n'autorise rien et ne bloque rien : il constate.

**Ce que P1 envoie** : un nom d'organisation pseudonyme, le nombre d'entrées du journal, l'empreinte de la dernière entrée, la date. Jamais de contenu, d'identité ni de clé.

**Ce que le témoin garde** : la suite des envois, en ajout seul, signée avec sa propre clé. Cette clé ne vient jamais sur le poste P1.

| Situation | Réponse attendue |
|---|---|
| Nombre d'entrées supérieur, ancienne empreinte toujours présente dans le journal | COHERENT |
| Nombre inférieur au dernier reçu | RETOUR_EN_ARRIERE |
| Même nombre, empreinte différente | HISTORIQUE_DIVERGENT |
| Témoin injoignable ou signature invalide | INCONNU : jamais traité comme cohérent |

**Procédure de qualification, le moment venu**
1. L'exploitant crée sa clé sur sa machine et remet la clé publique.
2. P1 envoie trois états successifs ; le témoin répond COHERENT trois fois.
3. On restaure une ancienne copie de la base de laboratoire ; le témoin doit répondre RETOUR_EN_ARRIERE.
4. On coupe le réseau ; P1 doit afficher INCONNU.
5. On change la clé du témoin sans prévenir ; P1 doit refuser la réponse.

**Décisions attendues** : qui exploite le témoin, sur quelle machine, combien de temps les envois sont gardés.

## F5 — Pilote avec une organisation volontaire

**Périmètre.** Lecture et propositions seulement. Aucun effet réel, aucune décision automatique sur une personne, aucune sanction.

**Préconditions**
- Accord écrit de l'organisation, avec droit d'arrêt à tout moment.
- Cadre juridique relu par une personne compétente, notamment sur les données personnelles.
- Un responsable et un approbateur humains distincts, nommés par l'organisation.
- Données réduites au nécessaire ; pseudonymes par défaut ; date d'effacement fixée avant le début.
- Requalification C2/K1 du nouveau candidat faite par le Fondateur.
- Fournisseur d'identité réel : celui de P1 est un émetteur de laboratoire.
- Chiffrement du transport : le service actuel est local et sans TLS.

**Déroulement proposé, quatre semaines**
| Semaine | Travail | Continuer si |
|---|---|---|
| 1 | Décrire l'organisation, la faire relire par elle | elle reconnaît sa structure |
| 2 | Rejouer un processus passé, sans rien changer | l'écart avec le réel est expliqué |
| 3 | Comparer des propositions, avec approbation humaine | aucune garantie retirée |
| 4 | Bilan avec l'organisation, puis effacement ou prolongation écrite | décision de l'organisation |

**Mesures, fixées avant le début** : temps passé par les personnes, propositions acceptées, refusées et corrigées, erreurs trouvées par l'organisation. Aucun gain n'est annoncé s'il n'est pas mesuré avec elle.

**Arrêt immédiat** : donnée visible par une autre organisation, action non approuvée, demande d'arrêt.
