# Portée de régression P1

La régression finale s’exécute depuis `assembly/g1_g2_runtime_v1` sur les suites intégration et non-sovereignty du runtime avec fixtures synthétiques. Les preuves G4P existantes, signatures, stores anti-rejeu, registres protégés, endpoints live, USB et Writer ne sont pas rejoués ni mutés. Les suites qui nécessitent réseau, services ou secrets sont d’abord identifiées par leur marqueur; elles ne sont pas remplacées par de faux endpoints.

Le résultat exact de la passe finale est consigné dans `RESULTATS_REGRESSION_GLOBALE.json`. Un échec préexistant est séparé d’une régression; aucun résultat attendu ne sera assoupli.
