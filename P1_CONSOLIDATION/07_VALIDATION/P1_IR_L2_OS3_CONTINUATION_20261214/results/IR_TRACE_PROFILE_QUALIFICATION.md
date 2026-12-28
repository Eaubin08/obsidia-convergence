# Profil de trace IR L2 local (qualification partielle)

Ce profil conserve l'alphabet historique unique de 12 tokens. Le contrat source ne fournit que la liste des tokens et des `ir_hint`; aucun schema de charge utile par token n'a ete trouve. Le profil de capture locale decrit ici n'est donc pas declare comme schema canonique du pack.

`capture_python_transition` utilise le hook documente `sys.setprofile` pour observer CALL/RETURN Python, capture les exceptions remontant au wrapper comme ERROR et encadre le laboratoire par des mesures `time.monotonic_ns`. L'ordre des evenements est rendu en FLOW. Les probes applicatives enregistrent explicitement STATE, VALUE, READ, WRITE et EVENT. Les callbacks applicatifs ne sont pas une attestation independante.

COND et LOOP acceptes dans la representation restent `DECLARED_NOT_OBSERVED` quand ils proviennent d'une declaration du fixture. Aucune execution n'est declenchee par la lecture IR. Le profil n'a pas d'interpreteur, de dispatch CALL ni d'appliqueur WRITE.

La provenance `LOCAL_LAB_PYTHON_PROFILE_CAPTURE` signifie capture en processus local seulement; l'empreinte apporte l'integrite du JSON, pas l'authenticite d'un observateur externe. Le champ raw_source_bytes_observed reste false.
