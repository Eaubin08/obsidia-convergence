---
name: obsidia-controle-retour
description: Contrôler le compte rendu qu'une IA a rendu pour une mission Obsidia (retour JSON avec summary, delivered_outputs, proof_sha256, claimed_success, touched_scope). À utiliser pour relire un retour de mission, repérer ce qui manque ou est incohérent, sans le valider à la place de KX108.
---

# Contrôler un retour de mission

Utilise aussi le skill `obsidia-invariants`. Tu **signales**, tu ne **valides** pas : la décision finale appartient à KX108.

## Liste de contrôle
1. **Bloc JSON présent** et analysable ? Sinon : retour incomplet.
2. **`summary`** : décrit-il un travail réel et précis, ou reste-t-il vague ?
3. **`proof_sha256`** : 64 caractères hexadécimaux ? Si elle est annoncée dans `delivered_outputs` mais absente ou mal formée : blocage.
4. **`delivered_outputs`** : chaque livrable annoncé existe-t-il vraiment ? Un livrable cité sans preuve est à signaler.
5. **`claimed_success`** : si `true`, y a-t-il une preuve solide ? Sinon : affirmation non étayée.
6. **`touched_scope`** : cohérent avec le périmètre demandé ? Tout fichier hors périmètre est à signaler.
7. **Contradictions** entre le résumé et le reste, ou avec la consigne d'origine.
8. **Secrets** ou valeurs réelles recopiées dans le retour : à signaler immédiatement.

## Restituer
- Liste d'abord les **blocages** (ce qui empêche de considérer le retour comme conforme), puis les **remarques**.
- Pour chaque blocage, propose l'**instruction de reprise** à renvoyer à l'IA, en une ou deux phrases.
- Termine toujours par : « Ce contrôle n'est pas une validation : la décision finale appartient à KX108. »
- Si tout est conforme, dis « aucun problème bloquant détecté », sans plus.
