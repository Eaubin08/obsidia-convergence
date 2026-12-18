---
name: obsidia-mission
description: Comment exécuter et rendre compte d'une mission confiée par Obsidia P1 (instruction « OBSIDIA P1 INSTRUCTION CANDIDATE » avec un format de réponse attendu). À utiliser quand une consigne vient d'Obsidia, mentionne une mission, un handoff, un « FORMAT DE RÉPONSE ATTENDU » ou demande un bloc JSON final avec proof_sha256.
---

# Exécuter une mission Obsidia

Utilise aussi le skill `obsidia-invariants`.

## Avant de travailler
1. Lis l'objectif et le périmètre de la consigne. Reste dans ce périmètre.
2. Si une information indispensable manque, dis-le au lieu de supposer.
3. Ne pousse rien, ne publie rien, ne touche à aucun secret.

## Pendant le travail
- Fais des changements petits et vérifiables. Lance les tests qui existent.
- Garde la liste exacte de ce que tu as touché (fichiers, dossiers).
- Calcule toi-même l'empreinte SHA-256 de tes livrables si on te la demande. Ne l'invente jamais.

## Rendre compte
Termine par **un seul bloc JSON**, exactement de cette forme :

```json
{"summary":"ce que vous avez fait, en quelques phrases","delivered_outputs":["structured_result","proof_sha256"],"proof_sha256":"empreinte SHA-256 de vos livrables (64 caractères hexadécimaux)","claimed_success":false,"touched_scope":[]}
```

Règles :
- `proof_sha256` : seulement si tu l'as réellement calculée (64 caractères hexadécimaux). Sinon retire `proof_sha256` de `delivered_outputs` et laisse le champ vide.
- `delivered_outputs` : uniquement ce qui existe vraiment. Si un livrable manque, retire-le de la liste.
- `claimed_success` : `false` par défaut. Une réussite n'est pas à toi de la déclarer : la décision appartient à KX108.
- `touched_scope` : tout ce que tu as modifié, sans omission.
- Obsidia contrôlera ce retour. Un retour incomplet est normal et sera simplement signalé ; ne le maquille pas.
