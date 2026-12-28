# Proposition BUILD06 ? administration cliente locale versionn?e et gouvern?e

Priorit? : fermer le raccordement entre le parcours local BUILD05 et les contrats natifs d'identit?/session et de pr?sentation cliente, sans ajouter de moteur d'autorisation.

Construire un adaptateur API/CLI versionn? avec sch?ma de r?ponse client, pagination/limites de taille, contr?le d'isolation organisationnelle issu d'un contexte authentifi? natif, politique de minimisation, journal documentaire local et gestion de reprise idempotente. R?utiliser Product Intake, les consommateurs natifs d'identit?/juridiction/mandat, les refus S11-S13/S22 et les fonctions BUILD01-05. N'?mettre aucun droit: la d?cision reste au seul organe comp?tent.

L'admission d?pend d'une pr?condition explicite : identifier le contrat natif d'identit? cliente/session authentifi?e et son consommateur autoris?. Si indisponible, l'API reste simulation documentaire locale. Phase 3 devra traiter le transfert gouvern? du dossier, PRE/POST, Binder et op?rations ?ventuelles sous contr?les KX108; aucun de ces raccordements n'est inclus dans BUILD05.
