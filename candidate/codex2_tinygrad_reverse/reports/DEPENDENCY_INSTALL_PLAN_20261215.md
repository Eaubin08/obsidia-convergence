# Inventaire ciblé des dépendances — Codex 2

État vérifié pour cette continuation. Les chemins et versions peuvent évoluer; les installations qui demandent un toolchain ou une intervention système restent hors de ce delta.

| Famille | État observé | Interface utile | Action retenue |
|---|---|---|---|
| Python / Tinygrad | Tinygrad 0.14.0 dans venv candidate; wheel épinglé | UOps, types, réécriture, scheduling, renderers | Exploiter sans réalisation ni exécution GPU |
| Tree-sitter | Core 0.27.0, language-pack 2.2.0 dans venv candidate | CST, champs, offsets, erreurs | 21 profils exercés; 426 entrées au catalogue, le reste non qualifié |
| TypeScript | TypeScript 6.0.2 sous préfixe npm local temporaire | AST, TypeChecker, symboles, Printer | Déjà raccordé; aucune installation globale |
| .NET / Roslyn | SDK 9.0.313 disponible; SDK 10.0.202 également observé | SyntaxTree, SemanticModel, IOperation, CFG | Utilisé depuis SDK 9 |
| Clang / LLVM | 18.1.3 Ubuntu WSL2 | JSON AST, syntax-only, LLVM IR parse | Utilisé via WSL2 |
| Java | JDK 17.0.18 | javac Tree API, javap | Profil contrôlé ajouté; cible non exécutée |
| Lean | Lean 4.36.0 présent dans `.elan/toolchains/leanprover--lean4---v4.36.0/bin/lean.exe`; commit `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` | Formalisation IR bornée | Disponible; invoqué directement avec `-DwarningAsError=true`, sans installation Elan. Voir `reports/lean_ir_formal_qualification_20261215.txt`. |
| Rust | rustc/rust-analyzer/rustc-dev absents du PATH vérifié | MIR; HIR/THIR internes selon toolchain | Installation ciblée future; aucun coût disque vérifié |
| Go | `go` absent du PATH vérifié | go/ast, go/types, SSA | Installation ciblée future; pas d'installation faite |
| Ghidra / SLEIGH | Non confirmé installé | P-code, décompilation | Téléchargement/installation dédiée nécessaire; pas d'installation faite |
| angr / pyvex | Non confirmé dans venv cible | VEX, CFG, analyse | Dépendances Python additionnelles à mesurer avant approbation |
| Naga / Tint | Non confirmé présent | Validation WGSL | Dépendance ciblée utile; à installer avant de qualifier WGSL |
| SPIR-V Tools | Non confirmé présent | `spirv-val` sur SPIR-V réel | À installer seulement avec un profil SPIR-V produit |
| Z3 / cvc5 / CBMC / Alive2 | Non confirmés présents | Contraintes et validation bornée | Aucun package installé; déterminer le besoin par obligation précise |
| PTX assembler / ptxas | Non confirmé présent | Assemblage PTX finalisé | CUDA Toolkit/pilotes non installés; d'abord identifier la finalisation Tinygrad native |
| HIP / Metal | Dépendances runtimes non confirmées; pas de matériel qualifié | Génération source selon backend | Pas de pilotes modifiés ni de code exécuté |

Les frais disque de Ghidra, rustc, Go, Naga/Tint, SPIR-V Tools, solveurs et outils CUDA n'ont pas été mesurés dans cette campagne; ils sont donc marqués inconnus et ne sont pas inventés. Le prochain lot d'installation peut être groupé autour de rustc/rust-analyzer, Go, Naga, SPIR-V Tools et d'un solveur SMT après mesure ciblée, sans réinstaller Python/Tinygrad, Tree-sitter, TypeScript, .NET, Clang/LLVM ni le JDK déjà disponibles.

## Séquence proposée

1. Confirmer l'espace disque et les licences des seuls outils ciblés.
2. Installer Rust/Go en environnement local utilisateur, puis tester leurs interfaces publiques.
3. Ajouter Naga/Tint seulement pour qualifier des WGSL issus de fixtures contrôlées; `spirv-val` ne sera utilisé que sur du SPIR-V.
4. Mesurer séparément Ghidra et angr/pyvex pour les corpus binaires de laboratoire.
5. Ajouter Z3/CBMC/Alive2 si une obligation bornée utilise effectivement leur interface.
6. Ne pas installer CUDA Toolkit, pilotes GPU, ni environnement Apple artificiel sans besoin démontré et autorisation.
