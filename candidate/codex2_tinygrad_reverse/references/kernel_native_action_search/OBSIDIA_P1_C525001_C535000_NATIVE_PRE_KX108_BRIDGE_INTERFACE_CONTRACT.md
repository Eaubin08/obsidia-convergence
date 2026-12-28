# Contrat candidat PRE ? Sigma ? KX108 (laboratoire)

Le code est dans `lab/native_pre_kx108_bridge.py`. Il ajoute les structures `NativePRERequest`, `NativePREEvidenceBundle`, `NativePREVerificationResult`, `SigmaQualificationRequest`, `KX108DecisionRequest` et `KX108DecisionReceipt`. Les valeurs de statut ajout?es par l?adaptateur sont des statuts candidats, pas des codes natifs.

- `NativePRERequest` porte les empreintes de la proposition, du patch et des octets source, le chemin cible et les identifiants r?els d?enveloppe/contexte/approbation lorsqu?ils existent. Les secrets n?y figurent pas.
- `verify_native_pre` appelle `translate_pre_execution_evidence_to_tooling_build_state` dans le runtime copi?. Il v?rifie le statut natif, l?enfant exact, la cible, `source_content_sha256`, `execution_authority_hash` et le p?rim?tre approuv?. Les empreintes du JSON de proposition et du diff restent des r?f?rences de tra?abilit? ; elles ne sont pas pr?sent?es comme des champs sign?s par un contrat natif qui ne les lie pas.
- `invoke_native_kx108` appelle `run_and_persist_kx108_pre_execution_decision` uniquement avec l??tat et le contexte retourn?s par le v?rificateur natif. Sur preuve absente, le point d?entr?e est exerc? avec un contexte vide : son validateur rejette avant Sigma/KX108.
- Si des preuves authentiques devenaient v?rifiables, l?entr?e native revalide les artefacts avant d?invoquer `sigma.protocols.run_tooling_build_pipeline`, puis `GuardX108`. La persistance d?cisionnelle ?ventuelle est isol?e sous `lab/native_evidence/decision_records`.
- Le re?u candidat ne peut jamais appeler le writer. Une d?cision authentique serait restitu?e uniquement comme re?u ; application, commit et push sont hors p?rim?tre.

Aucun artefact humain, HMAC, nonce souverain, PRE, ALLOW ou signature n?a ?t? fabriqu?.
