# Dossier de qualification des sources locales — S20

| Question | État observé | Portée et limite |
|---|---|---|
| Intégrité | A : SHA-256 ZIP `aec3203b7c60af527b30a83957648e00d43a6e0758f65da4292985bc805b410a`; 751/751 fichiers conformes. B : SHA-256 ZIP `89434417728cf7f823a24f1f7494a2ff15846e0c13decec758f2022f4af8719d`; 164/164 conformes. Les 58 fichiers communs sont identiques. | Correspondance aux manifestes fournis. N'authentifie ni producteur ni origine historique. |
| Fonctionnement | S19 démontre les six fonctions F10, persistance confinée/relecture interprocessus/continuité et consommation de l'arbre par le join natif. S20 valide un candidat de gouvernance raccordé aux résolveurs natifs P1. | Laboratoire synthétique uniquement. Aucun effet de réponse finale, Writer, enregistrement canonique ou autorité active n'est démontré. |
| Provenance historique | `LOCAL_CANDIDATE_NOT_AUTHENTICATED`. La déclaration A « 51 mêmes blobs, 211 différents, 489 absents de HEAD » est une comparaison locale au HEAD de référence. | Les absences et différences ne disent pas à elles seules quel dépôt ou auteur a produit les octets. L'origine Git/remote n'est pas authentifiée. |
| Reconnaissance de source | Non établie par l'empreinte, le manifeste ou les tests. | Nécessite que le mainteneur ou une autorité de source reconnue confirme dépôt canonique, remote, branche/commit, périmètre et provenance des fichiers hors HEAD. |
| Autorisation d'intégration | `false`. | L'autorisation opérationnelle future doit être explicite, humaine et limitée aux fichiers, empreintes, base/HEAD et transitions visées. La reconnaissance de provenance ne vaut pas autorisation d'intégration. |

Une signature actuelle authentifie au mieux un acte nouveau, selon le contrat et l'autorité reconnue au moment de sa création. Elle ne reconstitue pas la provenance historique d'une archive et ne rend pas rétroactivement authentiques ses manifestes.

## Interventions humaines nécessaires

1. Le mainteneur/autorité légitime de la source authentifie l'origine historique et le lien dépôt/commit/manifeste des fichiers proposés. Conserver l'attestation de provenance distinctement des hashes de transfert.
2. L'autorité P1 compétente approuve explicitement une intégration déterminée : liste des chemins, empreintes, dépôt/base/HEAD cible, tests exigés et limites d'effet. Aucun accord général ne découle du présent dossier.
3. Le fondateur, s'il formalise D10–D12, examine le payload canonique exact, obtient un dossier et nonce frais via le mécanisme constituant natif puis signe personnellement. Les artefacts T97 examinés ont une portée `INITIAL_INTERNAL_AUTHORITY_DECLARATION`, nonce consommé et échéance passée; le reçu cryptographique associé ne signe pas D10–D12.
4. Les émetteurs/registrars reconnus fournissent ou reconnaissent les mandats, enregistrements/ancrages courants, état de révocation et politiques juridictionnelles applicables avant consultation/réutilisation réelle. Aucune preuve locale candidate ne remplace ces actes.
5. Pour la réutilisation à des fins d'apprentissage, une autorité de politique reconnue définit le périmètre et fait évaluer le risque de ré-identification; retirer les champs identifiants n'est pas une preuve d'anonymisation.

Aucune intervention n'est sollicitée ou exécutée par cette passe. Les conditions ci-dessus ne modifient pas `FREEZE=HOLD` ou `RELEASE=HOLD`.
