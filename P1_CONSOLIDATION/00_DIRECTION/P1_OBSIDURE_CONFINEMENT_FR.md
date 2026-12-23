# P1 — Obsidure : confinement des candidats (limites actuelles)

Un processus dans un dossier temporaire n'est PAS un confinement complet. Aucun candidat n'est exécuté sans confinement par défaut.

## Mécanismes déjà présents dans le patrimoine

- **Confinement structurel des chemins** — obsidia_batch_execution.py, obsidia_content_apply.py, obsidia_governed_apply_v0.py (« confinement du chemin source », durcissement C1), obsidia_bounded_mission_v0.py (regex lexicale + relative_to), obsidia_family_wiring_apply_bridge_v0.py. Protège : contre les chemins hors dépôt, protégés, symlinks, jonctions. Ne protège pas : n'exécute rien : ne confine pas un processus.
- **Unité de travail Git isolée** — obsidia_bounded_mission_v0 / work unit (worktree). Protège : le dépôt principal contre une écriture de mission. Ne protège pas : ne limite ni le réseau ni les ressources.
- **Espaces de noms Linux + prlimit sous WSL** — obsidia_translation_composition_v1.qualify_wsl_gdb_strace_lab_profile : unshare --user --map-root-user --mount --pid --net --fork, prlimit (cpu, mémoire, taille de fichier, descripteurs), racine en lecture seule, environnement minimal. Protège : réseau coupé, PID isolés, limites de ressources. Ne protège pas : qualifié pour un binaire C FIXE de laboratoire, pas pour du code arbitraire ; pas de seccomp.
- **Contrat du writer Windows isolé** — obsidia_governed_writer_v1.py (contrat PRÉPARATOIRE ; OS_ISOLATION_PRECONDITIONS = NOT_MET). Protège : rien aujourd'hui : aucun service, aucun IPC actif, aucun compte distinct. Ne protège pas : isolation par ACL Windows non prouvée.
- **Quarantaine du contenu hostile (caisson)** — obsidia_cognitive_runtime_bridge_v1 (statut CONFINED_PROVISIONAL). Protège : classement de contenu observé comme hostile, sans autorité. Ne protège pas : ce n'est pas un bac à sable d'exécution.

## État actuel de l'exécution des tests de candidats

- **Par défaut** : REFUS si WSL est absent (REFUSED_NO_CONFINEMENT) ; aucun candidat n'est exécuté sans confinement.
- **Confinement WSL** : `wsl.exe --exec unshare --user --map-root-user --mount --pid --net --fork sh -c « tmpfs sur /mnt /tmp /var/tmp /home /root ; prlimit --cpu=<limite> --as=1 Go --fsize=1 Mo --nofile=64 -- python3 -I - »`
  - Isolé : réseau (espace de noms réseau vide : tentative de connexion refusée, vérifié) ; disques Windows (/mnt vide, vérifié) ; écritures dans /tmp, /var/tmp, /home, /root (disparaissent, vérifié par sonde le 24/12 ; une première version laissait survivre /tmp : corrigée) ; PID (le candidat voit un espace de PID propre, vérifié) ; entrée : programme et données par l'entrée standard, aucun fichier Windows lu ou écrit
  - Ressources : CPU = limite demandée (120 s par défaut) ; mémoire virtuelle 1 Go ; taille de fichier 1 Mo ; 64 descripteurs
- **Sans confinement** : uniquement avec --sans-confinement (décision explicite de l'utilisateur) ; filtre statique obligatoire (imports et appels dangereux refusés) ; le filtre n'est PAS un confinement ; processus Python -I, dossier jetable supprimé, environnement minimal.

## Limites précises (à lire avant toute décision)

- Pas de filtrage des appels système (aucun seccomp) : le candidat peut effectuer tout appel système permis à un utilisateur non privilégié dans son espace de noms.
- Le reste du système de fichiers Linux de WSL reste LISIBLE (par exemple /etc, /usr, /proc) : fuite d'information possible ; il n'est pas modifiable par l'utilisateur non privilégié, hors les répertoires remplacés par des tmpfs.
- Pas de limite du nombre de processus ni de bombe de duplication contrôlée au-delà du délai maximal et de la limite CPU.
- Le noyau Linux de WSL2 est partagé avec vos autres distributions : une faille du noyau ou de l'espace de noms utilisateur casserait l'isolation (aucune garantie contre un attaquant déterminé).
- Dépend de WSL2 et d'une distribution avec unshare, prlimit et python3 : absent, rien ne s'exécute (refus).
- Uniquement du code Python ; aucun autre langage n'est exécuté.
- Aucun confinement Windows natif (jeton restreint, objet Job, AppContainer) n'existe dans le patrimoine.
- La qualification est celle d'un poste (ce portable) : elle n'a pas été rejouée sur le poste fixe.

**Permet** : Exécuter les cas de test d'un candidat de confiance moyenne issu de vos propres sources, sans réseau, sans accès à vos disques, sans écriture persistante.
**Ne permet pas** : Exécuter du code hostile ou inconnu sans risque : cela reste interdit par défaut.

## Pour un confinement complet

- décision du Fondateur sur le mécanisme (machine virtuelle jetable, conteneur, ou écriture d'un confinement Windows)
- qualification indépendante du mécanisme choisi
- aucun candidat arbitraire avant cela
