# Registre des Écarts (Non Bloquants)

1. **Ragnarok** : Non connecté dans le runtime G1/G2 (`ragnarok = NOT_CONNECTED`). Affiché explicitement comme non raccordé dans l'interface.
2. **Exécution métier (CREATE / UPDATE / APPLY / WORLD_ACTION)** : Maintenue volontairement en `HOLD` par le runtime natif (`KX108_ONLY`). Aucune écriture métier possible depuis la console.
3. **Adaptateurs LLM externes (Claude, Hermes, Qwen, MCP)** : Déclarés dans le catalogue des adaptateurs mais non raccordés par défaut (`NOT_CONNECTED`) afin de respecter l'absence d'exigence de connexion payante.
4. **Chiffres Brody fondateur** : Conservés à titre `INDICATIVE_UNCONSOLIDATED` en attente d'import des manifestes consolidés PC2.
