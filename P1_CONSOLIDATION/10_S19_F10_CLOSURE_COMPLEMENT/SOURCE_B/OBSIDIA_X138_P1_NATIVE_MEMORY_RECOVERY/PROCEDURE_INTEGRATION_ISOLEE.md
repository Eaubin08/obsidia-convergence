# Procédure d'intégration isolée PC1

Cette procédure ne modifie aucune source X138/Brody/KX108 et n'autorise aucune activation souveraine.

1. Décompresser le ZIP dans un environnement virtuel neuf, hors dépôt canonique P1.
2. Vérifier `SOURCE_MANIFEST.json` puis l'empreinte SHA-256 du ZIP.
3. Positionner le `PYTHONPATH` sur la racine du pack uniquement.
4. Importer les modules sans lancer de serveur : `persistent_fractal_memory`, `live_session_memory`, `memory_native_cognitive_join`, `multidimensional_memory`, `memory_tree_consumption`, `brody.memory.fractal`, `brody.memory.ars_ard`.
5. Exécuter uniquement les tests copiés dans `tests/`, en mode sans réseau et sans dossier de données actif.
6. Construire un checkpoint synthétique non privé, valider son digest, le persister dans un répertoire temporaire, le recharger dans un nouveau processus et comparer le digest.
7. Tester l'association à une identité/juridiction synthétique et vérifier le fail-closed sur provenance absente, preuve absente, accès interdit et mandat expiré.
8. Vérifier que les sorties portent `KX108_ONLY`, `advisory_only=true`, `memory_write=false` et `emits_act=false`.
9. Tester l'ablation mémoire : OFF doit produire un état d'insuffisance sans hallucination ; ON doit enrichir seulement le contexte autorisé.
10. Produire un rapport de validation PC1 séparé. Ne promouvoir le pack dans P1 qu'après revue humaine et décision explicite.

## Commandes de démonstration isolée proposées

```powershell
python -m pytest tests/test_brody_native_memory_response_c2b_m4b1a.py tests/test_brody_native_memory_product_switch_c2b_m4b2b.py tests/test_brody_memory_retrieval_query_c2b_m4b2b_p2a.py -q
python -m pytest tests/test_brody_real_cognitive_join_native_memory_c2b_m4b2a.py tests/test_brody_project_memory_native_c2b_m4b3.py -q
```

Ces commandes sont des tests existants transférés, pas une preuve exécutée pendant le présent audit.

## Interdictions

Ne pas copier les bases actives, checkpoints de production, secrets, clés privées, registres actifs ou états de replay. Ne pas appliquer `UCR29_FINAL_PATCH.patch`. Ne pas démarrer les serveurs UCR, Qwen ou Writer réel dans le cadre de ce pack.
