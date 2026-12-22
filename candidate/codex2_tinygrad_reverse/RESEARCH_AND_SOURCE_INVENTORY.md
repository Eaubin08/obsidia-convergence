# Inventaire historique et industriel — Codex 2

## Sources Obsidia retrouvées

| Source | Provenance | Ce qu'elle atteste | Ce qu'elle n'atteste pas |
|---|---|---|---|
| `C:\Users\User\Downloads\conversation partie  1.txt`, lignes 35663–36306 | Conversation locale | Tinygrad comme stack de calcul/IR/compilation; proximité stratégique; règle de ne pas faire un « Tinygrad bis » | Aucun adaptateur UOp exécutable préexistant ni qualification Tinygrad |
| `C:\Users\User\Downloads\conversation partie  2.txt`, lignes 1814–1985 et 2430–2500 | Conversation locale | Vision low-cost, calcul tensoriel, différence Tinygrad/Obsidia, recommandation de garder le kernel petit et de retarder CUDA/GPU | Ni API UOp précise ni contrat d'interopérabilité |
| `P1_TRANSLATOR_NATIVE_OPERATIONAL_RECONSTRUCTION_20261214.zip` | Pack canonique, SHA256 vérifié `036bd8f7ceaa750cd4e6d9017d9c78db2ba3cda4f56848fc98c8956b1fcc120a`, 105 entrées | Référence P1 native, LLVM/MLIR/WASM, alphabet IR, graphe candidat et artefacts Kernel Language | Qualification Tinygrad/UOp ou action KX108 |
| ZIP Reverse et ZIP Universal dans Downloads | Sources locales consultées en lecture seule | Contrats Reverse, sources et packs associés tels que listés dans `SOURCE_MANIFEST.json` | Inversion universelle ou raccordement Tinygrad |
| HEAD canonique observé | Branche `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882` | HEAD de référence et état local non commité relevés | Présence de ce WIP dans le worktree isolé |

Les ZIP sources sont conservés intacts. Le paquet garde les chemins et empreintes des entrées qu'il référence dans `SOURCE_MANIFEST.json`.

## Historique Kernel Language

La source Lean historique définit 14 atomes et huit familles: `CONTEXT_RUNTIME_HOOK_PACKET`, `MODULES_SHADOW_PACKET`, `GATES_SHADOW_REVIEW_PACKET`, `KX108_READONLY_INGRESS_PACKET`, `V4_STRUCTURED_CORPUS`, `ZIP2_READONLY_MEMORY`, `GRAPHITI_READONLY_INDEX` et `UNKNOWN_INPUT_FAMILY`. Tinygrad n'y figure pas. Le refus d'une famille inconnue appartient au binding consultatif. Aucun type natif d'opération KX108 ni chemin consommé par le runtime n'a été retrouvé dans les sources examinées. Aucune famille ni action Tinygrad n'est donc fabriquée.

## Tinygrad 0.14.0 — architecture et essai réel

La documentation décrit `UOp(op, src, arg)`, le registre `Ops`, le lowering vers UOps, la réécriture symbolique, le rendu et la compilation. La version installée depuis le wheel PyPI 0.14.0 a été examinée directement. Le test construit deux constantes int32 et leur addition, exporte le DAG, appelle `UOp.simplify()` et vérifie que Tinygrad retourne `Ops.CONST`; l'export résultant repasse le vérificateur de graphe.

Ceci démontre un chemin UOp et une simplification symbolique sur une fixture contrôlée. Cela n'exerce ni une API PatternMatcher directement, ni un renderer/compiler/backend, ni l'exécution GPU. Les sources sont les [docs UOp](https://docs.tinygrad.org/developer/uop/), le [guide développeur](https://github.com/tinygrad/tinygrad/blob/master/docs/developer/developer.md) et le [code UOp](https://github.com/tinygrad/tinygrad/blob/master/tinygrad/uop/ops.py). La version exacte et les empreintes du wheel sont dans `DEPENDENCIES.json`.

## Cartographie des mécanismes complémentaires

| Famille | Interface | État Codex 2 | Limite |
|---|---|---|---|
| Tinygrad | UOp DAG, symbolic rewrite, Renderer, Compiler | 79 Ops cataloguées, roundtrip par familles, PatternMatcher, graph_rewrite, scheduling et 45 rendus testés | 27 validations C/OpenCL/LLVM; PTX/WGSL non validés, aucun backend exécuté |
| Rust | AST/HIR/THIR/MIR/LLVM | MIR documenté; toolchain rustc/rust-analyzer non raccordé | Interfaces internes dépendantes du toolchain |
| Ghidra | SLEIGH/P-code/decompiler | Interface documentée; outil non qualifié localement | Dépend architecture, langue et données |
| VEX/angr/QEMU/RetDec/Remill/McSema/rev.ng/Reko | Lifting et décompilation | Recherche et documentation seulement | Disponibilité/licence/versions à examiner |
| Tree-sitter/LSP/Clang/Roslyn/TypeScript/Go/Java/Python | CST/AST, symboles, types, références | Tree-sitter 21 profils CST, Clang JSON AST, Roslyn IOperation/CFG, TypeScript Compiler API, Python AST/symtable, Java javac/javap | LSP et Go non raccordés; CST ne vaut pas analyse sémantique |
| Alive2/CBMC/KLEE/Z3/cvc5/Lean | Validation et preuve | Artefacts Lean hérités référencés; aucune preuve nouvelle d'équivalence | Domaine et hypothèses requis |
| TVM/OpenXLA/Triton/IREE/SYCL/SPIR-V | Compute/codegen multi-cible | Recherche seulement | Runtime, pilotes et versions déterminent l'accès |

La machine exposait Python 3.13.3. Tinygrad 0.14.0 a été installé uniquement dans le `.venv` local du candidat, sans dépendances, depuis le wheel épinglé. Aucune installation globale, modification de pilote ou exécution matérielle n'a eu lieu.

## Limite du graphe IR historique

Le schéma `OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1` examiné décrit des traces IR ordonnées en capture; ses relations sont explicitement non causales. Il n'établit pas un contrat général de DAG de calcul ni un format payload UOp. Le graphe Codex 2 est distinct et nomme ses arêtes `UOP_SOURCE_DEPENDENCY`, `causal=false`. Une intégration dans le graphe commun exige un contrat validé.

La documentation [rustc-dev-guide MIR](https://rustc-dev-guide.rust-lang.org/mir/index.html) décrit MIR comme CFG sans expressions imbriquées; l'accès HIR/THIR/MIR dépend des composants du toolchain. Ghidra expose P-code par des interfaces de décompilation pour les langages pris en charge ([DecompInterface](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Features/Decompiler/src/main/java/ghidra/app/decompiler/DecompInterface.java)). Cela ne signifie pas que ces outils ont été raccordés ici.


## Continuation du 15 décembre 2026

L'état précédent de 25 rendus est conservé comme mesure historique; l'archive Extended a ensuite qualifié 45 rendus : 9/9 C, 9/9 OpenCL et 9/9 LLVM syntaxiques/structurels, soit 27 validations. Les neuf rendus PTX et neuf WGSL restent non validés dans cette campagne. Aucun code généré n'a été exécuté.

Python reconstruit maintenant depuis les enregistrements AST; Roslyn exporte `IOperation`, CFG et analyses de flux; Clang JSON AST, TypeScript Compiler API 6.0.2, Tree-sitter et Java javac/javap sont raccordés dans leurs profils bornés. Tree-sitter compte 426 grammaires au catalogue et 21 profils CST exercés dans l'état courant. `reports/CONTINUATION_STATUS_IR_SUFFICIENCY_20261215.json` et le JUnit courant donnent les comptes actualisés.

La recherche KX108 a inclus le dépôt canonique, le worktree historique suivi par Git `C:\Users\User\.codex\visualizations\2026\11\kx108_zero_vote_guard_fix`, les packs Codex et les archives C515/C525/P0. Elle a retrouvé une chaîne readonly et un consommateur dry-run, mais pas de consommateur KX108 mère pour un langage général d'opérations logicielles. Les chemins et empreintes sont dans `reports/kernel_language_discovery_20261215.json`. Cette source historique est un candidat/worktree, pas une modification ou preuve de KX108 mère.

La nouvelle matrice de suffisance confronte les 79 opérations Tinygrad et conserve l'alphabet historique. Les collisions de projection primitive seule établissent des pertes bornées; elles ne démontrent ni insuffisance fondamentale ni minimalité. Voir `IR_SUFFICIENCY_RESEARCH_REPORT.md`.
