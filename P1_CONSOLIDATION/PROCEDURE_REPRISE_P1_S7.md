# Procédure de reprise P1-S7

## Point de départ stable

- Checkout de construction : `C:\Users\User\obsidia-convergence-p1-build-repair`.
- Branche attendue : `repair/p1-governed-build-convergence`.
- HEAD de référence conservé : `064c3e87192b84cb9d7bea2770ac70c83f8f8882`.
- Checkpoint courant : `P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_P1_S6.json` et dernière phase S6 dans `CHECKPOINT_GLOBAL.json`.
- Les sorties de laboratoire S6 sont temporaires et synthétiques. Ne pas les importer dans un registre souverain.

## Reprise automatique sans acte humain

Depuis n’importe quel répertoire PowerShell :

```powershell
$entry = 'C:\Users\User\obsidia-convergence-p1-build-repair\P1_CONSOLIDATION\00_DIRECTION\p1_entrypoint.ps1'
& $entry -Mode Check
if ($LASTEXITCODE -ne 0) { throw 'HEAD, manifeste ou environnement divergent; conserver et arrêter.' }
& $entry -Mode Resume
& $entry -Mode Evidence
& $entry -Mode Blockers
```

Ces commandes contrôlent et consultent le candidat. Elles ne signent pas, n’émettent aucun nonce temporel, ne publient aucun ancrage et n’activent aucune autorité.

## Séquence S7 après les décisions constituantes

| Étape | Machine / acteur | Préconditions et acte | Sortie / arrêt |
|---|---|---|---|
| 1 | Fondateur, hors runtime | Examiner `DECISIONS_FONDATEUR_A_TRANCHER.md`; décider racine, pouvoirs/limites, cycle de vie, politiques issuer/registrar/publisher/vérificateur et garantie anti-rollback attendue. Ne pas signer avant livraison d’une version exacte des contrats et de la procédure d’acte. | Décisions écrites et versionnées. Si la question reste ouverte, le sous-parcours correspondant reste HOLD. |
| 2 | Revue juridique, acteur externe | Examiner décisions et juridictions pertinentes, confirmer portée et forme des actes. | Avis référencé, date et limites. Pas de ratification implicite. |
| 3 | Fondateur + mainteneur désigné, PC1 | Convertir les décisions reçues en configuration/politique candidate; implémenter d’abord le mécanisme natif de reconnaissance/rotation/révocation requis. Faire relire code, format, empreintes et tests avant tout pin ou chargement. | Test sur données synthétiques, production toujours HOLD. Arrêt si une clé ou une valeur CLI suffit à créer la confiance. |
| 4 | Issuer civil reconnu, hors runtime | Produire l’attestation G4Q, chaîne publique, `FounderKeyBinding` et `RevocationSnapshot` courants selon le contrat. Challenge neuf seulement après que le consommateur, le stockage et la fenêtre soient prêts. | Originaux reçus; PC1 calcule les hashes, vérifie intégrité, dates, audience, issuer et révocation. Arrêt sur mismatch/expiration. |
| 5 | Producteur G4P si la politique l’exige | Fournir provenance authentifiée de l’événement historique ou, seulement si le contrat final l’exige, préparer une preuve fraîche selon une procédure complète séparée. | Conserver l’historique existant. Ne pas renouveler T98B, ne pas rejouer le nonce et ne pas transformer une preuve historique. PC2 seulement si la preuve déterminée est réellement indisponible sur PC1. |
| 6 | Autorité d’origine/registrar reconnu, PC1 | Après admission G4Q/Genesis et contrat C655 souverain accepté, vérifier le mandat complet et sa provenance; produire l’événement natif d’enregistrement et le statut de révocation selon le contrat adopté. | Reçu natif + hash. Arrêt si seul le staging candidat ou une table parallèle est atteint. |
| 7 | Publisher/témoin C675 reconnu, PC1 et service externe | Préparer le request depuis l’état C655 courant; faire publier et signer l’extension complète par le publisher reconnu; vérifier en chaîne, puis résolution C875 sur le même état. | Reçu externe, chaîne C675, statut courant C655, résultat C875 déterministe. Arrêt sur divergence, fork, stale ou signer inconnu. |
| 8 | Vérificateur indépendant C132, machine séparée; opérateur PC1 | Après reconnaissance du vérificateur et readiness de PRE, émettre le challenge exact; recevoir l’attestation signée et vérifier identité/mandat, trois dimensions d’indépendance, mesure, contexte, révocation, fenêtre et nonce. Consommer atomiquement le nonce. | Reçu original et résultat C132. Les 124 parcours ne sont réexercés qu’après satisfaction de leurs préconditions véritables. |
| 9 | Témoin externe anti-rollback ou matériel | Recevoir le checkpoint exporté, maintenir son compteur hors de la sauvegarde du runtime, renvoyer le receipt signé liant namespace, compteur, tête, Merkle et hash du checkpoint. | Vérifier politique reconnue et continuité. Tant que ce témoin n’est pas disponible, afficher `EXTERNAL_ANCHOR_PENDING` et `ANTI_ROLLBACK_NOT_PROVEN`; arrêter les parcours qui exigent cette garantie. |
| 10 | Owner Sigma, puis KX108 | Qualifier chaque règle par sa décision compétente; soumettre le même contexte à PRE natif après tous les contrats/preuves. PRE évalue la transaction exacte et son autorisation native. | Aucun succès anticipé. Si HOLD, ne pas appeler Writer. Writer/POST restent désactivés sans conditions et permissions propres. |

## Sauvegarde et reprise après interruption

Avant toute opération externe, relever `CHECKPOINT_GLOBAL.json`, l’empreinte des fichiers et l’identifiant de transaction; sauvegarder les sources/procédures et preuves exportables. Les bases actives, registres anti-rejeu, secrets et données protégées sont conservés selon leurs règles natives; aucun backup de ces éléments ne doit servir à restaurer un compteur anti-rejeu. Après interruption, reprendre au dernier reçu vérifié et comparer le checkpoint local à la référence indépendante. Toute divergence implique HOLD et conservation des deux états.

Le checkpoint Git est sélectif et reste préparatoire : identifier le diff, séparer le WIP historique des modifications S6, vérifier les empreintes et demander une autorisation de commit distincte. Cette procédure ne commit, ne fusionne et ne pousse rien.

## États invariants de reprise

`FREEZE=HOLD`; `RELEASE=HOLD`; `KX108_AUTHORITY=UNCHANGED`; `SIGMA_POLICY=UNCHANGED`; `CONSTITUTION_RATIFIED=FALSE`; `G4Q=HOLD`; `LEGAL_VALIDATION=PENDING`. PC2 n’est pas requis à la reprise S7 tant qu’une preuve essentielle précise ne s’avère pas absente de PC1.
