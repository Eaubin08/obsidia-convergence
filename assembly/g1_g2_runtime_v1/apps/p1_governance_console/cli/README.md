# Terminal OBSIDIA P1 (non souverain)

Même API locale que l'interface. Aucun pouvoir en plus : l'autorité reste KX108.

    cli\obsidia.cmd sante
    cli\obsidia.cmd etat
    cli\obsidia.cmd etat --detail C04
    cli\obsidia.cmd connexions
    cli\obsidia.cmd processus liste
    cli\obsidia.cmd processus lancer "Lire mes dépôts GitHub"
    cli\obsidia.cmd github depots
    cli\obsidia.cmd gmail messages --max 5
    cli\obsidia.cmd --espace client connexions

Par défaut : espace Fondateur, serveur http://127.0.0.1:8413 (variables OBSIDIA_ESPACE, OBSIDIA_URL).
Garanties : bibliothèque standard, aucun sous-processus, serveur local uniquement,
lectures + lancement de processus en lecture seule. Pas d'option --apply / --deploy / --act.
