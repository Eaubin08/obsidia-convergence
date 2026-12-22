# PARCOURS FONCTIONNELS & ÉCARTS RESTANTS (V13)

## Parcours navigateur vérifiés (`V13_BROWSER_FUNCTIONAL_JOURNEYS`)
- **Commande exécutée** : `START_P1_CONSOLE.ps1 -Restart` + `playwright_v12_check.py 8410`
- **Résultat** : `PLAYWRIGHT_V12_OK: 10 journeys verified, 0 errors` (incluant recherche catalogue `#cat-q`, test labo `.cat-lab-btn`, outil personnalisé `#res-add-btn`, comparateur 4 stratégies, BUILD09 labo, et BUILD10 `#fg-b10-link`).

## Écarts produit restants (`V13_REMAINING_PRODUCT_GAPS`)
1. Connecteurs SaaS externes (Shopify, HubSpot, Gmail, Odoo, Stripe) : `SYNTHETIC_DEMO_DATA` / `NOT_CONNECTED` sans OAuth client réel.
2. Mesures `C132` indépendantes (`9` règles candidates non promues) et autorisation humaine `EAH` absentes -> `22 SKIP` natifs conservés.
3. `Brody` sur `PC2` (`SOURCE_ABSENTE` sur `PC1`) et `Traducteur universel` (`Codex 1/2`) maintenus intacts en parallèle.
4. Validation manuelle du fondateur requise.
