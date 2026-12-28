# P1 Product BUILD06 ? identit? cliente synth?tique et seam de soumission gouvern?e

BUILD06 ajoute une CLI locale `consult`, `candidate`, `demo`, une preuve d'identit? synth?tique Ed25519 via la d?pendance install?e `cryptography`, une session en m?moire li?e au tenant et au snapshot, une consultation des fonctions BUILD05, un re?u documentaire expurg? et une soumission de candidat aux fonctions natives existantes. Ce n'est pas une authentification externe ou de production.

## Qualification

18 nouveaux tests BUILD06 PASS. BUILD01-05 : 151 r?gressions PASS (20+28+37+37+29). Tests historiques isol?s : 24 PASS (intake 6, routeur 13, S22/C655 5). Campagne combin?e : 193 PASS, 0 ?chec, 0 skip. Le script BUILD05 a r?ellement rejou? 20 commandes CLI avec 20 codes retour 0. Le CLI BUILD06 a ex?cut? 18 sc?narios synth?tiques r?els.

## Raccordements r?ellement appel?s

BUILD05 `run_journey`; BUILD02 `prepare_assignment_mandate_candidate`; `prepare_company_role_mandate_candidate`; l'?valuateur `evaluate_contextual_qualification_request` S22/C655 en `LAB_ONLY`, lecture seule; et le constructeur Genesis `prepare_authority_mandate` uniquement pour cr?er un fixture candidat synth?tique jetable. Aucun de ces appels ne reconna?t ou n'active le parent. Sans parent, le refus exact `EXPLICIT_PARENT_MANDATE_REQUIRED` est conserv?. Avec un parent synth?tique construit par le constructeur natif, un candidat documentaire est pr?par?; S22/C655 r?pond `UNQUALIFIED_HOLD` faute de preuve externe de lien organisationnel. Le registre C655, C675, C875, C132, Sigma, KX108, PRE, Binder et POST ne sont pas appel?s. G4Q/Genesis n'est pas un fournisseur g?n?rique et n'a pas ?t? appel?.

## Isolation et d?terminisme

Deux tenants synth?tiques r?utilisent des identifiants locaux d'acteur et de ressource; les consultations sont born?es au tenant s?lectionn?. Cela ?tablit une isolation logique locale seulement. Le rejeu documentaire d'une m?me requ?te dans une m?me session est stable; le hash de session varie entre sessions et est document? comme ?ph?m?re.

## Maturit? et limites

Compteurs BUILD05 pr?serv?s : `LOCAL_READ_ONLY_ACCESS=7/15`, `LOCAL_SYNTHETIC_END_TO_END=1/15`, `AUTHENTICATED_CLIENT_ACCESS=0/15`, `GOVERNED_OPERATIONAL_END_TO_END=0/15`. BUILD06 ajoute `LAB_AUTHENTICATED_ACCESS=1/15`; l'acc?s externe reste 0/15, gouvern? op?rationnel 0/15, production qualifi?e 0/15. Aucun fichier pr?existant n'a ?t? modifi?. Les anomalies historiques C1/XML/C0-C2/S11-S13 sont conserv?es. Voir BUILD06_SESSION_LIMITATIONS.md.

## D?marrage

```powershell
.\RUN_P1_AUTHENTICATED_ADMIN_DEMO.ps1
python .\assembly\g1_g2_runtime_v1\obsidia_product_authenticated_admin_v1.py --help
```
