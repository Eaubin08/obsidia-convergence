// Traduit les codes d'erreur techniques du backend en messages compréhensibles.
const MESSAGES: Record<string, string> = {
  GITHUB_TOKEN_REJECTED: "GitHub a refusé cette clé. Vérifiez que vous avez copié la clé en entier (elle commence par « github_pat_ »), ou créez-en une nouvelle.",
  GITHUB_FINE_GRAINED_TOKEN_INVALID: "Cette clé n’a pas le bon format. Utilisez le bouton « Ouvrir GitHub et créer la clé » de l’étape 1.",
  GITHUB_TOKEN_REAUTHENTICATION_REQUIRED: "La clé n’est plus valable (expirée ou supprimée). Créez-en une nouvelle et collez-la ici.",
  GITHUB_PERMISSION_OR_RATE_LIMIT_DENIED: "GitHub a refusé l’accès : droits insuffisants ou trop de demandes. Réessayez dans quelques minutes.",
  GITHUB_TOKEN_STORE_UNAVAILABLE: "Impossible d’enregistrer la clé de façon sécurisée sur cet ordinateur.",
  GITHUB_ACCOUNT_NOT_AUTHENTICATED: "GitHub n’est pas encore connecté. Suivez les étapes 1 et 2.",
  GITHUB_RESOURCE_NOT_FOUND_OR_NOT_AUTHORIZED: "Ce dossier ou fichier est introuvable, ou la clé n’y donne pas accès.",
  GITHUB_FILE_EXCEEDS_READ_LIMIT: "Ce fichier est trop volumineux pour être affiché.",
  GITHUB_FILE_NOT_UTF: "Ce fichier n’est pas un fichier texte.",
  GITHUB_PROJECT_AND_REPOSITORY_REQUIRED: "Choisissez un projet et un dépôt.",
  SIGMA_TOOLING_QUORUM_INVALID: "Il faut exactement 4 avis.",
  SIGMA_AGENT_ID_INVALID_OR_DUPLICATE: "Chaque avis doit avoir un nom différent et non vide.",
  SIGMA_VOTE_SCOPE_OR_CONTENT_INVALID: "Chaque avis doit avoir un constat écrit et un verdict valide (aller de l’avant, attendre ou bloquer).",
  SIGMA_VOTE_CONFIDENCE_INVALID: "La confiance doit être un nombre entre 0 et 100 %.",
  SIGMA_VOTE_SIGNALS_INVALID: "Les inconnues, contradictions et risques doivent être de courts textes (20 au maximum par avis).",
  SIGMA_VOTE_FIELDS_INVALID: "Un avis contient un champ non autorisé : un avis ne peut pas s’attribuer une autorité.",
  GITHUB_ACCOUNT_IDENTITY_CHANGED: "La clé appartient à un autre compte GitHub que celui déjà connecté. Déconnectez-vous d’abord.",
};

export function friendlyError(reason: unknown, fallback: string): string {
  const raw = reason instanceof Error ? reason.message : String(reason ?? "");
  for (const code of Object.keys(MESSAGES)) if (raw.includes(code)) return MESSAGES[code];
  if (/^[A-Z0-9_]{6,}$/.test(raw.trim())) return fallback;
  return raw || fallback;
}
