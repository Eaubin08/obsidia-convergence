# Commande unique à exécuter sur la deuxième machine (LOT D02.C)

Copier sur la deuxième machine :
- `09_DIAGNOSTIC_MACHINE.ps1`
- `p1_temoin_portable_v1.py` (SHA-256 : `e13ae86d915b1c0ab9419b85cab57b32d1aba64db7a1ea36854fc1531434045b`)

Puis exécuter **cette commande PowerShell unique** dans le dossier du kit :

```powershell
$kit = Get-Location; $hash = (Get-FileHash .\p1_temoin_portable_v1.py -Algorithm SHA256).Hash.ToLower(); if ($hash -ne "e13ae86d915b1c0ab9419b85cab57b32d1aba64db7a1ea36854fc1531434045b") { throw "SHA256 invalide: $hash" }; .\09_DIAGNOSTIC_MACHINE.ps1 -Role Complet -SortieJson .\recu_machine_externe.json | Out-Null; Get-Content .\recu_machine_externe.json
```

Rapatrier ensuite `recu_machine_externe.json` sur la machine principale (ne contient aucun secret).
Si la deuxième machine n'est pas disponible maintenant, l'état reste `ATTENTE_MACHINE_EXTERNE`.
