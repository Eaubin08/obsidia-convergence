# Garde-fou Claude Code pour Obsidia (non activé)

`obsidia_guard.py` est un **hook PreToolUse** : Claude Code l'appelle avant chaque commande ou écriture de fichier. Il bloque ce qui ne doit jamais se faire sans votre accord, et laisse passer le reste. La machine applique la règle, pas la mémoire de l'IA.

## Ce qu'il bloque
- `git push`, fusion vers `main`/`master`, `gh pr merge`
- changement de visibilité ou suppression d'un dépôt (`gh repo edit --visibility`, `gh repo delete`)
- suppression de `ObsidiaP1Backups`
- tout secret apparent (jeton GitHub, clé privée, clé API) écrit dans une commande ou un fichier

## Ce qu'il ne fait pas
Il ne lit rien, n'écrit rien, n'accède à aucun réseau. Si son entrée est illisible, il laisse passer (il ne doit jamais casser l'outil). Ce n'est pas une barrière de sécurité complète : une IA déterminée pourrait contourner une règle textuelle. C'est un filet contre les erreurs.

## L'activer (vous seul décidez)
Ajoutez ceci dans `.claude/settings.json` du projet (ou dans vos réglages utilisateur) :

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|Write|Edit|MultiEdit",
        "hooks": [
          { "type": "command", "command": "python \"C:/Users/User/obsidia-p1-product-engineering/assembly/g1_g2_runtime_v1/apps/p1_governance_console/hooks/obsidia_guard.py\"" }
        ]
      }
    ]
  }
}
```

## Le désactiver
Retirez le bloc `hooks` du fichier de réglages. Rien d'autre n'a été modifié.

## Tester à la main
```
echo {"tool_name":"Bash","tool_input":{"command":"git push"}} | python obsidia_guard.py
```
doit afficher « Bloqué par le garde-fou Obsidia… » et rendre le code 2.
