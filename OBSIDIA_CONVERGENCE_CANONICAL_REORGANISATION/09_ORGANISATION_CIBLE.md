# 09 — Organisation cible

## Principe

Le dépôt reste unique. Les frontières sont portées par les dossiers et par le sens des dépendances :

```
interface  →  adaptateurs  →  porte unique P1  →  noyau P1  →  KX108
```

Une flèche ne remonte jamais.

## Cible

| Zone | Emplacement | État |
|---|---|---|
| Noyau P1 | `assembly/g1_g2_runtime_v1/` | En place |
| Interface, service et adaptateurs | `assembly/g1_g2_runtime_v1/apps/p1_governance_console/` | En place |
| Direction, constitution, preuves | `P1_CONSOLIDATION/` | En place |
| Recherche du traducteur | `candidate/codex2_tinygrad_reverse/`, `tools/application_model/` | En place |
| Sources d'origine | `imports/` | En place, figé |
| Doctrine et guides | `docs/` | En place |
| Registre et référentiels communs | Une zone partagée du runtime | **À déplacer à l'étape B1** |

## Ce qui n'est pas déplacé, et pourquoi

- **Runtime et console** : les importations, les paquets installés et l'hôte Rust utilisent ces chemins. Un déplacement casserait la livraison sans rien clarifier.
- **Rapports R06 à R08 de la racine** : neuf manifestes ou points de reprise les désignent à cet emplacement, et `build_build10.py` les y cherche. Les déplacer rendrait ces preuves fausses. Ils sont classés F et signalés dans le README.
- **`frontend/` et `frontend_v12/`** : encore servis par le service local.
- **Registre et référentiels** : le déplacement est utile, mais il touche la ligne de commande et l'interface. Il demande un essai complet dédié.
