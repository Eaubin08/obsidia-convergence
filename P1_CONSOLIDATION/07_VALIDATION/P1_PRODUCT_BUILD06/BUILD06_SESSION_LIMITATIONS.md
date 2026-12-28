# Limites BUILD06

- Aucun fournisseur g?n?rique d'identit? cliente ou session de production n'existe dans le runtime. L'adaptateur emploie des cl?s Ed25519 synth?tiques ?ph?m?res en m?moire via `cryptography` 46.0.7, sans secret r?el.
- Une preuve synth?tique v?rifi?e en labo n'est ni une identit? civile ni une identit? externe. Le lien avec une organisation reste d?claratif et ne reconna?t pas un emploi ou une appartenance juridique.
- La allowlist locale n'est pas une politique native de permission cliente.
- Sans parent, le pr?parateur natif conserve `EXPLICIT_PARENT_MANDATE_REQUIRED`. Un parent synth?tique construit par le constructeur natif produit un candidat documentaire, puis S22/C655 retourne `UNQUALIFIED_HOLD` faute de preuve externe du lien organisationnel. Aucune inscription C655, ancre C675, consommation C875, d?cision Sigma, PRE, Binder ou POST n'a ?t? ex?cut?e.
- Deux tenants synth?tiques se chevauchent sur des identifiants locaux. Leur s?paration a ?t? test?e logiquement, pas en d?ploiement multi-client.
- Le hash de r?f?rence de session est propre ? une session et varie. Les re?us rejou?s dans la m?me session sont stables; les r?f?rences ?ph?m?res ne le sont pas.
- Anomalies BUILD05 conserv?es : r?f?rence C1 locale distincte de l'historique, XML divergent, C0/C2 indisponibles, S11-S13 non rejou?s.
