/** Organisation réelle : natures, force des rattachements et regroupements. Sans React ni réseau, pour être essayé seul.
 *  Un nom semblable ou une proximité ne prouve rien, et rien ici ne transforme une hypothèse en fait. */
type Any = Record<string, any>;
export const STATUTS: Record<string, [string, "" | "ok" | "warn" | "bad" | "info", string]> = {
  VALIDEE: ["Validée par vous", "ok", "Rattachement que vous avez fait vous-même."], OBSERVEE: ["Observée", "info", "Fait lu directement : adresse du dépôt, code ou contrat."], DERIVEE: ["Déduite", "", "Déduite du nom du dossier ou de la branche, selon le registre."],
  CANDIDATE: ["Candidate", "warn", "Son nom cite un projet. Ce n’est pas une preuve."], CONTRADICTOIRE: ["Contradictoire", "bad", "Des sources se contredisent. Aucune n’est effacée."], INCONNUE: ["Inconnue", "", "Aucun fait ne le rattache à un projet."], HORS: ["Autre auteur", "", "Dépôt d’un tiers, tenu à part."] };
export const NATURES: Record<string, string> = { DEPOT: "Dépôt", COPIE: "Copie de travail", LIVRAISON: "Livraison", PAQUET: "Paquet", ARCHIVE: "Archive", RAPPORT: "Rapport", DOCUMENT: "Document", PREUVE: "Preuve consignée", RESULTAT: "Résultat d’essai", DOSSIER: "Dossier" };
export const ANOMALIES: Record<string, string> = { REFERENCE_CASSEE: "Références cassées", COPIE_INTROUVABLE: "Copies de travail introuvables", DISPARU_DEPUIS: "Emplacements disparus", COPIES_MULTIPLES: "Dépôts en plusieurs exemplaires", DEPOT_IMBRIQUE: "Dépôts imbriqués", CONTRADICTION: "Sources qui se contredisent", VARIANTE_DE_NOM: "Noms presque identiques", DOSSIER_ET_ARCHIVE: "Dossier et archive du même nom", LIVRAISON_SANS_PROJET: "Livraisons sans projet", ARCHIVE_SANS_PROJET: "Archives sans projet" };
export const SOURCES: Record<string, string> = { nov: "Cartographie de novembre", r05: "Cartographie UI-R05", r07: "Cartographie UI-R07", registre: "Registre d’Obsidia", fondateur: "Vos rattachements" };
export const CONFIANCES: Record<string, [string, "" | "ok" | "warn"]> = { FORTE: ["Confiance forte", "ok"], MOYENNE: ["Confiance moyenne", ""], FAIBLE: ["Confiance faible", "warn"], ATTENDRE: ["À ne pas déplacer maintenant", "warn"] };
/** Statut d'une relation du registre. La validation vient d'une instruction du fondateur, pas du code. */
export function relation(r: Any): string { if (r.status === "CANDIDATE") return "CANDIDATE"; if (r.status === "NON_VERIFIEE") return "INCONNUE"; if (String(r.source || "").startsWith("Instruction")) return "VALIDEE"; return r.status === "CODE" || r.status === "CONTRAT" ? "OBSERVEE" : "DERIVEE"; }
const nu = (p: string) => p.replace(/\//g, "\\").replace(/\\+$/, "").toLowerCase();
export const sous = (a: string, b: string) => { const x = nu(a), y = nu(b); return !!y && (x === y || x.startsWith(`${y}\\`)); };
export const sessionsDe = (i: Any, agents: Any[]) => agents.filter((a) => a.cwd && sous(a.cwd, i.path));

export const PAR: Array<[string, string]> = [["projet", "Projet"], ["chantier", "Chantier"], ["organe", "Organe"], ["depot", "Dépôt"], ["branche", "Branche"], ["nature", "Nature"], ["statut", "Preuve du rattachement"], ["date", "Date"], ["source", "Source"], ["session", "Session"]];
/** Groupes d'un élément. Un élément lié à deux projets figure dans les deux vues ; il n'existe qu'une fois sur le disque. */
export function groupes(i: Any, par: string, now: number, agents: Any[] = []): Array<[string, string]> {
  const l = (v: Any[] | undefined, f: (x: Any) => [string, string], vide: string): Array<[string, string]> => (v?.length ? [...new Map(v.map(f)).entries()] : [["", vide]]);
  switch (par) {
    case "chantier": return l([...(i.chantiers || []), ...(i.works || [])], (x) => [x.id, x.name], "Sans chantier");
    case "organe": return l(i.projects, (x) => [x.family, x.family], "Sans organe");
    case "depot": return i.repo ? [[i.family || i.repo, i.repo]] : [["", "Hors dépôt"]];
    case "branche": return i.branch ? [[i.branch, i.branch]] : [["", "Sans branche"]];
    case "nature": return [[i.kind, NATURES[i.kind] || i.kind]];
    case "statut": return [[i.statut, STATUTS[i.statut]?.[0] || i.statut]];
    case "date": { const j = i.at ? (now - i.at) / 86400 : Infinity; return [j < 1 ? ["a", "Moins d’un jour"] : j < 7 ? ["b", "Moins d’une semaine"] : j < 30 ? ["c", "Moins d’un mois"] : j < 90 ? ["d", "Moins de trois mois"] : j < Infinity ? ["e", "Plus ancien"] : ["f", "Date inconnue"]]; }
    case "source": { const s = [...(i.projects?.length ? ["registre"] : []), ...(i.chantiers?.length ? ["fondateur"] : []), ...(i.variantes || []).map((x: Any) => x.source)]; return s.length ? [...new Set(s)].map((x) => [x, SOURCES[x] || x]) : [["", "Aucune source"]]; }
    case "session": return l(sessionsDe(i, agents), (x) => [x.key, x.name], "Sans session");
    default: return l(i.projects, (x) => [x.id, x.name], i.statut === "HORS" ? "Autres auteurs" : "Sans projet");
  }
}
const ORDRE_STATUT = ["CONTRADICTOIRE", "VALIDEE", "OBSERVEE", "DERIVEE", "CANDIDATE", "INCONNUE", "HORS"];
export function regrouper(items: Any[], par: string, now: number, agents: Any[] = []): Array<{ id: string; nom: string; items: Any[] }> {
  const m = new Map<string, { id: string; nom: string; items: Any[] }>(); for (const i of items) for (const [id, nom] of groupes(i, par, now, agents)) { const g = m.get(id); if (g) g.items.push(i); else m.set(id, { id, nom, items: [i] }); }
  const vide = (g: { id: string }) => (g.id === "" ? 1 : 0); return [...m.values()].sort((a, b) => vide(a) - vide(b) || (par === "date" ? a.id.localeCompare(b.id) : par === "statut" ? ORDRE_STATUT.indexOf(a.id) - ORDRE_STATUT.indexOf(b.id) : b.items.length - a.items.length || a.nom.localeCompare(b.nom, "fr")));
}
/** Tous les mots doivent se trouver dans l'élément. L'ordre n'importe pas. */
export function chercher(items: Any[], texte: string): Any[] { const plat = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); const w = plat(texte).split(/\s+/).filter(Boolean); if (!w.length) return items; return items.filter((i) => { const t = plat([i.name, i.path, i.branch, i.repo, NATURES[i.kind], ...(i.projects || []).map((p: Any) => p.name), ...(i.works || []).map((p: Any) => p.name), ...(i.chantiers || []).map((p: Any) => p.name)].filter(Boolean).join(" ")); return w.every((x) => t.includes(x)); }); }
