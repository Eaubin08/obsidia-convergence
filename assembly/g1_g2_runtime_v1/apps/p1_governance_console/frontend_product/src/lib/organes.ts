/** Organes natifs : le vocabulaire et les règles d'affichage, sans React ni réseau, pour être essayés seuls.
 *  Un état n'en entraîne aucun autre, une panne n'est jamais un résultat, et rien n'est joint à une demande sans avoir été coché. */
type Any = Record<string, any>;
export type Niveau = "utiliser" | "comprendre" | "architecture" | "sources";
export const NIVEAUX: Array<[Niveau, string]> = [["utiliser", "Utiliser"], ["comprendre", "Comprendre"], ["architecture", "Architecture"], ["sources", "Sources et preuves"]];
export const niveauDe = (v: string | null): Niveau => (NIVEAUX.some((x) => x[0] === v) ? (v as Niveau) : "utiliser");

export const ETATS_C: Array<[string, string, string]> = [
  ["EXISTANTE", "Existante", "La source est présente sur cet ordinateur."], ["TESTEE", "Testée", "Un relevé d’essais accompagne la source, sans échec."], ["RACCORDEE", "Raccordée", "Un adaptateur permet de l’appeler."],
  ["DISPONIBLE", "Disponible", "Le dernier appel réel a reçu une réponse."], ["AUTORISEE", "Autorisée", "KX108 aurait autorisé un effet réel. Une lecture n’en demande pas."],
];
/** oui, non, ou non établi. L'absence d'information n'est pas un « non ». */
export const mot = (e: Any | undefined, code: string): [string, "" | "ok" | "warn"] => (code === "AUTORISEE" ? (e?.oui ? ["oui", "ok"] : e?.oui === null ? ["sans objet", ""] : ["non", ""]) : e?.oui === true ? ["oui", "ok"] : e?.oui === false ? ["non", ""] : ["non établi", "warn"]);
export const NATURES_C: Record<string, string> = { LECTURE: "Lecture", PROPOSITION: "Proposition", EFFET: "Effet réel", DECISION: "Décision" };
export const STATUTS: Record<string, [string, "" | "ok" | "warn" | "bad" | "info"]> = { EN_COURS: ["Réponse en cours", "info"], REPONSE: ["Réponse reçue", "ok"], REFUS: ["Demande refusée par l’organe", "warn"], ERREUR: ["Pas de réponse : panne ou absence", "bad"], INTERROMPU: ["Interrompu", "warn"] };
export const SERVICES: Record<string, [string, "" | "ok" | "warn" | "bad"]> = { REPOND: ["Répond", "ok"], PORT_OUVERT: ["Un programme écoute", "ok"], SOURCE_LUE: ["Source lisible", "ok"], SOURCE_SANS_RUNTIME: ["Source sans service", ""], ARRETE: ["Arrêté", ""], INACCESSIBLE: ["Inaccessible", "bad"] };
const RAISONS: Record<string, string> = {
  RUNTIME_ABSENT: "Le programme de cet organe est introuvable sur cet ordinateur.", ORGANE_SANS_REPONSE: "L’organe a été appelé et n’a rien rendu.", DELAI_DEPASSE: "L’organe n’a pas répondu à temps.", UWG_UNREACHABLE: "Le service du graphe ne répond pas. Obsidia ne le démarre pas.", P1_SERVICE_NOT_REACHABLE: "Le service P1 ne répond pas.",
  MESSAGE_REQUIRED: "Écrivez votre demande.", MESSAGE_TROP_LONG: "Demande et contexte dépassent 2 000 caractères. Raccourcissez, ou décochez des références.", CAPACITE_NON_RACCORDEE: "Cette capacité existe, mais rien ne permet de l’appeler.", ESPACE_INVALIDE: "Cet espace n’est pas reconnu.", SOURCE_VIDE_OU_TROP_LONGUE: "Le texte est vide ou dépasse 60 Ko.", FORMAT_NON_SAISISSABLE: "Ce format ne se saisit pas en texte.", PLAN_D_UN_AUTRE_ESPACE: "Cette proposition vient d’un autre espace. Refaites la demande ici.", DEMANDE_INVALIDE: "La demande est incomplète.",
};
export const raison = (r: string) => RAISONS[r] || (/^P1_SERVICE/.test(r) ? `Le service P1 n’a pas démarré (${r}).` : r);

export type Ref = { label: string; ref: string; organe?: string; le?: number };
/** Références qu'un résultat permet de garder. Seulement ce que l'organe a réellement rendu. */
export function referencesDe(organe: string, r: Any | null | undefined): Ref[] {
  if (!r) return []; const l: Array<[unknown, unknown]> = organe === "memoire" ? (r.results || []).map((x: Any) => [x.title, x.source_ref]) : organe === "uwg" ? (r.nodes || []).map((x: Any) => [x.label, `graphe:${x.id}`]) : organe === "preuves" && r.root ? [["Racine scellée", r.root]] : ["translator", "reverse"].includes(organe) && r.result_sha256 ? [[`${r.source_format} vers ${r.target_format}`, `sha256:${r.result_sha256}`]] : organe === "brody" ? (r.reply?.sources || []).map((x: string) => ["Fiche citée par Brody", x]) : [];
  return l.filter((x) => x[0]).map(([a, b]) => ({ label: String(a).slice(0, 160), ref: String(b || "").slice(0, 300), organe }));
}
export const memeRef = (a: Ref, b: Ref) => a.label === b.label && a.ref === b.ref;
/** Même texte que celui que l'hôte transmet : la personne voit exactement ce qui part. */
export const texteTransmis = (m: string, l: Ref[]) => (l.length ? `${m.trim()}\n\nContexte choisi :\n${l.map((x) => `- ${x.label}${x.ref ? ` : ${x.ref}` : ""}`).join("\n")}` : m.trim());

/** Formats que la personne peut taper, et leurs arrivées : tirés du catalogue, en suivant les passages déclarés. */
export function arrivees(edges: Any[], depart: string): string[] { const vu = new Set<string>(); const file = [depart]; while (file.length) { const a = file.shift()!; for (const e of edges) if (e.source === a && !vu.has(e.target)) { vu.add(e.target); file.push(e.target); } } vu.delete(depart); return [...vu]; }
const F: Record<string, string> = { JSON_TEXT: "Texte JSON", JSON_VALUE: "Valeur JSON", IR_VALUE: "Représentation commune (IR)", PYTHON_SOURCE: "Code Python", PYTHON_AST: "Arbre syntaxique Python", PYTHON_BYTECODE: "Bytecode Python", HTML_TEXT: "Page HTML", HTML_DOM: "Structure HTML", SQL_SELECT: "Requête SQL", SQLITE_QUERY_PLAN: "Plan de requête SQLite", CSV_BYTES: "Tableau CSV", TABULAR_DATA: "Données en tableau", ARROW_IPC_BYTES: "Fichier Arrow" };
export const formatNom = (k: string) => F[k] || k;
/** Ce que vaut un passage. « Exact » n'est jamais déduit : il faut une égalité contrôlée sur la valeur donnée. */
export function portee(r: Any): string[] { const l: string[] = []; if (r.restoration) l.push(r.restoration.restored_equals_source ? "La source gardée a été rendue à l’identique. Ce n’est pas une inversion." : "La source rendue diffère de la source gardée."); if (r.reversible_exact === true) l.push("Égalité contrôlée sur cette valeur. Elle ne vaut pas pour toutes les valeurs."); if (r.reversible_exact === false) l.push("La valeur revenue est différente."); if (r.verification && !r.verification.semantic_equivalence_verified) l.push("Résultat candidat : l’équivalence de sens n’a pas été vérifiée."); if (r.information_loss?.length) l.push(`Pertes déclarées : ${r.information_loss.join(", ")}`); if (r.verification && r.information_loss && !r.information_loss.length) l.push("Aucune perte déclarée par ce passage."); if (r.inverses?.some((x: string) => /NOT_/.test(x))) l.push("Au moins une étape ne se remonte pas."); return l; }
/** Étapes d'un travail d'Obsidure. Aucune ne vaut la suivante. */
export function etapes(x: { plan: boolean; changements: boolean; compile?: boolean }): Array<[string, string, "" | "ok" | "warn" | "bad"]> { return [["Proposition", x.plan ? "montrée, non écrite" : "aucune en attente", x.plan ? "warn" : ""], ["Candidat", x.changements ? "écrit dans le dossier confiné" : "aucun", x.changements ? "warn" : ""], ["Validation", x.compile === undefined ? "pas de contrôle relevé ici" : x.compile ? "le code compile" : "le code ne compile pas", x.compile === undefined ? "" : x.compile ? "ok" : "bad"], ["Autorisation", "non demandée à KX108", ""], ["Exécution réelle", "aucune", ""]]; }
