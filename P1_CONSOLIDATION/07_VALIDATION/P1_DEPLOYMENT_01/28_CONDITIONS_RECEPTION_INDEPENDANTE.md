# Conditions de réception indépendante (LOT D07.D)

| ID | Condition | État | Responsable | Outil / Dossier | Critère | Conséquence si absent |
|---|---|---|---|---|---|---|
| IND-01 | Relecture sécurité indépendante (Q01) | `ATTENTE_INTERVENTION` | Examinateur tiers | `P1_QUALIFICATION_02/25_DOSSIER_EXAMINATEUR_INDEPENDANT.md` | Aucun contournement non documenté | Pas d'exploitation multi-organisations |
| IND-02 | Exercice physique C26 sur 2e machine | `ATTENTE_MACHINE_EXTERNE` | Fondateur / Tiers | `15_PROTOCOLE_C26_PHYSIQUE.md` + `11_INSTALLATION_TEMOIN.ps1` | Essai 3 (`ROLLBACK_SUSPECTE`) refusé | Anti-rollback disque non démontré |
| IND-03 | Attestation C132 indépendante | `ATTENTE_INTERVENTION` | Vérificateur tiers | `17_PROTOCOLE_C132.md` | `measurement-review` conforme + contre-épreuves HOLD | Tout `PRE` reste `HOLD` |
| IND-04 | Transmission autonome par un tiers | `ATTENTE_INTERVENTION` | Autre exploitant | `10_INSTALLATION_RUNTIME.ps1` + `12_VERIFICATION_INSTALLATION.ps1` | Installation et cycle sans aide | Autonomie d'exploitation non prouvée |
| IND-05 | Relecture formelle Lean ↔ Python | `ATTENTE_INTERVENTION` | Spécialiste Lean | `P1_QUALIFICATION_02/PREUVES/*.lean` | Avis écrit sur écarts et portée | Raffinement formel non établi |
