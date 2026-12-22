# Provenance des divergences KX108/PRE

La suite ciblée native distingue quatre erreurs Sigma de version et le test PRE `test_16_17_real_clean_approved_pre_state_yields_allow` qui reçoit HOLD. Les 21 erreurs POST sont des échecs de setup de `test_kx108_post_pre_binding_v0.py`; les fixtures imposent un PRE ALLOW avant d'atteindre les cas POST. Ce résultat n'établit donc pas que chaque assertion POST a été exécutée.

Le worktree partagé observé à HEAD `1d13d5209c4e8741cc33a6022efea9cf131184e2` contient des modifications non publiées de Sigma, de l'adaptateur PRE et du stockage de décisions. Elles ajoutent et transmettent les mesures C132 à l'entrée PRE/KX. Cette divergence est classée comme affectant le chemin d'autorité; BUILD11 ne la copie pas et ne modifie pas KX108. La provenance exacte des contenus WIP est le worktree partagé à cette observation, pas un commit publié qualifié.

KX108 reste l'unique autorité. Les HOLD et les erreurs sont conservés sans conversion en SKIP ou PASS. Aucun test positif d'autorisation n'a été construit.
