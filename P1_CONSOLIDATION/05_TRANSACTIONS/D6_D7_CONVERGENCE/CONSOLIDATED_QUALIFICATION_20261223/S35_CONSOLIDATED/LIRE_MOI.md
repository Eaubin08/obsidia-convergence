# S34-D5 — Réconciliation C2 et tests K1 à fixture partagée

Le journal D4 Windows confirme 16/16 pilote et 15/22 historique, 7 FAIL. Aucun SKIP natif levé. Ce pack ne modifie aucun moteur natif. Il distingue les nouveaux tests de remplacement et les originaux. Les deux cas de récupération avant POST restent ouverts : aucune autorité de restauration inventée.

## Exécution
Windows : `python -B run_lab.py --runtime <runtime> --historical` : 16 pilote + 9 réconciliation + 11 liaison + 12 tickets + 15 historiques conservés = 63 attendus. `--diagnostic-original` rejoue en plus les 22 corps originaux (7 échecs D4 attendus, non masqués). `--regression` ajoute 17 PRE et 24 POST, sans compter ces tests deux fois. Linux/archive : `--local-only` exclut explicitement deux scénarios dépendant des modules manquants (reader Obsidure, DPAPI); 46 attendus hors historique. Les sources auxiliaires du runtime local reconstruit hors manifeste ne sont pas déclarées identiques à S32. Les deux dépendances PC1 supplémentaires sont vérifiées avant/après, mais ne sont pas épinglées à une empreinte historique connue.

## Correspondance D4 -> D5
- 07/08 : séparation entre restauration après POST négatif authentique (source supprimée ou modifiée entre POST et rollback) et refus d'une restauration après POST ALLOW sur un simple code d'erreur. L'indépendance par rapport à la source est démontrée, pas la restauration après ALLOW sans nouvelle autorité.
- 12/14/15 : injection effectivement atteinte au niveau de `os.replace` du circuit C2 natif, vérification des octets et de l'absence de revue positive. Pour 15, une exception non OSError exerce le catch externe. Les corps historiques originaux restent inchangés et ne sont pas comptés comme PASS.
- 10/13 : panne de scellement ou écriture B suivie d'une exception. Préimage scellée conservée et refus de restauration non authentifiée. La récupération sûre avant POST n'est PAS implémentée.

## Écart 45
Le log S32 `Texte collé(20261212-164813).txt` ligne 124 contient un groupe SKIPPED [45] attribué à `test_governed_content_apply_c2_v0.py:224` (lieu du pytest.skip, non identifiant du test). Le fichier a 22 fonctions appelant `_world`; `test_k1_pre_action_binding_positive_v1.py` en ajoute 11 via `runpy`; `test_kx108_k1_ticket_decision_binding.py` en ajoute vraisemblablement 12 via `_approved_world`. 22+11+12=45. Inventaire cohérent, exactitude des node IDs du S32 à confirmer via JUnit/rapport détaillé. Les tests de liaison et de ticket réutilisent le PRE signé D3. La fixture `_decide` du second groupe recharge le reçu authentique déjà produit au lieu de créer une seconde décision; ses appels négatifs natifs sont conservés. Le test de perte de clé porte alors sur la vérification d'un reçu existant, non sur la production d'un nouveau reçu. Aucune conclusion de fermeture native.

## Suite technique
Le chemin C2 de récupération avant POST doit utiliser une autorité de transaction explicitement liée au PRE, au worktree, à A/B et au journal durable, en réutilisant si possible les invariants WAL déjà démontrés par K1. Ne pas restaurer sur déclaration du producteur, ne pas fabriquer de reçu POST, ne pas effacer l'état C inconnu, ne pas assimiler le scellement structurel C2 à une authentification indépendante. Le confinement OS intégral et la consommation unique inter-circuits restent ouverts.
