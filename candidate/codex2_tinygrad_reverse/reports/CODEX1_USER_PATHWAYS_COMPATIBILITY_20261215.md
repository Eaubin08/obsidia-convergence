# Compatibilité Codex 1 — parcours utilisateurs et Reverse

Référence vérifiée: `P1_TRANSLATOR_USER_PATHWAYS_OPERATIONAL_REVERSE_20261214.zip`, SHA-256 `dc4ea03fba3c9c6da96c0b211fb4fd8fee79dd3b0c45761e4d28da4e8fe480b8`.

- 133 entrées dans le ZIP.
- JUnit du rapport: 124/124 PASS; cinq rejeux UIA PASS; l'audit du chemin WSL reste borné à WSL2 et à un chroot isolé.
- Reverse DOM→HTML: projection structurelle bornée, sans récupération des octets HTML d'origine, CSSOM, pixels ou causalité.
- D-Bus/AT-SPI: découverte partielle; l'objet d'accessibilité n'est pas qualifié.
- `obsidia_ir_trace_v1.py` a le même SHA-256 dans le ZIP et le dépôt canonique vérifié: `745596b280707f8d488380429cd96651fb7d967a0ddde84f63781a0dc2f1abbf`.
- Les sept producteurs demandés sont présents dans le fichier canonique inchangé: `PLAYWRIGHT_DOM_PERFORMANCE_CLOCK`, `PLAYWRIGHT_DOM_STATE_SNAPSHOT`, `PLAYWRIGHT_DOM_MUTATION_OBSERVER`, `WINDOWS_UIA_INVOKE_CALL`, `STRACE_SYSCALL_RECORD`, `STRACE_SYSCALL_TIME`, `WSL_FILE_STATE_SNAPSHOT`.

Action d'intégration Codex 2: aucune copie de l'ancien snapshot vers le runtime. L'adaptateur Tinygrad/Tree-sitter/TypeScript reste un delta familial séparé. À la réunification, intégrer ses relations typées au moteur de composition existant en distinguant DAG de données, CST/AST, sémantique/type, contrôle, ordre de capture et transitions observées. Ne pas traiter les sept producteurs comme absents et ne pas inférer une identité UIA↔DOM.
