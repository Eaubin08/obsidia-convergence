# Rejeu natif propre BUILD11

Rejeu ex?cut? depuis le commit natif `44d8e6f` dans un clone local neuf cr?? avec `git clone --local --no-hardlinks --no-checkout`, puis checkout d?tach?. Aucun fichier du worktree AGY ni console n'a ?t? lu. L'artefact externe Codex1 ?tait absent du clone et a ?t? d?clar? `ABSENT_EXTERNAL_DEPENDENCY`; le g?n?rateur l'a conserv? comme d?pendance externe sans l'importer.

R?sultats : g?n?rateur BUILD10 exit 0; suite native BUILD10 = 15 PASS; BUILD11 nouveaux contr?les + convergence BUILD10 = 25 PASS; finaliseur exit 0; r?gression BUILD07?09 = **263 PASS, 5 FAIL, 21 ERROR, 50 sous-tests PASS, 0 SKIP**, statut `FAIL`. Le rejeu complet retourne donc exit 1 de fa?on attendue, sans masquer les ?checs. Les quatre divergences Sigma/C132 et le HOLD PRE restent ouverts; les 21 erreurs POST sont des setup bloqu?s par ce HOLD.

L'archive historique conserv?e dans la branche garde SHA-256 `e47a05d0c41802bbfcf3a395fc831a6f0a57484f8568182d8994d00e14c00e1a`. L'archive r?g?n?r?e dans le clone temporaire a SHA-256 `e6afd176942f317f772498d9f327314e4f80211d10bbcfe89ada38ddf061d4de`; elle ne remplace pas l'archive historique. Transcription int?grale : `NATIVE_CLEAN_REPLAY_TRANSCRIPT.txt`.
