# GUIDE D'UTILISATION DU RUNTIME CANONIQUE

```python
import obsidia_p1_client_service_v1 as S
import obsidia_p1_canonical_runtime_v1 as CR  # enregistre les opérations dans S.OPERATIONS

svc = S.Service(chemin_dossier)
caller = svc.operateur("org:alpha", "actor:ada")
# 1. Soumettre un besoin :
svc.appeler(caller, "besoin.soumettre", {"mission_ref": "m1", "besoin": {"intent": "..."}, "finalites": ["GOUVERNER", "OPTIMISER"]})
# 2. Exécuter un graphe générique et persister ses résultats :
CR.executer_graphe_dans_service(svc, caller, "m1", noeuds, liens, handlers)
# 3. Invalider et recalculer sélectivement :
CR.invalider_et_recalculer_generique(svc, caller, "m1", "N2", handlers, nouvelles_entrees={...})
```
