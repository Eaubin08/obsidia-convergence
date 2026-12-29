# K1 : diagnostic et nouvel emplacement

## Deux choses distinctes

| | État |
|---|---|
| Reçu historique du Fondateur, 172 sur 172 | **valide**. Le module couvert, `scripts/obsidia_governed_apply_v0.py`, a toujours l'empreinte `f6c102ac…32c93d`. |
| Rejeu de K1 aujourd'hui, sur ce poste | **indisponible** : la clé protégée et l'enregistrement PRE ne sont plus à leur emplacement historique. |

L'essai `test_current_pre_status_revalidates_the_persisted_hold_and_build_approval` échoue donc. C'est un incident d'environnement. Il reste compté comme un échec.

## Dépendances à l'ancien chemin

| Où | Ce qui en dépendait | Maintenant |
|---|---|---|
| `periphery/world_calls/k1_dpapi_bootstrap.py` | lit la clé sous `LOCALAPPDATA` | **inchangé** ; le rejeu lui passe l'emplacement choisi, dans son seul processus |
| `fonctions fondateur k1-etat`, `k1-rejouer`, `finalite-qualifier` | chemins écrits en dur | emplacement commun |
| relecture de la demande PRE | chemins absolus scellés dans la demande | recherche au nouvel emplacement, **même empreinte exigée** ; une approbation nouvelle n'en profite pas |
| essai K1 de `test_p1_admin_cli_v1.py` | chemin écrit en dur | emplacement commun |

## Emplacement commun

Module : `obsidia_p1_trust_location_v1.py`. Ordre de recherche :

1. la variable `OBSIDIA_P1_CONFIANCE` ;
2. un `LOCALAPPDATA` redéfini : une démonstration isolée reste isolée ;
3. `C:\Users\User\ObsidiaP1Confiance`, s'il contient `Obsidia` ;
4. l'emplacement historique.

Le dossier dédié est créé, **vide**, sans héritage de droits, réservé au compte Windows et au système. Un emplacement dans un dépôt Git, dans AppData ou redirigé par un lien est refusé.

## Ce qui n'a pas changé

KX108, la cryptographie et le chargeur de clé. Aucune clé n'a été lue, copiée ou régénérée. L'archive n'a pas été ouverte : seuls ses noms de fichiers ont été consultés. K1 n'a pas été rejoué.
