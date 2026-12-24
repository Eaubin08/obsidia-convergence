/** Gouvernance assistée : le vocabulaire et les règles d'affichage, sans React ni réseau, pour être essayés seuls.
 *  Cet écran n'accorde rien. HOLD reste HOLD, une raison inconnue est dite inconnue, et une simulation ne passe jamais pour une preuve. */
import type { Code } from "../shared/etat";
type Any = Record<string, any>;
type Ton = "" | "ok" | "warn" | "bad" | "info";
export const ETAPE: Record<string, [string, Ton]> = {
  FAIT: ["fait", "ok"], A_FAIRE: ["à faire", ""], INCOMPLET: ["incomplet", "warn"], EN_COURS: ["réponse attendue", "info"], HOLD: ["HOLD", "warn"], REFUS: ["refusé", "bad"], ERREUR: ["pas de réponse", "bad"],
  PERIMEE: ["à refaire", "warn"], NON_ATTEINTE: ["non atteinte", ""], NON_RACCORDEE: ["non raccordée ici", ""], SANS_OBJET: ["sans objet", ""],
};
/** Un état que l'écran ne connaît pas est montré tel quel, sans couleur favorable. */
export const etape = (c: string): [string, Ton] => ETAPE[c] || [c, "warn"];
export const DOSSIER: Record<string, [string, Code]> = { EN_PREPARATION: ["En préparation", "EXAMINER"], HOLD: ["KX108 : HOLD", "ATTENTE"], REFUS: ["Refusé", "BLOQUE"], FAIT: ["Réponse reçue", "EXAMINER"] };
export const dossier = (c: string): [string, Code] => DOSSIER[c] || [c, "NON_VERIFIE"];
export const NATURES: Record<string, [string, string, Ton]> = {
  NATIVE: ["Trace native", "Rendue par un module natif et enregistrée par P1.", "ok"], CONTROLE: ["Résultat de contrôle", "Un contrôle a été fait. Ce n’est pas une autorisation.", "info"], RAPPORT: ["Rapport historique", "Raconte un travail passé. À vérifier dans sa source.", ""],
  JOURNAL: ["Journal technique", "Trace de fonctionnement, sans valeur de décision.", ""], SIMULATION: ["Simulation", "Exemple fictif. Ne prouve rien sur une vraie opération.", "warn"], DECLARATION: ["Déclaration", "Écrit par une personne. Non vérifié.", ""], INVALIDE: ["Preuve invalide", "L’empreinte ne correspond pas à son contenu.", "bad"],
};
export const naturePreuve = (c?: string) => NATURES[c || ""] || ["Origine non établie", "Rien ne permet de qualifier cette trace.", "warn"] as [string, string, Ton];
/** Nature d'un événement du journal de P1. Même règle que l'hôte. */
export const natureTrace = (p: string) => (p === "REAL_NATIVE" ? "NATIVE" : p === "READONLY_CONNECTED" ? "CONTROLE" : /SYNTH|DEMO|SIMUL/.test(p) ? "SIMULATION" : /IMPORT|HISTOR|REPORT/.test(p) ? "RAPPORT" : "JOURNAL");
/** Une phrase pour dire où en est le dossier, sans jamais annoncer plus que la dernière réponse. */
export function phrase(d: Any): string {
  const e = (id: string) => d.parcours?.find((x: Any) => x.id === id)?.etat; const dec = e("decision");
  if (dec === "HOLD") return "KX108 a répondu HOLD. Rien n’a été exécuté, et ce n’est pas une panne."; if (dec === "REFUS") return "KX108 a refusé. Rien n’a été exécuté.";
  if (dec === "PERIMEE") return "Vous avez modifié la demande : la réponse de KX108 ne vaut plus pour elle."; if (dec === "ERREUR") return "KX108 n’a pas pu être joint. Aucune réponse n’est supposée."; if (dec === "FAIT") return "KX108 a répondu. L’exécution reste à la chaîne native.";
  return d.manques?.length ? `Il manque ${d.manques.join(" et ")}.` : "Demande complète. Aucune décision n’a encore été demandée.";
}
/** Lignes saisies, une par ligne, sans doublon ni ligne vide. */
export const lignes = (t: string) => [...new Set(t.split("\n").map((x) => x.trim()).filter(Boolean))].slice(0, 30);
/** Huit états d'une capacité gouvernée. Aucun n'en entraîne un autre. */
export const ETATS_G: Array<[string, string]> = [["EXISTANTE", "Existante"], ["DOCUMENTEE", "Documentée"], ["TESTEE", "Testée"], ["RACCORDEE", "Raccordée"], ["DISPONIBLE", "Disponible"], ["AUTORISEE", "Autorisée"], ["BLOQUEE", "Bloquée"], ["CANDIDATE", "Candidate"]];
export type Oui = { oui: boolean | null; preuve: string };
/** Compose les huit états à partir du catalogue des organes. Ce que le catalogue ne dit pas reste « non établi ». */
export function etatsGouvernes(o: Any, c: Any, hold: boolean | null): Record<string, Oui> {
  const e = c.etats || {}; const docs: Any[] = (o.docs || []).filter((x: Any) => x.present); const effet = c.nature === "EFFET" || c.nature === "DECISION"; const relie = e.RACCORDEE?.oui === true;
  return { EXISTANTE: e.EXISTANTE, TESTEE: e.TESTEE, RACCORDEE: e.RACCORDEE, DISPONIBLE: e.DISPONIBLE, AUTORISEE: e.AUTORISEE,
    DOCUMENTEE: { oui: docs.length > 0, preuve: docs.length ? `Document présent : ${String(docs[0].path).split("\\").pop()}` : "Aucun document présent pour cet organe" },
    BLOQUEE: effet ? { oui: hold, preuve: hold === null ? "État de la chaîne native non lu" : hold ? "Les préconditions natives répondent HOLD" : "Aucun HOLD relevé" } : { oui: false, preuve: "Lecture ou proposition : KX108 n’a rien à bloquer" },
    CANDIDATE: { oui: c.nature === "PROPOSITION" || (e.EXISTANTE?.oui === true && !relie), preuve: c.nature === "PROPOSITION" ? "Rend une proposition, à examiner" : relie ? "Raccordée" : "Présente, sans adaptateur" } };
}
