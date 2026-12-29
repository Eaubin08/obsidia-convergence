# Conservation et incident K1 — état au 29/12/2026

Relevé en lecture seule. Aucune clé lue, aucune archive téléchargée, rien de restauré.

## 1. Références des campagnes

| Campagne | Commit | Protégé sur ce poste par | Sur GitHub |
|---|---|---|---|
| FUNCTIONAL-01 | `fab305c` | `main`, `p1-exploitation-02-udip`, `p1-functional-03` | non |
| FUNCTIONAL-02 | `68e893e` | `p1-functional-03` | non |
| EXPLOITATION-02 à 06 | `f7ae6a5` | `p1-exploitation-02-udip`, `p1-functional-03` | non |
| Convergence | `a95cbf4`, `649a380` | `p1-functional-03` | non |
| FUNCTIONAL-03 | `549f340` | `p1-functional-03` | non |

L'étiquette protège contre un nettoyage de Git, pas contre la perte du disque : **tout ce qui suit `d8af432` (METADATA-05) n'existe que sur ce portable.**

## 2. Proposition A : correction

Le dossier du Fondateur de FUNCTIONAL-03 disait que 17 fichiers n'étaient gardés nulle part. **C'était faux.** Le pilote compare aux têtes des chantiers et ignorait les références `conservation/metadata-01`.

- Les 17 sont sur GitHub depuis le 28/12 à 03:07, au même chemin et avec la même taille. Le reçu METADATA-01 déclare une relecture conforme, et leurs dates de modification sont antérieures.
- La tête du worktree P1 est maintenant gardée par `p1-functional-03`.
- **Il ne reste donc rien à appliquer dans la proposition A.**

| Chantier | Fichiers concernés | Dernière modification | Gardés par |
|---|---|---|---|
| `obsidia-convergence` | `scripts/obsidia_build.py`, `scripts/obsidia_governed_apply_v0.py`, `scripts/obsidia_governed_rollback_v0.py` | 28 et 30/11 | `conservation/metadata-01/historique` (`04d4925`) |
| `obsidia-convergence-p1-build-repair` | `scripts/obsidia_governed_apply_v0.py`, `proofs/audit_merkle_readonly_4a1.py`, et 12 captures de `apps/p1_governance_console/docs/screenshots/` : `01_vue_generale`, `brody`, `campaigns`, `conservation`, `constitution_v8`, `contracts`, `diagnostics`, `executions`, `gateway`, `heritage`, `missions`, `workflows` | 09 au 16/12 | `conservation/metadata-01/codex1` (`97dc4fa`) |

Chemins relatifs à `assembly/g1_g2_runtime_v1/`.

**Ce que le pilote ne comptait pas** : les fichiers jamais ajoutés à Git. Les 6 d'`obsidia-convergence` sont conservés. Dans `p1-build-repair`, 6 518 sur 11 278 ne le sont pas dans les références examinées (45 Mo, au plus tard du 11/12). Tous sont dans des dossiers `07_VALIDATION/run-temp-*`, des restes d'essais d'après leur nom. À ne pas supprimer sans décision.

## 3. Incident K1

`AppData\Local\Obsidia` a été retiré à 07:11 le 29/12, par AGY, sur consigne du Fondateur. **Ce n'est pas une régression démontrée de KX108** : le module couvert par le reçu a toujours l'empreinte `f6c102ac…`, celle du reçu.

| Élément | État sur ce poste | Trace dans l'archive d'AGY |
|---|---|---|
| Reçu fondateur | intact : `P1_FUNCTIONAL_02/RECU_K1_FINALITE.json`, dans Git | sans objet |
| Demande et décision PRE | absentes | présentes dans la liste des noms |
| Chemin K1 | écrit dans le code : `%LOCALAPPDATA%\Obsidia\KX108` pour la clé, dossier personnel en dur pour la demande PRE | sans objet |
| Clé fondatrice | absente | présente dans la liste des noms |

**L'archive** faite par AGY avant le retrait existe et contient ces éléments, d'après la seule liste de ses noms. Son emplacement, son contenu et sa fragilité sont décrits au Fondateur hors de ce dépôt, qui est public. Que la clé et la demande y soient intactes n'est pas prouvé : seul un essai K1 après restauration le dira. Une clé protégée par DPAPI ne s'ouvre qu'avec le compte Windows qui l'a protégée.

**Précaution** : tant que la clé manque, le code utilise hors production une clé provisoire, différente à chaque lancement. Rien de ce qui serait signé ainsi ne vaut preuve K1. De plus, 20 modules désignent encore `AppData\Local\Obsidia` ; certaines commandes peuvent recréer ce dossier.

## 4. Emplacement durable proposé (non créé, non essayé)

Un dossier dédié, hors dépôt, hors interface, hors AppData et hors OneDrive, par exemple `C:\Users\User\ObsidiaP1Confiance\`, désigné par un seul réglage, `OBSIDIA_P1_CONFIANCE`.

- P1 donnerait ce dossier comme `LOCALAPPDATA` à la seule commande K1. Le chargeur de clé, qui lit déjà cette variable, resterait **inchangé**, avec tous ses contrôles.
- À modifier après accord : la commande `fonctions fondateur` et l'essai K1, qui portent un chemin en dur. Aucun fichier du noyau.
- Réglage absent ou dossier absent : refus clair, jamais de clé de remplacement.
- Accès limité au compte du Fondateur.

Restauration, par le Fondateur seul : extraire uniquement `KX108/` et `p1_native_pre/2cc400…/`, lancer `k1-etat`, puis `k1-rejouer --confirmer`. En cas d'échec, conserver la sortie et ne rien régénérer.
