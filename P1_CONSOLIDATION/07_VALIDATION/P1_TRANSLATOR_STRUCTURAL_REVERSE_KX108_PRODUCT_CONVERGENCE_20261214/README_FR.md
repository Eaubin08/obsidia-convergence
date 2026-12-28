# P1 - convergence du traducteur structurel et de la frontiere KX108

Ce paquet contient les sources completes de la voie modifiee, les suites de qualification, les contrats IR historiques et les references readonly KX108 utilisees. Il ne contient pas une activation produit ou une autorisation d action.

## Resultats

- Corrections HTTP : erreur attribuee a l operation tentee; operation suivante explicitement NOT_EXECUTED; secrets occultes dans query, URL et corps JSON, pertes signalees.
- ContextPacketV2 : correspondance exacte du contenu IR et des champs proteges; booleens stricts; extensions explicites non qualifiees.
- Reverse structurel : JSON et XML ElementTree projettent vers une representation compatible; relations/provenance preservees; pertes lexicales XML declarees; formats non definis refuses. Aucune inversion causale revendiquee.
- Kernel Language : constructeur Python/Lean candidat, sans mapping un-a-un des deux alphabets. Familles inconnues refusees. Lean candidat compile strictement; axiom dependency observee : propext. Binding historique Python/Lean complet et conformite runtime NON PROUVES.
- Product 1 : routeur allowliste les adaptateurs existants; IR structurel/trace verifie peut etre transmis au checker ContextPacket readonly; contrat et contexte explicites permettent aussi Product Translator -> OS4; aucun Binder/PRE/ACT n est appele.
- Campagne Windows ciblee : 128 PASS, 24 sous-tests, 0 echec, 0 skip.

## Execution

Rejouer depuis le runtime canonique avec le `test_command` de `RESULTS.json`. Compiler le candidat avec `lean -DwarningAsError=true contracts/P1_KERNEL_LANGUAGE_BINDING_CANDIDATE_V1.lean`. La liste des axiomes est dans RESULTS.json.

Les tests OS3 loopback et Windows UIA ont des dependances locales listees dans DEPENDENCIES.json.

KX108_ONLY. FREEZE=HOLD. RELEASE=HOLD. Aucun commit/push, aucune mutation souveraine et aucune requete de production.
