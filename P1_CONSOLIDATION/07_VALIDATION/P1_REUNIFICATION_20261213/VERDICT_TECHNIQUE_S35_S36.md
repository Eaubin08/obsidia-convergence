# Verdict technique S35/S36 ? reunification P1

**PARTIAL_CONVERGENCE ? runtime local reunifi?, qualification compl?te non acquise.**

Les archives des jalons, assemblages candidats pr?sents, suites de qualification, fixtures et re?us identifi?s ont ?t? conserv?s et compar?s par hash au runtime canonique. Les ?volutions pr?sentes dans le runtime ont ?t? pr?serv?es. Les archives de construction fournissent les sources et tests de laboratoire manquants de la promotion ?troite B2H2A; ils sont maintenant index?s dans la consolidation et rejou?s sans modifier leurs assertions.

R?sultats ex?cut?s sur le runtime unifi?:

- R?gression native: 732 PASS, 124 SKIP, 146 sous-tests, 0 ?chec.
- S33-D2 + pont D6/D7 cibl?s: 20 PASS, 0 ?chec.
- S35-A labo: 187/223 PASS, 29 FAIL, 7 ERROR, 0 SKIP.
- B2H2A + late-flush: 34/40 PASS, 6 FAIL.
- B2H1-Q: 16/22 PASS, 6 FAIL.

Les non-pass des essais de laboratoire s?expliquent par des liaisons historiques au registre temporaire refus?es par le contr?le courant `SHARED_LEDGER_BINDING_INVALID`, et par des d?saccords PRE/POST/C2 list?s par nodeid. Ils ne sont ni maquill?s ni corrig?s en supprimant des assertions. Les 124 SKIP restent exactement SKIP.

Les re?us Windows des candidats restent distincts des r?sultats natifs actuels. Aucune attestation externe ind?pendante, qualification de production, confinement OS Writer complet, r?cup?ration Writer ou protection anti-rollback n?est revendiqu?e. Le store reste `PARTIAL_CANDIDATE`.

`KX108_ONLY`; `FREEZE=HOLD`; `RELEASE=HOLD`. Aucune action ACT r?elle ni op?ration Git destructive ou de publication n?a ?t? ex?cut?e.
