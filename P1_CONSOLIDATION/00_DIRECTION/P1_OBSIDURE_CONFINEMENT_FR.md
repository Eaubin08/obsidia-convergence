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
- **Confinement WSL** : `wsl.exe --exec env -i … sh -c « systemd-run --user --scope -p MemoryMax=1G -p MemorySwapMax=0 -p TasksMax=96 -p CPUQuota=100% -- timeout -s KILL <limite + 5> unshare --user --map-root-user --mount --pid --net --ipc --uts --fork --kill-child sh -c (racine neuve : /usr seul en lecture seule, partages de /usr/lib/wsl masqués, cinq périphériques, /proc, /tmp de 32 Mo ; pivot_root ; setpriv sans aucune capacité ni nouveau privilège ; prlimit) -- python3 -I - » ; liste d'autorisation d'appels système posée avant ; un processus juge, et un processus neuf par cas pour le candidat`
  - Isolé : réseau (espace de noms réseau vide : tentative de connexion refusée, vérifié) ; disques Windows et fichiers Linux : la racine ne contient que /usr, en lecture seule ; /etc, /var/log, /init, /sys et les partages de pilotes Windows sont absents (29/12/2026, vérifié) ; écritures : un seul endroit, un /tmp de 32 Mo qui disparaît ; /var/tmp, /home et /root y renvoient ; PID, IPC, nom d'hôte : espaces propres ; aucune capacité ; verdict : le juge n'exécute pas le candidat ; chaque cas a son processus ; le rapport nomme l'empreinte du candidat, sinon il n'est pas retenu ; entrée : programme et données par l'entrée standard, aucun fichier Windows lu ou écrit
  - Ressources : mémoire de TOUTE la famille : 1 Go, sans pagination disque (groupe de contrôle) ; 96 tâches pour la famille ; un cœur au plus pour la famille (CPUQuota) ; temps processeur par processus = limite demandée ; temps réel = limite + 5 s ; écritures : 32 Mo et 4096 fichiers au total, 1 Mo par fichier ; 64 descripteurs par processus ; rapport : 1,5 Mo au plus, un message du candidat 1 Mo au plus
- **Sans confinement** : uniquement avec --sans-confinement (décision explicite) ET uniquement pour du CALCUL PUR : liste blanche stricte (fonctions, retours, affectations, conditions, boucles for, compréhensions, appels aux fonctions intégrées abs, all, any, bool, dict, enumerate, float, int, isinstance, len, list, max, min, range, reversed, round, set, sorted, str, sum, tuple, zip et à des méthodes de données) ; sont REFUSÉS : import, while, classe, with, try, global, décorateur, lambda imbriqué hors liste, tout nom ou attribut commençant par un souligné, open, eval, exec, getattr, tout autre attribut ; les expressions de test sont filtrées de la même façon ; fonctions intégrées restreintes à l'exécution ; un candidat arbitraire reste donc REFUSÉ même avec cette option ; la liste blanche n'est PAS un confinement.

## Limites précises (à lire avant toute décision)

- Ce n'est pas une isolation complète : le noyau Linux de WSL2 est partagé avec les autres distributions ; une faille du noyau ou des espaces de noms la casserait.
- Une expression de cas n'est jugée hors du candidat (observation SEPAREE) que si elle n'emploie que des fonctions de premier niveau du candidat, des noms intégrés admis et des compréhensions. Sinon (objet, constante, attribut d'un résultat) elle est évaluée chez le candidat et marquée NON_SEPAREE : un candidat hostile peut alors falsifier la valeur observée.
- Même SEPAREE, le verdict porte sur les valeurs rendues pour les cas posés : il ne démontre rien sur d'autres entrées, et un candidat peut reconnaître les entrées d'un cas.
- /usr de la distribution reste lisible et ses programmes exécutables par le candidat.
- Le filtre est une liste d'autorisation pour x86_64 ; les appels admis (dont clone sans nouvel espace de noms, execve, socket locale ou IPv4) restent une surface d'attaque du noyau.
- Exige WSL2, systemd utilisateur actif (groupe de contrôle), unshare, pivot_root, setpriv, prlimit et python3 : absent, rien ne s'exécute (refus).
- Uniquement du code Python ; aucun autre langage n'est exécuté. Aucun confinement Windows natif n'existe dans le patrimoine.
- La qualification est celle d'un poste (ce portable) : elle n'a pas été rejouée sur le poste fixe.
- Le mode sans confinement n'exécute que du calcul pur (liste blanche), dans un seul interpréteur : toutes ses observations sont NON_SEPAREE.

**Permet** : Exécuter les cas de test d'un candidat de confiance moyenne issu de vos propres sources, sans réseau, sans accès à vos disques, sans écriture persistante, avec des ressources bornées pour l'ensemble.

**Ne permet pas** : Exécuter du code hostile ou inconnu sans risque : cela reste interdit par défaut.

## Pour un confinement complet

- décision du Fondateur sur le mécanisme (machine virtuelle jetable, conteneur, ou écriture d'un confinement Windows)
- qualification indépendante du mécanisme choisi
- aucun candidat arbitraire avant cela
