/** Convergence et patrimoine : vocabulaire et tris, sans React ni réseau, pour être essayés seuls.
 *  Une relation, un raccordement, un essai et un usage ne se déduisent jamais l'un de l'autre. */
type Any = Record<string, any>; type Ton = "" | "ok" | "warn" | "bad" | "info";
/** Les distinctions affichées pour chaque capacité. */
export const DISTINCTIONS: Array<[string, string, string]> = [
  ["SOURCES", "Présente dans les sources", "Le dossier existe sur cet ordinateur."], ["INVENTAIRE", "Inscrite à un inventaire", "Un registre la cite."], ["RUNTIME", "Service en marche", "Un programme répond à cet instant."], ["RACCORDEMENT", "Raccordée", "Un adaptateur permet de l’appeler."],
  ["ESSAIS", "Essayée", "Le dernier relevé d’essais n’a aucun échec."], ["COMPOSITION_POSSIBLE", "Composition possible", "Une relation la laisse envisager. Ce n’est pas une démonstration."], ["COMPOSITION_TESTEE", "Essayée avec un autre organe", "Un fichier d’essai réunit réellement les deux."], ["UTILISATION", "Utilisée ici", "Elle a répondu à une vraie demande."], ["CANDIDATE", "Encore candidate", "Repérée, mais rien ne permet de l’appeler."], ["DEPENDANCE_MANQUANTE", "Il lui manque quelque chose", "Source, adaptateur ou service."], ["AUTORISATION", "Autorisée à agir", "KX108 aurait autorisé un effet réel."],
];
export const POPULATIONS: Array<[string, string, string]> = [["NATIVE", "Capacités natives", "Reprises dans OBSIDIA_UNIFIED."], ["INTERFACE", "Dans l’interface", "Ce que les pages d’organes proposent. Elles s’appuient souvent sur une capacité native."], ["CANDIDATE", "Candidates", "Repérées, non raccordées."]];
export const RELATIONS: Record<string, [string, Ton, string]> = { CODE: ["Lue dans le code", "ok", "Un appel ou un import a été relu."], CONTRAT: ["Inscrite dans un contrat", "info", "Un contrat la prévoit. Il ne prouve pas l’appel."], DOCUMENTEE: ["Documentée", "info", "Un document la décrit."], HISTORIQUE: ["Historique", "", "Vraie à une époque, non recontrôlée."], CANDIDATE: ["Candidate", "warn", "Proposée, à confirmer."], NON_VERIFIEE: ["Non vérifiée", "warn", "Aucune preuve trouvée."] };
export const PIECES: Record<string, [string, Ton]> = { PARTIELLE: ["Partielle", "warn"], LOCALE: ["Vérifiée en local", "info"], LECTURE: ["Lecture seule", "info"], NON_DEMONTREE: ["Non démontrée", "warn"], POINT_D_ATTENTE: ["En attente", ""] };
export const CITATIONS: Record<string, [string, Ton]> = { CITATION_RETROUVEE: ["Citation retrouvée dans la source", "ok"], CITATION_CHANGEE: ["La source a changé depuis", "warn"], ABSENTE: ["Source introuvable", "bad"] };
/** Ce qu'on peut dire d'une paire d'organes, du plus établi au moins établi. Chaque mention a sa propre preuve. */
export function mentions(p: Any): Array<[string, Ton, string]> {
  const l: Array<[string, Ton, string]> = [];
  if (p.usages.length) l.push(["Utilisés ensemble ici", "ok", `${p.usages.length} échange(s) réel(s)`]);
  if (p.essayee) l.push(["Essai commun réussi", "ok", `${p.compositions.filter((c: Any) => c.statut === "ESSAYEE").length} relevé(s) sans échec`]); else if (p.compositions.length) l.push(["Essai commun avec échecs", "warn", "Le relevé contient des échecs"]);
  if (p.pieces.length) l.push(["Constat du socle", "info", `${p.pieces.length} document(s)`]);
  if (p.relations.length) l.push([p.relations.some((r: Any) => r.statut === "CODE") ? "Relation lue dans le code" : "Relation décrite", p.relations.some((r: Any) => r.statut === "CODE") ? "info" : "", `${p.relations.length} relation(s)`]);
  return l;
}
/** Une paire qui n'a qu'une relation reste « seulement décrite » : rien ne montre qu'elle fonctionne. */
export const seulementDecrite = (p: Any) => !p.usages.length && !p.compositions.length && !p.pieces.length;
const poids = (p: Any) => (p.usages.length ? 8 : 0) + (p.essayee ? 4 : p.compositions.length ? 2 : 0) + (p.pieces.length ? 1 : 0);
export const trierPaires = (l: Any[]) => [...l].sort((a, b) => poids(b) - poids(a) || a.id.localeCompare(b.id));
export const ouiNon = (e: Any | undefined): [string, Ton] => (e?.oui === true ? ["oui", "ok"] : e?.oui === false ? ["non", ""] : ["non établi", ""]);

export const TYPES: Array<[string, string]> = [["FONDATEUR", "Documents fondateurs"], ["DECISION", "Décisions"], ["CONTRAT", "Contrats"], ["RAPPORT", "Rapports"], ["PREUVE", "Preuves"], ["TEST", "Tests"], ["CAMPAGNE", "Campagnes et résultats"], ["DEMONSTRATION", "Démonstrations"], ["CARTOGRAPHIE", "Cartographies et registres"], ["LIVRAISON", "Livraisons"], ["ARCHIVE", "Archives"], ["DOCUMENT", "Autres documents"]];
export const STATUTS_P: Record<string, [string, Ton, string]> = { TRAVAIL: ["Document de travail", "", "Rien n’indique qu’il a été relu ou clos."], HISTORIQUE: ["Rapport historique", "", "Il décrit son époque, pas l’état actuel."], EXPERIMENTAL: ["Résultat expérimental", "info", "Un essai borné, avec ses conditions."], FORMELLE: ["Preuve formelle", "info", "Source formelle. Obsidia ne l’a pas recompilée."], HYPOTHESE: ["Hypothèse", "warn", "À éprouver."], PARTIEL: ["Résultat partiel", "warn", "Incomplet ou en attente."], CANDIDAT: ["Candidat", "warn", "Proposé, non retenu."] };
export const CONTROLES: Record<string, [string, "ok" | "warn" | "error" | "info"]> = { INTEGRE: ["Le fichier est identique à celui de la liste d’empreintes.", "ok"], DIFFERENT: ["Le fichier diffère de la liste d’empreintes.", "error"], SANS_EMPREINTE: ["Aucune liste d’empreintes voisine ne cite ce fichier.", "info"] };
export const DOCS: Record<string, [string, Ton]> = { CONFORME: ["Document inchangé depuis sa lecture", "ok"], MODIFIE: ["Modifié depuis sa lecture : citations à revoir", "warn"], ABSENT: ["Introuvable", "bad"] };
