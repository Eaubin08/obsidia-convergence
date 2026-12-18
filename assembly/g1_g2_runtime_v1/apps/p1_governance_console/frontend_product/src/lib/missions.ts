// Regroupe les états techniques d'une mission en 4 colonnes lisibles (utilisé par Missions et par l'Accueil).
export type MissionGroup = "todo" | "ai" | "check" | "done";

export const MISSION_GROUPS: Array<{ id: MissionGroup; title: string; hint: string; action: string }> = [
  { id: "todo", title: "À envoyer à l’IA", hint: "L’instruction est prête : copiez-la dans votre IA.", action: "Ouvrir" },
  { id: "ai", title: "Chez l’IA", hint: "L’IA travaille. Quand elle a fini, collez sa réponse.", action: "Coller la réponse" },
  { id: "check", title: "Retour à lire", hint: "Obsidia a lu le retour : voyez ce qui manque, le cas échéant.", action: "Voir le contrôle" },
  { id: "done", title: "Conformes", hint: "Rien de bloquant. La décision finale appartient à KX108.", action: "Relire" },
];

export function missionGroup(state: string): MissionGroup {
  if (state === "INSTRUCTION_PREPARED" || state === "INSTRUCTION_EXPORTED") return "todo";
  if (state === "EXTERNAL_TRANSMISSION_DECLARED") return "ai";
  if (state === "NATIVE_VALIDATION_REQUIRED") return "done";
  return "check";
}
