# P1-R07B — Dossier séparé de réparation documentaire

## Constat

Le DOCX Constitution V0.3 présente six titres d’articles sans corps de disposition. Les Archives V0.3 retrouvent pour chacun un titre source et une provenance vers un export historique, mais le DOCX Archives ne contient pas les lignes du corps elles-mêmes. Il ne contient que l’index de provenance et le manifeste. La méthode inscrite dans les Archives indique que 105 extraits ont été comparés verbatim aux fichiers bruts et que les 28 empreintes ont été vérifiées; elle précise aussi qu’aucun texte n’a été inventé.

Une recherche bornée du worktree n’a pas trouvé les fichiers bruts `Git_11.txt`, `Git_16.txt` et `Git_10.txt`, ni l’archive source V0.2. Les documents originaux ne sont pas modifiés. Les sources sont identifiées ci-dessous; les corps ne sont pas reconstitués à partir des seuls intitulés.

| Disposition | Titre exact présent dans l’index Archives | Source brute désignée | Référence source | Taille et empreinte inscrites dans l’index | Restauration R07B |
|---|---|---|---|---|---|
| Article 55 ter | Deux formes de HOLD | S11 — Branche — Vérification provenance Git_11.txt | l. 7–17 | 4 811 octets; 99 lignes; SHA-256 `1cff643712373250ee849fd935bcf63fca1c59aa8954239e94e76ea5be393720` | Référence exacte retrouvée; corps absent du DOCX Archives et du DOCX Constitution. Non restitué sans fichier brut. |
| Article 55 quinquies | Traitement des remontées externes | S11 — Branche — Vérification provenance Git_11.txt | l. 26–74 | 4 811 octets; 99 lignes; SHA-256 `1cff643712373250ee849fd935bcf63fca1c59aa8954239e94e76ea5be393720` | Référence exacte retrouvée; corps absent des fichiers fournis. Non restitué sans source brute. |
| Article 57 | Droits fondamentaux de l’utilisateur | S28 — Branche — Vérification provenance Git_10.txt | l. 11–27 | 5 180 octets; 111 lignes; SHA-256 `95c5d5dbdcbc55ad6fdb3b9c83702ac71325c97915ba57364bf6dc9c67eba7ec` | Référence exacte retrouvée; aucun corps textuel extrait des archives fournies. |
| Article 58 | Devoirs fondamentaux de l’utilisateur | S28 — Branche — Vérification provenance Git_10.txt | l. 28–40 | 5 180 octets; 111 lignes; même SHA-256 S28 | Référence exacte retrouvée; aucun corps textuel extrait des archives fournies. |
| Article 60 | Séparation des patrimoines cognitifs | S28 — Branche — Vérification provenance Git_10.txt | l. 72–84 | 5 180 octets; 111 lignes; même SHA-256 S28 | Référence exacte retrouvée; aucun corps textuel extrait des archives fournies. |
| Article 86 | Cycle de vie d’une autorité | S16 — Branche — Vérification provenance Git_16.txt | l. 40–61 | 6 243 octets; 131 lignes; SHA-256 `c8b56d618dd101f9f57476731374eec69911f19cba18067c9cddbedaa4848fe6` | Référence exacte retrouvée; corps non restitué faute du fichier brut. |

## Action documentaire requise

Pour restaurer ces corps sans interprétation, récupérer les trois fichiers historiques exactement identifiés par leurs hashes, extraire les lignes indiquées avec leur contexte d’en-tête et vérifier leurs empreintes complètes avant d’éditer une nouvelle révision du DOCX. La source d’extraction doit être l’artefact historique authentique correspondant; les références Sxx seules ne suffisent pas à reconstruire le contenu.

Les dispositions 55 ter et 55 quinquies ne reçoivent donc aucune règle comportementale R07B fondée sur leur intitulé. Les fonctions génériques de signal et de HOLD réutilisent leurs contrats runtime existants, sans les attribuer à ces deux articles.
