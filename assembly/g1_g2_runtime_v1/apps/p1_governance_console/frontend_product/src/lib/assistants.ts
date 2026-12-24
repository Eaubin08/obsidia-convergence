/** Assistants, modèles, quotas et relais : le modèle, sans React ni réseau, pour être essayé seul.
 *  Un exécutable présent n'est pas une connexion, un nom de modèle n'est pas une disponibilité, un quota ancien n'est pas un quota. */
import { maitrise, situation } from "./travaux.ts";
type Any = Record<string, any>;

export type CodeA = "CONNU" | "INSTALLE" | "DETECTE" | "DISPONIBLE" | "LANCE" | "OUVERT" | "ACTIF" | "ATTENTE" | "DECONNECTE" | "PILOTABLE" | "NON_PILOTABLE" | "INCONNU";
export const ETATS_A: Record<CodeA, string> = { CONNU: "Connu", INSTALLE: "Installé", DETECTE: "Détecté", DISPONIBLE: "Disponible", LANCE: "Lancé ici", OUVERT: "Ouvert", ACTIF: "Actif", ATTENTE: "En attente", DECONNECTE: "Déconnecté", PILOTABLE: "Pilotable", NON_PILOTABLE: "Non pilotable", INCONNU: "Connexion inconnue" };
export type EtatA = { code: CodeA; source: string };
const n = (k: number, m: string) => `${k} ${m}${k > 1 ? "s" : ""}`;
/** États d'un outil. Ils ne s'excluent pas, et chacun dit d'où il vient. `locaux` : relevé d'Ollama. */
export function etats(o: Any, agents: Any[], locaux?: Any): EtatA[] {
  const r: EtatA[] = []; const put = (code: CodeA, source: string) => { r.push({ code, source }); };
  if (!o.present) { put("CONNU", "Obsidia sait s’en servir, aucun programme n’a été trouvé sur cet ordinateur"); return r; }
  put("INSTALLE", o.origine === "déclaré" ? "Déclaré par vous" : o.version_source ? `Programme trouvé. Version : ${o.version_source.toLowerCase()}` : "Programme trouvé sur cet ordinateur");
  const l = agents.filter((a) => a.tool === o.id); const c = (s: string) => l.filter((a) => situation(a) === s).length;
  if (o.id === "ollama") { if (locaux) put(locaux.service ? "DISPONIBLE" : "DECONNECTE", locaux.service ? "Le service local répond" : "Le service local ne répond pas. Obsidia ne le démarre pas"); }
  const lances = l.filter((a) => a.terminal && a.alive).length; const dehors = c("DETECTE");
  if (lances) put("LANCE", `${n(lances, "terminal").replace("terminals", "terminaux")} tenu${lances > 1 ? "s" : ""} par Obsidia`);
  if (c("ATTENTE")) put("ATTENTE", `${n(c("ATTENTE"), "session")} vous attend${c("ATTENTE") > 1 ? "ent" : ""}`);
  if (c("ACTIF")) put("ACTIF", `Activité constatée dans ${n(c("ACTIF"), "session")}`);
  if (c("OUVERT")) put("OUVERT", `${n(c("OUVERT"), "session")} ouverte${c("OUVERT") > 1 ? "s" : ""}, sans activité constatée`);
  if (dehors) put("DETECTE", `${n(dehors, "programme")} vu${dehors > 1 ? "s" : ""} par Windows hors d’Obsidia`);
  const vifs = l.filter((a) => maitrise(a)); if (vifs.some((a) => maitrise(a) === "PILOTABLE")) put("PILOTABLE", "Au moins une session est tenue par Obsidia"); else if (vifs.length) put("NON_PILOTABLE", "Ses sessions ouvertes sont dans d’autres fenêtres : elles se lisent, Obsidia ne leur écrit pas");
  if (o.id !== "ollama" && !c("ACTIF")) put("INCONNU", "Rien n’est lancé pour vérifier le compte. La première session le dira");
  return r;
}

/** Âge d'une limite. Une période terminée ne dit plus rien ; au-delà de six heures, la valeur est ancienne. */
export type EtatQ = "RECENTE" | "ANCIENNE" | "EXPIREE" | "SANS_DATE";
export function etatQuota(f: Any, at: number | undefined | null, now = Date.now() / 1000): EtatQ { if (f.reset && f.reset <= now) return "EXPIREE"; if (!at) return "SANS_DATE"; return now - at > 6 * 3600 ? "ANCIENNE" : "RECENTE"; }
export const MOTS_Q: Record<EtatQ, [string, string]> = { RECENTE: ["Récente", "Relevée il y a moins de six heures."], ANCIENNE: ["Ancienne", "D’autres usages ont pu avoir lieu depuis."], EXPIREE: ["Période terminée", "La limite a été remise à zéro depuis ce relevé. La valeur n’est plus valable."], SANS_DATE: ["Sans date", "Le relevé n’est pas daté."] };
export const NATURES_Q: Record<string, [string, string]> = { FOURNISSEUR: ["Déclarée par le fournisseur", "ok"], MESURE: ["Mesurée ici", "ok"], ESTIMATION: ["Estimation", "warn"], SAISIE: ["Notée par vous", "info"], INDISPONIBLE: ["Indisponible", ""], A_LA_DEMANDE: ["À la demande", ""], SANS_OBJET: ["Sans objet", ""] };
/** Valeur écrite telle qu'elle a été relevée. Un pourcentage n'est calculé que si les deux nombres existent. */
export function valeur(f: Any): string { const nb = (x: number) => x.toLocaleString("fr-FR", { maximumFractionDigits: 1 }); if (f.unite === "%") return `${nb(f.utilise)} % utilisés`; return f.limite ? `${nb(f.utilise)} sur ${nb(f.limite)}${f.unite ? ` ${f.unite}` : ""}` : `${nb(f.utilise)}${f.unite ? ` ${f.unite}` : ""} utilisés, limite inconnue`; }

export type Choix = { consigne: string; de: { nom: string; outil: string; id: string }; dossier?: string; depot?: string; branche?: string; demande?: string; reponse?: string; fichiers: string[]; resultats: string[]; commits: Array<{ sha: string; titre: string }> };
/** Texte d'un relais : des références choisies une à une. Rien n'est ajouté que la personne n'ait vu. */
export function composer(c: Choix): string {
  const l = (t: string, v: string[]) => (v.length ? `\n\n${t} :\n${v.map((x) => `- ${x}`).join("\n")}` : "");
  return `${c.consigne.trim()}\n\nTravail repris de : ${c.de.nom} (${c.de.outil}${c.de.id ? `, session ${c.de.id}` : ""})${c.dossier ? `\nDossier : ${c.dossier}` : ""}${c.depot ? `\nDépôt : ${c.depot}${c.branche ? `, branche ${c.branche}` : ""}` : ""}${c.demande ? `\n\nDemande initiale :\n${c.demande}` : ""}${c.reponse ? `\n\nDernière réponse de cette session :\n${c.reponse}` : ""}${l("Fichiers à lire", c.fichiers)}${l("Résultats d’essais à lire, non revérifiés", c.resultats)}${l("Commits", c.commits.map((x) => `${x.sha.slice(0, 10)} ${x.titre}`))}`;
}
